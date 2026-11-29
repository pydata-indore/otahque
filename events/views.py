"""The events app's views: one function per page."""
from django.contrib import messages
from django.contrib.auth.decorators import (
    login_required, permission_required,
)
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.utils import timezone

from .forms import EventForm
from .models import Event


def home(request):
    """Welcome visitors to Otahque."""
    return render(request, 'events/home.html')


def event_list(request):
    """List upcoming published events, then past ones."""
    now = timezone.now()
    events = Event.objects.published().with_places()
    return render(request, 'events/list.html', {
        'upcoming': events.upcoming(now),
        'past': events.past(now),
        'now': now,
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
            return redirect('events:detail', event.pk)
    else:
        form = EventForm()
    return render(request, 'events/form.html',
                  {'form': form})


@login_required
def event_edit(request, event_id):
    """Edit the event, for those who may change it."""
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        raise Http404('No event matches the given query.')
    if not event.can_be_edited_by(request.user):
        raise PermissionDenied
    title = event.title
    if request.method == 'POST':
        form = EventForm(request.POST, instance=event)
        if form.is_valid():
            form.save()
            messages.success(request, 'Changes saved.')
            return redirect('events:detail', event.pk)
    else:
        form = EventForm(instance=event)
    return render(request, 'events/edit.html', {
        'form': form,
        'title': title,
        'event_id': event.pk,
        'taken': event.places_taken(),
    })
