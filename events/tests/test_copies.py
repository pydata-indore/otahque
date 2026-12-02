"""A copied event's cover is its own file (Chapter 42)."""
from datetime import timedelta

from django.core.files.storage import default_storage
from django.test import TestCase

from config.helpers import (
    TemporaryMedia, in_group, picture, save_event,
)
from events.images import cleaned_image, replace


class CopyTests(TemporaryMedia, TestCase):
    """A copy owns its cover; the gallery stays behind."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def test_a_copy_keeps_its_reminders(self):
        event = save_event(reminders=[168, 2])
        copy = event.copy_as_draft(
            self.sam, event.starts_at + timedelta(days=28))
        self.assertEqual(copy.reminders, [168, 2])

    def test_a_copy_has_its_own_cover_and_no_gallery(self):
        event = save_event()
        replace(event, 'cover', cleaned_image(picture()))
        event.add_photo(cleaned_image(picture()), 'The room')
        copy = event.copy_as_draft(
            self.sam, event.starts_at + timedelta(days=28))
        self.assertTrue(copy.cover)
        self.assertNotEqual(copy.cover.name, event.cover.name)
        self.assertEqual(copy.photos.count(), 0)
        with self.captureOnCommitCallbacks(execute=True):
            replace(copy, 'cover', None)
        self.assertTrue(default_storage.exists(
            event.cover.name))
