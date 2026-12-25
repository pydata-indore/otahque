"""Error pages that name the request's reference (Chapter 39)."""
import logging

from django.test import Client, RequestFactory, TestCase
from django.test.utils import override_settings
from django.urls import path, reverse

from accounts.models import User
from config.helpers import save_event
from config.middleware import RequestIDFilter
from config.views import busy, server_error


def broken(request):
    """Fail on purpose, for the 500 page."""
    raise ZeroDivisionError('a practice failure')


# A URLconf for ServerErrorTests: Django reads handler500
# from the root URLconf, so this one names it too.
urlpatterns = [path('broken/', broken)]
handler500 = 'config.views.server_error'


@override_settings(ROOT_URLCONF=__name__)
class ServerErrorTests(TestCase):
    """The 500 page and the log name the same reference."""

    def test_the_page_and_the_log_name_the_reference(self):
        self.client.raise_request_exception = False
        logger = logging.getLogger('django.request')
        logger.addFilter(RequestIDFilter())
        self.addCleanup(logger.filters.clear)
        with self.assertLogs('django.request') as logs:
            page = self.client.get('/broken/')
        reference = page['X-Request-ID']
        self.assertContains(page, reference, status_code=500)
        self.assertEqual(logs.records[0].request_id, reference)

    # A support address set in .env must not change the result.
    @override_settings(SUPPORT_EMAIL='support@otahque.example')
    def test_the_page_needs_no_request_context(self):
        request = RequestFactory().get('/')
        request.id = 'abc123'
        page = server_error(request)
        self.assertContains(page, 'abc123', status_code=500)
        self.assertContains(page, 'support@otahque.example',
                            status_code=500)


class ProblemPageTests(TestCase):
    """403 and 404 pages explain, and name the reference."""

    def test_a_missing_page(self):
        page = self.client.get('/events/999999/')
        self.assertContains(page, 'This page is not here',
                            status_code=404)
        self.assertContains(page, page['X-Request-ID'],
                            status_code=404)

    def test_a_refused_page(self):
        event = save_event()
        sai = User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        self.client.force_login(sai)
        page = self.client.get(
            reverse('registrations:attendees', args=[event.pk])
        )
        self.assertContains(page, 'You cannot open this page',
                            status_code=403)
        self.assertContains(page, page['X-Request-ID'],
                            status_code=403)


class FormExpiredPageTests(TestCase):
    """The 403 page for a refused form (Chapter 60)."""

    def setUp(self):
        self.browser = Client(enforce_csrf_checks=True)
        self.browser.force_login(
            User.objects.create_user(
                'sai@example.org', display_name='Sai'))

    def refused(self, **headers):
        """POST the profile form without its token."""
        return self.browser.post(
            reverse('accounts:profile'),
            {'display_name': 'Sai'}, headers=headers)

    def test_it_explains_and_reopens_the_form(self):
        page = self.refused(
            referer='http://testserver/accounts/profile/')
        self.assertContains(page, 'This form has expired',
                            status_code=403)
        self.assertContains(
            page, 'href="http://testserver/accounts/profile/"',
            status_code=403)
        self.assertNotContains(page, 'developing',
                               status_code=403)

    def test_another_sites_page_gets_no_link(self):
        page = self.refused(
            referer='https://elsewhere.example/form/')
        self.assertNotContains(page, 'elsewhere',
                               status_code=403)
        self.assertNotContains(page, 'Open the form again',
                               status_code=403)

    @override_settings(DEBUG=True)
    def test_the_reason_only_while_developing(self):
        page = self.refused()
        self.assertContains(page, 'CSRF cookie not set',
                            status_code=403)


class BusyPageTests(TestCase):
    """The 503 page (Chapter 58): wait, then the same page."""

    def busy(self, path):
        """Return the busy page for a GET of path."""
        request = RequestFactory().get(path)
        request.id = 'abc123'
        return busy(request)

    def test_it_says_wait_and_links_back(self):
        page = self.busy('/events/?q=python')
        self.assertContains(page, 'Otahque is busy',
                            status_code=503)
        self.assertContains(page, 'href="/events/?q=python"',
                            status_code=503)
        self.assertContains(page, 'abc123', status_code=503)
        self.assertEqual(page['Retry-After'], '60')

    def test_it_never_links_to_another_site(self):
        page = self.busy('//elsewhere.example/')
        # The name, Try again, and Go to the home page.
        self.assertContains(page, 'href="/"', count=3,
                            status_code=503)
        self.assertNotContains(page, 'elsewhere',
                               status_code=503)


class BadRequestPageTests(TestCase):
    """The 400 page (Chapter 60): an untrusted request."""

    def test_an_unknown_host_gets_the_page(self):
        page = self.client.get(
            '/', headers={'host': 'elsewhere.example'})
        self.assertContains(page, 'could not read this',
                            status_code=400)
        self.assertContains(page, page['X-Request-ID'],
                            status_code=400)
