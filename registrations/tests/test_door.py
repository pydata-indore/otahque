"""The check-in page, for the event's organizers (46)."""
from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent
from config.helpers import in_group
from registrations.models import CheckIn, Registration

from .test_checkin import tonight
from .test_registrations import url, verified

HTMX = {'HX-Request': 'true'}


class DoorTests(TestCase):
    """The check-in page, for the event's organizers."""

    @classmethod
    def setUpTestData(cls):
        cls.event = tonight(capacity=3)
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        now = timezone.now()
        cls.sai = cls.event.register(
            verified('sai@example.org'), now)
        cls.raj = cls.event.register(
            verified('raj@example.org'), now)
        cls.door = url('door', cls.event.pk)

    def setUp(self):
        self.client.force_login(self.sam)

    def test_the_page_counts_and_lists_by_name(self):
        page = self.client.get(self.door)
        self.assertContains(page, '<strong>0 of 2</strong>')
        self.assertContains(page, 'Raj')
        self.assertContains(page, 'Check in')

    def test_a_search_narrows_the_list(self):
        part = self.client.get(self.door, {'q': 'sa'}, headers={
            'HX-Request': 'true', 'HX-Target': 'door-list'})
        self.assertNotContains(part, '<html')
        self.assertContains(part, 'Sai')
        self.assertNotContains(part, 'Raj')

    def test_large_door_list_has_pages_and_whole_count(self):
        self.event.capacity = 40
        self.event.save(update_fields=['capacity'])
        for number in range(28):
            member = verified(
                f'person{number}@example.org')
            Registration.objects.create(
                event=self.event, member=member)
        first = self.client.get(self.door)
        self.assertEqual(len(first.context['places']), 25)
        self.assertEqual(
            first.context['page_obj'].start_index(), 1)
        self.assertContains(first, '<strong>0 of 30</strong>')
        self.assertContains(
            first, 'of 30 attendees')
        second = self.client.get(self.door + '?page=2')
        self.assertEqual(len(second.context['places']), 5)
        self.assertEqual(
            second.context['page_obj'].start_index(), 26)

    def test_check_in_by_name_with_htmx_swaps_the_row(self):
        response = self.client.post(url('checkin', self.sai.pk),
                                    headers=HTMX)
        row = f'id="place-{self.sai.pk}"'
        self.assertContains(response, row)
        self.assertContains(response, 'Checked in')
        self.assertContains(response, '<strong>1 of 2</strong>')
        self.assertEqual(CheckIn.objects.get().method, 'name')

    def test_undo_without_htmx_goes_back_to_the_door(self):
        self.client.post(url('checkin', self.sai.pk))
        response = self.client.post(url('undo_checkin',
                                         self.sai.pk))
        self.assertRedirects(response, self.door)
        self.assertFalse(CheckIn.objects.get().is_current())

    def test_another_organizer_is_refused_and_recorded(self):
        raj = in_group('raj2@example.org', 'Organizers')
        self.client.force_login(raj)
        for response in (self.client.get(self.door),
                         self.client.post(url('checkin',
                                              self.sai.pk))):
            self.assertEqual(response.status_code, 403)
        refused = AuditEvent.objects.filter(
            actor=raj, action='check_in', outcome='refused')
        self.assertEqual(refused.count(), 2)
        self.assertFalse(CheckIn.objects.exists())

    def test_the_administrator_is_refused(self):
        admin = in_group('admin@example.org', 'Administrators',
                         is_staff=True)
        self.client.force_login(admin)
        page = self.client.get(self.door)
        self.assertEqual(page.status_code, 403)

    def test_a_refusal_is_recorded_with_its_reason(self):
        self.client.post(url('checkin', self.sai.pk))
        self.client.post(url('checkin', self.sai.pk))
        refused = AuditEvent.objects.get(outcome='refused')
        self.assertEqual(refused.detail,
                         {'reason': 'already_checked_in'})
