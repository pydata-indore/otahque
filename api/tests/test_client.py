"""The example client, against httpx's MockTransport (51).

No server runs: each test's handler answers the requests
the client sends, and records them, so a test can count
the tries and read the address that was sent.
"""
import io
from contextlib import redirect_stdout
from unittest import mock

import httpx
from django.test import SimpleTestCase

from examples import my_events
from examples.otahque_client import Otahque

BASE = 'http://otahque.test'
MINE_1 = {'id': 1, 'status': 'draft', 'title': 'First'}
MINE_2 = {'id': 2, 'status': 'draft', 'title': 'Second'}


def page(titles, next_url=None):
    """Return a list page's JSON body."""
    return {'next': next_url, 'previous': None,
            'results': [{'title': t} for t in titles]}


class ClientTests(SimpleTestCase):
    """Paging, waiting, and retrying only what is safe."""

    def api_with(self, *answers):
        """Return a client whose server gives answers in turn.

        Each answer is a response, or an exception to raise.
        """
        self.sent, self.slept = [], []
        queue = list(answers)

        def handle(request):
            """Record the request; give the next answer."""
            self.sent.append(request)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        return Otahque(BASE, 'otq_test',
                       transport=httpx.MockTransport(handle),
                       sleep=self.slept.append)

    def test_it_follows_next_to_the_end(self):
        api = self.api_with(
            httpx.Response(200, json=page(
                ['A', 'B'], f'{BASE}/api/v1/events/?cursor=x')),
            httpx.Response(200, json=page(['C'])))
        titles = [e['title'] for e in api.events()]
        self.assertEqual(titles, ['A', 'B', 'C'])
        self.assertEqual(self.sent[1].url.params['cursor'], 'x')

    def test_the_token_and_an_encoded_plus_are_sent(self):
        api = self.api_with(httpx.Response(200, json=page([])))
        list(api.events(starts_after='2027-01-01T09:00+05:30'))
        request = self.sent[0]
        self.assertEqual(request.headers['Authorization'],
                         'Bearer otq_test')
        self.assertIn(b'%2B05%3A30', request.url.query)

    def test_429_waits_as_told(self):
        api = self.api_with(
            httpx.Response(429, headers={'Retry-After': '7'}),
            httpx.Response(200, json=page(['A'])))
        self.assertEqual(len(list(api.events())), 1)
        self.assertEqual(self.slept, [7])

    def test_timeouts_and_503_are_tried_four_times(self):
        api = self.api_with(httpx.ReadTimeout('slow'),
                            httpx.Response(503),
                            httpx.Response(502),
                            httpx.Response(504))
        with self.assertRaises(httpx.HTTPStatusError):
            list(api.events())
        self.assertEqual(len(self.sent), 4)
        self.assertEqual(self.slept, [1, 2, 4])

    def test_other_errors_are_not_retried(self):
        api = self.api_with(httpx.Response(404))
        with self.assertRaises(httpx.HTTPStatusError):
            api.get('/api/v1/events/99/')
        self.assertEqual(len(self.sent), 1)

    def test_a_write_is_sent_once(self):
        api = self.api_with(httpx.Response(503))
        with self.assertRaises(httpx.HTTPStatusError):
            api.change(7, 3, title='New')
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0].headers['If-Match'],
                         '"v3"')


class MyEventsScriptTests(SimpleTestCase):
    """examples/my_events.py follows every page."""

    def test_it_prints_the_events_on_later_pages(self):
        pages = {
            '/api/v1/my/events/': {'next': BASE + '/p2',
                                   'results': [MINE_1]},
            BASE + '/p2': {'next': None, 'results': [MINE_2]},
        }

        def get(path):
            """Answer as the server would, page by page."""
            return pages[path]

        out = io.StringIO()
        with (mock.patch.object(my_events, 'get', get),
              redirect_stdout(out)):
            self.assertEqual(my_events.main(), 0)
        self.assertIn('First', out.getvalue())
        self.assertIn('Second', out.getvalue())
