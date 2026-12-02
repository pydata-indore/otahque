"""The organizer's own events, as one viewset (Chapter 49).

The list, publish, cancel, and deleting a draft, each
through the same model method as the site's page, with a
dry run; and only the methods the contract lists.
"""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from api.tests.test_writes import MINE
from audit.models import AuditEvent
from config.helpers import in_group, save_event
from events.models import Delivery, Event
from events.tests.test_tasks import QUEUE_ONLY
from registrations.tests.test_registrations import verified


def ready(**changes):
    """Save a draft that could be published."""
    start = timezone.now() + timedelta(days=10)
    fields = {'starts_at': start,
              'description': 'Bring a laptop.',
              'registration_closes_at': start,
              'cancellation_deadline': start,
              'status': Event.Status.DRAFT}
    return save_event(**(fields | changes))


class Mine(TestCase):
    """Sam signed in, with a draft of his own."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')

    def setUp(self):
        self.event = ready(title='Clinic')
        self.event.add_organizer(self.sam)
        self.api = APIClient()
        self.api.force_login(self.sam)
        self.address = f'{MINE}{self.event.pk}/'


class ListTests(Mine):
    """GET /api/v1/my/events/."""

    def test_only_my_events_drafts_included(self):
        ready(title='Raj only').add_organizer(self.raj)
        page = self.api.get(MINE)
        titles = [e['title'] for e in page.json()['results']]
        self.assertEqual(titles, ['Clinic'])

    def test_a_member_who_organizes_nothing_gets_403(self):
        self.api.force_login(verified('sai@example.org'))
        page = self.api.get(MINE)
        self.assertEqual(page.status_code, 403)
        self.assertEqual(page.json()['detail'],
                         'Only organizers have events here.')


class ActionTests(Mine):
    """Publish, cancel, and delete, as on the site."""

    def test_publish_a_ready_draft(self):
        page = self.api.post(f'{self.address}publish/')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.json()['status'], 'published')
        self.assertEqual(page['ETag'], '"v2"')
        self.assertTrue(AuditEvent.objects.filter(
            action='publish_event').exists())

    def test_a_draft_not_ready_says_why(self):
        self.event.description = ''
        self.event.save()
        page = self.api.post(f'{self.address}publish/')
        self.assertEqual(page.status_code, 422)
        self.assertEqual(page.json()['errors'], [
            {'pointer': '#', 'detail': 'Add a description.'}])

    def test_delete_a_draft(self):
        page = self.api.delete(self.address)
        self.assertEqual(page.status_code, 204)
        self.assertFalse(Event.objects.filter(
            pk=self.event.pk).exists())

    def test_a_published_event_is_not_deleted(self):
        self.event.publish()
        page = self.api.delete(self.address)
        self.assertEqual(page.status_code, 422)
        self.assertTrue(Event.objects.filter(
            pk=self.event.pk).exists())

    def test_dry_runs_change_nothing(self):
        for method, address in [
                ('post', f'{self.address}publish/'),
                ('delete', self.address)]:
            with self.subTest(method):
                page = getattr(self.api, method)(
                    f'{address}?dry_run=true')
                self.assertEqual(page.status_code, 200)
                self.assertTrue(page.json()['dry_run'])
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, 'draft')
        self.assertFalse(AuditEvent.objects.exists())

    def test_put_is_not_routed(self):
        page = self.api.put(self.address, {}, format='json')
        self.assertEqual(page.status_code, 405)
        self.assertEqual(page['Allow'],
                         'GET, HEAD, PATCH, DELETE')


@override_settings(TASKS=QUEUE_ONLY)
class CancelTests(Mine):
    """Cancelling tells every member holding a place."""

    def setUp(self):
        super().setUp()
        self.event.publish()
        for email in ('sai@example.org', 'soni@example.org'):
            self.event.registrations.create(
                member=verified(email))
        self.cancel = f'{self.address}cancel/'

    def test_a_dry_run_counts_the_emails(self):
        page = self.api.post(f'{self.cancel}?dry_run=true')
        self.assertEqual(page.json()['effects'],
                         {'emails': 2})
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, 'published')
        self.assertFalse(Delivery.objects.exists())

    def test_cancel_queues_the_emails(self):
        page = self.api.post(self.cancel)
        self.assertEqual(page.json()['status'], 'cancelled')
        self.assertEqual(Delivery.objects.filter(
            key__startswith='event_cancelled').count(), 2)


class MyEventsPageTests(Mine):
    """The site's My events page shows each API address."""

    def test_each_event_has_its_api_address(self):
        self.client.force_login(self.sam)
        page = self.client.get(reverse('events:manage'))
        self.assertContains(
            page, f'<code id="api-{self.event.pk}">'
                  f'{self.address}</code>', html=True)
        self.assertContains(page, 'Copy API address')
