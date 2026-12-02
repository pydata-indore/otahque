"""The pages' live parts, and their fallback (Chapter 54)."""
from django.test import TestCase
from django.utils import timezone

from config.helpers import in_group
from registrations.tests.test_checkin import tonight
from registrations.tests.test_registrations import (
    soon, url, verified,
)

POLL = {'HX-Request': 'true', 'HX-Target': 'places-left'}


class LivePageTests(TestCase):
    """What live.js connects to, and what htmx polls."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon(capacity=3)
        cls.sai = verified('sai@example.org')

    def test_the_page_names_its_socket_and_script(self):
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(
            page, f'data-live="/ws/events/{self.event.pk}/"')
        self.assertContains(page, '/static/live/live.js')
        self.assertNotContains(page, 'id="live-banner"')

    def test_members_get_the_banner_hidden(self):
        self.client.force_login(self.sai)
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, 'id="live-banner"')

    def test_polling_gets_the_places_alone(self):
        self.event.register(self.sai, timezone.now())
        page = self.client.get(self.event.get_absolute_url(),
                               headers=POLL)
        html = page.content.decode().strip()
        self.assertTrue(
            html.startswith('<span id="places-left"'))
        self.assertIn('2 of 3 places left', html)
        self.assertNotIn('<html', html)


class DoorPollTests(TestCase):
    """The door's count, polled by organizers."""

    @classmethod
    def setUpTestData(cls):
        cls.event = tonight()
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.event.register(verified('sai@example.org'),
                           timezone.now())

    def test_polling_gets_the_count_alone(self):
        self.client.force_login(self.sam)
        page = self.client.get(
            url('door', self.event.pk),
            headers={'HX-Request': 'true',
                     'HX-Target': 'door-count'})
        html = page.content.decode().strip()
        self.assertTrue(html.startswith('<p id="door-count"'))
        self.assertIn('0 of 1', html)
