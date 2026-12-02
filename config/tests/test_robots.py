"""Tests for the robots.txt view."""
from django.test import TestCase, Client
from django.urls import reverse

from config.settings import ADMIN_URL


class TestRobotsTxt(TestCase):
    """Test the robots.txt view."""

    def test_robots_txt_is_plain_text(self):
        """GET /robots.txt returns 200 with text/plain
        content type."""
        client = Client()
        response = client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'],
                         'text/plain; charset=utf-8')

    def test_robots_txt_keeps_private_pages_out(self):
        """Disallow lines cover private pages, not public
        ones."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        # Check disallowed paths exist
        self.assertIn('Disallow: /accounts/', content)
        self.assertIn('Disallow: /events/new/', content)
        self.assertIn('Disallow: /events/manage/', content)
        self.assertIn('Disallow: /api/', content)

        # Check public pages are not disallowed
        self.assertNotIn('Disallow: /', content)
        self.assertNotIn('Disallow: /about/', content)
        self.assertNotIn('Disallow: /events/', content)

    def test_robots_txt_paths_match_the_urls(self):
        """Disallow prefixes match the actual URL patterns."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        # Check each disallowed path matches a real URL
        self.assertIn('Disallow: /accounts/', content)
        self.assertIn('Disallow: /events/new/', content)
        self.assertIn('Disallow: /events/manage/', content)
        self.assertIn('Disallow: /api/', content)

        # Verify these paths actually exist in the URLconf
        account_login = reverse('account_login')
        events_create = reverse('events:create')
        events_manage = reverse('events:manage')
        api_event_list = reverse('api:event_list')

        self.assertTrue(account_login.startswith('/accounts/'))
        self.assertTrue(events_create.startswith('/events/new/'))
        self.assertTrue(
            events_manage.startswith('/events/manage/')
        )
        self.assertTrue(api_event_list.startswith('/api/'))

    def test_robots_txt_never_names_the_admin(self):
        """The admin URL never appears in robots.txt."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        self.assertNotIn(ADMIN_URL, content)
