"""Who came, on the attendee list (Chapter 46)."""
from django.test import TestCase
from django.utils import timezone

from config.helpers import in_group

from .test_checkin import tonight
from .test_registrations import url, verified


class AttendanceTests(TestCase):
    """Badges and counts for the event's organizers."""

    @classmethod
    def setUpTestData(cls):
        cls.event = tonight(capacity=3)
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        now = timezone.now()
        cls.sai = cls.event.register(
            verified('sai@example.org'), now)
        cls.event.register(verified('raj@example.org'), now)

    def setUp(self):
        self.client.force_login(self.sam)

    def test_attendance_on_the_attendee_list(self):
        self.client.post(url('checkin', self.sai.pk))
        page = self.client.get(url('attendees', self.event.pk))
        self.assertContains(page, '1\n      checked in')
        self.assertContains(page, '1 not\n      yet')
