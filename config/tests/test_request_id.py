"""Each request's id, in its header and logs (Chapter 39)."""
import logging

from django.http import HttpResponse, StreamingHttpResponse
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


def streamed(request):
    """Stream the id seen while the body is being made."""
    return StreamingHttpResponse(
        current_id.get() for _ in range(1)
    )


class RequestIDTests(TestCase):
    """Every request gets its own id, in header and logs."""

    def test_a_streamed_body_keeps_the_id(self):
        request = RequestFactory().get('/')
        response = RequestIDMiddleware(streamed)(request)
        body = b''.join(response.streaming_content).decode()
        self.assertEqual(body, response['X-Request-ID'])
        self.assertEqual(current_id.get(), '-')

    async def test_an_async_streamed_body_keeps_the_id(self):
        async def view(request):
            """Stream the id seen while the body is made."""
            async def body():
                yield current_id.get()
            return StreamingHttpResponse(body())

        request = RequestFactory().get('/')
        response = await RequestIDMiddleware(view)(request)
        parts = [part async for part in response]
        self.assertEqual(b''.join(parts).decode(),
                         response['X-Request-ID'])

    def test_a_streamed_body_restores_the_outer_id(self):
        request = RequestFactory().get('/')
        response = RequestIDMiddleware(streamed)(request)
        token = current_id.set('outer')
        try:
            b''.join(response.streaming_content)
            self.assertEqual(current_id.get(), 'outer')
        finally:
            current_id.reset(token)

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

    def test_security_warnings_carry_the_id(self):
        # A CSRF refusal is logged by django.security.
        handlers = logging.getLogger('django.security').handlers
        self.assertTrue(any(
            isinstance(f, RequestIDFilter)
            for handler in handlers for f in handler.filters
        ))

    def test_no_id_is_left_behind(self):
        with self.assertLogs('otahque.tests'):
            RequestIDMiddleware(seen_by_view)(
                RequestFactory().get('/')
            )
        self.assertEqual(current_id.get(), '-')
