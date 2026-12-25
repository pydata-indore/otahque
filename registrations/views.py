"""Pages for members' places and organizers' lists."""
import logging

from asgiref.sync import sync_to_async
from django.contrib import messages
from django.contrib.humanize.templatetags.humanize import ordinal
from django.core.exceptions import ValidationError
from django.core.paginator import InvalidPage, Paginator
from django.core.handlers.asgi import ASGIRequest
from django.http import Http404, StreamingHttpResponse
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.db import (
    OperationalError, connection, models, transaction,
)
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.decorators import method_decorator
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import (
    DetailView, FormView, ListView,
)
from django.views.decorators.http import (
    require_http_methods, require_POST,
)
from django_htmx.http import HttpResponseClientRedirect

from audit.models import AuditEvent, record
from events import emails
from events.models import (
    LOCK_NOT_AVAILABLE, LOCK_TIMEOUT, REASONS, Event,
)
from events.views import deny, page_numbers, registration_panel

from .codes import qr_svg
from .forms import DetailsForm, MyPlacesForm
from .models import CheckIn, Registration, WaitlistEntry
from .table import (
    columns, csv_lines, extra_cells, lines,
)

Action = AuditEvent.Action
log = logging.getLogger('otahque.registrations')


def event_for(request, event_id):
    """Return the event if the viewer may see it, or 404."""
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, Action.VIEW_EVENT, event, hidden=True)
    return event


def swapped_panel(request, event):
    """Render the event page's panel for htmx (Chapter 45).

    It replaces the redirect, which htmx would follow and
    swap a whole page into the panel. The messages are
    shown in the panel and read out, so none is left over
    for the next page.
    """
    event = Event.objects.with_places().get(pk=event.pk)
    context = {
        'event': event, 'swapped': True,
        'notes': list(messages.get_messages(request)),
    } | registration_panel(event, request.user,
                           timezone.now())
    return render(request, 'registrations/swapped.html',
                  context)


def take_place(request, event, answers=None):
    """Register the member, then say what happened.

    If the event still needs a phone number or answers,
    the member is sent to the details page: for htmx, as a
    whole page (HX-Redirect).
    """
    try:
        # The email's Delivery row is written with the place,
        # so a crash in between cannot lose it (Chapter 44).
        with transaction.atomic():
            place = event.register(request.user,
                                   timezone.now(), answers)
            emails.place_confirmed(place)
    except ValidationError as error:
        codes = [e.code for e in error.error_list]
        if set(codes) <= {'phone_missing', 'answers_needed'}:
            details = reverse('registrations:details',
                              args=[event.pk])
            if request.htmx:
                return HttpResponseClientRedirect(details)
            return redirect(details)
        if codes == ['already_registered']:
            messages.info(request, REASONS['already_registered'])
        else:
            if 'busy' in codes:
                # The member will ask what went wrong: one
                # line, with this request's id (Chapter 39).
                log.warning('register busy: event %s',
                            event.pk)
            for message in error.messages:
                messages.error(request, message)
    else:
        messages.success(request, _('You have a place.'))
    if request.htmx:
        return swapped_panel(request, event)
    return redirect(event)


@require_POST
def register(request, event_id):
    """Register the signed-in member for the event."""
    return take_place(request, event_for(request, event_id))


@method_decorator(
    require_http_methods(['GET', 'POST']), name='dispatch',
)
class RegistrationDetailsView(View):
    """Ask for what an event needs, then register.

    The phone number and profile facts the event asks for,
    then its own questions (Chapter 38). The list runs in
    order: sign-in (the middleware), the method check,
    then dispatch() loads the event.
    """

    def dispatch(self, request, *args, **kwargs):
        """Load the event, then call get() or post()."""
        self.event = event_for(request, kwargs['event_id'])
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, event_id):
        """Show the empty form."""
        return self.show(self.form())

    def post(self, request, event_id):
        """Keep the details and take a place, or show errors."""
        form = self.form(request.POST)
        if form.is_valid():
            form.save_profile()
            return take_place(request, self.event,
                              form.answers(timezone.now()))
        return self.show(form)

    def form(self, data=None):
        """Return the form this event asks for."""
        return DetailsForm(data, event=self.event,
                           member=self.request.user)

    def show(self, form):
        """Render the page with the form."""
        return render(
            self.request, 'registrations/details.html',
            {'event': self.event, 'form': form,
             'joining': self.joining},
        )

    # Chapter 46: the same page joins the waitlist.
    joining = False


class MyRegistrationsView(ListView):
    """The signed-in member's places, twelve to a page.

    Places held at events to come are listed first, soonest
    first; the rest follow, the latest first.
    """

    template_name = 'registrations/mine.html'
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        """Read the ticked parts from the address."""
        self.now = timezone.now()
        self.form = MyPlacesForm(request.GET or None)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return this member's places, never anyone else's."""
        return self.request.user.registrations.select_related(
            'event'
        ).showing(
            self.form.parts(), self.now
        ).in_list_order(self.now).with_questions()

    def get_context_data(self, **kwargs):
        """Add the filter form and the time it is now."""
        context = super().get_context_data(**kwargs)
        waiting = self.request.user.waitlist_entries
        waiting = waiting.waiting().select_related('event')
        paginator = Paginator(waiting, 5)
        number = self.request.GET.get('waiting_page', 1)
        try:
            waiting_page = paginator.page(number)
        except InvalidPage as error:
            raise Http404('No waitlist page matches.') from error
        return context | {
            'form': self.form,
            'now': self.now,
            'page_numbers': page_numbers(context['page_obj']),
            'waiting': waiting_page,
            'waiting_numbers': page_numbers(waiting_page),
        }


class CancelRegistrationView(DetailView):
    """Confirm, then cancel the member's own place.

    get_object() answers someone else's place as if it were
    missing, and records the attempt (Chapter 31).
    """

    template_name = 'registrations/cancel.html'
    pk_url_kwarg = 'registration_id'
    http_method_names = ['get', 'post']

    def get_queryset(self):
        """Return places with their events, in one query."""
        return Registration.objects.select_related('event')

    def get_object(self, queryset=None):
        """Return the place, or 404 if it is not theirs."""
        registration = super().get_object(queryset)
        if registration.member_id != self.request.user.pk:
            deny(self.request, Action.CANCEL_REGISTRATION,
                 registration, hidden=True)
        return registration

    def get_context_data(self, **kwargs):
        """Add what the page says about the deadline."""
        now = timezone.now()
        event = self.object.event
        deadline = event.cancellation_deadline
        return super().get_context_data(**kwargs) | {
            'registration': self.object,
            'event': event,
            'started': now >= event.starts_at,
            'late': deadline is not None and now >= deadline,
        }

    def post(self, request, *args, **kwargs):
        """Cancel the place, then say what happened."""
        registration = self.get_object()
        try:
            with transaction.atomic():
                changed = registration.cancel(timezone.now())
                if changed:
                    emails.place_cancelled(registration)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            say_cancelled(request, registration, changed)
        # From the event page's dialog (Chapter 45).
        if request.htmx:
            return swapped_panel(request, registration.event)
        return redirect('registrations:mine')


def say_cancelled(request, registration, changed):
    """Tell the member what their cancel request did."""
    if not changed:
        messages.info(request,
                      _('This place was already cancelled.'))
        return
    if registration.is_late():
        messages.success(request, _(
            'Place cancelled. It counts as a late '
            'cancellation.'))
    else:
        messages.success(request, _('Place cancelled.'))


def own_place(request, registration_id, action):
    """Return the member's own place, or 404, recorded."""
    registration = get_object_or_404(
        Registration.objects.select_related('event'),
        pk=registration_id,
    )
    if registration.member_id != request.user.pk:
        deny(request, action, registration, hidden=True)
    return registration


class AnswersView(FormView):
    """Change your answers to an event's questions.

    Until the event starts; agreements are not changed
    (Chapter 38, D38.5 and D38.8).
    """

    template_name = 'registrations/answers.html'
    http_method_names = ['get', 'post']

    def dispatch(self, request, *args, **kwargs):
        """Refuse another member's place, or after the start."""
        self.place = own_place(request,
                               kwargs['registration_id'],
                               Action.CHANGE_ANSWERS)
        refusal = closed(self.place, timezone.now())
        if refusal:
            messages.error(request, refusal)
            return redirect('registrations:mine')
        return super().dispatch(request, *args, **kwargs)

    def get_form(self, form_class=None):
        """Return the answers form, filled in."""
        return DetailsForm(
            **self.get_form_kwargs(), event=self.place.event,
            member=self.request.user, registration=self.place,
        )

    def get_context_data(self, **kwargs):
        """Add the place and its event."""
        return super().get_context_data(**kwargs) | {
            'place': self.place,
            'event': self.place.event,
        }

    def form_valid(self, form):
        """Save only the answers changed on this page.

        Another tab may have saved meanwhile: an answer this
        page did not change keeps its saved value. Agreements
        are not on the page, and an answer to a question no
        longer asked stays, as the attendee list shows it.
        """
        try:
            with transaction.atomic():
                place = locked_place(self.place)
                now = timezone.now()
                refusal = closed(place, now)
                if refusal:
                    messages.error(self.request, refusal)
                    return redirect('registrations:mine')
                new = form.answers(now)
                for key in form.changed_data:
                    place.answers.pop(key, None)
                    if key in new:
                        place.answers[key] = new[key]
                place.save(update_fields=['answers'])
        except OperationalError as error:
            code = getattr(error.__cause__, 'sqlstate', None)
            if code != LOCK_NOT_AVAILABLE:
                raise
            messages.error(self.request, REASONS['busy'])
            return redirect(self.request.path)
        messages.success(self.request, _('Answers saved.'))
        return redirect('registrations:mine')


def closed(place, now):
    """Return why answers can no longer change, or None."""
    if place.status != Registration.Status.ACTIVE:
        return ('This place was cancelled, so its answers '
                'can no longer change.')
    if now >= place.event.starts_at:
        return ('The event has started, so answers can no '
                'longer change.')
    return None


def locked_place(place):
    """Return the place and its event, both rows locked.

    Read again under the locks: another tab may have saved,
    or an edit may have moved the start, meanwhile. The
    event's row is locked first, as registering and the
    edit page lock it, and each wait is limited as for the
    event's row (Chapter 33).
    """
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SET LOCAL lock_timeout = %s',
                           [LOCK_TIMEOUT])
    event = Event.objects.select_for_update().get(
        pk=place.event_id
    )
    locked = Registration.objects.select_for_update().get(
        pk=place.pk
    )
    locked.event = event
    return locked


def attendees_of(request, event_id, action):
    """Return the event, if this member may see its list.

    The page and the download refuse the same people, each
    refusal recorded as an attempt at action.
    """
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, action, event, hidden=True)
    if not event.can_see_attendees(request.user):
        deny(request, action, event)
    return event


class AttendeesView(ListView):
    """The attendee list, for the event's organizers.

    One column per profile fact the event asks for, and
    one per question; archived questions keep their column.
    """

    template_name = 'registrations/attendees.html'
    context_object_name = 'places'
    paginate_by = 25

    def get(self, request, *args, **kwargs):
        """Refuse anyone who may not see the list."""
        self.event = attendees_of(request, kwargs['event_id'],
                                  Action.VIEW_ATTENDEES)
        self.query = request.GET.get('q', '').strip()[:100]
        self.came_filter = request.GET.get('came', 'all')
        if self.came_filter not in ('all', 'came', 'not_yet'):
            self.came_filter = 'all'
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return places held now, with member and profile."""
        places = self.event.registrations.active()
        if self.query:
            places = places.filter(
                models.Q(member__display_name__icontains=
                         self.query)
                | models.Q(member__email__icontains=
                           self.query)
            )
        if self.came_filter == 'came':
            places = places.filter(
                checkin__isnull=False,
                checkin__undone_at__isnull=True,
            )
        elif self.came_filter == 'not_yet':
            places = places.filter(
                models.Q(checkin__isnull=True)
                | models.Q(
                    checkin__undone_at__isnull=False)
            )
        return places.with_people().select_related(
            'checkin').order_by('member__display_name', 'pk')

    def get_context_data(self, **kwargs):
        """Add the columns and a row of answers per place."""
        context = super().get_context_data(**kwargs)
        facts, questions = columns(self.event)
        rows = [(place, *extra_cells(place, facts, questions))
                for place in context['places']]
        attendance = self.event.registrations.attendance()
        attendance['not_yet'] = (
            attendance['held'] - attendance['came'])
        return context | {
            'event': self.event,
            'facts': facts,
            'questions': questions,
            'rows': rows,
            'query': self.query,
            'came_filter': self.came_filter,
            'page_numbers': page_numbers(context['page_obj']),
            'counts': self.event.registrations
            .cancellation_counts(),
            'attendance': attendance,
            'can_check_in': self.event.can_check_in(
                self.request.user),
        }


class AttendeesDownloadView(View):
    """The attendee table as a CSV file (Chapter 41).

    The same people as the page may download it; each
    download is recorded, with how many rows it held.
    """

    async def get(self, request, event_id):
        """Record the download, then stream the file.

        Chapter 53: async, so that under ASGI the file goes
        out row by row instead of being built whole first.
        The checks and the record are sync code, so they run
        in a thread.
        """
        event = await sync_to_async(attendees_of)(
            request, event_id, Action.DOWNLOAD_ATTENDEES)
        # Read once, so the recorded count is the file's.
        places = [place async for place in
                  event.registrations.active().with_people()]
        if request.method == 'GET':
            user = await request.auser()
            await sync_to_async(record)(
                user, Action.DOWNLOAD_ATTENDEES, event,
                rows=len(places))
        if isinstance(request, ASGIRequest):
            content = csv_lines(event, places)
        else:
            # A WSGI server reads only sync iterators; given
            # an async one, Django would build the file whole.
            facts, questions = await sync_to_async(columns)(
                event)
            content = lines(event, places, facts, questions)
        response = StreamingHttpResponse(
            content, content_type='text/csv; charset=utf-8',
        )
        response['Content-Disposition'] = (
            f'attachment; filename="attendees-{event.pk}.csv"'
        )
        return response


# Chapter 46: the waitlist.

def join(request, event, answers=None):
    """Put the member on the waitlist, then say so.

    As take_place(): if the event still needs a phone
    number or answers, the member goes to the details page
    first, so a later promotion has everything (N46.9).
    """
    try:
        entry = event.join_waitlist(request.user,
                                    timezone.now(), answers)
    except ValidationError as error:
        codes = [e.code for e in error.error_list]
        if set(codes) <= {'phone_missing', 'answers_needed'}:
            details = reverse('registrations:waitlist_details',
                              args=[event.pk])
            if request.htmx:
                return HttpResponseClientRedirect(details)
            return redirect(details)
        for message in error.messages:
            messages.error(request, message)
    else:
        messages.success(request, _(
            'You are on the waitlist, %(turn)s in line.')
            % {'turn': ordinal(entry.position())})
    if request.htmx:
        return swapped_panel(request, event)
    return redirect(event)


@require_POST
def join_waitlist(request, event_id):
    """Join the full event's waitlist."""
    return join(request, event_for(request, event_id))


class WaitlistDetailsView(RegistrationDetailsView):
    """Ask what the event needs, then join its waitlist.

    The same form as for a place. A member already waiting
    changes their answers here, and keeps their turn.
    """

    joining = True

    def post(self, request, event_id):
        """Keep the details; join, or update the answers."""
        form = self.form(request.POST)
        if not form.is_valid():
            return self.show(form)
        form.save_profile()
        answers = form.answers(timezone.now())
        entry = self.event.waitlist.waiting().filter(
            member=request.user).first()
        if entry is None:
            return join(request, self.event, answers)
        try:
            entry = entry.save_answers(answers, timezone.now())
        except ValidationError as error:
            # Busy: the event's lock was not taken (Ch. 33).
            messages.error(request, error.messages[0])
            return redirect(self.event)
        if entry is None:
            messages.info(request,
                          _('You were no longer waiting.'))
        elif entry.status == WaitlistEntry.Status.PROMOTED:
            messages.success(request, _(
                'Answers saved. A place was free, and it '
                'is yours.'))
        else:
            messages.success(
                request, _(
                    'Answers saved. You keep your turn.'))
        return redirect(self.event)


@require_POST
def leave_waitlist(request, entry_id):
    """Leave a waitlist; only your own (404, recorded)."""
    entry = get_object_or_404(
        WaitlistEntry.objects.select_related('event'),
        pk=entry_id)
    if entry.member_id != request.user.pk:
        deny(request, Action.LEAVE_WAITLIST, entry, hidden=True)
    try:
        left = entry.leave(timezone.now())
    except ValidationError as error:
        # Busy: the event's lock was not taken (Ch. 33).
        messages.error(request, error.messages[0])
    else:
        if left:
            messages.success(request,
                             _('You left the waitlist.'))
        else:
            messages.info(request,
                          _('You were no longer waiting.'))
    if request.htmx:
        return swapped_panel(request, entry.event)
    return redirect(entry.event)


# Chapter 46: check-in codes and the door.

class PlaceCodeView(DetailView):
    """The member's check-in code, as a QR picture.

    Only their own place (404, recorded). POST gives the
    place a new code; the old one stops working.
    """

    template_name = 'registrations/code.html'
    http_method_names = ['get', 'post']
    context_object_name = 'place'

    def get_object(self, queryset=None):
        """Return the member's own place."""
        return own_place(self.request,
                         self.kwargs['registration_id'],
                         Action.VIEW_CODE)

    def get_context_data(self, **kwargs):
        """Add the picture, unless the place is gone."""
        place = self.object
        held = place.status == Registration.Status.ACTIVE
        return super().get_context_data(**kwargs) | {
            'event': place.event,
            'qr': qr_svg(place.checkin_url()) if held else '',
        }

    def post(self, request, *args, **kwargs):
        """Give the place a new code."""
        place = self.get_object()
        place.new_checkin_ref()
        messages.success(request, _(
            'Here is your new code. The old one no longer '
            'works.'))
        return redirect('registrations:code', place.pk)


def door_event(request, event_id):
    """Return the event if this member may check people in.

    Hidden: 404; visible but not theirs: 403. Both are
    recorded as refused check-in attempts.
    """
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, Action.CHECK_IN, event, hidden=True)
    if not event.can_check_in(request.user):
        deny(request, Action.CHECK_IN, event)
    return event


class DoorView(ListView):
    """The check-in page: find a member, check them in.

    Sized for a phone at the door. Searching by name swaps
    the list with htmx; the count stays on top.
    """

    template_name = 'registrations/door.html'
    context_object_name = 'places'
    paginate_by = 25

    def get(self, request, *args, **kwargs):
        """Refuse anyone who may not check members in."""
        self.event = door_event(request, kwargs['event_id'])
        self.query = request.GET.get('q', '').strip()[:100]
        response = super().get(request, *args, **kwargs)
        patch_vary_headers(response, ['HX-Request'])
        return response

    def get_template_names(self):
        """Return the list alone when htmx asks for it."""
        htmx = self.request.htmx
        if (htmx and htmx.target == 'door-list'
                and not htmx.history_restore_request):
            return [f'{self.template_name}#door-list']
        # Chapter 54: the count alone, when polled.
        if htmx and htmx.target == 'door-count':
            return [f'{self.template_name}#door-count']
        return super().get_template_names()

    def get_queryset(self):
        """Return places held, by name, matching the search."""
        places = self.event.registrations.active()
        places = places.select_related(
            'member', 'checkin').order_by('member__display_name')
        if self.query:
            places = places.filter(
                member__display_name__icontains=self.query)
        return places

    def get_context_data(self, **kwargs):
        """Add the event, the search, the window, and counts."""
        now = timezone.now()
        context = super().get_context_data(**kwargs)
        return context | {
            'event': self.event,
            'query': self.query,
            'page_numbers': page_numbers(context['page_obj']),
            'open': self.event.is_checkin_open(now),
            'window': self.event.checkin_window(),
            'counts': self.event.registrations.attendance(),
        }


def door_answer(request, event, place):
    """Answer a check-in or undo: the row for htmx, else go.

    For htmx, the changed row, the count out of band, and
    the message for the live region.
    """
    if not request.htmx:
        return redirect('registrations:door', event.pk)
    place = Registration.objects.select_related(
        'member', 'checkin').get(pk=place.pk)
    return render(request, 'registrations/door_swap.html', {
        'event': event, 'place': place,
        'open': event.is_checkin_open(timezone.now()),
        'counts': event.registrations.attendance(),
        'notes': list(messages.get_messages(request)),
    })


def refuse_check_in(request, place, error):
    """Show why a check-in or undo was refused; record it."""
    record(request.user, Action.CHECK_IN, place,
           AuditEvent.Outcome.REFUSED,
           reason=error.error_list[0].code)
    messages.error(request, error.messages[0])


def door_place(request, registration_id):
    """Return the place and its event, for the door's buttons."""
    place = get_object_or_404(
        Registration.objects.select_related('member'),
        pk=registration_id)
    return place, door_event(request, place.event_id)


@require_POST
def check_in(request, registration_id):
    """Check a member in, found by name on the door page."""
    place, event = door_place(request, registration_id)
    try:
        place.check_in(request.user, CheckIn.Method.NAME,
                       timezone.now())
    except ValidationError as error:
        refuse_check_in(request, place, error)
    else:
        messages.success(request, f'{place.member.display_name}'
                         ' is checked in.')
    return door_answer(request, event, place)


@require_POST
def undo_check_in(request, registration_id):
    """Undo a mistaken check-in; the record stays."""
    place, event = door_place(request, registration_id)
    checkin = get_object_or_404(CheckIn, registration=place)
    try:
        checkin.undo(request.user, timezone.now())
    except ValidationError as error:
        refuse_check_in(request, place, error)
    else:
        messages.success(request, 'Check-in undone for '
                         f'{place.member.display_name}.')
    return door_answer(request, event, place)


class ScanView(DetailView):
    """Where an organizer lands after scanning a code (46).

    GET only shows whose code it is; POST checks them in,
    so a link preview or the member's own phone changes
    nothing (B8). Anyone but the event's organizers gets
    403, recorded; an unknown code, 404.
    """

    template_name = 'registrations/scan.html'
    http_method_names = ['get', 'post']
    context_object_name = 'place'
    slug_field = 'checkin_ref'
    slug_url_kwarg = 'ref'
    queryset = Registration.objects.select_related(
        'event', 'member', 'checkin')

    def get_object(self, queryset=None):
        """Return the place, if this member may check it in."""
        place = super().get_object(queryset)
        if not place.event.can_check_in(self.request.user):
            deny(self.request, Action.CHECK_IN, place)
        return place

    def get_context_data(self, **kwargs):
        """Add the event and whether check-in is open."""
        event = self.object.event
        return super().get_context_data(**kwargs) | {
            'event': event,
            'open': event.is_checkin_open(timezone.now()),
        }

    def post(self, request, *args, **kwargs):
        """Check the member in, then go back to the door."""
        place = self.get_object()
        try:
            place.check_in(request.user, CheckIn.Method.CODE,
                           timezone.now())
        except ValidationError as error:
            refuse_check_in(request, place, error)
        else:
            name = place.member.display_name
            messages.success(request, f'{name} is checked in.')
        return redirect('registrations:door', place.event_id)
