"""Browser access from other sites (Chapter 47, N47.8).

A page on another site may read the public addresses,
without cookies; nowhere else sends CORS headers.
"""
from django.test import TestCase

from config.helpers import save_event

LIBRARY = {'Origin': 'https://library.example'}


class CorsTests(TestCase):
    """django-cors-headers, limited by CORS_URLS_REGEX."""

    def test_any_site_may_read_the_events(self):
        save_event()
        page = self.client.get('/api/v1/events/',
                               headers=LIBRARY)
        self.assertEqual(page['Access-Control-Allow-Origin'],
                         '*')
        self.assertEqual(
            page['Access-Control-Expose-Headers'], 'ETag')
        self.assertNotIn('Access-Control-Allow-Credentials',
                         page)

    def test_a_preflight_offers_reading_only(self):
        page = self.client.options(
            '/api/v1/events/',
            headers={**LIBRARY,
                     'Access-Control-Request-Method': 'PATCH'})
        self.assertEqual(page['Access-Control-Allow-Methods'],
                         'GET, HEAD, OPTIONS')

    def test_a_script_may_send_if_none_match(self):
        page = self.client.options(
            '/api/v1/events/',
            headers={**LIBRARY,
                     'Access-Control-Request-Method': 'GET',
                     'Access-Control-Request-Headers':
                         'if-none-match'})
        self.assertEqual(page['Access-Control-Allow-Headers'],
                         'accept, if-none-match')

    def test_the_site_and_other_addresses_send_none(self):
        for address in ('/events/', '/api/v1/nope/'):
            with self.subTest(address):
                page = self.client.get(address,
                                       headers=LIBRARY)
                self.assertNotIn(
                    'Access-Control-Allow-Origin', page)
