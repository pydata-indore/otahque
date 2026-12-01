"""The events app's views: a function or a class per page."""
from functools import wraps

from allauth.account.decorators import (
    reauthentication_required,
)
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import (
    PermissionRequiredMixin,
)
from django.core.exceptions import (
    PermissionDenied, ValidationError,
)
from django.db import models, transaction
from django.forms.models import model_to_dict
from django.http import Http404
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.utils import timezone
from django.views.generic import DetailView, ListView
from django.views.decorators.http import (
    require_http_methods, require_POST,
)

from audit.models import AuditEvent, record

from .forms import (
    CopyForm, EventFilterForm, EventForm, MyEventsForm,
    OrganizerForm, RemoveOrganizerForm, VersionForm,
)
from .models import REASONS, Event, OrganizerAssignment

Action = AuditEvent.Action


def deny(request, action, event=None, hidden=False):
    """Record a refused attempt, then refuse it.

    Only a signed-in person's attempt is recorded. The answer
    is 404 if the event is hidden, else 403.
    """
    if request.user.is_authenticated:
        record(request.user, action, event,
               AuditEvent.Outcome.REFUSED)
    if hidden:
        raise Http404('No event matches the given query.')
    raise PermissionDenied


def home(request):
    """Welcome visitors to Otahque."""
    return render(request, 'events/home.html')


def page_numbers(page):
    """Return the page numbers a list links to.

    The first and last pages, the current page and one each
    side; gaps show as an ellipsis (Paginator.ELLIPSIS).
    """
    return page.paginator.get_elided_page_range(
        page.number, on_each_side=1, on_ends=1
    )


def list_filters(request):
    """Return the event list's filter form, bound.

    If the address names a filter, a valid choice is saved
    in the session; a bare /events/ uses the saved choice.
    Viewing alone saves nothing (Chapter 28).
    """
    session = request.session
    if 'show' in request.GET or 'places' in request.GET:
        sent = EventFilterForm(request.GET)
        if sent.is_valid():
            choice = {'event_parts': sent.cleaned_data['show'],
                      'places_only': sent.places_only()}
            # Saved only when it changes, so a reload does not
            # write the session again.
            for key, value in choice.items():
                if session.get(key) != value:
                    session[key] = value
    return EventFilterForm({
        'show': session.get('event_parts', []),
        'places': '1' if session.get('places_only') else '0',
    })


class EventListView(ListView):
    """Published events, twelve to a page (Chapter 36).

    Events not yet ended come first, soonest first; ended
    events follow, the latest first, shown faded.
    """

    template_name = 'events/list.html'
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        """Read the filters, then let ListView do the rest."""
        self.now = timezone.now()
        self.form = list_filters(request)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return the filtered events in the list's order."""
        events = Event.objects.published().with_places()
        events = events.showing(self.form.parts(), self.now)
        if self.form.places_only():
            events = events.filter(ends_at__gt=self.now,
                                   places_left__gt=0)
        return events.in_list_order(self.now)

    def get_context_data(self, **kwargs):
        """Add the filter form and the time it is now."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'now': self.now,
            'page_numbers': page_numbers(context['page_obj']),
        }


class EventDetailView(DetailView):
    """Show an event its viewer may see, or 404.

    DetailView loads the event by the number in the address
    (pk_url_kwarg); get_object() adds the visibility check
    and the refused record. Methods are answered as by the
    View class it replaces (D35.4).
    """

    pk_url_kwarg = 'event_id'
    template_name = 'events/detail.html'

    def get_queryset(self):
        """Return events with places_left, as the page shows."""
        return Event.objects.with_places()

    def get_object(self, queryset=None):
        """Return the event, or 404 if it is hidden."""
        event = super().get_object(queryset)
        if not event.is_visible_to(self.request.user):
            deny(self.request, Action.VIEW_EVENT, event,
                 hidden=True)
        return event

    def get_context_data(self, **kwargs):
        """Add the time, the edit link, and the panel."""
        now = timezone.now()
        user = self.request.user
        return super().get_context_data(**kwargs) | {
            'now': now,
            'can_edit': self.object.can_be_edited_by(user),
        } | registration_panel(self.object, user, now)


def registration_panel(event, user, now):
    """Return what the event page says about registering."""
    if not user.is_authenticated:
        codes = event.open_problems(now)
        return {'reasons': [REASONS[c] for c in codes]}
    place = event.place_of(user)
    codes = [] if place else event.registration_problems(
        user, now
    )
    return {
        'place': place,
        'reasons': [REASONS[c] for c in codes
                    if c != 'phone_missing'],
        'needs_phone': 'phone_missing' in codes,
        'unverified': 'unverified' in codes,
        'can_see_attendees': event.can_see_attendees(user),
    }


@login_required
def event_create(request):
    """Create an event, for members who may add events."""
    if not request.user.has_perm('events.add_event'):
        deny(request, Action.CREATE_EVENT)
    if request.method == 'POST':
        form = EventForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                event = form.save()
                event.add_organizer(request.user)
                record(request.user, Action.CREATE_EVENT,
                       event)
            messages.success(request, 'Draft saved.')
            return redirect(event)
    else:
        form = EventForm()
    return render(request, 'events/form.html',
                  {'form': form})


def event_to_manage(request, event_id, action):
    """Return the event, if this member may change it.

    A refusal is recorded as an attempt at action.
    """
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, action, event, hidden=True)
    if not event.can_be_edited_by(request.user):
        deny(request, action, event)
    return event


STALE = ('This event was changed after you opened this '
         'page, so your changes were not saved. The form '
         'now shows the event as it is: make them again.')


def save_edit(request, event):
    """Save the edit form under the event's lock.

    Return None once saved, or the form to show again.
    The lock makes the capacity floor count the places
    taken now; the version shows whether anyone saved the
    event after this page was opened.
    """
    with transaction.atomic():
        event = event.locked()
        seen = VersionForm(request.POST)
        if (not seen.is_valid()
                or seen.cleaned_data['version']
                != event.version):
            messages.error(request, STALE)
            return EventForm(instance=event)
        before = model_to_dict(event)
        form = EventForm(request.POST, instance=event)
        if not form.is_valid():
            return form
        event.version += 1
        form.save()
        after = model_to_dict(event)
        # confirm_zone is a form field only, not one of
        # the event's.
        changed = [name for name in form.fields
                   if name in before
                   and before[name] != after[name]]
        record(request.user, Action.EDIT_EVENT, event,
               fields=changed)
    return None


@login_required
def event_edit(request, event_id):
    """Edit the event, for those who may change it."""
    event = event_to_manage(request, event_id,
                            Action.EDIT_EVENT)
    title = event.title
    if request.method == 'POST':
        try:
            form = save_edit(request, event)
        except ValidationError as error:
            refuse(request, error)
            # Keep the version this page was opened at, so a
            # retry is still checked against later saves.
            seen = VersionForm(request.POST)
            if seen.is_valid():
                event.version = seen.cleaned_data['version']
            form = EventForm(request.POST, instance=event)
        if form is None:
            messages.success(request, 'Changes saved.')
            return redirect(event)
        if not form.is_bound:
            # Refused as out of date: the new form holds the
            # event as saved, read under the lock, so the
            # heading and count come from it too.
            event = form.instance
            title = event.title
    else:
        form = EventForm(instance=event)
    return render(request, 'events/edit.html', {
        'form': form,
        'title': title,
        'event_id': event.pk,
        'taken': event.places_taken(),
    })


class MyEventsView(PermissionRequiredMixin, ListView):
    """My events: what this member organizes now.

    PermissionRequiredMixin sends a visitor to sign in and
    refuses a member without change_event with 403, as the
    two decorators did.
    """

    permission_required = 'events.change_event'
    template_name = 'events/manage.html'
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        """Read the ticked parts from the address."""
        self.now = timezone.now()
        self.form = MyEventsForm(request.GET or None)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return this member's events in the ticked parts."""
        return Event.objects.organized_by(
            self.request.user
        ).organized_parts(
            self.form.parts(), self.now
        ).with_places()

    def get_context_data(self, **kwargs):
        """Add the filter form."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'page_numbers': page_numbers(context['page_obj']),
        }


def refuse(request, error):
    """Show why a change was refused; nothing changed."""
    for message in error.messages:
        messages.error(request, message)


@require_POST
@login_required
def event_publish(request, event_id):
    """Publish the event, or say why not."""
    event = event_to_manage(request, event_id,
                            Action.PUBLISH_EVENT)
    try:
        with transaction.atomic():
            event.publish()
            record(request.user, Action.PUBLISH_EVENT,
                   event)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Published.')
    return redirect(event)


@require_POST
@login_required
def event_cancel(request, event_id):
    """Cancel the event, or say why not."""
    event = event_to_manage(request, event_id,
                            Action.CANCEL_EVENT)
    try:
        with transaction.atomic():
            event.cancel()
            record(request.user, Action.CANCEL_EVENT,
                   event)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Event cancelled.')
    return redirect(event)


@require_http_methods(['GET', 'POST'])
@login_required
def event_delete(request, event_id):
    """Confirm, then delete a draft; or say why not."""
    event = event_to_manage(request, event_id,
                            Action.DELETE_EVENT)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                # Recorded first: deleting clears event.pk.
                record(request.user, Action.DELETE_EVENT,
                       event, title=event.title)
                event.delete_draft()
        except ValidationError as error:
            refuse(request, error)
            return redirect(event)
        messages.success(request, 'Draft deleted.')
        return redirect('events:manage')
    if event.status != Event.Status.DRAFT:
        refuse(request, ValidationError(
            'Only a draft can be deleted.'
        ))
        return redirect(event)
    return render(request, 'events/delete.html',
                  {'event': event})


@require_http_methods(['GET', 'POST'])
@login_required
def event_copy(request, event_id):
    """Ask for a start, then copy the event as a draft.

    A copy is a new event, so it also needs add_event, as the
    New event page does.
    """
    event = event_to_manage(request, event_id,
                            Action.COPY_EVENT)
    if not request.user.has_perm('events.add_event'):
        deny(request, Action.COPY_EVENT, event)
    if request.method == 'POST':
        form = CopyForm(request.POST, event=event)
        if form.is_valid():
            with transaction.atomic():
                copy = event.copy_as_draft(
                    request.user,
                    form.cleaned_data['starts_at'],
                )
                record(request.user, Action.COPY_EVENT,
                       copy, source=event.pk)
            messages.success(
                request, 'Copied as a new draft.'
            )
            return redirect('events:edit', copy.pk)
    else:
        form = CopyForm(event=event)
    return render(request, 'events/copy.html',
                  {'event': event, 'form': form})


def organizer_access(view):
    """Allow only holders of events.manage_organizers.

    Anyone else gets 403, and the attempt is recorded.
    """
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.has_perm(
                'events.manage_organizers'):
            deny(request, Action.MANAGE_ORGANIZERS)
        return view(request, *args, **kwargs)
    return wrapper


@login_required
@organizer_access
def organizer_events(request):
    """List every event with its current organizers."""
    current = OrganizerAssignment.objects.filter(
        revoked_at__isnull=True
    ).select_related('member')
    events = Event.objects.order_by(
        '-starts_at'
    ).prefetch_related(models.Prefetch(
        'organizer_assignments', queryset=current,
        to_attr='current_organizers',
    ))
    return render(request, 'events/organizer_events.html',
                  {'events': events})


@login_required
@organizer_access
@reauthentication_required(allow_get=True)
def event_organizers(request, event_id):
    """List an event's organizers; add one by email."""
    event = get_object_or_404(Event, pk=event_id)
    form = OrganizerForm(request.POST or None)
    if form.is_valid():
        try:
            event.grant_organizer(form.member, request.user)
        except ValidationError as error:
            form.add_error('email', error)
        else:
            messages.success(request, 'Organizer added.')
            return redirect('events:organizers', event.pk)
    # Current organizers first, on SQLite and PostgreSQL.
    assignments = event.organizer_assignments.order_by(
        models.F('revoked_at').asc(nulls_first=True),
        'assigned_at',
    ).select_related('member')
    return render(request, 'events/organizers.html', {
        'event': event,
        'form': form,
        'assignments': assignments,
    })


@require_POST
@login_required
@organizer_access
@reauthentication_required
def remove_organizer(request, event_id):
    """Remove one current organizer, if allowed."""
    event = get_object_or_404(Event, pk=event_id)
    form = RemoveOrganizerForm(request.POST, event=event)
    if not form.is_valid():
        raise Http404('No current organizer matches.')
    try:
        form.cleaned_data['assignment'].revoke(request.user)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Organizer removed.')
    return redirect('events:organizers', event.pk)
