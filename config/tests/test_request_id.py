"""Each request's id, in its header and logs (Chapter 39)."""
import logging

from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from config.middleware import (
    RequestIDFilter, RequestIDMiddleware, current_id,
)

log = logging.getLogger('otahque.tests')


def seen_by_view(request):
    """Report the id this view sees, and log one line."""
    log.warning('inside the view')
    return HttpResponse(current_id.get())


class RequestIDTests(TestCase):
    """Every request gets its own id, in header and logs."""

    def test_the_header_holds_a_new_id_each_time(self):
        first = self.client.get(reverse('events:list'))
        second = self.client.get(reverse('events:list'))
        self.assertEqual(len(first['X-Request-ID']), 32)
        self.assertNotEqual(first['X-Request-ID'],
                            second['X-Request-ID'])

    def test_an_id_sent_by_the_browser_is_not_used(self):
        page = self.client.get(reverse('events:list'),
                               headers={'X-Request-ID': 'x1'})
        self.assertNotEqual(page['X-Request-ID'], 'x1')

    def test_the_view_and_the_log_see_the_same_id(self):
        middleware = RequestIDMiddleware(seen_by_view)
        log.addFilter(RequestIDFilter())
        self.addCleanup(log.filters.clear)
        with self.assertLogs('otahque.tests') as logs:
            response = middleware(RequestFactory().get('/'))
        reference = response['X-Request-ID']
        self.assertEqual(response.content.decode(), reference)
        self.assertEqual(logs.records[0].request_id, reference)

    def test_no_id_is_left_behind(self):
        with self.assertLogs('otahque.tests'):
            RequestIDMiddleware(seen_by_view)(
                RequestFactory().get('/')
            )
        self.assertEqual(current_id.get(), '-')
