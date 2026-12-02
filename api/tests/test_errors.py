"""Errors as problem details, never HTML (Chapter 47)."""
from django.test import TestCase

from config.helpers import save_event

PROBLEM = 'application/problem+json'


class ProblemTests(TestCase):
    """Each error is JSON a program can read."""

    def assertProblem(self, page, status):
        self.assertEqual(page.status_code, status)
        self.assertEqual(page['Content-Type'], PROBLEM)
        body = page.json()
        self.assertEqual(body['status'], status)
        self.assertEqual(body['type'], 'about:blank')
        return body

    def test_an_unknown_id_is_404(self):
        page = self.client.get('/api/v1/events/0/')
        body = self.assertProblem(page, 404)
        self.assertEqual(body['title'], 'Not Found')

    def test_an_unknown_address_is_404_in_json(self):
        for address in ('/api/v1/nope/', '/api/v1/events',
                        '/api/v1/events/abc/'):
            with self.subTest(address):
                page = self.client.get(address)
                self.assertProblem(page, 404)

    def test_post_is_405_with_allow(self):
        page = self.client.post('/api/v1/events/')
        body = self.assertProblem(page, 405)
        self.assertEqual(page['Allow'], 'GET, HEAD')
        self.assertEqual(body['detail'],
                         'POST is not allowed here.')

    def test_only_json_is_406(self):
        page = self.client.get(
            '/api/v1/events/',
            headers={'Accept': 'application/xml'})
        self.assertProblem(page, 406)

    def test_any_type_and_json_are_accepted(self):
        save_event()
        for accept in ('*/*', 'application/json',
                       'text/html, application/json;q=0.5'):
            with self.subTest(accept):
                page = self.client.get(
                    '/api/v1/events/',
                    headers={'Accept': accept})
                self.assertEqual(page.status_code, 200)
