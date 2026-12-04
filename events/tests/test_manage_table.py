"""My events as a table: status tabs with counts, search."""
from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from config.helpers import in_group, save_event
from events.models import Event

MANAGE = reverse('events:manage')


class MyEventsTableTests(TestCase):
    """Tabs count each part; the table has one row each."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        start = timezone.now() + timedelta(days=7)
        for title, status in [
                ('Clinic', Event.Status.DRAFT),
                ('Meetup', Event.Status.PUBLISHED),
                ('Picnic', Event.Status.PUBLISHED),
                ('Walk', Event.Status.CANCELLED)]:
            event = save_event(title=title, status=status,
                               starts_at=start)
            event.add_organizer(cls.sam)
        save_event(title='Someone else', starts_at=start)

    def setUp(self):
        self.client.force_login(self.sam)

    def test_tabs_count_each_part(self):
        page = self.client.get(MANAGE)
        counts = {tab.label: tab.count
                  for tab in page.context['tabs']}
        self.assertEqual(counts, {
            'All': 4, 'Draft': 1, 'Published': 2,
            'Cancelled': 1, 'Past': 0,
        })

    def test_a_tab_shows_its_part(self):
        page = self.client.get(MANAGE, {'show': 'published'})
        self.assertContains(page, 'Meetup')
        self.assertNotContains(page, 'Clinic')
        current = [tab.label for tab in page.context['tabs']
                   if tab.current]
        self.assertEqual(current, ['Published'])

    def test_a_search_finds_by_title(self):
        page = self.client.get(MANAGE, {'q': 'pic'})
        self.assertContains(page, 'Picnic')
        self.assertNotContains(page, 'Meetup')

    def test_no_match_offers_clearing(self):
        page = self.client.get(MANAGE, {'q': 'cricket'})
        self.assertContains(page, 'No events match')
        self.assertContains(page, f'href="{MANAGE}"')

    def test_it_is_a_table_with_headers(self):
        page = self.client.get(MANAGE)
        self.assertContains(page, '<table')
        for header in ('Event', 'Date', 'Status',
                       'Registered'):
            self.assertContains(
                page, f'<th scope="col">{header}</th>',
                html=True)

    def test_registered_shows_taken_of_capacity(self):
        page = self.client.get(MANAGE)
        self.assertContains(page, '0 of 40')

    def test_only_a_draft_offers_delete(self):
        page = self.client.get(MANAGE)
        self.assertContains(page, '/delete/', count=1)

    def test_the_search_is_escaped(self):
        page = self.client.get(MANAGE, {'q': '<i>x</i>'})
        self.assertNotContains(page, '<i>x</i>')

    def test_the_tabs_add_one_query_whatever_the_count(self):
        with CaptureQueriesContext(connection) as few:
            self.client.get(MANAGE)
        start = timezone.now() + timedelta(days=9)
        for number in range(3):
            save_event(title=f'More {number}',
                       starts_at=start).add_organizer(self.sam)
        with CaptureQueriesContext(connection) as many:
            self.client.get(MANAGE)
        self.assertEqual(len(few), len(many))
