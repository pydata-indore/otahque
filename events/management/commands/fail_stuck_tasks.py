"""Mark tasks whose worker stopped as failed (Chapter 58).

When the worker takes a task, django-tasks-db marks it
RUNNING. If the worker is stopped while running it, by a
restart or a crash, nothing changes that mark again. This
command finds tasks running far longer than any Otahque
task takes, and marks them failed, so the admin shows
them and Chapter 66 can count them. It never runs them
again: the email or webhook they were sending is still
queued in its own row, and send_due_reminders enqueues
it again, sent at most once.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.tasks import TaskResultStatus
from django.utils import timezone
from django_tasks_db.models import DBTaskResult


class StoppedWorker(Exception):
    """The worker running a task stopped before it ended."""


class Command(BaseCommand):
    """Mark tasks running longer than --minutes as failed."""

    help = 'Mark tasks whose worker stopped as failed.'

    def add_arguments(self, parser):
        """Accept how long a task may run, in minutes."""
        parser.add_argument('--minutes', type=int, default=30)

    def handle(self, *args, **options):
        """Mark each stuck task failed; report them."""
        since = timezone.now() - timedelta(
            minutes=options['minutes'])
        stuck = DBTaskResult.objects.filter(
            status=TaskResultStatus.RUNNING,
            started_at__lt=since,
        ).order_by('started_at')
        count = 0
        for result in stuck:
            started = result.started_at.isoformat(
                timespec='seconds')
            result.set_failed(StoppedWorker(
                f'Running since {started}; its worker '
                'stopped.'))
            self.stdout.write(f'Failed {result.task_path} '
                              f'(running since {started}).')
            count += 1
        self.stdout.write(f'Marked {count} stuck tasks '
                          'failed.')
