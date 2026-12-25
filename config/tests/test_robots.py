"""Tests for the robots.txt view."""
from django.conf import settings
from django.test import TestCase, Client
from django.urls import reverse

PRIVATE = ['/accounts/', '/dashboard/', '/events/new/',
           '/events/manage/', '/api/', '/hi/accounts/',
           '/hi/dashboard/', '/hi/events/new/',
           '/hi/events/manage/']


def disallowed(content):
    """Return the paths of the Disallow lines, in order."""
    return [line.split(':', 1)[1].strip()
            for line in content.splitlines()
            if line.startswith('Disallow:')]


class TestRobotsTxt(TestCase):
    """Test the robots.txt view."""

    def test_robots_txt_is_plain_text(self):
        """Check robots.txt answers 200 as plain text."""
        client = Client()
        response = client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'],
                         'text/plain; charset=utf-8')

    def test_robots_txt_keeps_private_pages_out(self):
        """Check the rules cover private pages only."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        self.assertEqual(content.splitlines()[0],
                         'User-agent: *')
        self.assertEqual(disallowed(content), PRIVATE)

        # No rule is a prefix of a public page. A substring
        # check can't tell: 'Disallow: /' is inside every
        # Disallow line.
        for page in ('/', '/about/', '/events/'):
            for rule in disallowed(content):
                self.assertFalse(page.startswith(rule),
                                 (page, rule))

    def test_robots_txt_paths_match_the_urls(self):
        """Check each rule is where its pages live."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        self.assertEqual(disallowed(content), PRIVATE)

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
        """Check the admin's address is never listed."""
        client = Client()
        response = client.get('/robots.txt')
        content = response.content.decode()

        self.assertNotIn(settings.ADMIN_URL, content)
