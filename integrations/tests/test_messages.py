"""Which changes queue a webhook, and what it says (52)."""
import json

from django.test import TestCase, override_settings

from api.serializers import EventSerializer
from api.tests.test_mine import ready
from config.helpers import (
    admin_url, event_form, in_group, staff_sign_in,
)
from events.models import Event
from events.tests.test_tasks import QUEUE_ONLY, enqueued
from integrations.models import WebhookDelivery
from integrations.tests.helpers import endpoint


def retitle(title):
    """Return an edit's change(): set the title."""
    def change(locked):
        """Set the new title on the locked copy."""
        locked.title = title
        return []
    return change


def bodies():
    """Return every queued message's body, oldest first."""
    return [json.loads(d.body) for d in
            WebhookDelivery.objects.order_by('id')]


@override_settings(TASKS=QUEUE_ONLY)
class MessageTests(TestCase):
    """Publish, change, and cancel each queue one message."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        self.hook = endpoint()
        self.event = ready(title='Clinic')
        self.event.add_organizer(self.sam)

    def test_publish_change_and_cancel(self):
        event = self.event
        event.publish_by(self.sam)
        event.edit(self.sam, event.version, retitle('Clinic 2'))
        event.refresh_from_db()
        event.cancel_by(self.sam)
        self.assertEqual([b['type'] for b in bodies()], [
            'event.published', 'event.changed',
            'event.cancelled'])
        versions = [b['data']['version'] for b in bodies()]
        self.assertEqual(versions, sorted(set(versions)))

    def test_the_data_is_the_public_event_and_version(self):
        self.event.publish_by(self.sam)
        data = bodies()[0]['data']
        self.assertEqual(set(data),
                         set(EventSerializer().fields)
                         | {'version'})
        self.assertNotIn('@', json.dumps(data))

    def test_drafts_and_dry_runs_send_nothing(self):
        event = self.event
        event.edit(self.sam, event.version, retitle('Draft'))
        event.publish_by(self.sam, dry_run=True)
        self.assertFalse(WebhookDelivery.objects.exists())

    def test_only_endpoints_that_want_it_are_told(self):
        endpoint(kinds=['event.cancelled'])
        endpoint(active=False)
        self.event.publish_by(self.sam)
        self.assertEqual(
            list(WebhookDelivery.objects.values_list(
                'endpoint', flat=True)), [self.hook.pk])

    def test_sending_waits_for_the_commit(self):
        before = len(enqueued())
        with self.captureOnCommitCallbacks(execute=True):
            self.event.publish_by(self.sam)
            self.assertEqual(len(enqueued()), before)
        self.assertEqual(len(enqueued()), before + 1)


@override_settings(TASKS=QUEUE_ONLY)
class AdminEditTests(TestCase):
    """An admin edit is an edit like any other (N52.8)."""

    def test_it_is_recorded_and_announced(self):
        root = in_group('root@example.org', 'Administrators',
                        is_staff=True, is_superuser=True)
        hook = endpoint()
        event = ready(title='Clinic',
                      status=Event.Status.PUBLISHED)
        staff_sign_in(self.client, root)
        self.client.post(admin_url(Event, 'change', event.pk),
                         event_form(event, title='Renamed'))
        event.refresh_from_db()
        self.assertEqual((event.title, event.version),
                         ('Renamed', 2))
        self.assertTrue(root.audit_events.filter(
            action='edit_event').exists())
        message = hook.deliveries.get()
        self.assertEqual(message.kind, 'event.changed')
