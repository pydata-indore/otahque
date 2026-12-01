"""Pages for members' places and organizers' lists."""
import logging

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import StreamingHttpResponse
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.db import OperationalError, connection, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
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

from .forms import DetailsForm, MyPlacesForm
from .models import Registration
from .table import columns, csv_lines, extra_cells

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
        messages.success(request, 'You have a place.')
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
            {'event': self.event, 'form': form},
        )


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
        return context | {
            'form': self.form,
            'now': self.now,
            'page_numbers': page_numbers(context['page_obj']),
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
                      'This place was already cancelled.')
        return
    if registration.is_late():
        messages.success(request, 'Place cancelled. It '
                         'counts as a late cancellation.')
    else:
        messages.success(request, 'Place cancelled.')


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
        messages.success(self.request, 'Answers saved.')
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

    def get(self, request, *args, **kwargs):
        """Refuse anyone who may not see the list."""
        self.event = attendees_of(request, kwargs['event_id'],
                                  Action.VIEW_ATTENDEES)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return places held now, with member and profile."""
        return self.event.registrations.active().with_people()

    def get_context_data(self, **kwargs):
        """Add the columns and a row of answers per place."""
        context = super().get_context_data(**kwargs)
        facts, questions = columns(self.event)
        rows = [(place, *extra_cells(place, facts, questions))
                for place in context['places']]
        return context | {
            'event': self.event,
            'facts': facts,
            'questions': questions,
            'rows': rows,
            'counts': self.event.registrations
            .cancellation_counts(),
        }


class AttendeesDownloadView(View):
    """The attendee table as a CSV file (Chapter 41).

    The same people as the page may download it; each
    download is recorded, with how many rows it held.
    """

    def get(self, request, event_id):
        """Record the download, then stream the file."""
        event = attendees_of(request, event_id,
                             Action.DOWNLOAD_ATTENDEES)
        # Read once, so the recorded count is the file's.
        places = list(
            event.registrations.active().with_people()
        )
        if request.method == 'GET':
            record(request.user, Action.DOWNLOAD_ATTENDEES,
                   event, rows=len(places))
        response = StreamingHttpResponse(
            csv_lines(event, places),
            content_type='text/csv; charset=utf-8',
        )
        response['Content-Disposition'] = (
            f'attachment; filename="attendees-{event.pk}.csv"'
        )
        return response
