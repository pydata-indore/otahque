"""Queue the reminders that are due, and stale deliveries."""
# Run every ten minutes by the operating system's scheduler
# (Chapter 44): Task Scheduler on Windows, cron or a systemd
# timer elsewhere. It only queues; db_worker sends. Since
# Chapter 46 it also closes waitlists whose registration
# has ended; since Chapter 58 it enqueues stale webhook
# deliveries too.
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from events import emails
from events.models import Event, reminder_fits
from events.tasks import requeue_stale
from integrations import tasks as webhooks
from registrations.models import WaitlistEntry

# The earliest reminder: 7 days before the start.
FURTHEST = timedelta(hours=168)


def due_reminders(now):
    """Queue each reminder whose time has come; return how many.

    A reminder is due once now is past its time. It goes to
    each member who held their place before that time;
    someone who registers later already knows the date. A
    reminder already queued is not queued again, and one
    found too late for its words ("in a week" two days
    before) is not queued at all.
    """
    count = 0
    events = Event.objects.filter(
        status=Event.Status.PUBLISHED,
        starts_at__gt=now, starts_at__lte=now + FURTHEST,
    )
    for event in events:
        for hours in event.reminders:
            due = event.starts_at - timedelta(hours=hours)
            # Not yet due, or too late for its words.
            if not reminder_fits(hours, event.starts_at, now):
                continue
            places = event.registrations.filter(
                status='active', registered_at__lt=due,
            ).select_related('member')
            with transaction.atomic():
                for place in places:
                    _, new = emails.reminder(event, place.member,
                                             hours)
                    count += new
    return count


def close_waitlists(now):
    """Close entries whose registration has ended; count them.

    Registration ends at its closing time, or at the start
    if none was set; a cancelled event ends it at once.
    Each member is told no place came up (D46.2).
    """
    ended = (
        Q(event__status=Event.Status.CANCELLED)
        | Q(event__registration_closes_at__lte=now)
        | Q(event__registration_closes_at=None,
            event__starts_at__lte=now)
    )
    count = 0
    for entry in WaitlistEntry.objects.waiting().filter(
            ended).select_related('event', 'member'):
        count += close_if_ended(entry, now)
    return count


def close_if_ended(entry, now):
    """Close entry if it still waits and its time has come.

    Read again under the event's lock, as promotion takes
    it: the member may have been given a place, or left,
    since the list was read (AGENTS.md rule 8). Return
    whether it was closed; a busy event waits for the next
    run.
    """
    with transaction.atomic():
        try:
            event = entry.event.locked()
        except ValidationError:
            return False
        entry = WaitlistEntry.objects.select_for_update(
        ).select_related('member').get(pk=entry.pk)
        entry.event = event
        closes = event.registration_closes_at or event.starts_at
        if (entry.status != WaitlistEntry.Status.WAITING
                or not (event.status == Event.Status.CANCELLED
                        or closes <= now)):
            return False
        entry.close(now)
    return True


class Command(BaseCommand):
    """Queue due reminders; enqueue stale deliveries again."""

    help = 'Queue the reminders that are due.'

    def handle(self, *args, **options):
        """Queue, close, then report the counts."""
        now = timezone.now()
        queued = due_reminders(now)
        again = (requeue_stale(now)
                 + webhooks.requeue_stale(now))
        closed = close_waitlists(now)
        self.stdout.write(f'Queued {queued} reminders; '
                          f'enqueued {again} stale deliveries '
                          f'again; closed {closed} waitlist '
                          'entries.')
