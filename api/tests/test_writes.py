"""The organizer's own events: create and PATCH (Chapter 48).

A write follows the edit page's rules exactly: through
Event.save_draft() and Event.edit(), checked by the
model's full_clean(), with the version as the ETag.
"""
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from config.helpers import in_group, save_event
from events.models import Delivery, Event, refusal
from events.tests.test_tasks import QUEUE_ONLY
from registrations.tests.test_registrations import verified
from registrations.tests.test_waitlist import full

MINE = '/api/v1/my/events/'


def iso(moment):
    """Write moment as a client would, with its offset."""
    return moment.isoformat()


class Organizer(TestCase):
    """Sam, an organizer, signed in to the API."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.start = (timezone.now() + timedelta(days=10)
                     ).replace(microsecond=0)

    def setUp(self):
        self.api = APIClient()
        self.api.force_login(self.sam)

    def errors(self, page):
        """Return {pointer: detail} from a 422 problem."""
        self.assertEqual(page.status_code, 422, page.content)
        self.assertEqual(page['Content-Type'],
                         'application/problem+json')
        return {e['pointer']: e['detail']
                for e in page.json()['errors']}


class CreateTests(Organizer):
    """POST /api/v1/my/events/."""

    def draft(self, address=MINE, **changes):
        fields = {'title': 'API clinic', 'location': 'Delhi',
                  'timezone': 'Asia/Kolkata', 'capacity': 20,
                  'starts_at': iso(self.start),
                  'ends_at': iso(self.start
                                 + timedelta(hours=2))}
        fields.update(changes)
        return self.api.post(address, fields, format='json')

    def test_a_draft_its_author_organizes_recorded(self):
        page = self.draft()
        self.assertEqual(page.status_code, 201)
        event = Event.objects.get(pk=page.json()['id'])
        self.assertEqual(event.status, 'draft')
        self.assertTrue(event.has_organizer(self.sam))
        self.assertEqual(page['ETag'], '"v1"')
        self.assertEqual(page['Location'],
                         f'{MINE}{event.pk}/')
        self.assertTrue(AuditEvent.objects.filter(
            action='create_event', target_id=event.pk).exists())

    def test_status_cannot_be_set(self):
        page = self.draft(status='published')
        self.assertEqual(self.errors(page), {
            '#/status': 'This field cannot be set through the '
                        'API.'})

    def test_a_dry_run_saves_nothing(self):
        page = self.draft(f'{MINE}?dry_run=true')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.json()['event']['id'], None)
        self.assertEqual(page.json()['event']['url'], None)
        self.assertFalse(Event.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())

    def test_a_member_who_may_not_add_events_is_refused(self):
        member = verified('raj@example.org')
        self.api.force_login(member)
        self.assertEqual(self.draft().status_code, 403)


class PatchTests(Organizer):
    """PATCH /api/v1/my/events/{id}/ with If-Match."""

    def setUp(self):
        super().setUp()
        self.event = save_event(starts_at=self.start,
                                status=Event.Status.DRAFT)
        self.event.add_organizer(self.sam)
        self.address = f'{MINE}{self.event.pk}/'

    def patch(self, data, tag='"v1"', **query):
        headers = {'If-Match': tag} if tag else {}
        address = self.address + ('?dry_run=true'
                                  if query else '')
        return self.api.patch(address, data, format='json',
                              headers=headers)

    def test_read_with_the_version_as_etag(self):
        page = self.api.get(self.address)
        self.assertEqual(page['ETag'], '"v1"')
        self.assertEqual(page.json()['status'], 'draft')

    def test_a_valid_change_is_a_new_version(self):
        page = self.patch({'location': 'Room 2'})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page['ETag'], '"v2"')
        self.event.refresh_from_db()
        self.assertEqual(self.event.location, 'Room 2')
        record = AuditEvent.objects.get(action='edit_event')
        self.assertEqual(record.detail['fields'], ['location'])

    def test_a_list_with_the_current_tag_matches(self):
        page = self.patch({'location': 'Room 2'},
                          tag='"v9", "v1"')
        self.assertEqual(page.status_code, 200)

    def test_a_busy_event_is_503_to_retry(self):
        with mock.patch.object(Event, 'locked',
                               side_effect=refusal(['busy'])):
            page = self.patch({'location': 'Room 2'})
        self.assertEqual(page.status_code, 503)
        self.assertEqual(page['Retry-After'], '3')
        self.assertEqual(page.json()['status'], 503)

    def test_a_field_name_is_escaped_in_its_pointer(self):
        page = self.patch({'x/y~z': 1})
        self.assertIn('#/x~1y~0z', self.errors(page))

    def test_unknown_and_read_only_fields_are_named(self):
        page = self.patch({'status': 'published', 'room': 'B2'})
        self.assertEqual(self.errors(page), {
            '#/status': 'This field cannot be set through the '
                        'API.',
            '#/room': 'Events have no field with this name.'})

    def test_a_time_without_an_offset_is_refused(self):
        page = self.patch({'starts_at': '2027-03-28T17:30:00'})
        self.assertEqual(self.errors(page), {
            '#/starts_at': 'Include an offset, such as Z or '
                           '+05:30.'})

    def test_a_new_zone_needs_its_times(self):
        page = self.patch({'timezone': 'Asia/Kolkata'})
        self.assertIn('#/timezone', self.errors(page))

    def test_the_models_rules_are_field_errors(self):
        page = self.patch({'capacity': 0,
                           'ends_at': iso(self.start)})
        self.assertEqual(self.errors(page), {
            '#/capacity': 'Capacity must be more than 0.',
            '#/ends_at': 'An event must end after it starts.'})

    def test_no_if_match_is_428(self):
        page = self.patch({'location': 'Room 2'}, tag=None)
        self.assertEqual(page.status_code, 428)

    def test_an_old_tag_is_412_and_saves_nothing(self):
        self.patch({'location': 'Room 2'})
        page = self.patch({'location': 'Room 3'})
        self.assertEqual(page.status_code, 412)
        self.event.refresh_from_db()
        self.assertEqual(self.event.location, 'Room 2')

    def test_put_is_not_allowed(self):
        page = self.api.put(self.address, {}, format='json')
        self.assertEqual(page.status_code, 405)

    def test_a_dry_run_changes_nothing(self):
        page = self.patch({'location': 'Room 2'}, dry_run=True)
        self.assertEqual(page.status_code, 200)
        body = page.json()
        self.assertEqual(body['event']['location'], 'Room 2')
        self.assertEqual(body['effects']['changed'],
                         ['location'])
        self.event.refresh_from_db()
        self.assertEqual((self.event.location,
                          self.event.version),
                         ('Leeds Central Library', 1))
        self.assertFalse(AuditEvent.objects.filter(
            action='edit_event').exists())

    def test_publishing_is_a_new_version(self):
        self.event.description = 'Bring a laptop.'
        self.event.registration_closes_at = self.start
        self.event.cancellation_deadline = self.start
        self.event.save()
        self.event.publish()
        self.assertEqual(self.api.get(self.address)['ETag'],
                         '"v2"')


@override_settings(TASKS=QUEUE_ONLY)
class SamePathTests(TestCase):
    """What the edit page triggers, PATCH triggers too."""

    def setUp(self):
        self.event = full(title='Django clinic')
        self.sam = in_group('sam@example.org', 'Organizers')
        self.event.add_organizer(self.sam)
        self.sai = verified('sai@example.org')
        self.event.join_waitlist(self.sai, timezone.now())
        self.api = APIClient()
        self.api.force_login(self.sam)
        self.address = f'{MINE}{self.event.pk}/'
        self.tag = self.api.get(self.address)['ETag']

    def test_more_places_promote_the_waiting(self):
        self.api.patch(self.address, {'capacity': 2},
                       format='json',
                       headers={'If-Match': self.tag})
        self.assertIsNotNone(self.event.place_of(self.sai))

    def test_a_new_place_tells_the_holders(self):
        self.api.patch(self.address, {'location': 'Room 2'},
                       format='json',
                       headers={'If-Match': self.tag})
        self.assertTrue(Delivery.objects.filter(
            event=self.event, key__startswith='changed'
        ).exists())

    def test_a_dry_run_lists_the_effects(self):
        page = self.api.patch(
            f'{self.address}?dry_run=true',
            {'capacity': 2, 'location': 'Room 2'},
            format='json', headers={'If-Match': self.tag})
        effects = page.json()['effects']
        self.assertEqual(effects['promoted'], 1)
        self.assertGreater(effects['emails'], 0)
        self.assertIsNone(self.event.place_of(self.sai))
        self.assertFalse(Delivery.objects.exists())


class AccessTests(TestCase):
    """Who may use the organizer's own events."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')
        cls.event = save_event(status=Event.Status.DRAFT)
        cls.event.add_organizer(cls.sam)
        cls.address = f'{MINE}{cls.event.pk}/'

    def test_a_visitor_gets_401(self):
        self.assertEqual(APIClient().get(self.address)
                         .status_code, 401)

    def test_basic_authentication_is_off(self):
        page = APIClient().get(self.address, headers={
            'Authorization': 'Basic c2FtQGV4YW1wbGUub3JnOng='})
        self.assertEqual(page.status_code, 401)

    def test_another_organizers_draft_is_404(self):
        api = APIClient()
        api.force_login(self.raj)
        self.assertEqual(api.get(self.address).status_code, 404)

    def test_a_session_write_needs_the_csrf_token(self):
        api = APIClient(enforce_csrf_checks=True)
        api.force_login(self.sam)
        page = api.patch(self.address, {'title': 'x'},
                         format='json',
                         headers={'If-Match': '"v1"'})
        self.assertEqual(page.status_code, 403)
        self.assertIn('CSRF', page.json()['detail'])
