"""The container health check at /ready/ (Chapter 63)."""
import logging
from unittest import mock

from django.db import OperationalError
from django.test import SimpleTestCase, TestCase

from config.caches import CacheUnavailable
from config.logging_format import NotReadiness


class ReadyTests(TestCase):
    """Ready only when the database and cache answer."""

    def test_ready_answers_200_without_sign_in(self):
        response = self.client.get('/ready/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ready\n')

    def test_ready_answers_503_when_the_database_is_down(self):
        # The query fails, as it does when the server stops
        # while a pooled connection is still open (66).
        with mock.patch(
            'django.db.backends.base.base.BaseDatabaseWrapper.'
            'cursor', side_effect=OperationalError('down'),
        ):
            response = self.client.get('/ready/')
        self.assertEqual(response.status_code, 503)

    def test_ready_answers_503_when_the_cache_is_down(self):
        with mock.patch(
            'config.caches.StrictDatabaseCache.set',
            side_effect=CacheUnavailable('default'),
        ):
            response = self.client.get('/ready/')
        self.assertEqual(response.status_code, 503)


class NotReadinessFilterTests(SimpleTestCase):
    """The admin email skips readiness failures."""

    def kept(self, path):
        """Return whether an error at path is emailed."""
        record = logging.LogRecord(
            'django.request', logging.ERROR, __file__, 1,
            'Service Unavailable', None, None)
        record.request = mock.Mock(path=path)
        return NotReadiness().filter(record)

    def test_readiness_failures_are_not_emailed(self):
        self.assertFalse(self.kept('/ready/'))

    def test_other_server_errors_are_still_emailed(self):
        self.assertTrue(self.kept('/events/'))
