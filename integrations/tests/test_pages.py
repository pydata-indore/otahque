"""The Webhooks page, for administrators (Chapter 52)."""
from django.test import TestCase
from django.urls import reverse

from audit.models import AuditEvent
from config.helpers import SAI_PASSWORD, in_group
from integrations.models import WebhookEndpoint
from integrations.tests.helpers import endpoint, resolving_to


class PageTests(TestCase):
    """Who may open it, and what each form does."""

    @classmethod
    def setUpTestData(cls):
        cls.ann = in_group('ann@example.org', 'Administrators')
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        self.url = reverse('integrations:endpoints')

    def confirm(self, user):
        """Sign in, then give the password again."""
        self.client.force_login(user)
        self.client.post(reverse('account_reauthenticate'),
                         {'password': SAI_PASSWORD})

    def add(self, url='https://library.example/hooks/'):
        """Send the Add an endpoint form; return the answer."""
        return self.client.post(self.url, {
            'url': url, 'description': 'Library',
            'kinds': ['event.published', 'event.cancelled']})

    def test_organizers_get_403_recorded(self):
        self.client.force_login(self.sam)
        self.assertEqual(self.client.get(self.url).status_code,
                         403)
        refused = AuditEvent.objects.filter(
            action='manage_webhooks', outcome='refused')
        self.assertTrue(refused.exists())

    def test_the_password_is_asked_first(self):
        self.client.force_login(self.ann)
        page = self.client.get(self.url)
        self.assertTrue(page.url.startswith(
            reverse('account_reauthenticate')))

    def test_adding_shows_the_secret_once(self):
        self.confirm(self.ann)
        with resolving_to('93.184.215.14'):
            page = self.add()
        hook = WebhookEndpoint.objects.get()
        self.assertContains(page, hook.secret)
        self.assertIn('no-store', page['Cache-Control'])
        self.assertEqual(hook.kinds, ['event.published',
                                      'event.cancelled'])
        self.assertNotContains(self.client.get(self.url),
                               hook.secret)

    def test_an_inner_address_is_refused_at_save(self):
        self.confirm(self.ann)
        with resolving_to('10.0.0.5'):
            page = self.add('https://intranet.example/')
        self.assertContains(page, 'may not call')
        self.assertFalse(WebhookEndpoint.objects.exists())

    def test_rotating_shows_the_new_secret(self):
        hook = endpoint()
        old = hook.secret
        self.confirm(self.ann)
        page = self.client.post(
            reverse('integrations:rotate', args=[hook.pk]))
        hook.refresh_from_db()
        self.assertContains(page, hook.secret)
        self.assertEqual(hook.secrets_now(), [hook.secret, old])

    def test_the_log_says_each_status_in_words(self):
        hook = endpoint()
        hook.deliveries.create(kind='event.published',
                               body='{}', status='failed')
        self.client.force_login(self.ann)
        page = self.client.get(
            reverse('integrations:endpoint', args=[hook.pk]))
        self.assertContains(page, 'Failed')
        self.assertContains(page, 'data-label="Status"')

    def test_turning_off_asks_the_password_recorded(self):
        hook = endpoint()
        self.client.force_login(self.ann)
        switch = reverse('integrations:switch', args=[hook.pk])
        self.assertTrue(self.client.post(switch).url.startswith(
            reverse('account_reauthenticate')))
        hook.refresh_from_db()
        self.assertTrue(hook.active)
        self.confirm(self.ann)
        self.client.post(switch)
        hook.refresh_from_db()
        self.assertFalse(hook.active)
        self.client.post(switch)
        hook.refresh_from_db()
        self.assertTrue(hook.active)
        self.assertEqual(AuditEvent.objects.filter(
            action='manage_webhooks').count(), 2)
