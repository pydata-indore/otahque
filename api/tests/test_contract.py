"""The API's promises (docs/api/contract.md), Chapter 47.

Each test reads the API as a partner's program would:
signed out, asking for JSON.
"""
from datetime import UTC, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from config.helpers import in_group, save_event
from events.models import Event
from registrations.models import Registration

User = get_user_model()

FIELDS = {
    'id', 'title', 'description', 'starts_at', 'ends_at',
    'timezone', 'location', 'format', 'status',
    'capacity',
    'places_left', 'registration_opens_at',
    'registration_closes_at', 'cancellation_deadline',
    'organizers', 'cover', 'url',
}


def soon(days, **changes):
    """Save a published event starting days from now."""
    start = timezone.now().replace(microsecond=0)
    return save_event(starts_at=start + timedelta(days=days),
                      **changes)


class ListTests(TestCase):
    """GET /api/v1/events/."""

    @classmethod
    def setUpTestData(cls):
        cls.later = soon(9, title='Later')
        cls.first = soon(2, title='First')
        cls.gone = soon(3, title='Called off',
                        status=Event.Status.CANCELLED)
        cls.draft = soon(1, title='Draft',
                         status=Event.Status.DRAFT)
        cls.over = soon(-3, title='Over')

    def titles(self):
        page = self.client.get('/api/v1/events/')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page['Content-Type'],
                         'application/json')
        return [e['title'] for e in page.json()['results']]

    def test_signed_out_not_ended_soonest_first(self):
        self.assertEqual(self.titles(),
                         ['First', 'Called off', 'Later'])

    def test_each_event_has_exactly_the_fields(self):
        page = self.client.get('/api/v1/events/')
        for event in page.json()['results']:
            self.assertEqual(set(event), FIELDS)

    def test_queries_do_not_grow_with_events(self):
        for n in range(5):
            soon(4 + n)
        # Chapter 57: the throttle's count, in PostgreSQL:
        # six queries (read it, count the table, write it in
        # a savepoint). Then the events with their places
        # left, and their organizers: two queries, however
        # many events.
        with self.assertNumQueries(8):
            self.titles()


class DetailTests(TestCase):
    """GET /api/v1/events/{id}/."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.sai = User.objects.create_user(
            'sai@example.org', display_name='Sai')
        cls.event = soon(5, title='Clinic', capacity=3,
                         timezone='Asia/Kolkata')
        cls.event.add_organizer(cls.sam)
        Registration.objects.create(event=cls.event,
                                    member=cls.sai)

    def read(self, event_id):
        return self.client.get(f'/api/v1/events/{event_id}/')

    def test_fields_and_values(self):
        data = self.read(self.event.pk).json()
        self.assertEqual(set(data), FIELDS)
        self.assertEqual(data['status'], 'published')
        self.assertEqual(data['places_left'], 2)
        self.assertEqual(data['organizers'], ['Sam'])
        self.assertEqual(data['timezone'], 'Asia/Kolkata')
        self.assertIsNone(data['cover'])
        self.assertTrue(data['url'].endswith(
            f'/events/{self.event.pk}/'))

    def test_times_are_utc_ending_in_z(self):
        data = self.read(self.event.pk).json()
        start = self.event.starts_at.astimezone(UTC)
        self.assertEqual(data['starts_at'],
                         start.strftime('%Y-%m-%dT%H:%M:%SZ'))

    def test_no_member_data(self):
        body = self.read(self.event.pk).content.decode()
        for private in ('sai@example.org', 'Sai',
                        'sam@example.org'):
            self.assertNotIn(private, body)

    def test_a_draft_is_like_an_unknown_id(self):
        self.event.status = Event.Status.DRAFT
        self.event.save()
        draft, missing = self.read(self.event.pk), self.read(0)
        self.assertEqual(draft.status_code, 404)
        self.assertEqual(draft.json(), missing.json())

    def test_a_cancelled_event_is_shown_as_cancelled(self):
        self.event.status = Event.Status.CANCELLED
        self.event.save()
        page = self.read(self.event.pk)
        self.assertEqual(page.json()['status'], 'cancelled')
