"""Queue the reminders that are due, and stale deliveries."""
# Run every ten minutes by the operating system's scheduler
# (Chapter 44): Task Scheduler on Windows, cron or a systemd
# timer elsewhere. It only queues; db_worker sends.
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from events import emails
from events.models import Event, reminder_fits
from events.tasks import requeue_stale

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


class Command(BaseCommand):
    """Queue due reminders; enqueue stale deliveries again."""

    help = 'Queue the reminders that are due.'

    def handle(self, *args, **options):
        """Queue, then report both counts."""
        now = timezone.now()
        queued = due_reminders(now)
        again = requeue_stale(now)
        self.stdout.write(f'Queued {queued} reminders; '
                          f'enqueued {again} stale deliveries '
                          'again.')
