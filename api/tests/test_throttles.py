"""How often each kind of caller may call (Chapter 51).

Counts live in the cache, so each test starts and ends
with it empty: no count leaks into another test.
"""
from django.core.cache import caches
from django.test import TestCase
from rest_framework.test import APIClient

from api.models import PersonalAccessToken as Token
from api.tests.test_mine import ready
from api.tests.test_tokens import bearer
from api.tests.test_writes import MINE
from config.helpers import in_group

EVENTS = '/api/v1/events/'


class ThrottleTests(TestCase):
    """Visitors, members, and tokens, each at their rate."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        counts = caches['throttles']
        counts.clear()
        self.addCleanup(counts.clear)

    def last_of(self, count, send):
        """Send count requests; return the last answer."""
        for _ in range(count):
            answer = send()
        return answer

    def test_a_visitor_gets_60_a_minute(self):
        api = APIClient()
        self.assertEqual(
            self.last_of(60, lambda: api.get(EVENTS))
            .status_code, 200)
        page = api.get(EVENTS)
        self.assertEqual(page.status_code, 429)
        self.assertTrue(page['Retry-After'].isdigit())
        self.assertEqual(page['Content-Type'],
                         'application/problem+json')

    def test_counts_are_shared_by_every_process(self):
        api = APIClient()
        self.last_of(10, lambda: api.get(EVENTS))
        # Chapter 57: another process's cache client.
        other_process = caches.create_connection('throttles')
        counted = other_process.get('throttle_visitor_127.0.0.1')
        self.assertEqual(len(counted), 10)

    def test_a_claimed_address_changes_nothing(self):
        api = APIClient()
        self.last_of(60, lambda: api.get(EVENTS))
        page = api.get(EVENTS, headers={
            'X-Forwarded-For': '203.0.113.9'})
        self.assertEqual(page.status_code, 429)
        other = APIClient(REMOTE_ADDR='198.51.100.7')
        self.assertEqual(other.get(EVENTS).status_code, 200)

    def test_a_member_gets_120_a_minute(self):
        api = APIClient()
        api.force_login(self.sam)
        self.last_of(120, lambda: api.get(MINE))
        self.assertEqual(api.get(MINE).status_code, 429)

    def test_a_tokens_writes_and_reads_count_apart(self):
        event = ready(title='Clinic')
        event.add_organizer(self.sam)
        api = bearer(Token.issue(self.sam, 'agent',
                                 ['read', 'write'])[1])

        def write():
            """Send a dry-run change: a write, saving nothing."""
            return api.patch(
                f'{MINE}{event.pk}/?dry_run=true',
                {'title': 'New'}, format='json',
                headers={'If-Match': '"v1"'})

        self.assertEqual(self.last_of(20, write).status_code,
                         200)
        self.assertEqual(write().status_code, 429)
        self.assertEqual(api.get(MINE).status_code, 200)

    def test_each_token_has_its_own_count(self):
        first = bearer(Token.issue(self.sam, 'a', ['read'])[1])
        second = bearer(Token.issue(self.sam, 'b', ['read'])[1])
        self.last_of(60, lambda: first.get(MINE))
        self.assertEqual(first.get(MINE).status_code, 429)
        self.assertEqual(second.get(MINE).status_code, 200)
