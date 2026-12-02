"""The lists' filters and pages (Chapter 51).

The public list takes four filters, each checked, and
both lists come twenty events a page, by cursor.
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from api.tests.test_mine import ready
from api.tests.test_writes import MINE
from config.helpers import in_group, save_event, save_events
from events.models import Event
from registrations.tests.test_waitlist import full

EVENTS = '/api/v1/events/'


def titles(page):
    """Return the titles on a page of the list."""
    return [e['title'] for e in page.json()['results']]


class FilterTests(TestCase):
    """GET /api/v1/events/?starts_after=...&has_places=..."""

    @classmethod
    def setUpTestData(cls):
        cls.soon = timezone.now().replace(microsecond=0) + (
            timedelta(days=2))
        save_event(title='Soon', starts_at=cls.soon)
        save_event(title='Later',
                   starts_at=cls.soon + timedelta(days=30))
        save_event(title='Called off',
                   starts_at=cls.soon + timedelta(days=5),
                   status=Event.Status.CANCELLED)
        full(title='Full')

    def get(self, **query):
        """Return the list, filtered by query."""
        return APIClient().get(EVENTS, query)

    def problem(self, **query):
        """Return {pointer: detail} from a 422 for query."""
        page = self.get(**query)
        self.assertEqual(page.status_code, 422)
        return {e['pointer']: e['detail']
                for e in page.json()['errors']}

    def test_no_filters_lists_every_upcoming_event(self):
        self.assertEqual(len(titles(self.get())), 4)

    def test_times_with_offsets(self):
        week = (self.soon + timedelta(days=7)).isoformat()
        self.assertEqual(titles(self.get(starts_after=week)),
                         ['Later'])
        self.assertNotIn('Later',
                         titles(self.get(starts_before=week)))

    def test_places_and_status(self):
        self.assertEqual(titles(self.get(has_places='false')),
                         ['Full'])
        self.assertEqual(titles(self.get(status='cancelled')),
                         ['Called off'])

    def test_filters_combine(self):
        found = titles(self.get(has_places='true',
                                status='published'))
        self.assertEqual(sorted(found), ['Later', 'Soon'])

    def test_bad_values_are_422_by_parameter(self):
        errors = self.problem(status='draft',
                              has_places='maybe',
                              starts_after='soon')
        self.assertEqual(set(errors), {
            '#/status', '#/has_places', '#/starts_after'})

    def test_a_time_needs_an_offset(self):
        errors = self.problem(starts_after='2027-01-01T09:00')
        self.assertIn('Add an offset', errors['#/starts_after'])

    def test_a_time_with_a_space_needs_an_offset(self):
        errors = self.problem(starts_after='2027-01-01 09:00')
        self.assertIn('Add an offset', errors['#/starts_after'])

    def test_an_unencoded_plus_is_explained(self):
        page = APIClient().get(
            f'{EVENTS}?starts_after=2027-01-01T09:00+05:30')
        detail = page.json()['errors'][0]['detail']
        self.assertIn('Encode it as %2B,', detail)
        page = APIClient().get(
            f'{EVENTS}?starts_after=2027-01-01T09:00%2B05:30')
        self.assertEqual(page.status_code, 200)


class PageTests(TestCase):
    """Twenty a page, by cursor, for both lists."""

    @classmethod
    def setUpTestData(cls):
        cls.first = timezone.now() + timedelta(days=1)
        save_events(25, cls.first)

    def test_twenty_then_five(self):
        api = APIClient()
        page = api.get(EVENTS).json()
        self.assertEqual(len(page['results']), 20)
        self.assertIsNone(page['previous'])
        rest = api.get(page['next']).json()
        self.assertEqual(len(rest['results']), 5)
        self.assertIsNone(rest['next'])
        self.assertIsNotNone(rest['previous'])

    def test_an_event_added_meanwhile_repeats_nothing(self):
        api = APIClient()
        page = api.get(EVENTS)
        # A new event that sorts on the first page, before
        # the cursor: page numbers would now repeat one.
        save_event(title='Event 000',
                   starts_at=self.first - timedelta(hours=1))
        rest = api.get(page.json()['next'])
        seen = titles(page) + titles(rest)
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(seen[-1], 'Event 025')

    def test_events_at_the_same_time_are_none_skipped(self):
        Event.objects.all().delete()
        tied = save_events(25, self.first, gap=timedelta(0))
        api = APIClient()
        page = api.get(EVENTS)
        # One on the first page goes before the next request.
        tied[0].delete()
        rest = api.get(page.json()['next'])
        self.assertEqual(titles(rest), [
            f'Event {n:03}' for n in range(21, 26)])

    def test_my_events_are_paged_too(self):
        sam = in_group('sam@example.org', 'Organizers')
        for n in range(21):
            ready(title=f'Draft {n:02}').add_organizer(sam)
        api = APIClient()
        api.force_login(sam)
        page = api.get(MINE).json()
        self.assertEqual(len(page['results']), 20)
        self.assertIsNotNone(page['next'])

    def test_a_made_up_cursor_is_404(self):
        page = APIClient().get(f'{EVENTS}?cursor=nonsense')
        self.assertEqual(page.status_code, 404)
        self.assertEqual(page['Content-Type'],
                         'application/problem+json')


class DocsPageTests(TestCase):
    """The documentation page, while developing only."""

    def test_it_is_not_served_with_debug_off(self):
        # Tests run with DEBUG off, as production does.
        page = APIClient().get('/api/v1/docs/')
        self.assertEqual(page.status_code, 404)
