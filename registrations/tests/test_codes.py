"""Check-in codes, shown as QR pictures (Chapter 46)."""
from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent

from .test_registrations import soon, url, verified


class CodeTests(TestCase):
    """A random reference per place, shown as a QR code."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.sai = verified('sai@example.org')
        cls.place = cls.event.register(cls.sai, timezone.now())

    def setUp(self):
        self.client.force_login(self.sai)

    def test_each_place_has_its_own_reference(self):
        raj = verified('raj@example.org')
        other = self.event.register(raj, timezone.now())
        self.assertEqual(len(self.place.checkin_ref), 22)
        self.assertNotEqual(self.place.checkin_ref,
                            other.checkin_ref)

    def test_the_code_page_shows_an_svg_without_style(self):
        page = self.client.get(url('code', self.place.pk))
        self.assertContains(page, 'class="qr-code"')
        self.assertContains(page, '<svg')
        self.assertContains(page, 'Show this at the door.')
        self.assertNotContains(page, '<style')

    def test_someone_elses_code_is_missing_and_recorded(self):
        raj = verified('raj@example.org')
        self.client.force_login(raj)
        page = self.client.get(url('code', self.place.pk))
        self.assertEqual(page.status_code, 404)
        self.assertTrue(AuditEvent.objects.filter(
            actor=raj, action='view_code',
            outcome='refused').exists())

    def test_a_cancelled_place_has_no_code(self):
        self.place.cancel(timezone.now())
        page = self.client.get(url('code', self.place.pk))
        # The page's icons are SVG too; the code's box is not.
        self.assertNotContains(page, 'class="qr-code"')

    def test_a_new_code_replaces_the_old_one(self):
        old = self.place.checkin_ref
        self.client.post(url('code', self.place.pk))
        self.place.refresh_from_db()
        self.assertNotEqual(self.place.checkin_ref, old)
