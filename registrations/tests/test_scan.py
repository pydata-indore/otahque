"""The address in the QR code: look, then confirm (46)."""
from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent
from config.helpers import in_group
from registrations.models import CheckIn

from .test_checkin import tonight
from .test_registrations import url, verified


class ScanTests(TestCase):
    """The address in the QR code: look, then confirm."""

    @classmethod
    def setUpTestData(cls):
        cls.event = tonight()
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.sai = verified('sai@example.org')
        cls.place = cls.event.register(cls.sai, timezone.now())
        cls.scan = url('scan', cls.place.checkin_ref)

    def test_opening_the_link_changes_nothing(self):
        self.client.force_login(self.sam)
        page = self.client.get(self.scan)
        self.assertContains(page, 'Check in Sai')
        self.assertFalse(CheckIn.objects.exists())

    def test_confirming_checks_in_by_code(self):
        self.client.force_login(self.sam)
        response = self.client.post(self.scan)
        self.assertRedirects(response,
                             url('door', self.event.pk))
        self.assertEqual(CheckIn.objects.get().method, 'code')

    def test_the_member_cannot_check_themselves_in(self):
        self.client.force_login(self.sai)
        for response in (self.client.get(self.scan),
                         self.client.post(self.scan)):
            self.assertEqual(response.status_code, 403)
        self.assertFalse(CheckIn.objects.exists())
        self.assertTrue(AuditEvent.objects.filter(
            actor=self.sai, action='check_in',
            outcome='refused').exists())

    def test_an_unknown_code_is_missing(self):
        self.client.force_login(self.sam)
        page = self.client.get(url('scan', 'not-a-real-code'))
        self.assertEqual(page.status_code, 404)

    def test_a_cancelled_place_says_so_and_is_refused(self):
        self.place.cancel(timezone.now())
        self.client.force_login(self.sam)
        page = self.client.get(self.scan)
        self.assertContains(page, 'This place is cancelled.')
        self.client.post(self.scan)
        self.assertFalse(CheckIn.objects.exists())

    def test_a_replaced_code_is_missing(self):
        old = self.place.checkin_ref
        self.place.new_checkin_ref()
        self.client.force_login(self.sam)
        page = self.client.get(url('scan', old))
        self.assertEqual(page.status_code, 404)
