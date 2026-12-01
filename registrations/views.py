"""Pages for members' places and organizers' lists."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import DetailView, ListView
from django.views.decorators.http import (
    require_http_methods, require_POST,
)

from accounts.forms import PhoneForm
from audit.models import AuditEvent
from events.models import REASONS, Event
from events.views import deny, page_numbers

from .forms import MyPlacesForm
from .models import Registration

Action = AuditEvent.Action


def event_for(request, event_id):
    """Return the event if the viewer may see it, or 404."""
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, Action.VIEW_EVENT, event, hidden=True)
    return event


def take_place(request, event):
    """Register the member, then say what happened."""
    try:
        event.register(request.user, timezone.now())
    except ValidationError as error:
        codes = [e.code for e in error.error_list]
        if codes == ['phone_missing']:
            return redirect('registrations:phone', event.pk)
        if codes == ['already_registered']:
            messages.info(request, REASONS['already_registered'])
        else:
            for message in error.messages:
                messages.error(request, message)
    else:
        messages.success(request, 'You have a place.')
    return redirect(event)


@require_POST
@login_required
def register(request, event_id):
    """Register the signed-in member for the event."""
    return take_place(request, event_for(request, event_id))


@method_decorator(
    [require_http_methods(['GET', 'POST']), login_required],
    name='dispatch',
)
class RegistrationDetailsView(View):
    """Ask for what an event needs, then register.

    Today that is a phone number; Chapter 38 adds the
    event's own questions. The list runs in order, as the
    function's decorators did: the method check, sign-in,
    then dispatch() loads the event.
    """

    def dispatch(self, request, *args, **kwargs):
        """Load the event, then call get() or post()."""
        self.event = event_for(request, kwargs['event_id'])
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, event_id):
        """Show the empty form."""
        return self.show(PhoneForm())

    def post(self, request, event_id):
        """Keep the number and take a place, or show errors."""
        form = PhoneForm(request.POST)
        if form.is_valid():
            form.save(request.user)
            return take_place(request, self.event)
        return self.show(form)

    def show(self, form):
        """Render the page with the form."""
        return render(
            self.request, 'registrations/phone.html',
            {'event': self.event, 'form': form},
        )


class MyRegistrationsView(LoginRequiredMixin, ListView):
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
        ).in_list_order(self.now)

    def get_context_data(self, **kwargs):
        """Add the filter form and the time it is now."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'now': self.now,
            'page_numbers': page_numbers(context['page_obj']),
        }


class CancelRegistrationView(LoginRequiredMixin, DetailView):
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
            changed = registration.cancel(timezone.now())
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            say_cancelled(request, registration, changed)
        return redirect('registrations:mine')


def say_cancelled(request, registration, changed):
    """Tell the member what their cancel request did."""
    if not changed:
        messages.info(request,
                      'This place was already cancelled.')
    elif registration.is_late():
        messages.success(request, 'Place cancelled. It '
                         'counts as a late cancellation.')
    else:
        messages.success(request, 'Place cancelled.')


@login_required
def attendees(request, event_id):
    """Show the attendee list to the event's organizers."""
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, Action.VIEW_ATTENDEES, event,
             hidden=True)
    if not event.can_see_attendees(request.user):
        deny(request, Action.VIEW_ATTENDEES, event)
    places = event.registrations.active().with_people()
    return render(request, 'registrations/attendees.html', {
        'event': event,
        'places': places,
        'counts': event.registrations.cancellation_counts(),
    })
