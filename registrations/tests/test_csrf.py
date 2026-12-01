"""htmx and the CSRF check (Chapter 45)."""
from django.test import Client, TestCase

from .test_panel import HTMX
from .test_registrations import soon, url, verified


class CsrfTests(TestCase):
    """htmx sends the form's token, like the browser does."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.sai = verified('sai@example.org')
        cls.address = url('register', cls.event.pk)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.sai)

    def test_without_the_token_htmx_is_refused(self):
        response = self.client.post(self.address,
                                    headers=HTMX)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.event.registrations.exists())

    def test_with_the_page_token_htmx_registers(self):
        page = self.client.get(self.event.get_absolute_url())
        token = page.context['csrf_token']
        response = self.client.post(
            self.address, {'csrfmiddlewaretoken': token},
            headers=HTMX,
        )
        self.assertContains(response, 'You have a place.')
