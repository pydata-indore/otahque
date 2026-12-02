"""The edit page lists its errors at the top (Chapter 48)."""
from django.test import TestCase
from django.urls import reverse

from config.helpers import as_sent, in_group, save_event


class ErrorSummaryTests(TestCase):
    """Each error, once at the top, linked to its field."""

    def test_each_error_links_to_its_field(self):
        event = save_event()
        sam = in_group('sam@example.org', 'Organizers')
        event.add_organizer(sam)
        self.client.force_login(sam)
        page = self.client.post(
            reverse('events:edit', args=[event.pk]),
            as_sent(event, capacity=0))
        self.assertContains(page, 'Correct these to save')
        self.assertContains(page, 'href="#id_capacity"')

    def test_no_summary_without_errors(self):
        event = save_event()
        sam = in_group('sam@example.org', 'Organizers')
        event.add_organizer(sam)
        self.client.force_login(sam)
        page = self.client.get(
            reverse('events:edit', args=[event.pk]))
        self.assertNotContains(page, 'error-summary')
