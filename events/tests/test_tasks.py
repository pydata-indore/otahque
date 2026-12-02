"""Emails as deliveries, sent by a task (Chapter 44)."""
from contextlib import contextmanager
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.db import OperationalError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from events.emails import place_confirmed, reminder
from events.models import Delivery
from events.tasks import RETRIES, requeue_stale, send_delivery
from events.tests.test_email_failures import BROKEN
from registrations.tests.test_registrations import (
    soon, verified,
)

# The dummy backend keeps what is enqueued, and runs nothing.
QUEUE_ONLY = {'default': {
    'BACKEND': 'django.tasks.backends.dummy.DummyBackend',
}}


def enqueued():
    """Return the tasks the dummy backend was given."""
    return send_delivery.get_backend().results


@override_settings(TASKS=QUEUE_ONLY)
class QueueTests(TestCase):
    """A change writes a delivery; the request sends nothing."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = verified('sai@example.org')
        cls.event = soon()

    def setUp(self):
        self.client.force_login(self.sai)
        enqueued().clear()

    def test_registering_queues_and_sends_nothing(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse('registrations:register',
                                     args=[self.event.pk]))
        delivery = Delivery.objects.get()
        self.assertEqual(delivery.status, 'queued')
        place = self.event.registrations.get()
        self.assertEqual(delivery.key,
                         f'confirmed:{place.pk}:{self.sai.pk}')
        self.assertEqual([r.args for r in enqueued()],
                         [[delivery.pk]])
        self.assertEqual(mail.outbox, [])

    def test_a_rolled_back_change_queues_nothing(self):
        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                place = self.event.register(self.sai,
                                            timezone.now())
                place_confirmed(place)
                transaction.set_rollback(True)
        self.assertFalse(Delivery.objects.exists())
        self.assertEqual(enqueued(), [])


@override_settings(TASKS=QUEUE_ONLY)
class SendTests(TestCase):
    """The task sends a delivery once, or retries it."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = verified('sai@example.org')
        cls.event = soon()
        cls.place = cls.event.register(cls.sai, timezone.now())

    def setUp(self):
        enqueued().clear()
        self.delivery, _ = reminder(self.event, self.sai, 24)

    def test_running_twice_sends_once(self):
        send_delivery.call(self.delivery.pk)
        send_delivery.call(self.delivery.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'sent')

    def test_a_reminder_says_the_current_place(self):
        type(self.event).objects.filter(pk=self.event.pk).update(
            location='Room 2, Leeds Library')
        send_delivery.call(self.delivery.pk)
        [email] = mail.outbox
        self.assertIn('Room 2, Leeds Library', email.body)

    def test_a_held_row_is_left_to_its_worker(self):
        cause = Exception('lock timeout')
        cause.sqlstate = '55P03'  # As psycopg's error has.
        timeout = OperationalError('lock timeout')
        timeout.__cause__ = cause
        with mock.patch('events.tasks.locked_delivery',
                        side_effect=timeout):
            status = send_delivery.call(self.delivery.pk)
        self.assertEqual(status, 'queued')
        self.assertEqual(mail.outbox, [])

    def test_a_long_or_broken_title_makes_a_subject(self):
        for title in ('T' * 200, 'Two\nlines'):
            with self.subTest(title=title[:10]):
                event = soon(title=title)
                place_confirmed(
                    event.register(self.sai, timezone.now()))
                subject = Delivery.objects.filter(
                    event=event).get().subject
                self.assertLessEqual(len(subject), 200)
                self.assertNotIn('\n', subject)

    def test_a_cancelled_place_is_not_reminded(self):
        self.place.cancel(timezone.now())
        self.assertEqual(send_delivery.call(self.delivery.pk),
                         'skipped')
        self.assertEqual(mail.outbox, [])

    @override_settings(MAILERS=BROKEN)
    def test_a_failure_is_retried_then_given_up(self):
        with self.assertLogs('otahque.email', 'ERROR'):
            with self.captureOnCommitCallbacks(execute=True):
                send_delivery.call(self.delivery.pk)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'queued')
        self.assertEqual(self.delivery.attempts, 1)
        wait = enqueued()[-1].task.run_after - timezone.now()
        self.assertAlmostEqual(wait.total_seconds(), 60, delta=5)
        with self.assertLogs('otahque.email', 'ERROR'):
            for _ in RETRIES:
                send_delivery.call(self.delivery.pk)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'failed')
        self.assertEqual(self.delivery.attempts, 4)


@override_settings(TASKS=QUEUE_ONLY)
class StaleTests(TestCase):
    """A delivery whose task was lost is enqueued again."""

    def test_an_old_queued_delivery_is_enqueued_again(self):
        sai = verified('sai@example.org')
        event = soon()
        delivery, _ = reminder(event, sai, 24)
        enqueued().clear()
        Delivery.objects.update(
            due_at=timezone.now() - timedelta(minutes=20))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(requeue_stale(timezone.now()), 1)
        self.assertEqual([r.args for r in enqueued()],
                         [[delivery.pk]])
        self.assertEqual(requeue_stale(timezone.now()), 0)

    def test_a_retry_time_set_meanwhile_is_kept(self):
        sai = verified('sai@example.org')
        delivery, _ = reminder(soon(), sai, 24)
        old = timezone.now() - timedelta(minutes=20)
        retry = timezone.now() + timedelta(minutes=5)
        Delivery.objects.update(due_at=old)
        atomic = transaction.atomic

        @contextmanager
        def worker_first():
            """Let a worker set a retry time, then go on."""
            Delivery.objects.update(due_at=retry)
            with atomic():
                yield

        with mock.patch('events.tasks.transaction.atomic',
                        worker_first):
            self.assertEqual(requeue_stale(timezone.now()), 0)
        delivery.refresh_from_db()
        self.assertEqual(delivery.due_at, retry)
