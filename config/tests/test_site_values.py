"""Values every template may use, and the footer (Chapter 39)."""
from django.test import RequestFactory, TestCase
from django.urls import reverse

from config.context_processors import site


class SiteValuesTests(TestCase):
    """site() reads settings and the request: no queries."""

    def test_no_queries(self):
        request = RequestFactory().get('/')
        request.id = 'abc123'
        with self.assertNumQueries(0):
            values = site(request)
        self.assertEqual(values['request_id'], 'abc123')
        self.assertEqual(values['site_name'], 'Otahque')

    def test_every_page_has_the_footer(self):
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, 'Need help?')
        self.assertContains(page, page['X-Request-ID'])

    def test_skip_link_moves_keyboard_focus_to_main(self):
        page = self.client.get(reverse('events:home'))
        self.assertContains(page, 'href="#main"')
        self.assertContains(page, 'class="skip-link"')
        self.assertContains(
            page, '<main id="main" tabindex="-1"',
        )
        self.assertContains(page, 'aria-label="Site"')
