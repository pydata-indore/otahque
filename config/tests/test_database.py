"""Otahque's database setting (Chapter 56)."""
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class PostgreSQLRequiredTests(SimpleTestCase):
    """Without DB_ENGINE, Otahque stops with a clear message."""

    def test_empty_db_engine_stops(self):
        env = dict(os.environ, DB_ENGINE='')
        result = subprocess.run(
            [sys.executable, 'manage.py', 'check'],
            cwd=settings.BASE_DIR, env=env,
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('needs PostgreSQL from Chapter 56',
                      result.stderr)
