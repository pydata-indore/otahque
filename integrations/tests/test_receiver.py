"""The partner's receiver, fed by Otahque's signer (52).

The receiver, examples/receiver.py, checks messages with
the standardwebhooks library; Otahque signs them with its
own code. Each test signs a real message and hands it to
the receiver, as the network would.
"""
import json
import time

from django.test import TestCase

from examples.receiver import Receiver
from integrations import signing
from integrations.models import WebhookDelivery
from integrations.tests.helpers import endpoint


class ReceiverTests(TestCase):
    """What a careful partner accepts, and ignores."""

    def setUp(self):
        self.hook = endpoint()
        self.receiver = Receiver(self.hook.secret)

    def message(self, version, stamp=None):
        """Return headers and body of a signed message."""
        body = json.dumps({'type': 'event.changed',
                           'timestamp': '2027-01-01T09:00:00Z',
                           'data': {'id': 7, 'title': 'Clinic',
                                    'version': version}})
        delivery = WebhookDelivery.objects.create(
            endpoint=self.hook, kind='event.changed', body=body)
        headers = signing.headers(
            self.hook, delivery, stamp or int(time.time()))
        return headers, body.encode()

    def test_a_signed_message_is_applied(self):
        status, said = self.receiver.handle(*self.message(3))
        self.assertEqual(status, 200)
        self.assertEqual(said,
                         'event.changed: Clinic, version 3')

    def test_a_wrong_secret_is_refused(self):
        other = Receiver(endpoint().secret)
        status, said = other.handle(*self.message(3))
        self.assertEqual(status, 400)
        self.assertIn('refused', said)

    def test_an_old_message_is_refused(self):
        stamp = int(time.time()) - 600
        status, _ = self.receiver.handle(*self.message(3, stamp))
        self.assertEqual(status, 400)

    def test_the_same_message_twice_is_applied_once(self):
        headers, body = self.message(3)
        self.receiver.handle(headers, body)
        status, said = self.receiver.handle(headers, body)
        self.assertEqual((status, said),
                         (200, 'seen before; ignored'))

    def test_a_test_message_is_received(self):
        body = json.dumps({'type': 'webhook.test',
                           'timestamp': '2027-01-01T09:00:00Z',
                           'data': {'message': 'A test.'}})
        delivery = WebhookDelivery.objects.create(
            endpoint=self.hook, kind='webhook.test', body=body)
        headers = signing.headers(self.hook, delivery,
                                  int(time.time()))
        status, said = self.receiver.handle(headers,
                                            body.encode())
        self.assertEqual((status, said),
                         (200, 'webhook.test: received'))

    def test_an_older_version_is_ignored(self):
        self.receiver.handle(*self.message(4))
        status, said = self.receiver.handle(*self.message(3))
        self.assertEqual((status, said),
                         (200, 'older than version 4; ignored'))
