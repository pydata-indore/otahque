"""The mailer the environment names (#141, before Chapter 63).

None of these tests opens a network connection: the SMTP
backend connects only when it sends, and smtplib is stubbed
so that a connection would fail the test.
"""
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import get_connection
from django.test import SimpleTestCase, override_settings
from django.views.debug import SafeExceptionReporterFilter

from config.mailers import mailers

SECRET = 'not-a-real-password-41'
SMTP = {
    'DJANGO_MAILER': 'smtp',
    'DJANGO_EMAIL_HOST': 'smtp.example.org',
    'DJANGO_EMAIL_USER': 'otahque',
    'DJANGO_EMAIL_PASSWORD': SECRET,
}


def reader(**values):
    """Return a read(name, default) that sees only values."""
    def read(name, default):
        """Return the value set for name, or default."""
        return values.get(name, default)
    return read


class ChoiceTests(SimpleTestCase):
    """console stays the default; mailpit is unchanged."""

    def test_nothing_set_is_the_console(self):
        backend = mailers(reader())['default']['BACKEND']
        self.assertEqual(
            backend,
            'django.core.mail.backends.console.EmailBackend')

    def test_mailpit_is_this_computer(self):
        options = mailers(reader(DJANGO_MAILER='mailpit'))[
            'default']['OPTIONS']
        self.assertEqual(
            (options['host'], options['port'],
             options['timeout']),
            ('127.0.0.1', 1025, 5))


@mock.patch('smtplib.SMTP', side_effect=AssertionError(
    'connected'))
@mock.patch('smtplib.SMTP_SSL', side_effect=AssertionError(
    'connected'))
class SmtpTests(SimpleTestCase):
    """smtp hands every value to Django's SMTP backend."""

    def connection(self, **changes):
        """Return the backend the settings would build."""
        with override_settings(
                MAILERS=mailers(reader(**SMTP | changes))):
            return get_connection()

    def test_every_value_reaches_the_backend(self, *stubs):
        backend = self.connection(DJANGO_EMAIL_PORT='2525')
        self.assertEqual(
            (backend.host, backend.port, backend.username,
             backend.password, backend.use_tls,
             backend.use_ssl, backend.timeout),
            ('smtp.example.org', 2525, 'otahque', SECRET,
             True, False, 5))

    def test_the_defaults_are_587_and_tls(self, *stubs):
        backend = self.connection()
        self.assertEqual((backend.port, backend.use_tls),
                         (587, True))

    def test_ssl_instead_of_tls(self, *stubs):
        backend = self.connection(DJANGO_EMAIL_USE_TLS='False',
                                  DJANGO_EMAIL_USE_SSL='True',
                                  DJANGO_EMAIL_PORT='465')
        self.assertEqual((backend.use_tls, backend.use_ssl),
                         (False, True))


class RefusalTests(SimpleTestCase):
    """Bad settings stop Django at start-up, by name."""

    def refusal(self, **values):
        """Return the message mailers() refuses values with."""
        with self.assertRaises(ImproperlyConfigured) as caught:
            mailers(reader(**values))
        return str(caught.exception)

    def test_each_mistake_names_its_variable(self):
        for changes, name in [
                ({'DJANGO_MAILER': 'sendgrid'},
                 'DJANGO_MAILER'),
                ({'DJANGO_EMAIL_HOST': ''}, 'DJANGO_EMAIL_HOST'),
                ({'DJANGO_EMAIL_PORT': 'five'},
                 'DJANGO_EMAIL_PORT'),
                ({'DJANGO_EMAIL_PORT': '70000'},
                 'DJANGO_EMAIL_PORT'),
                ({'DJANGO_EMAIL_PORT': '\u00b2'},
                 'DJANGO_EMAIL_PORT'),
                ({'DJANGO_EMAIL_USE_SSL': 'True'},
                 'DJANGO_EMAIL_USE_SSL'),
                ({'DJANGO_EMAIL_USE_TLS': 'maybe'},
                 'DJANGO_EMAIL_USE_TLS')]:
            with self.subTest(name):
                message = self.refusal(**SMTP | changes)
                self.assertIn(name, message)
                self.assertNotIn(SECRET, message)


class ErrorReportTests(SimpleTestCase):
    """Django's error pages hide the password."""

    def test_the_password_is_hidden(self):
        with override_settings(MAILERS=mailers(reader(**SMTP))):
            safe = SafeExceptionReporterFilter(
            ).get_safe_settings()
        options = safe['MAILERS']['default']['OPTIONS']
        self.assertNotEqual(options['password'], SECRET)
        self.assertEqual(options['host'], 'smtp.example.org')
