"""Error pages that name the request's reference (Chapter 39)."""
import logging

from django.test import RequestFactory, TestCase
from django.test.utils import override_settings
from django.urls import path, reverse

from accounts.models import User
from config.helpers import save_event
from config.middleware import RequestIDFilter
from config.views import server_error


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
