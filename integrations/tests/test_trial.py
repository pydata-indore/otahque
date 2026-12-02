"""Send test: one signed message, at once (Chapter 53)."""
import asyncio
from unittest import mock

import httpx
from django.test import TestCase
from standardwebhooks import Webhook

from integrations import trial
from integrations.models import WebhookDelivery
from integrations.tests.helpers import endpoint, resolving_to

Status = WebhookDelivery.Status


class TrialTests(TestCase):
    """What a test message sends, and what it records."""

    @classmethod
    def setUpTestData(cls):
        cls.hook = endpoint()

    def answering(self, handle):
        """Play the partner with handle, an async function."""
        patch = mock.patch.object(
            trial, 'transport', httpx.MockTransport(handle))
        patch.start()
        self.addCleanup(patch.stop)

    async def test_a_signed_message_once(self):
        seen = []

        async def handle(request):
            seen.append(request)
            return httpx.Response(204)
        self.answering(handle)
        with resolving_to('93.184.215.14'):
            delivery = await trial.send(self.hook)
        self.assertEqual(len(seen), 1)
        sent = seen[0]
        Webhook(self.hook.secret).verify(sent.content,
                                         dict(sent.headers))
        self.assertEqual(sent.headers['host'],
                         'library.example')
        self.assertEqual(delivery.kind, 'webhook.test')
        self.assertEqual(delivery.status, Status.SENT)
        self.assertEqual(delivery.attempts, 1)
        self.assertEqual(delivery.last_code, 204)

    async def test_a_failure_is_final(self):
        async def handle(request):
            return httpx.Response(500, text='Down for repairs')
        self.answering(handle)
        with resolving_to('93.184.215.14'):
            delivery = await trial.send(self.hook)
        self.assertEqual(delivery.status, Status.FAILED)
        self.assertEqual(delivery.reply, 'Down for repairs')
        await self.hook.arefresh_from_db()
        self.assertEqual(self.hook.failures_in_a_row, 0)

    async def test_an_inner_address_is_never_called(self):
        async def handle(request):
            raise AssertionError('called')
        self.answering(handle)
        with resolving_to('10.0.0.5'):
            delivery = await trial.send(self.hook)
        self.assertEqual(delivery.status, Status.FAILED)
        self.assertIn('may not call', delivery.last_error)

    async def test_a_timeout_is_a_failure(self):
        async def handle(request):
            raise httpx.ReadTimeout('no answer', request=request)
        self.answering(handle)
        with resolving_to('93.184.215.14'):
            delivery = await trial.send(self.hook)
        self.assertEqual(delivery.status, Status.FAILED)
        self.assertTrue(delivery.last_error.startswith(
            'ReadTimeout'))

    async def test_leaving_early_closes_the_call(self):
        started, closed = asyncio.Event(), asyncio.Event()

        async def handle(request):
            started.set()
            try:
                await asyncio.sleep(10)
            finally:
                closed.set()
        self.answering(handle)
        with resolving_to('93.184.215.14'):
            sending = asyncio.create_task(
                trial.send(self.hook))
            await started.wait()
            sending.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await sending
        self.assertTrue(closed.is_set())
        self.assertFalse(await WebhookDelivery.objects.filter(
            kind='webhook.test').aexists())
