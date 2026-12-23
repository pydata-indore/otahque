"""Covers and the gallery: who may upload, who may see.

Chapter 42. Files go to a temporary folder (TemporaryMedia).
"""
from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent
from accounts.models import User
from config.helpers import (
    TemporaryMedia, admin_url, in_group, picture, save_event,
    staff_sign_in,
)
from events.images import cleaned_image, replace
from events.models import GALLERY_FULL, GALLERY_LIMIT, Event


def pictures(event):
    """Return the address of an event's pictures page."""
    return reverse('events:pictures', args=[event.pk])


def fetch(client, address):
    """Get a stored file, reading it to the end as browsers do.

    Reading to the end closes the file: on Windows an open
    file cannot be deleted, so the test could not clean up
    its folder. Do not call page.close(): it tells Django
    the request finished, which closes the database
    connection the test is still using.
    """
    page = client.get(address)
    if page.streaming:
        b''.join(page.streaming_content)
    return page


def upload_cover(client, event):
    """Send a cover through the pictures page."""
    return client.post(pictures(event), {
        'action': 'cover', 'cover-image': picture(),
    })


def add_photo(client, event, alt='Sam at the whiteboard'):
    """Send a gallery photo through the pictures page."""
    return client.post(pictures(event), {
        'action': 'photo', 'photo-image': picture(),
        'photo-alt_text': alt,
    })


class CoverTests(TemporaryMedia, TestCase):
    """Organizers upload a cover; the event's rule shows it."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')
        cls.draft = save_event(status=Event.Status.DRAFT)
        cls.draft.add_organizer(cls.sam)

    def setUp(self):
        super().setUp()
        self.client.force_login(self.sam)

    def test_an_organizer_uploads_a_cover(self):
        with self.captureOnCommitCallbacks(execute=True):
            page = upload_cover(self.client, self.draft)
        self.assertRedirects(page, pictures(self.draft))
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.cover.name.startswith(
            'covers/'))
        self.assertTrue(default_storage.exists(
            self.draft.cover.name))
        change = AuditEvent.objects.latest('pk')
        self.assertEqual(change.detail, {'fields': ['cover']})

    def test_another_organizer_is_refused(self):
        self.client.force_login(self.raj)
        page = upload_cover(self.client, self.draft)
        self.assertEqual(page.status_code, 404)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.cover.name, '')

    def test_a_drafts_cover_is_hidden_from_others(self):
        upload_cover(self.client, self.draft)
        self.draft.refresh_from_db()
        address = self.draft.cover.url
        self.assertEqual(fetch(self.client, address).status_code,
                         200)
        self.client.logout()
        self.assertEqual(fetch(self.client, address).status_code,
                         404)
        self.client.force_login(self.raj)
        self.assertEqual(fetch(self.client, address).status_code,
                         404)

    def test_a_published_cover_is_public_and_cached(self):
        upload_cover(self.client, self.draft)
        self.draft.refresh_from_db()
        Event.objects.filter(pk=self.draft.pk).update(
            status=Event.Status.PUBLISHED)
        self.client.logout()
        page = fetch(self.client, self.draft.cover.url)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page['Content-Type'], 'image/jpeg')
        self.assertEqual(page['Cache-Control'],
                         'public, max-age=3600')
        self.assertEqual(page['X-Content-Type-Options'],
                         'nosniff')

    def test_a_private_picture_is_not_kept(self):
        upload_cover(self.client, self.draft)
        self.draft.refresh_from_db()
        page = fetch(self.client, self.draft.cover.url)
        self.assertEqual(page['Cache-Control'],
                         'private, no-cache')

    def test_a_file_no_row_names_is_not_found(self):
        default_storage.save('covers/stray.jpg',
                             cleaned_image(picture()))
        page = fetch(self.client, '/media/covers/stray.jpg')
        self.assertEqual(page.status_code, 404)

    def test_a_bad_file_is_refused_with_its_reason(self):
        page = self.client.post(pictures(self.draft), {
            'action': 'cover',
            'cover-image': picture('logo.gif', kind='GIF',
                                   mode='P'),
        })
        self.assertContains(
            page, 'Choose a JPEG, PNG, or WebP picture.')


class ReplaceTests(TemporaryMedia, TestCase):
    """The old file goes only once the new one is saved."""

    def setUp(self):
        super().setUp()
        self.event = save_event()
        replace(self.event, 'cover', cleaned_image(picture()))
        self.old = self.event.cover.name

    def test_replacing_deletes_the_old_file_after_commit(self):
        with self.captureOnCommitCallbacks(execute=True):
            replace(self.event, 'cover',
                    cleaned_image(picture()))
        self.assertFalse(default_storage.exists(self.old))
        self.assertTrue(default_storage.exists(
            self.event.cover.name))

    def test_a_rolled_back_change_keeps_the_old_file(self):
        with self.captureOnCommitCallbacks(execute=True):
            with transaction.atomic():
                replace(self.event, 'cover', None)
                transaction.set_rollback(True)
        self.event.refresh_from_db()
        self.assertEqual(self.event.cover.name, self.old)
        self.assertTrue(default_storage.exists(self.old))


class GalleryTests(TemporaryMedia, TestCase):
    """Organizers add up to twelve photos, each described."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = save_event(
            starts_at=timezone.now() + timedelta(days=7))
        cls.event.add_organizer(cls.sam)

    def setUp(self):
        super().setUp()
        self.client.force_login(self.sam)

    def test_a_photo_needs_a_description(self):
        page = add_photo(self.client, self.event, alt='')
        self.assertContains(page, 'This field is required.')
        self.assertEqual(self.event.photos.count(), 0)

    def test_the_thirteenth_photo_is_refused(self):
        for _ in range(GALLERY_LIMIT):
            self.event.add_photo(cleaned_image(picture()), 'A')
        page = add_photo(self.client, self.event)
        self.assertContains(page, GALLERY_FULL)
        self.assertEqual(self.event.photos.count(),
                         GALLERY_LIMIT)

    def test_removing_a_photo_removes_its_file(self):
        add_photo(self.client, self.event)
        photo = self.event.photos.get()
        address = reverse('events:remove_photo',
                          args=[self.event.pk, photo.pk])
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(address)
        self.assertEqual(self.event.photos.count(), 0)
        self.assertFalse(default_storage.exists(
            photo.image.name))


class DeleteTests(TemporaryMedia, TestCase):
    """A deleted draft leaves no file behind."""

    def test_deleting_a_draft_deletes_its_files(self):
        draft = save_event(status=Event.Status.DRAFT)
        replace(draft, 'cover', cleaned_image(picture()))
        photo = draft.add_photo(cleaned_image(picture()), 'A')
        names = [draft.cover.name, photo.image.name]
        with self.captureOnCommitCallbacks(execute=True):
            draft.delete_draft()
        for name in names:
            self.assertFalse(default_storage.exists(name))


    def test_a_draft_published_meanwhile_is_kept(self):
        draft = save_event(status=Event.Status.DRAFT)
        # Another request publishes it after this one read it.
        Event.objects.filter(pk=draft.pk).update(
            status=Event.Status.PUBLISHED)
        with self.assertRaises(ValidationError):
            draft.delete_draft()
        self.assertTrue(Event.objects.filter(
            pk=draft.pk).exists())

    @skipUnlessDBFeature('has_select_for_update')
    def test_deleting_locks_the_event_first(self):
        # add_photo() locks it, so a photo added meanwhile
        # is listed and its file deleted too.
        draft = save_event(status=Event.Status.DRAFT)
        with CaptureQueriesContext(connection) as queries:
            draft.delete_draft()
        first = next(q['sql'] for q in queries
                     if 'events_event' in q['sql'])
        self.assertIn('FOR UPDATE', first)

    def test_two_replacements_leave_no_stray_file(self):
        event = save_event()
        replace(event, 'cover', cleaned_image(picture()))
        first = Event.objects.get(pk=event.pk)
        second = Event.objects.get(pk=event.pk)
        with self.captureOnCommitCallbacks(execute=True):
            replace(first, 'cover', cleaned_image(picture()))
        kept = first.cover.name
        with self.captureOnCommitCallbacks(execute=True):
            replace(second, 'cover', cleaned_image(picture()))
        self.assertFalse(default_storage.exists(kept))
        self.assertTrue(default_storage.exists(
            second.cover.name))


class AdminTests(TestCase):
    """The admin cannot upload a cover past the checks."""

    def test_the_event_page_has_no_file_field(self):
        soni = User.objects.create_superuser(
            'soni@example.org', display_name='Soni')
        staff_sign_in(self.client, soni)
        page = self.client.get(
            admin_url(Event, 'change', save_event().pk))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'type="file"')
