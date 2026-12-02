"""The Send test button, an async view (Chapter 53)."""
from unittest import mock

import httpx
from asgiref.sync import iscoroutinefunction
from django.test import TestCase
from django.urls import reverse

from audit.models import AuditEvent
from config.helpers import in_group
from integrations import trial, views
from integrations.tests.helpers import endpoint, resolving_to


async def accepted(request):
    """Play a partner that accepts every message."""
    return httpx.Response(204)


class SendTestTests(TestCase):
    """Who may press it, and what the page shows."""

    @classmethod
    def setUpTestData(cls):
        cls.ann = in_group('ann@example.org', 'Administrators')
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.hook = endpoint()

    def setUp(self):
        self.url = reverse('integrations:test',
                           args=[self.hook.pk])
        patch = mock.patch.object(
            trial, 'transport', httpx.MockTransport(accepted))
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_view_stays_async(self):
        self.assertTrue(iscoroutinefunction(views.send_test))

    async def test_an_organizer_gets_403_recorded(self):
        await self.async_client.aforce_login(self.sam)
        page = await self.async_client.post(self.url)
        self.assertEqual(page.status_code, 403)
        self.assertTrue(await AuditEvent.objects.filter(
            action='manage_webhooks', outcome='refused',
            actor=self.sam).aexists())

    async def test_sent_without_the_password_again(self):
        await self.async_client.aforce_login(self.ann)
        with resolving_to('93.184.215.14'):
            page = await self.async_client.post(self.url)
        self.assertContains(page, 'Test message')
        self.assertContains(page, '204')
        self.assertContains(page, '<span class="badge '
                            'badge-info badge-sm">Test</span>',
                            html=True)
        tested = await AuditEvent.objects.aget(
            action='manage_webhooks', outcome='allowed')
        self.assertEqual(tested.detail,
                         {'did': 'tested', 'status': 'sent'})

    async def test_htmx_gets_the_card_alone(self):
        await self.async_client.aforce_login(self.ann)
        with resolving_to('93.184.215.14'):
            page = await self.async_client.post(
                self.url, headers={'HX-Request': 'true'})
        html = page.content.decode()
        self.assertTrue(html.strip().startswith(
            '<div id="test-result"'))
        self.assertNotIn('<html', html)
        self.assertIn('hx-swap-oob="true"', html)
        self.assertIn('webhook.test', html)

    async def test_get_is_not_allowed(self):
        await self.async_client.aforce_login(self.ann)
        page = await self.async_client.get(self.url)
        self.assertEqual(page.status_code, 405)
