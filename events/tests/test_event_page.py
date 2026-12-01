"""What an event's page shows of its pictures (Chapter 42)."""
from django.core.files.storage import default_storage
from django.test import TestCase

from config.helpers import TemporaryMedia, in_group, picture
from events.images import cleaned_image, replace
from events.tests.test_pictures import fetch
from registrations.tests.test_registrations import soon


class PicturesOnThePageTests(TemporaryMedia, TestCase):
    """The cover and the gallery, seen by a visitor."""

    def test_the_cover_and_gallery_are_shown(self):
        event = soon()
        replace(event, 'cover', cleaned_image(picture()))
        photo = event.add_photo(cleaned_image(picture()),
                                'Sam at the whiteboard')
        page = self.client.get(event.get_absolute_url())
        self.assertContains(page, event.cover.url)
        # Twice: the thumbnail, and the larger one it opens.
        self.assertContains(page, 'alt="Sam at the whiteboard"',
                            count=2)
        file = fetch(self.client, photo.image.url)
        self.assertEqual(file.status_code, 200)
        self.assertTrue(default_storage.exists(photo.image.name))


class OrganizedByTests(TestCase):
    """Organizers are shown with a photo, or initials."""

    def test_initials_stand_in_for_a_missing_photo(self):
        sai = in_group('sai.kumar@example.org', 'Organizers')
        sai.display_name = 'Sai Kumar'
        sai.save()
        event = soon()
        event.add_organizer(sai)
        page = self.client.get(event.get_absolute_url())
        self.assertContains(page, 'Organized by')
        self.assertContains(page, 'SK</span>')
        self.assertContains(page, 'Sai Kumar</li>')
