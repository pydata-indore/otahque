"""Check the database connection pool's size (Chapter 67)."""
from django.conf import settings
from django.test import SimpleTestCase


class PoolSizeTests(SimpleTestCase):
    """The pool's bounds must be ones psycopg accepts."""

    def test_pool_bounds_are_usable(self):
        pool = settings.DATABASES['default']['OPTIONS']['pool']
        self.assertLessEqual(pool['min_size'], pool['max_size'])
