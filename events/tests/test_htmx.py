"""The event list's results, swapped by htmx (Chapter 45).

Without the HX-Request header the list answers with the
whole page; with it, and the results as the target, with
the results alone.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.helpers import save_events

RESULTS = {'HX-Request': 'true', 'HX-Target': 'results'}


class ListSwapTests(TestCase):
    """The filters and page links swap only the results."""

    @classmethod
    def setUpTestData(cls):
        save_events(13, timezone.now() + timedelta(days=1))
        cls.address = reverse('events:list')

    def test_without_htmx_the_whole_page(self):
        page = self.client.get(self.address)
        self.assertContains(page, '<html')
        self.assertContains(page, 'id="results"')

    def test_with_htmx_the_results_alone(self):
        part = self.client.get(self.address, headers=RESULTS)
        self.assertNotContains(part, '<html')
        self.assertNotContains(part, '<h1>')
        self.assertContains(part, 'id="results"')
        self.assertContains(part, 'Event 012')

    def test_page_links_swap_the_results_too(self):
        part = self.client.get(self.address, {'page': 2},
                               headers=RESULTS)
        self.assertContains(part, 'Event 013')
        self.assertContains(part, 'hx-boost="true"')

    def test_both_answers_vary_on_the_header(self):
        page = self.client.get(self.address)
        part = self.client.get(self.address, headers=RESULTS)
        for response in (page, part):
            self.assertIn('HX-Request', response['Vary'])

    def test_going_back_in_history_gets_the_page(self):
        page = self.client.get(self.address, headers=RESULTS | {
            'HX-History-Restore-Request': 'true'})
        self.assertContains(page, '<html')

    def test_another_target_gets_the_page(self):
        page = self.client.get(self.address, headers={
            'HX-Request': 'true', 'HX-Target': 'main'})
        self.assertContains(page, '<html')
