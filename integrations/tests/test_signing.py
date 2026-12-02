"""Otahque signs as Standard Webhooks says (Chapter 52).

Otahque signs with its own few lines of hmac; the checks
use the specification's published library, so a pass means
the two agree.
"""
import time

from django.core.exceptions import ValidationError
from django.test import TestCase
from standardwebhooks.webhooks import (
    Webhook, WebhookVerificationError,
)

from integrations import signing
from integrations.models import WebhookDelivery
from integrations.tests.helpers import endpoint


class SigningTests(TestCase):
    """Signatures a receiver's library accepts, or not."""

    def setUp(self):
        self.hook = endpoint()
        self.delivery = WebhookDelivery.objects.create(
            endpoint=self.hook, kind='event.published',
            body='{"type":"event.published"}')

    def sent(self, timestamp=None):
        """Return the headers of an attempt made now."""
        stamp = timestamp or int(time.time())
        return signing.headers(self.hook, self.delivery, stamp)

    def test_the_library_accepts_it(self):
        message = Webhook(self.hook.secret).verify(
            self.delivery.body, self.sent())
        self.assertEqual(message['type'], 'event.published')

    def test_a_changed_body_is_refused(self):
        with self.assertRaises(WebhookVerificationError):
            Webhook(self.hook.secret).verify(
                '{"type":"event.cancelled"}', self.sent())

    def test_an_old_message_is_refused(self):
        ten_minutes_ago = int(time.time()) - 600
        with self.assertRaises(WebhookVerificationError):
            Webhook(self.hook.secret).verify(
                self.delivery.body, self.sent(ten_minutes_ago))

    def test_both_secrets_sign_during_a_rotation(self):
        old = self.hook.secret
        self.hook.rotate()
        headers = self.sent()
        self.assertEqual(
            len(headers['webhook-signature'].split()), 2)
        for secret in (old, self.hook.secret):
            Webhook(secret).verify(self.delivery.body, headers)

    def test_a_second_rotation_waits_for_the_overlap(self):
        old = self.hook.secret
        self.hook.rotate()
        with self.assertRaises(ValidationError):
            self.hook.rotate()
        self.hook.refresh_from_db()
        self.assertEqual(self.hook.previous_secret, old)

    def test_every_attempt_has_the_same_id(self):
        first = self.sent()
        later = self.sent(int(time.time()) + 60)
        self.assertEqual(first['webhook-id'],
                         later['webhook-id'])
        self.assertNotEqual(first['webhook-signature'],
                            later['webhook-signature'])
