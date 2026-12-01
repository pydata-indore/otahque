"""Members' photos, and organizers' photos on event pages.

Chapter 42. Files go to a temporary folder (TemporaryMedia).
"""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile
from config.helpers import (
    TemporaryMedia, in_group, picture, save_event,
)
from events.models import Event

PHOTO = reverse('accounts:photo')


def fetch(client, address):
    """Get a stored file and read it all (see test_pictures)."""
    page = client.get(address)
    if page.streaming:
        b''.join(page.streaming_content)
    return page


class PhotoTests(TemporaryMedia, TestCase):
    """A member's photo is theirs, and their events' pages'."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')

    def setUp(self):
        super().setUp()
        self.client.force_login(self.sam)
        self.client.post(PHOTO, {'image': picture()})
        self.photo = Profile.of(self.sam).photo

    def test_a_member_adds_a_photo(self):
        self.assertTrue(self.photo.name.startswith('photos/'))
        page = self.client.get(reverse('accounts:profile'))
        self.assertContains(page, self.photo.url)

    def test_only_its_owner_sees_it_at_first(self):
        address = self.photo.url
        self.assertEqual(fetch(self.client, address).status_code,
                         200)
        self.client.force_login(self.raj)
        self.assertEqual(fetch(self.client, address).status_code,
                         404)

    def test_it_is_public_once_they_organize_an_event(self):
        save_event().add_organizer(self.sam)
        self.client.logout()
        page = fetch(self.client, self.photo.url)
        self.assertEqual(page.status_code, 200)

    def test_a_drafts_organizer_stays_private(self):
        draft = save_event(status=Event.Status.DRAFT)
        draft.add_organizer(self.sam)
        self.client.logout()
        page = fetch(self.client, self.photo.url)
        self.assertEqual(page.status_code, 404)

    def test_a_member_removes_their_photo(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(PHOTO, {'action': 'remove'})
        self.assertEqual(Profile.of(self.sam).photo.name, '')
        self.assertFalse(self.photo.storage.exists(
            self.photo.name))
