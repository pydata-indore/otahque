"""What the production settings say (Chapters 63 and 64)."""
from importlib import import_module, reload
from unittest import mock

from django.test import SimpleTestCase

ENVIRONMENT = {
    'DJANGO_ALLOWED_HOSTS': 'otahque.example',
    'DJANGO_SITE_URL': 'https://otahque.example',
    'DJANGO_EMAIL_HOST': 'mail.example',
    'DJANGO_PROXIES': '1',
    'DJANGO_S3_BUCKET': '',
}


def production(**changes):
    """Read the production settings from an environment."""
    with mock.patch.dict('os.environ', ENVIRONMENT | changes):
        name = 'config.settings.production'
        return reload(import_module(name))


class ProductionSettingsTests(SimpleTestCase):
    """The parts a mistake would open or break."""

    def test_nothing_is_left_from_development(self):
        found = production()
        self.assertFalse(found.DEBUG)
        self.assertTrue(found.SESSION_COOKIE_SECURE)
        self.assertTrue(found.CSRF_COOKIE_SECURE)
        self.assertTrue(found.SECURE_SSL_REDIRECT)

    def test_email_is_sent_whatever_the_mailer_says(self):
        """The names are the ones in .env.example."""
        found = production(DJANGO_MAILER='console',
                           DJANGO_EMAIL_PORT='2525')
        options = found.MAILERS['default']['OPTIONS']
        self.assertEqual(options['host'], 'mail.example')
        self.assertEqual(options['port'], 2525)
        self.assertTrue(options['use_tls'])

    def test_every_limit_counts_the_same_address(self):
        """Sign-in limits must not count the proxy's."""
        found = production(DJANGO_PROXIES='2')
        self.assertEqual(
            found.REST_FRAMEWORK['NUM_PROXIES'], 2)
        self.assertEqual(found.ALLAUTH_TRUSTED_PROXY_COUNT, 2)

    def test_pictures_stay_on_disk_without_a_bucket(self):
        found = production()
        self.assertEqual(
            found.STORAGES['default']['BACKEND'],
            'django.core.files.storage.FileSystemStorage')

    def test_a_bucket_is_private_and_its_links_expire(self):
        found = production(
            DJANGO_S3_BUCKET='pictures',
            DJANGO_S3_ACCESS_KEY_ID='id',
            DJANGO_S3_SECRET_ACCESS_KEY='not-a-real-key')
        self.assertTrue(found.MEDIA_OBJECT_STORAGE)
        self.assertIsNone(found.AWS_DEFAULT_ACL)
        self.assertTrue(found.AWS_QUERYSTRING_AUTH)
        self.assertEqual(found.AWS_QUERYSTRING_EXPIRE, 300)
