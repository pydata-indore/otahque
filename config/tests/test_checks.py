"""Otahque's system checks, one test each (Chapter 40)."""
import io

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from config import checks


def ids(messages):
    """Return the ids of a check's messages."""
    return [message.id for message in messages]


class TimeZoneCheckTests(SimpleTestCase):
    """otahque.E001: aware times, UTC by default."""

    def test_quiet_on_otahques_settings(self):
        self.assertEqual(checks.check_time_zone(None), [])

    @override_settings(TIME_ZONE='Asia/Kolkata')
    def test_another_default_zone(self):
        self.assertEqual(ids(checks.check_time_zone(None)),
                         ['otahque.E001'])

    @override_settings(USE_TZ=False)
    def test_naive_times(self):
        self.assertEqual(ids(checks.check_time_zone(None)),
                         ['otahque.E001'])


class DeployCheckTests(SimpleTestCase):
    """otahque.W002 to W004 describe production settings."""

    @override_settings(ADMIN_URL='admin/')
    def test_the_default_admin_address(self):
        self.assertEqual(ids(checks.check_admin_url(None)),
                         ['otahque.W002'])

    @override_settings(ADMIN_URL='staff-7f3k/')
    def test_another_admin_address(self):
        self.assertEqual(checks.check_admin_url(None), [])

    @override_settings(DEFAULT_FROM_EMAIL='webmaster@localhost')
    def test_djangos_from_address(self):
        self.assertEqual(ids(checks.check_from_email(None)),
                         ['otahque.W003'])

    @override_settings(DEFAULT_FROM_EMAIL='hi@otahque.example')
    def test_a_real_from_address(self):
        self.assertEqual(checks.check_from_email(None), [])

    # Chapter 43: links in emails.
    @override_settings(SITE_URL='http://127.0.0.1:8000')
    def test_this_computers_site_url(self):
        self.assertEqual(ids(checks.check_site_url(None)),
                         ['otahque.W004'])

    @override_settings(SITE_URL='https://otahque.tech')
    def test_a_real_site_url(self):
        self.assertEqual(checks.check_site_url(None), [])

    @override_settings(ADMIN_URL='admin/',
                       DEFAULT_FROM_EMAIL='webmaster@localhost',
                       SITE_URL='http://127.0.0.1:8000')
    def test_they_run_only_with_deploy(self):
        quiet, loud = io.StringIO(), io.StringIO()
        call_command('check', '--tag', 'otahque',
                     stdout=quiet, stderr=quiet)
        call_command('check', '--deploy', '--tag', 'otahque',
                     stdout=loud, stderr=loud)
        self.assertIn('no issues', quiet.getvalue())
        self.assertIn('otahque.W002', loud.getvalue())
        self.assertIn('otahque.W003', loud.getvalue())
        self.assertIn('otahque.W004', loud.getvalue())


class BrowsableCheckTests(SimpleTestCase):
    """otahque.W005: DRF's HTML pages stay in development."""

    JSON = 'rest_framework.renderers.JSONRenderer'

    @override_settings(DEBUG=False, REST_FRAMEWORK={
        'DEFAULT_RENDERER_CLASSES': [JSON, checks.BROWSABLE]})
    def test_browsable_pages_in_production(self):
        self.assertEqual(ids(checks.check_browsable_api(None)),
                         ['otahque.W005'])

    @override_settings(DEBUG=False, REST_FRAMEWORK={
        'DEFAULT_RENDERER_CLASSES': [JSON]})
    def test_json_only_in_production(self):
        self.assertEqual(checks.check_browsable_api(None), [])
