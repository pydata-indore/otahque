"""The event list's toolbar: search, format, tabs, chips."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.helpers import save_event, save_events
from events.models import Event

LIST = reverse('events:list')


def soon(**changes):
    """Save a published event that starts in a week."""
    start = timezone.now() + timedelta(days=7)
    return save_event(starts_at=start, **changes)


class SearchTests(TestCase):
    """q finds events by title or place, in any case."""

    @classmethod
    def setUpTestData(cls):
        soon(title='Django evening')
        soon(title='Data meetup', location='Pune Tech Park')

    def test_a_word_in_the_title(self):
        page = self.client.get(LIST, {'q': 'django'})
        # Chapter 56 marks the word the search matched.
        self.assertContains(page, '<mark>Django</mark> evening')
        self.assertNotContains(page, 'Data meetup')

    def test_a_word_in_the_place(self):
        page = self.client.get(LIST, {'q': 'pune'})
        self.assertContains(page, 'Data meetup')
        self.assertNotContains(page, 'Django evening')

    def test_no_match_says_so_and_offers_clearing(self):
        page = self.client.get(LIST, {'q': 'cricket'})
        self.assertContains(page, 'No events match')
        self.assertContains(page, '“cricket”')
        self.assertContains(page, 'Clear filters')

    def test_the_search_is_escaped(self):
        page = self.client.get(LIST, {'q': '<b>x</b>'})
        self.assertNotContains(page, '<b>x</b>')
        self.assertContains(page, '&lt;b&gt;x&lt;/b&gt;')

    def test_the_box_keeps_what_was_typed(self):
        page = self.client.get(LIST, {'q': 'django'})
        self.assertContains(page, 'name="q"')
        self.assertContains(page, 'value="django"')


class FormatFilterTests(TestCase):
    """format shows one way of taking part."""

    @classmethod
    def setUpTestData(cls):
        soon(title='Room event')
        soon(title='Zoom event', format=Event.Format.ONLINE)

    def test_one_format(self):
        page = self.client.get(LIST, {'format': 'online'})
        self.assertContains(page, 'Zoom event')
        self.assertNotContains(page, 'Room event')

    def test_an_unknown_format_shows_everything(self):
        page = self.client.get(LIST, {'format': 'moon'})
        self.assertContains(page, 'Zoom event')
        self.assertContains(page, 'Room event')


class TabTests(TestCase):
    """All, On now, Upcoming, and Past are links."""

    def test_each_tab_links_one_part(self):
        page = self.client.get(LIST)
        self.assertContains(page, 'show=upcoming')
        self.assertContains(page, 'show=past')
        self.assertContains(page, 'show=ongoing')

    def test_the_current_tab_is_marked(self):
        page = self.client.get(LIST, {'show': 'past'})
        html = page.content.decode()
        mark = html.index('aria-current="true"')
        self.assertLess(mark, html.index('>Past<', mark))
        self.assertLess(html.index('>Past<', mark) - mark, 200)


class ChipTests(TestCase):
    """Each active filter shows as a chip that removes it."""

    @classmethod
    def setUpTestData(cls):
        soon(title='Django evening')

    def test_a_search_chip_removes_the_search(self):
        page = self.client.get(LIST, {'q': 'django'})
        chips = page.context['chips']
        self.assertEqual([c.label for c in chips],
                         ['“django”'])
        self.assertNotIn('q=', chips[0].address)

    def test_no_chips_without_filters(self):
        page = self.client.get(LIST)
        self.assertEqual(page.context['chips'], [])
        self.assertNotContains(page, 'Clear all')

    def test_clear_all_removes_every_filter(self):
        page = self.client.get(
            LIST, {'q': 'django', 'format': 'online',
                   'places': '1'})
        self.assertContains(page, 'Clear all')
        address = page.context['clear_address']
        self.assertNotIn('q=', address)
        self.assertNotIn('format=', address)
        self.assertIn('places=0', address)


class CountTests(TestCase):
    """The list says which results the page holds."""

    @classmethod
    def setUpTestData(cls):
        first = timezone.now() + timedelta(days=1)
        save_events(15, first)

    def test_first_page(self):
        page = self.client.get(LIST)
        self.assertContains(page, 'Showing 1–12 of 15 events')

    def test_last_page(self):
        page = self.client.get(LIST, {'page': 2})
        self.assertContains(page, 'Showing 13–15 of 15 events')

    def test_one_event_is_singular(self):
        page = self.client.get(LIST, {'q': 'Event 001'})
        self.assertContains(page, 'Showing 1 event')
