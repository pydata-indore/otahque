"""When check-in is open, chosen per event (Chapter 46)."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from config.helpers import as_sent, in_group, save_event
from events.models import Event


class WindowTests(TestCase):
    """Two hours before the start to the end, or as chosen."""

    @classmethod
    def setUpTestData(cls):
        cls.event = save_event(
            starts_at=timezone.now() + timedelta(days=7))

    def test_the_window_is_two_hours_before_to_the_end(self):
        opens, closes = self.event.checkin_window()
        self.assertEqual(self.event.starts_at - opens,
                         timedelta(hours=2))
        self.assertEqual(closes, self.event.ends_at)
        self.assertFalse(self.event.is_checkin_open(
            opens - timedelta(seconds=1)))
        self.assertTrue(self.event.is_checkin_open(opens))
        self.assertFalse(self.event.is_checkin_open(closes))

    def test_an_organizer_may_choose_the_window(self):
        Event.objects.filter(pk=self.event.pk).update(
            checkin_opens=timedelta(minutes=30),
            checkin_closes=timedelta(hours=1))
        self.event.refresh_from_db()
        opens, closes = self.event.checkin_window()
        self.assertEqual(self.event.starts_at - opens,
                         timedelta(minutes=30))
        self.assertEqual(closes - self.event.ends_at,
                         timedelta(hours=1))

    def test_the_choice_is_saved(self):
        event = self.event
        sam = in_group('sam@example.org', 'Organizers')
        event.add_organizer(sam)
        self.client.force_login(sam)
        page = self.client.get(f'/events/{event.pk}/edit/')
        self.assertContains(page, '1 day before')
        # The choices are sent as Python writes a timedelta.
        self.client.post(f'/events/{event.pk}/edit/', as_sent(
            event, checkin_opens=str(timedelta(days=1)),
            checkin_closes=str(timedelta(hours=1))))
        event.refresh_from_db()
        self.assertEqual(event.checkin_opens, timedelta(days=1))
        self.assertEqual(event.checkin_closes,
                         timedelta(hours=1))
