"""Views for the whole project (Chapters 39 and 42)."""
from django.conf import settings
from django.contrib.auth.decorators import (
    login_not_required,
)
from django.contrib.auth.models import AnonymousUser
from django.core.files.storage import default_storage
from django.http import (
    FileResponse, Http404, HttpResponseServerError,
)
from django.shortcuts import get_object_or_404
from django.template import loader
from django.views.decorators.http import require_safe

from accounts.models import Profile
from events.models import Event, EventPhoto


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
    response = FileResponse(default_storage.open(path))
    # Names are random and never reused, so a browser may
    # keep a public picture; a private one is checked again.
    if may_see(path, AnonymousUser()):
        response['Cache-Control'] = 'public, max-age=3600'
    else:
        response['Cache-Control'] = 'private, no-cache'
    return response
