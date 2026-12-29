"""Pictures from the store pass the policy (Chapter 64)."""
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

SHOW = ('from django.conf import settings; '
        'print(*settings.SECURE_CSP["img-src"])')


def image_sources(**extra):
    """Return img-src as the production settings build it."""
    values = {
        'DJANGO_SETTINGS_MODULE': 'config.settings.production',
        'DJANGO_SECRET_KEY': 'x' * 60,
        'DJANGO_ALLOWED_HOSTS': 'otahque.example',
        'DJANGO_SITE_URL': 'https://otahque.example',
        'DJANGO_EMAIL_HOST': 'mail.example',
        'DJANGO_S3_ACCESS_KEY_ID': 'id',
        'DJANGO_S3_SECRET_ACCESS_KEY': 'secret', **extra}
    done = subprocess.run(
        [sys.executable, '-c', SHOW], cwd=settings.BASE_DIR,
        env={**os.environ, **values}, text=True,
        capture_output=True, check=False)
    return done.stdout.split() or done.stderr


class PicturePolicyTests(SimpleTestCase):
    """Pages link to the store, so the policy must allow it."""

    def test_the_store_is_allowed(self):
        """Its address is added, and only when there is one."""
        store = 'https://objects.example'
        self.assertIn(store, image_sources(
            DJANGO_S3_BUCKET='media', DJANGO_S3_ENDPOINT=store))
        self.assertEqual(image_sources(DJANGO_S3_BUCKET=''),
                         ["'self'", 'data:'])
