"""cleanup_media finds files no row names (Chapter 42)."""
import io
import os
import time

from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase

from config.helpers import TemporaryMedia, picture, save_event
from events.images import cleaned_image, replace


def aged(name):
    """Make a stored file look two hours old."""
    path = default_storage.path(name)
    then = time.time() - 2 * 60 * 60
    os.utime(path, (then, then))


def cleanup(*args):
    """Run cleanup_media; return its output lines."""
    out = io.StringIO()
    call_command('cleanup_media', *args, stdout=out)
    return out.getvalue().splitlines()


class CleanupTests(TemporaryMedia, TestCase):
    """Only old files that no row names are deleted."""

    def setUp(self):
        super().setUp()
        self.event = save_event()
        replace(self.event, 'cover', cleaned_image(picture()))
        self.stray = default_storage.save(
            'covers/left.jpg', cleaned_image(picture()))
        aged(self.event.cover.name)
        aged(self.stray)
        self.new = default_storage.save(
            'covers/new.jpg', cleaned_image(picture()))

    def test_a_dry_run_lists_and_keeps(self):
        lines = cleanup('--dry-run')
        self.assertEqual(lines, ['covers/left.jpg',
                                 'Would delete 1 files.'])
        self.assertTrue(default_storage.exists(self.stray))

    def test_strays_are_deleted_and_the_rest_kept(self):
        self.assertEqual(cleanup()[-1], 'Deleted 1 files.')
        self.assertFalse(default_storage.exists(self.stray))
        self.assertTrue(default_storage.exists(
            self.event.cover.name))
        self.assertTrue(default_storage.exists(self.new))
