"""send_due_reminders closes waitlists (Chapter 46)."""
import io
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Delivery, Event
from events.tests.test_tasks import QUEUE_ONLY

from .test_waitlist import full
from .test_registrations import verified


@override_settings(TASKS=QUEUE_ONLY)
class ClosingTests(TestCase):
    """send_due_reminders closes waitlists that have ended."""

    @classmethod
    def setUpTestData(cls):
        cls.event = full()
        cls.sai = verified('sai@example.org')
        cls.entry = cls.event.join_waitlist(cls.sai,
                                            timezone.now())

    def run_command(self):
        """Run the scheduled command; return what it said."""
        out = io.StringIO()
        call_command('send_due_reminders', stdout=out)
        return out.getvalue().strip()

    def test_an_open_waitlist_stays_open(self):
        self.assertIn('closed 0 waitlist entries',
                      self.run_command())

    def test_closed_registration_closes_it_and_tells(self):
        Event.objects.filter(pk=self.event.pk).update(
            registration_closes_at=timezone.now()
            - timedelta(minutes=1))
        self.assertIn('closed 1 waitlist entries',
                      self.run_command())
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, 'closed')
        self.assertEqual(
            Delivery.objects.get(
                key__startswith='waitlist_closed').subject,
            'No place came up: Django clinic')

    def test_a_cancelled_event_closes_it(self):
        Event.objects.filter(pk=self.event.pk).update(
            status=Event.Status.CANCELLED)
        self.run_command()
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, 'closed')
