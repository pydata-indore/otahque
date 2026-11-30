"""The events app's views: one function per page."""
from django.contrib import messages
from django.contrib.auth.decorators import (
    login_required, permission_required,
)
from django.core.exceptions import (
    PermissionDenied, ValidationError,
)
from django.db import transaction
from django.http import Http404
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.utils import timezone
from django.views.decorators.http import (
    require_http_methods, require_POST,
)

from .forms import CopyForm, EventForm
from .models import Event


def home(request):
    """Welcome visitors to Otahque."""
    return render(request, 'events/home.html')


def event_list(request):
    """List published events; remember the places filter."""
    choice = request.GET.get('places')
    if choice in ('0', '1'):
        wanted = choice == '1'
        # Saved only when the visitor changes the filter, so a
        # reload does not write the session again.
        if request.session.get('places_only') != wanted:
            request.session['places_only'] = wanted
    places_only = request.session.get('places_only', False)
    now = timezone.now()
    events = Event.objects.published().with_places()
    upcoming = events.upcoming(now)
    past = events.past(now)
    if places_only:
        upcoming = upcoming.filter(places_left__gt=0)
        # A past event cannot be joined, so it has no place
        # left for anyone.
        past = past.none()
    return render(request, 'events/list.html', {
        'upcoming': upcoming,
        'past': past,
        'now': now,
        'places_only': places_only,
    })


def event_detail(request, event_id):
    """Show an event its viewer may see, or 404."""
    event = get_object_or_404(
        Event.objects.with_places(), pk=event_id
    )
    if not event.is_visible_to(request.user):
        raise Http404('No event matches the given query.')
    return render(request, 'events/detail.html', {
        'event': event,
        'now': timezone.now(),
        'can_edit': event.can_be_edited_by(request.user),
    })


@login_required
@permission_required(
    'events.add_event', raise_exception=True
)
def event_create(request):
    """Create an event, for members who may add events."""
    if request.method == 'POST':
        form = EventForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                event = form.save()
                event.add_organizer(request.user)
            messages.success(request, 'Draft saved.')
            return redirect(event)
    else:
        form = EventForm()
    return render(request, 'events/form.html',
                  {'form': form})


def event_to_manage(request, event_id):
    """Return the event, if this member may change it."""
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        raise Http404('No event matches the given query.')
    if not event.can_be_edited_by(request.user):
        raise PermissionDenied
    return event


@login_required
def event_edit(request, event_id):
    """Edit the event, for those who may change it."""
    event = event_to_manage(request, event_id)
    title = event.title
    if request.method == 'POST':
        form = EventForm(request.POST, instance=event)
        if form.is_valid():
            form.save()
            messages.success(request, 'Changes saved.')
            return redirect(event)
    else:
        form = EventForm(instance=event)
    return render(request, 'events/edit.html', {
        'form': form,
        'title': title,
        'event_id': event.pk,
        'taken': event.places_taken(),
    })


@login_required
@permission_required(
    'events.change_event', raise_exception=True
)
def event_manage(request):
    """List what this member organizes now, as My events."""
    events = Event.objects.organized_by(
        request.user
    ).with_places()
    return render(request, 'events/manage.html',
                  {'events': events})


def refuse(request, error):
    """Show why a change was refused; nothing changed."""
    for message in error.messages:
        messages.error(request, message)


@require_POST
@login_required
def event_publish(request, event_id):
    """Publish the event, or say why not."""
    event = event_to_manage(request, event_id)
    try:
        event.publish()
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Published.')
    return redirect(event)


@require_POST
@login_required
def event_cancel(request, event_id):
    """Cancel the event, or say why not."""
    event = event_to_manage(request, event_id)
    try:
        event.cancel()
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Event cancelled.')
    return redirect(event)


@require_http_methods(['GET', 'POST'])
@login_required
def event_delete(request, event_id):
    """Confirm, then delete a draft; or say why not."""
    event = event_to_manage(request, event_id)
    if request.method == 'POST':
        try:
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
    event = event_to_manage(request, event_id)
    if not request.user.has_perm('events.add_event'):
        raise PermissionDenied
    if request.method == 'POST':
        form = CopyForm(request.POST, event=event)
        if form.is_valid():
            copy = event.copy_as_draft(
                request.user, form.cleaned_data['starts_at']
            )
            messages.success(
                request, 'Copied as a new draft.'
            )
            return redirect('events:edit', copy.pk)
    else:
        form = CopyForm(event=event)
    return render(request, 'events/copy.html',
                  {'event': event, 'form': form})
