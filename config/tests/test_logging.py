"""Log lines: JSON, redacted, and one per request (66)."""
import io
import json
import logging
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils.functional import SimpleLazyObject

from config.logging_format import JSONFormatter, RedactionFilter
from config.middleware import user_id
from registrations.tests.test_registrations import verified


def written(name, act):
    """Return the JSON lines a logger writes during act()."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JSONFormatter())
    handler.addFilter(RedactionFilter())
    logger = logging.getLogger(name)
    logger.addHandler(handler)
    try:
        act()
    finally:
        logger.removeHandler(handler)
    return [json.loads(line)
            for line in stream.getvalue().splitlines()]


class RedactionTests(SimpleTestCase):
    """What an operator would read, through the same filter."""

    def line(self, message, **kwargs):
        """Log one warning; return its line."""
        logger = logging.getLogger('otahque.test')
        [line] = written(
            'otahque.test',
            lambda: logger.warning(message, **kwargs))
        return line

    def test_secret_links_are_removed_from_the_path(self):
        for path, kept in [
            ('/accounts/password/reset/key/Mg-abc123/',
             '/accounts/password/reset/key/[redacted]/'),
            ('/accounts/confirm-email/abc123/',
             '/accounts/confirm-email/[redacted]/'),
            ('/check-in/abc123/', '/check-in/[redacted]/'),
        ]:
            with self.subTest(path):
                line = self.line('x', extra={'path': path})
                self.assertEqual(line['path'], kept)

    def test_email_and_token_pairs_are_removed(self):
        line = self.line('mail member@example.com token=xyz789')
        self.assertEqual(line['message'],
                         'mail [email] token=[redacted]')

    def test_an_exception_is_redacted_too(self):
        try:
            raise ValueError('no mailbox member@example.com')
        except ValueError:
            line = self.line('failed', exc_info=True)
        self.assertIn('no mailbox [email]', line['exception'])
        self.assertNotIn('member@', line['exception'])

    def test_a_field_not_listed_is_left_out(self):
        line = self.line('x', extra={'phone': '12345'})
        self.assertNotIn('phone', line)


class RequestLineTests(TestCase):
    """A request writes one line, naming a member by id."""

    def get(self, path):
        """Open a page; return its line."""
        [line] = written('otahque.request',
                         lambda: self.client.get(path))
        return line

    def test_one_json_line_per_request(self):
        line = self.get('/ready/')
        self.assertEqual(line['method'], 'GET')
        self.assertEqual(line['path'], '/ready/')
        self.assertEqual(line['status'], 200)
        self.assertIsNone(line['user_id'])

    def test_a_member_is_named_by_id(self):
        member = verified('sai@example.org')
        self.client.force_login(member)
        line = self.get(reverse('dashboard'))
        self.assertEqual(line['user_id'], member.pk)

    def test_the_line_never_loads_the_member(self):
        load = mock.Mock()
        request = SimpleNamespace(user=SimpleLazyObject(load))
        self.assertIsNone(user_id(request))
        load.assert_not_called()
