"""Who hears what, and sending it after commit (Chapter 54)."""
# Each open event page joins groups in the channel layer:
# everyone joins the event's public group; members holding
# a place, its holders group; its organizers, its organizers
# group; and every signed-in member, a group of their own.
# A change sends a message to a group once its transaction
# commits, so a rolled-back change tells nobody. Messages
# carry counts and announcements, never a member's name.
from contextlib import contextmanager
from contextvars import ContextVar

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

# Chapter 56: True inside silent(); see after_commit().
SILENT = ContextVar('silent', default=False)


@contextmanager
def silent():
    """Send nothing for the changes made inside.

    For seed_demo, which nobody watches: at the measure size
    its one transaction would queue a message for every
    place, all sent at commit.
    """
    token = SILENT.set(True)
    try:
        yield
    finally:
        SILENT.reset(token)


def public(event_id):
    """Return the group every viewer of an event joins."""
    return f'event.{event_id}.public'


def holders(event_id):
    """Return the group of members holding a place."""
    return f'event.{event_id}.holders'


def organizers(event_id):
    """Return the group of the event's organizers."""
    return f'event.{event_id}.organizers'


def member(member_id):
    """Return one member's own group, for access changes."""
    return f'member.{member_id}'


def send(group, message):
    """Send message to group now, from sync code."""
    async_to_sync(get_channel_layer().group_send)(group,
                                                  message)


def after_commit(group, make):
    """Send make()'s message to group once committed.

    make() runs after the commit, so the counts it reads
    include the change. Inside silent(), nothing is sent.
    """
    if not SILENT.get():
        transaction.on_commit(lambda: send(group, make()))


def places_changed(event):
    """Tell the event's pages how many places are left.

    Called by every change to places: register() (and so a
    promotion from the waitlist), a place's cancel(),
    Event.edit(), and cancel_by(). The organizers also get
    the door's count, which counts places held.
    """
    after_commit(public(event.pk), lambda: places(event.pk))
    after_commit(organizers(event.pk), lambda: door(event.pk))


def door_changed(event):
    """Tell the organizers' pages the door's new count."""
    after_commit(organizers(event.pk), lambda: door(event.pk))


def announced(announcement):
    """Show a new announcement to members holding places."""
    after_commit(holders(announcement.event_id), lambda: {
        'type': 'announcement',
        'body': announcement.body,
        'sent_at': announcement.sent_at.isoformat(),
    })


def access_changed(member_id):
    """Ask the member's open pages to check access again."""
    after_commit(member(member_id),
                 lambda: {'type': 'access.changed'})


def signed_out(sender, request, user, **kwargs):
    """Close the member's open pages' live updates."""
    if user is not None:
        send(member(user.pk), {'type': 'signed.out'})


def places(event_id):
    """Return the places message: counts and status only."""
    from events.models import Event

    event = Event.objects.with_places().get(pk=event_id)
    return {'type': 'places', 'left': event.places_left,
            'capacity': event.capacity,
            'status': event.status}


def door(event_id):
    """Return the door's count: places held, and came."""
    from registrations.models import Registration

    counts = Registration.objects.filter(
        event_id=event_id).attendance()
    return {'type': 'door', **counts}
