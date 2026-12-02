"""Reminders chosen by organizers (Chapter 44)."""
import io
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Delivery
from events.tests.test_tasks import QUEUE_ONLY
from registrations.models import Registration
from registrations.tests.test_registrations import (
    soon, verified,
)


def reminders_now():
    """Run send_due_reminders; return what it printed."""
    out = io.StringIO()
    call_command('send_due_reminders', stdout=out)
    return out.getvalue().strip()


@override_settings(TASKS=QUEUE_ONLY)
class ReminderTests(TestCase):
    """A reminder is queued once, when it is due."""

    @classmethod
    def setUpTestData(cls):
        start = timezone.now() + timedelta(hours=20)
        cls.event = soon(starts_at=start,
                         ends_at=start + timedelta(hours=2),
                         registration_closes_at=start,
                         cancellation_deadline=start)
        cls.sai = verified('sai@example.org')
        cls.raj = verified('raj@example.org')
        now = timezone.now()
        for member in (cls.sai, cls.raj):
            cls.event.register(member, now)
        # Sai registered two days ago; Raj only just now,
        # after the 24-hour reminder's time had passed.
        Registration.objects.filter(member=cls.sai).update(
            registered_at=now - timedelta(days=2))

    def test_the_due_reminder_is_queued_once(self):
        # Chapter 46: the command closes waitlists too.
        self.assertEqual(reminders_now(),
                         'Queued 1 reminders; enqueued 0 stale '
                         'deliveries again; closed 0 waitlist '
                         'entries.')
        delivery = Delivery.objects.get()
        self.assertEqual(delivery.member, self.sai)
        self.assertEqual(delivery.subject,
                         'Reminder: Django clinic is tomorrow')
        self.assertTrue(reminders_now().startswith('Queued 0'))

    def test_no_reminders_chosen_sends_none(self):
        self.event.reminders = []
        self.event.save()
        reminders_now()
        self.assertFalse(Delivery.objects.exists())

    def test_a_reminder_not_yet_due_waits(self):
        self.event.reminders = [2]
        self.event.save()
        reminders_now()
        self.assertFalse(Delivery.objects.exists())

    def test_a_moved_event_is_reminded_with_its_new_time(self):
        reminders_now()
        old = Delivery.objects.get()
        self.event.starts_at += timedelta(hours=1)
        self.event.ends_at += timedelta(hours=1)
        self.event.save()
        reminders_now()
        new = Delivery.objects.exclude(pk=old.pk).get()
        old.refresh_from_db()
        self.assertFalse(old.still_wanted())
        self.assertTrue(new.still_wanted())

    def test_a_reminder_chosen_too_late_is_not_sent(self):
        # 20 hours before the start, "in a week" is wrong.
        Registration.objects.filter(member=self.sai).update(
            registered_at=timezone.now() - timedelta(days=8))
        self.event.reminders = [168]
        self.event.save()
        reminders_now()
        self.assertFalse(Delivery.objects.exists())

    def test_a_reminder_turned_off_is_not_sent(self):
        reminders_now()
        self.event.reminders = []
        self.event.save()
        delivery = Delivery.objects.get()
        self.assertFalse(delivery.still_wanted())

    def test_a_member_who_rejoins_after_it_was_due(self):
        reminders_now()
        place = Registration.objects.get(member=self.sai)
        place.cancel(timezone.now())
        self.event.register(self.sai, timezone.now())
        delivery = Delivery.objects.get(member=self.sai)
        self.assertFalse(delivery.still_wanted())


class ReminderFormTests(TestCase):
    """New events start with a reminder a day before."""

    def test_the_default(self):
        self.assertEqual(soon().reminders, [24])
