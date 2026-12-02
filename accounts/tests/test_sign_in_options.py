"""Tests for social sign-in options and fallback guidance."""
from django.test import TestCase, override_settings
from django.urls import reverse

GUIDE_URL = (
    'https://github.com/pydata-indore/otahque/blob/main/'
    'docs/design/sign-in-providers.md'
)
EXPLANATION = (
    "Google and GitHub sign-in aren't set up on this "
    'server.'
)
# What a provider's button links to; allauth 65 gives the
# list no class of its own to look for.
GOOGLE_BUTTON = '/accounts/google/login/'
GOOGLE_CONFIG = {
    'google': {
        'APPS': [{
            'client_id': 'test-google-client-id',
            'secret': 'test-google-secret',
        }],
    },
}


class SignInOptionsTests(TestCase):
    """Sign-in options with providers absent or configured."""

    @override_settings(SOCIALACCOUNT_PROVIDERS={})
    def test_no_providers_shows_guide_link_and_no_buttons(self):
        for route in ('account_login', 'account_signup'):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, EXPLANATION)
                self.assertContains(response, GUIDE_URL)
                self.assertNotContains(
                    response, GOOGLE_BUTTON
                )

    @override_settings(SOCIALACCOUNT_PROVIDERS={})
    def test_email_form_present_when_no_providers(self):
        login_page = self.client.get(reverse('account_login'))
        self.assertContains(login_page, 'name="login"')
        self.assertContains(login_page, 'name="password"')
        signup_page = self.client.get(reverse('account_signup'))
        self.assertContains(signup_page, 'name="email"')

    @override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_CONFIG)
    def test_configured_provider_shows_button_and_no_guide(self):
        response = self.client.get(reverse('account_login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, GOOGLE_BUTTON)
        self.assertNotContains(response, EXPLANATION)
        self.assertNotContains(response, GUIDE_URL)
        self.assertContains(response, 'name="login"')
        self.assertContains(response, 'name="password"')
