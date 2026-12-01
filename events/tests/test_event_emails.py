"""Holders hear when their event changes (Chapter 43)."""
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from config.helpers import RUN_TASKS_NOW, as_sent, in_group
from registrations.tests.test_registrations import (
    soon, verified,
)


# Chapter 44: emails are sent by tasks; run them at once.
@override_settings(TASKS=RUN_TASKS_NOW)
class EventEmailTests(TestCase):
    """Holders hear about a changed or cancelled event."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = soon(capacity=5)
        cls.event.add_organizer(cls.sam)
        now = timezone.now()
        for name in ('sai', 'raj', 'soni'):
            place = cls.event.register(
                verified(f'{name}@example.org'), now)
        place.cancel(now)

    def setUp(self):
        self.client.force_login(self.sam)

    def edit(self, **changes):
        """Save the edit page with changes."""
        self.event.refresh_from_db()
        data = as_sent(self.event, **changes)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                reverse('events:edit', args=[self.event.pk]),
                data)

    def test_a_new_place_tells_each_holder(self):
        self.edit(location='Room 2, Leeds Central Library')
        self.assertEqual(
            sorted(m.to[0] for m in mail.outbox),
            ['raj@example.org', 'sai@example.org'])
        self.assertIn('Room 2', mail.outbox[0].body)
        self.assertEqual(len(mail.outbox[0].to), 1)

    def test_a_new_title_tells_nobody(self):
        self.edit(title='Django clinic, autumn')
        self.assertEqual(mail.outbox, [])

    def test_cancelling_tells_each_holder(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('events:cancel', args=[self.event.pk]))
        self.assertEqual(len(mail.outbox), 2)
        self.assertTrue(all('Cancelled:' in m.subject
                            for m in mail.outbox))

    def test_the_edit_page_says_who_will_be_told(self):
        reply = self.client.get(
            reverse('events:edit', args=[self.event.pk]))
        self.assertContains(reply, 'the 2 members holding a')
        self.assertContains(reply, 'are told by email')
