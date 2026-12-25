"""Views for the whole project (Chapters 39, 42, and 60)."""
import logging

from django.conf import settings
from django.contrib.auth.decorators import (
    login_not_required, login_required,
)
from django.contrib.auth.models import AnonymousUser
from django.core.cache import caches
from django.core.files.storage import default_storage
from django.db import Error as DBError, connection
from django.db.models import Q
from django.http import (
    FileResponse, Http404, HttpResponse,
    HttpResponseBadRequest, HttpResponseServerError,
)
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.template import loader
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import (
    require_POST, require_safe,
)
from django.views.i18n import set_language

from accounts.models import Profile
from api.problems import problem
from events.models import Announcement, Event, EventPhoto
from registrations.models import Registration

from .caches import CacheUnavailable

logger = logging.getLogger(__name__)

# Seconds a busy client is asked to wait (Chapter 58).
BUSY_RETRY_AFTER = 60


def busy(request):
    """Answer 503 when a strict cache is unavailable.

    Rendered without a RequestContext, as the 500 page is.
    An API client gets problem details instead of a page.
    Retry-After says when to try again; the page's link
    asks again for the same address, if it is this site's.
    """
    if request.path.startswith('/api/'):
        response = problem(
            503, 'Otahque is busy. Nothing was changed. '
                 'Try again in a minute.')
    else:
        again = request.get_full_path()
        if not url_has_allowed_host_and_scheme(
                again, allowed_hosts=None):
            again = '/'
        template = loader.get_template('503.html')
        response = HttpResponse(template.render({
            'site_name': settings.SITE_NAME,
            'request_id': getattr(request, 'id', ''),
            'again': again,
        }), status=503)
    response['Retry-After'] = str(BUSY_RETRY_AFTER)
    return response


def server_error(request):
    """Show the 500 page, with the request's reference.

    Like Django's own, it renders without a RequestContext:
    context processors may need the database, which may be
    what failed. So it passes the few values it shows.
    """
    template = loader.get_template('500.html')
    return HttpResponseServerError(template.render({
        'site_name': settings.SITE_NAME,
        'support_email': settings.SUPPORT_EMAIL,
        'request_id': getattr(request, 'id', ''),
    }))


def may_see(path, user):
    """Return whether user may fetch the stored file at path.

    Each file belongs to one row, and the row's own rule
    decides: an event's cover and gallery follow the event
    page; a photo is seen by its owner, and by anyone who
    may see an event its owner organizes. A file no row
    names is not found.
    """
    folder = path.split('/')[0]
    if folder == 'covers':
        event = get_object_or_404(Event, cover=path)
        return event.is_visible_to(user)
    if folder == 'gallery':
        photo = get_object_or_404(EventPhoto, image=path)
        return photo.event.is_visible_to(user)
    if folder == 'photos':
        profile = get_object_or_404(Profile, photo=path)
        if profile.user == user:
            return True
        events = Event.objects.organized_by(profile.user)
        return any(e.is_visible_to(user) for e in events)
    raise Http404('No such file.')


@login_not_required
@require_safe
def media(request, folder, name):
    """Send an uploaded picture to those who may see it.

    Public even under login-by-default (Chapter 39), because
    published events' pictures are; may_see() decides each
    file. Others get 404, as for a hidden event.
    """
    path = f'{folder}/{name}'
    if not may_see(path, request.user):
        raise Http404('No such file.')
    if not default_storage.exists(path):
        raise Http404('No such file.')
    public = may_see(path, AnonymousUser())
    if getattr(settings, 'MEDIA_OBJECT_STORAGE', False):
        # Chapter 64: the bucket is private, so the reader
        # gets a link that expires. The browser may reuse the
        # redirect for less time than the link has left.
        response = redirect(default_storage.url(path))
        if public:
            left = max(settings.AWS_QUERYSTRING_EXPIRE - 60, 0)
            response['Cache-Control'] = (
                f'private, max-age={left}')
        else:
            response['Cache-Control'] = 'private, no-cache'
        return response
    response = FileResponse(default_storage.open(path))
    # Names are random and never reused, so a browser may
    # keep a public picture; a private one is checked again.
    if public:
        response['Cache-Control'] = 'public, max-age=3600'
    else:
        response['Cache-Control'] = 'private, no-cache'
    return response


def csrf_failure(request, reason=''):
    """Explain a refused form (Chapter 60): CSRF_FAILURE_VIEW.

    Django calls this when a POST lacks a valid CSRF token.
    Usually a page stayed open too long, or cookies are
    off; rarely, another site posted. The link reopens the
    page the form came from, if it was this site's. The
    technical reason is shown only while developing.
    """
    again = request.META.get('HTTP_REFERER', '')
    if not url_has_allowed_host_and_scheme(
            again, allowed_hosts={request.get_host()},
            require_https=request.is_secure()):
        again = ''
    return render(request, '403_csrf.html', {
        'again': again,
        'reason': reason if settings.DEBUG else '',
    }, status=403)


def bad_request(request, exception):
    """Show the 400 page (Chapter 60): handler400.

    Django answers 400 for a request it cannot trust, such
    as a Host header not in ALLOWED_HOSTS. Like the 500
    page, it renders without a RequestContext, since such a
    request is unsafe to read further.
    """
    template = loader.get_template('400.html')
    return HttpResponseBadRequest(template.render({
        'site_name': settings.SITE_NAME,
        'request_id': getattr(request, 'id', ''),
    }))


@login_not_required
@require_POST
def choose_language(request):
    """Show the page in the language chosen (Chapter 61).

    Django's set_language sends the visitor back to the
    page they were on, at its address in that language, and
    remembers the choice in a cookie. A member's choice is
    also kept on their profile: emails and the page after
    sign-in use it.
    """
    response = set_language(request)
    language = request.POST.get('language')
    if (request.user.is_authenticated
            and language in dict(settings.LANGUAGES)):
        Profile.objects.filter(user=request.user).update(
            language=language)
    return response


@login_required
def dashboard(request):
    """Show a member's places, events they run, and news.

    Chapter 62: each list stops at five rows; the See all
    links open the full pages. News comes from events the
    member holds a place at or organizes.
    """
    user = request.user
    now = timezone.now()
    # Until the end: during the event they need the code.
    places = list(
        Registration.objects.active().filter(member=user)
        .select_related('event')
        .filter(event__status=Event.Status.PUBLISHED,
                event__ends_at__gte=now)
        .order_by('event__starts_at', 'event_id')[:5]
    )
    # Events that are over stay behind the See all link.
    organized = list(Event.objects.organized_by(user)
                     .filter(ends_at__gte=now)[:5])
    held = Registration.objects.active().filter(
        member=user).values('event_id')
    run = Event.objects.organized_by(user).values('id')
    news = list(
        Announcement.objects.filter(
            Q(event_id__in=held) | Q(event_id__in=run)
        ).select_related('event', 'author')[:5]
    )
    return render(request, 'dashboard.html', {
        'places': places,
        'organized': organized,
        'news': news,
        'now': now,
    })


@login_not_required
@require_safe
def ready(request):
    """Answer the container health check (Chapter 63).

    200 only when the database and the cache Otahque needs
    both respond. The query runs on every call: a pooled
    connection that is still open would hide a stopped
    database (Chapter 66). It says nothing about the user,
    so it needs no sign-in.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        caches['default'].set('readiness', 'ok', 10)
    except (DBError, CacheUnavailable) as error:
        logger.error('Not ready: %s', error)
        return HttpResponse('not ready\n', status=503,
                            content_type='text/plain')
    return HttpResponse('ready\n', content_type='text/plain')
