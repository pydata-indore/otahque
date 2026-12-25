"""The production caches when Redis is away (Chapter 63)."""
from unittest import mock

from django.test import SimpleTestCase
from redis.exceptions import ConnectionError as RedisAway

from config.caches import (
    CacheUnavailable, RedisForgivingCache, RedisStrictCache,
)

ADDRESS = 'redis://redis.invalid:6379/0'
CLIENT = ('django.core.cache.backends.redis.'
          'RedisCacheClient.get_client')


class RedisAwayTests(SimpleTestCase):
    """The strict caches refuse; the forgiving one misses."""

    def setUp(self):
        away = mock.patch(CLIENT, side_effect=RedisAway('away'))
        away.start()
        self.addCleanup(away.stop)

    def test_the_strict_cache_refuses(self):
        cache = RedisStrictCache(ADDRESS, {})
        for use in (lambda: cache.get('a'),
                    lambda: cache.set('a', 1),
                    lambda: cache.incr('a')):
            with self.assertRaises(CacheUnavailable):
                use()

    def test_the_forgiving_cache_reads_a_miss(self):
        cache = RedisForgivingCache(ADDRESS, {})
        with self.assertLogs('otahque.cache', 'WARNING'):
            self.assertIsNone(cache.get('a'))
            self.assertEqual(cache.get('a', 7), 7)
            self.assertEqual(cache.get_many(['a']), {})

    def test_the_forgiving_cache_makes_the_value_again(self):
        """The report's totals are counted, not lost."""
        cache = RedisForgivingCache(ADDRESS, {})
        with self.assertLogs('otahque.cache', 'WARNING'):
            self.assertEqual(
                cache.get_or_set('a', lambda: 5, 60), 5)
