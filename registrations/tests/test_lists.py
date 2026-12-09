"""My registrations, a page at a time (Chapter 36)."""
import re
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from config.helpers import save_event, save_events
from registrations.models import (
    Registration, WaitlistEntry,
)

from .test_registrations import verified


def titles(response):
    """Return the event titles a page shows, in order."""
    return re.findall(r'Event \d{3}|Ended \w+',
                      response.content.decode())


class MyRegistrationsTests(TestCase):
    """Only this member's places, by part and in order."""

    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        cls.sai = verified('sai@example.org')
        raj = verified('raj@example.org')
        events = save_events(14, now + timedelta(days=1))
        for event in events[:13]:
            Registration.objects.create(event=event,
                                        member=cls.sai)
        Registration.objects.create(event=events[13],
                                    member=raj)
        Registration.objects.filter(
            event=events[0]
        ).update(status='cancelled',
                 cancelled_at=timezone.now())
        ended = save_event(title='Ended early',
                           starts_at=now - timedelta(days=9))
        Registration.objects.create(event=ended,
                                    member=cls.sai)

    def setUp(self):
        self.client.force_login(self.sai)

    def test_only_this_members_places(self):
        shown = (titles(self.client.get('/registrations/'))
                 + titles(self.client.get(
                     '/registrations/?page=2')))
        self.assertEqual(len(shown), 14)
        self.assertNotIn('Event 014', shown)

    def test_held_places_first_then_the_rest(self):
        shown = titles(self.client.get('/registrations/'))
        self.assertEqual(shown[:2], ['Event 002', 'Event 003'])
        shown = titles(self.client.get(
            '/registrations/?page=2'
        ))
        self.assertEqual(shown, ['Event 001', 'Ended early'])

    def test_each_part(self):
        for show, expected in [
                ('cancelled', ['Event 001']),
                ('past', ['Ended early'])]:
            with self.subTest(show):
                self.assertEqual(
                    titles(self.client.get(
                        f'/registrations/?show={show}'
                    )),
                    expected,
                )

    def test_a_fixed_number_of_queries(self):
        # Chapter 46: one more, for the events this member
        # is waiting for.
        for page in [1, 2]:
            with self.subTest(page):
                with self.assertNumQueries(8):
                    self.client.get(
                        f'/registrations/?page={page}'
                    )

    def test_waiting_has_its_own_pages_and_count(self):
        now = timezone.now()
        events = save_events(13, now + timedelta(days=30))
        for event in events:
            WaitlistEntry.objects.create(
                event=event, member=self.sai)
        first = self.client.get('/registrations/?page=2')
        self.assertEqual(len(first.context['waiting']), 5)
        self.assertEqual(
            first.context['waiting'].start_index(), 1)
        self.assertContains(
            first, 'of 13 waitlist entries')
        self.assertContains(
            first, '?page=2&amp;waiting_page=2')
        last = self.client.get(
            '/registrations/?page=2&waiting_page=3')
        self.assertEqual(len(last.context['waiting']), 3)
        self.assertEqual(
            last.context['waiting'].start_index(), 11)
        self.assertContains(
            last, 'of 13 waitlist entries')
        self.assertContains(last, 'of 14 places')
