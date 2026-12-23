"""Database caches that fail in a chosen way (Chapter 58).

Django's database cache lets a database error escape:
with its table missing, a page that reads it fails with
500. Each cache here decides instead. A strict cache holds
records that protect members, such as used two-factor
codes and rate limits: without them Otahque must refuse,
so it raises CacheUnavailable, and the busy page answers
(config.middleware.BusyMiddleware). A forgiving cache
holds what can be made again, such as an event's facts:
a failure is a miss, logged as a warning.
"""
import logging
from contextlib import nullcontext

from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.db import DatabaseCache
from django.db import (
    DatabaseError, connections, router, transaction,
)

logger = logging.getLogger('otahque.cache')


class CacheUnavailable(Exception):
    """A strict cache could not be read or written."""


class CheckedDatabaseCache(DatabaseCache):
    """A database cache that passes its errors to failed()."""

    def __init__(self, table, params):
        """Keep the table's name, for messages."""
        super().__init__(table, params)
        self.table = table

    def attempt(self, fallback, method, *args):
        """Return method(*args), or failed() on an error."""
        db = router.db_for_write(self.cache_model_class)
        try:
            with self.guard(db):
                return method(*args)
        except DatabaseError as error:
            return self.failed(error, fallback)

    def guard(self, db):
        """Return what to run the cache's statements in."""
        return nullcontext()

    def failed(self, error, fallback):
        """Handle a database error; subclasses decide."""
        raise NotImplementedError

    def get_many(self, keys, version=None):
        """Read keys; get() and get_or_set() come here."""
        return self.attempt({}, super().get_many, keys,
                            version)

    def set(self, key, value, timeout=DEFAULT_TIMEOUT,
            version=None):
        """Store value under key."""
        return self.attempt(None, super().set, key, value,
                            timeout, version)

    def add(self, key, value, timeout=DEFAULT_TIMEOUT,
            version=None):
        """Store value under key if the key is free."""
        return self.attempt(False, super().add, key, value,
                            timeout, version)

    def touch(self, key, timeout=DEFAULT_TIMEOUT,
              version=None):
        """Give key a new expiry time."""
        return self.attempt(False, super().touch, key,
                            timeout, version)

    def delete(self, key, version=None):
        """Remove key."""
        return self.attempt(False, super().delete, key,
                            version)

    def delete_many(self, keys, version=None):
        """Remove keys."""
        return self.attempt(None, super().delete_many, keys,
                            version)

    def has_key(self, key, version=None):
        """Return whether key is stored and not expired."""
        return self.attempt(False, super().has_key, key,
                            version)

    def clear(self):
        """Remove every key."""
        return self.attempt(None, super().clear)


class StrictDatabaseCache(CheckedDatabaseCache):
    """A cache Otahque cannot work safely without."""

    def failed(self, error, fallback):
        """Refuse: raise CacheUnavailable."""
        raise CacheUnavailable(self.table) from error


class ForgivingDatabaseCache(CheckedDatabaseCache):
    """A cache whose failures are misses."""

    def guard(self, db):
        """Run inside a savepoint when in a transaction.

        On PostgreSQL a failed statement spoils the whole
        transaction it is in. A savepoint lets the cache
        fail alone, and the page goes on.
        """
        if connections[db].in_atomic_block:
            return transaction.atomic(using=db)
        return nullcontext()

    def failed(self, error, fallback):
        """Log a warning; return the value for a miss."""
        logger.warning('Cache %s failed: %s', self.table,
                       error)
        return fallback
