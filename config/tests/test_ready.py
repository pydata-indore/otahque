"""The container health check at /ready/ (Chapter 63)."""
from unittest import mock

from django.db import OperationalError
from django.test import TestCase

from config.caches import CacheUnavailable


class ReadyTests(TestCase):
    """Ready only when the database and cache answer."""

    def test_ready_answers_200_without_sign_in(self):
        response = self.client.get('/ready/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ready\n')

    def test_ready_answers_503_when_the_database_is_down(self):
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
