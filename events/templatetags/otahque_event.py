"""The links between one event's organizer pages."""
from django import template
from django.urls import reverse

from events.models import Event

register = template.Library()


def event_pages(event, user):
    """Return (view name, label) for each page user may open.

    Each rule is the one the page itself applies, so the
    rail never offers a link that would be refused.
    """
    organizer = event.has_organizer(user)
    edits = organizer and user.has_perm('events.change_event')
    published = event.status == Event.Status.PUBLISHED
    rules = [
        ('events:edit', 'Edit details', edits),
        ('events:pictures', 'Cover and photos', edits),
        ('events:announcements', 'Announcements', edits),
        ('events:organizers', 'Organizers',
         user.has_perm('events.manage_organizers')),
        ('registrations:attendees', 'Attendee list',
         published and (organizer or user.has_perm(
             'registrations.view_registration'))),
        ('registrations:door', 'Check-in',
         published and organizer),
    ]
    return [(name, label) for name, label, may in rules if may]


@register.inclusion_tag('events/event_rail.html',
                        takes_context=True)
def event_rail(context, event):
    """Return the rail of event's pages, the current marked."""
    request = context['request']
    match = request.resolver_match
    current = match.view_name if match else None
    return {
        'event': event,
        'links': [
            (reverse(name, args=[event.pk]), label,
             name == current)
            for name, label in event_pages(event, request.user)
        ],
    }
