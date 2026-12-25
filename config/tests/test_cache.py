"""Otahque's cache: shared, kept apart, undone (Chapter 57)."""
from django.conf import settings
from django.core.cache import caches
from django.db import transaction
from django.test import TestCase


class CacheTests(TestCase):
    """Three database caches, as docs/design/caching.md says."""

    def test_three_tables_large_enough(self):
        tables = set()
        for name in ('default', 'throttles', 'pages'):
            with self.subTest(cache=name):
                found = settings.CACHES[name]
                self.assertIn('DatabaseCache', found['BACKEND'])
                self.assertGreaterEqual(
                    found['OPTIONS']['MAX_ENTRIES'], 100_000)
                tables.add(found['LOCATION'])
        self.assertEqual(len(tables), 3)

    def test_a_second_client_sees_the_same_entry(self):
        caches['default'].set('greeting', 'hello')
        other_process = caches.create_connection('default')
        self.assertEqual(other_process.get('greeting'), 'hello')

    def test_throttle_keys_stay_in_their_own_table(self):
        caches['throttles'].set('throttle_x_1', [1.0])
        self.assertIsNone(caches['default'].get('throttle_x_1'))

    def test_an_entry_set_in_a_rolled_back_transaction(self):
        with transaction.atomic():
            caches['default'].set('draft', 'kept?')
            transaction.set_rollback(True)
        self.assertIsNone(caches['default'].get('draft'))

    def test_connections_come_from_a_pool(self):
        found = settings.DATABASES['default']
        self.assertTrue(found['OPTIONS']['pool'])
        self.assertEqual(found['CONN_MAX_AGE'], 0)
