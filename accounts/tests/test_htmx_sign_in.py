"""Sign-in by default, answered for htmx (Chapter 45)."""
from django.test import TestCase

from registrations.tests.test_registrations import soon, url

HTMX = {'HX-Request': 'true'}


class SignedOutTests(TestCase):
    """A visitor, or a member whose session has ended."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.address = url('register', cls.event.pk)

    def test_htmx_is_told_to_open_sign_in_as_a_page(self):
        response = self.client.post(self.address,
                                    headers=HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['HX-Redirect'],
            f'/accounts/login/?next=/events/{self.event.pk}/',
        )

    def test_after_sign_in_a_post_goes_to_the_event(self):
        response = self.client.post(self.address)
        self.assertRedirects(
            response,
            f'/accounts/login/?next=/events/{self.event.pk}/',
            fetch_redirect_response=False,
        )

    def test_a_get_keeps_its_own_address(self):
        address = url('mine')
        response = self.client.get(address)
        self.assertRedirects(
            response, f'/accounts/login/?next={address}',
            fetch_redirect_response=False,
        )
