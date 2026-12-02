"""Organizers' announcements (Chapter 43)."""
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from audit.models import AuditEvent
from config.helpers import RUN_TASKS_NOW, in_group
from events.models import ANNOUNCE_FULL, Delivery, Event
from events.tests.test_tasks import QUEUE_ONLY
from registrations.tests.test_registrations import (
    soon, verified,
)


def page(event):
    """Return the address of an event's announcements."""
    return reverse('events:announcements', args=[event.pk])


# Chapter 44: emails are sent by tasks; run them at once.
@override_settings(TASKS=RUN_TASKS_NOW)
class AnnouncementTests(TestCase):
    """Sam writes to the members holding places."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')
        cls.event = soon(capacity=5)
        cls.event.add_organizer(cls.sam)
        now = timezone.now()
        cls.sai = verified('sai@example.org')
        cls.soni = verified('soni@example.org')
        for member in (cls.sai, cls.soni):
            cls.event.register(member, now)
        profile = Profile.of(cls.soni)
        profile.announcement_emails = False
        profile.save()

    def setUp(self):
        self.client.force_login(self.sam)

    def send(self, body='Bring a laptop.', public=False):
        """Send an announcement through the page."""
        data = {'body': body}
        if public:
            data['public'] = 'on'
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(page(self.event), data)

    @override_settings(TASKS=QUEUE_ONLY)
    def test_an_opt_out_after_queueing_is_kept(self):
        self.send()
        delivery = Delivery.objects.get(member=self.sai)
        profile = Profile.of(self.sai)
        profile.announcement_emails = False
        profile.save()
        self.assertFalse(delivery.still_wanted())

    def test_the_page_counts_who_will_get_it(self):
        reply = self.client.get(page(self.event))
        self.assertContains(reply, '1 member holding')

    def test_each_wanting_holder_gets_one_copy(self):
        self.send()
        [email] = mail.outbox
        self.assertEqual(email.to, ['sai@example.org'])
        self.assertIn('Bring a laptop.', email.body)
        self.assertEqual(
            AuditEvent.objects.latest('pk').action, 'announce')

    def test_another_organizer_is_refused(self):
        self.client.force_login(self.raj)
        reply = self.send()
        self.assertEqual(reply.status_code, 403)
        self.assertEqual(mail.outbox, [])

    def test_the_fourth_in_a_day_is_refused(self):
        for _ in range(3):
            self.send()
        reply = self.send()
        self.assertContains(reply, ANNOUNCE_FULL)
        self.assertEqual(self.event.announcements.count(), 3)
        self.assertEqual(len(mail.outbox), 3)

    def test_a_draft_cannot_announce(self):
        draft = soon(status=Event.Status.DRAFT)
        with self.assertRaises(ValidationError):
            draft.announce(self.sam, 'Hello', public=False)

    def test_only_public_ones_show_on_the_event_page(self):
        self.send('Room 2 this week.', public=True)
        self.send('The door code is 4512.')
        self.client.logout()
        reply = self.client.get(self.event.get_absolute_url())
        self.assertContains(reply, 'From the organizers')
        self.assertContains(reply, 'Room 2 this week.')
        self.assertNotContains(reply, '4512')

    def test_the_body_is_escaped(self):
        self.send('<script>alert(1)</script>', public=True)
        reply = self.client.get(self.event.get_absolute_url())
        self.assertNotContains(reply, '<script>alert(1)')
        html = mail.outbox[0].alternatives[0][0]
        self.assertNotIn('<script>', html)

    def test_the_list_counts_deliveries(self):
        self.send()
        reply = self.client.get(page(self.event))
        self.assertContains(reply, '1 sent')
        self.assertContains(reply, '0 queued')
        self.assertNotContains(reply, 'failed</span>')
