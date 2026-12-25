"""Pictures in the private bucket (Chapter 64).

The bucket is never read directly: media redirects each reader
to a short signed link. The rules that decide who may see a
picture stay the same (Chapter 42), so these tests check the
redirect, its cache time, and the copy command.
"""

import shutil
import tempfile
from io import StringIO
from unittest import mock

from django.core.files.storage import (
    FileSystemStorage,
    default_storage,
)
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from config.helpers import (
    TemporaryMedia,
    in_group,
    picture,
    save_event,
)
from events.images import cleaned_image
from events.models import Event
from events.tests.test_pictures import fetch, upload_cover

SIGNED = (
    'https://objects.example/otahque/covers/x.jpg'
    '?X-Amz-Signature=1'
)
BUCKET_ON = {
    'MEDIA_OBJECT_STORAGE': True,
    'AWS_QUERYSTRING_EXPIRE': 300,
}


@override_settings(**BUCKET_ON)
class SignedPictureTests(TemporaryMedia, TestCase):
    """A picture in the bucket is sent as a signed link."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.draft = save_event(status=Event.Status.DRAFT)
        cls.draft.add_organizer(cls.sam)

    def setUp(self):
        super().setUp()
        self.client.force_login(self.sam)
        upload_cover(self.client, self.draft)
        self.draft.refresh_from_db()
        self.client.logout()
        # The address is read before the bucket is faked: the
        # cover's own url() asks the storage, which is patched.
        self.address = self.draft.cover.url
        patcher = mock.patch.object(
            default_storage, 'url', return_value=SIGNED
        )
        self.url = patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_published_cover_redirects_to_the_link(self):
        Event.objects.filter(pk=self.draft.pk).update(
            status=Event.Status.PUBLISHED
        )
        page = self.client.get(self.address)
        self.assertEqual(page.status_code, 302)
        self.assertEqual(page['Location'], SIGNED)
        self.assertEqual(
            page['Cache-Control'], 'private, max-age=240'
        )

    def test_the_browser_keeps_it_less_time_than_the_link(self):
        Event.objects.filter(pk=self.draft.pk).update(
            status=Event.Status.PUBLISHED
        )
        page = self.client.get(self.address)
        max_age = int(page['Cache-Control'].split('=')[1])
        self.assertLess(max_age, 300)

    def test_a_hidden_cover_never_reaches_the_bucket(self):
        page = self.client.get(self.address)
        self.assertEqual(page.status_code, 404)
        self.url.assert_not_called()

    def test_a_private_cover_is_not_kept(self):
        self.client.force_login(self.sam)
        page = self.client.get(self.address)
        self.assertEqual(page.status_code, 302)
        self.assertEqual(
            page['Cache-Control'], 'private, no-cache'
        )


class LocalFilesUnchangedTests(TemporaryMedia, TestCase):
    """Without the bucket, the picture is still streamed."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.draft = save_event(status=Event.Status.DRAFT)
        cls.draft.add_organizer(cls.sam)

    def test_a_published_cover_is_streamed(self):
        self.client.force_login(self.sam)
        upload_cover(self.client, self.draft)
        self.draft.refresh_from_db()
        Event.objects.filter(pk=self.draft.pk).update(
            status=Event.Status.PUBLISHED
        )
        self.client.logout()
        page = fetch(self.client, self.draft.cover.url)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(
            page['Cache-Control'], 'public, max-age=3600'
        )


class CopyMediaTests(TestCase):
    """The copy command moves files once and keeps the rest."""

    def setUp(self):
        self.source = tempfile.mkdtemp()
        self.target = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.source, True)
        self.addCleanup(shutil.rmtree, self.target, True)
        FileSystemStorage(location=self.source).save(
            'covers/one.jpg', cleaned_image(picture())
        )
        FileSystemStorage(location=self.source).save(
            'gallery/two.jpg', cleaned_image(picture())
        )
        target = FileSystemStorage(location=self.target)
        patch_media = override_settings(
            MEDIA_ROOT=self.source, **BUCKET_ON
        )
        patch_media.enable()
        self.addCleanup(patch_media.disable)
        patcher = mock.patch(
            'events.management.commands.copy_media_to_bucket.'
            'default_storage',
            target,
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.target_storage = target

    def run_copy(self, *args):
        out = StringIO()
        call_command('copy_media_to_bucket', *args, stdout=out)
        return out.getvalue()

    def test_copies_every_file_once(self):
        self.assertIn('Copied 2 picture(s)', self.run_copy())
        self.assertTrue(
            self.target_storage.exists('covers/one.jpg')
        )
        self.assertTrue(
            self.target_storage.exists('gallery/two.jpg')
        )

    def test_running_again_keeps_what_is_there(self):
        self.run_copy()
        self.assertIn(
            'Copied 0 picture(s); 2 already', self.run_copy()
        )

    def test_dry_run_copies_nothing(self):
        self.assertIn(
            'Would copy 2 picture(s)', self.run_copy('--dry-run')
        )
        self.assertFalse(
            self.target_storage.exists('covers/one.jpg')
        )

    def test_refuses_when_the_bucket_is_off(self):
        with override_settings(MEDIA_OBJECT_STORAGE=False):
            with self.assertRaises(CommandError):
                self.run_copy()
