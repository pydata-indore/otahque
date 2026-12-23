"""A worker stopped in the middle of a task (Chapter 58)."""
import io
from datetime import timedelta

from django.core.management import call_command
from django.tasks import TaskResultStatus
from django.test import TestCase
from django.utils import timezone
from django_tasks_db.models import DBTaskResult

from events.emails import place_confirmed
from events.models import Delivery
from integrations.models import WebhookDelivery
from integrations.tests.helpers import endpoint
from registrations.tests.test_registrations import (
    soon, verified,
)


def run(command, *args):
    """Run a management command; return what it printed."""
    out = io.StringIO()
    call_command(command, *args, stdout=out)
    return out.getvalue()


def stopped_mid_task(task_path):
    """Leave the newest task as a stopped worker leaves it.

    The worker marked it RUNNING an hour ago; its own
    transaction, which would have marked the row sent,
    rolled back when it stopped.
    """
    result = DBTaskResult.objects.filter(
        task_path=task_path).latest('enqueued_at')
    result.claim('worker-that-stopped')
    DBTaskResult.objects.filter(pk=result.pk).update(
        started_at=timezone.now() - timedelta(hours=1))
    return result


def waiting(task_path, pk):
    """Return how many tasks wait to run for row pk."""
    return DBTaskResult.objects.filter(
        task_path=task_path, status=TaskResultStatus.READY,
        args_kwargs__args=[pk]).count()


class StoppedWorkerTests(TestCase):
    """A row still queued is sent later, at most once."""

    def setUp(self):
        self.sai = verified('sai@example.org')
        self.event = soon()

    def test_a_stuck_task_is_failed_not_run_again(self):
        with self.captureOnCommitCallbacks(execute=True):
            place_confirmed(self.event.register(
                self.sai, timezone.now()))
        result = stopped_mid_task('events.tasks.send_delivery')
        printed = run('fail_stuck_tasks')
        self.assertIn('Marked 1 stuck tasks failed.', printed)
        result.refresh_from_db()
        self.assertEqual(result.status, TaskResultStatus.FAILED)
        self.assertIn('StoppedWorker',
                      result.exception_class_path)
        delivery = Delivery.objects.get()
        self.assertEqual(delivery.status,
                         Delivery.Status.QUEUED)
        self.assertEqual(waiting('events.tasks.send_delivery',
                                 delivery.pk), 0)

    def test_a_task_still_within_its_time_is_left(self):
        with self.captureOnCommitCallbacks(execute=True):
            place_confirmed(self.event.register(
                self.sai, timezone.now()))
        result = DBTaskResult.objects.get()
        result.claim('worker-still-going')
        self.assertIn('Marked 0 stuck tasks failed.',
                      run('fail_stuck_tasks'))

    def test_the_email_is_enqueued_again(self):
        with self.captureOnCommitCallbacks(execute=True):
            place_confirmed(self.event.register(
                self.sai, timezone.now()))
        stopped_mid_task('events.tasks.send_delivery')
        Delivery.objects.update(
            due_at=timezone.now() - timedelta(hours=1))
        with self.captureOnCommitCallbacks(execute=True):
            printed = run('send_due_reminders')
        self.assertIn('enqueued 1 stale deliveries', printed)
        delivery = Delivery.objects.get()
        self.assertEqual(waiting('events.tasks.send_delivery',
                                 delivery.pk), 1)

    def test_the_webhook_is_enqueued_again(self):
        delivery = WebhookDelivery.objects.create(
            endpoint=endpoint(), kind='event.published',
            body='{}',
            due_at=timezone.now() - timedelta(hours=1))
        with self.captureOnCommitCallbacks(execute=True):
            printed = run('send_due_reminders')
        self.assertIn('enqueued 1 stale deliveries', printed)
        self.assertEqual(
            waiting('integrations.tasks.send_webhook',
                    delivery.pk), 1)
