"""ETags that change whenever the answer does (Chapter 47).

The event's version counts edits, and since Chapter 48
publishing and cancelling; every place taken, and every
organizer added, leave it alone. So the tag is a hash of
the body, which changes with all of them.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from config.helpers import save_event
from registrations.models import Registration

User = get_user_model()


class ETagTests(TestCase):
    """GET with If-None-Match."""

    def setUp(self):
        start = timezone.now() + timedelta(days=5)
        self.event = save_event(starts_at=start)
        self.address = f'/api/v1/events/{self.event.pk}/'

    def tag(self):
        return self.client.get(self.address)['ETag']

    def test_a_quoted_tag_and_no_cache(self):
        page = self.client.get(self.address)
        self.assertRegex(page['ETag'], r'^"[0-9a-f]{32}"$')
        self.assertEqual(page['Cache-Control'], 'no-cache')

    def test_unchanged_is_304_with_no_body(self):
        page = self.client.get(
            self.address, headers={'If-None-Match': self.tag()})
        self.assertEqual(page.status_code, 304)
        self.assertEqual(page.content, b'')

    def test_cancelling_changes_the_tag(self):
        before = self.tag()
        self.event.cancel()
        self.assertNotEqual(self.tag(), before)

    def test_a_place_taken_changes_the_tag_not_the_version(self):
        before, version = self.tag(), self.event.version
        sai = User.objects.create_user('sai@example.org',
                                       display_name='Sai')
        Registration.objects.create(event=self.event,
                                    member=sai)
        page = self.client.get(
            self.address, headers={'If-None-Match': before})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.json()['places_left'], 39)
        self.event.refresh_from_db()
        self.assertEqual(self.event.version, version)
