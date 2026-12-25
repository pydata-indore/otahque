"""The Sites framework follows SITE_URL (Chapter 62).

SITE_URL is the one address of the site. The Site row is set
from it after every migrate, a deploy check warns when the
two drift apart, and the Sites admin page is read-only.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.core.checks import run_checks
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from config.helpers import staff_sign_in
from config.sites import sync_site

User = get_user_model()


def expected_domain():
    """Return the host of SITE_URL, for the Site row."""
    return urlsplit(settings.SITE_URL).netloc


class SiteRowTests(TestCase):
    """The row follows SITE_URL, and drift is put right."""

    def test_the_settings_name_site_one(self):
        self.assertEqual(settings.SITE_ID, 1)
        self.assertIn(
            'django.contrib.sites', settings.INSTALLED_APPS
        )

    def test_the_row_matches_site_url_after_migrate(self):
        call_command('migrate', verbosity=0)
        site = Site.objects.get(pk=settings.SITE_ID)
        self.assertEqual(site.domain, expected_domain())

    def test_sync_puts_back_a_drifted_row(self):
        Site.objects.filter(pk=settings.SITE_ID).update(
            domain='wrong.example.org'
        )
        sync_site()
        site = Site.objects.get(pk=settings.SITE_ID)
        self.assertEqual(site.domain, expected_domain())


class DeployCheckTests(TestCase):
    """otahque.W008 names a Site row unlike SITE_URL."""

    def test_no_warning_when_they_agree(self):
        sync_site()
        found = [
            e.id
            for e in run_checks(
                databases=['default'],
                include_deployment_checks=True,
            )
        ]
        self.assertNotIn('otahque.W008', found)

    def test_a_drifted_row_is_reported(self):
        Site.objects.filter(pk=settings.SITE_ID).update(
            domain='wrong.example.org'
        )
        found = [
            e.id
            for e in run_checks(
                databases=['default'],
                include_deployment_checks=True,
            )
        ]
        self.assertIn('otahque.W008', found)

    def test_no_database_no_site_check(self):
        """Without a named database, the check does not read."""
        Site.objects.filter(pk=settings.SITE_ID).update(
            domain='wrong.example.org'
        )
        found = [
            e.id
            for e in run_checks(include_deployment_checks=True)
        ]
        self.assertNotIn('otahque.W008', found)


class ReadOnlySiteAdminTests(TestCase):
    """The Sites page shows the row; nobody edits it."""

    def setUp(self):
        self.staff = staff_sign_in(
            self.client,
            User.objects.create_superuser(
                'admin@example.org',
                'a-long-test-password-1',
                display_name='Admin',
            ),
        )

    def test_the_page_shows_the_row(self):
        response = self.client.get(
            reverse('admin:sites_site_changelist')
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, expected_domain())

    def test_a_change_is_refused(self):
        site = Site.objects.get(pk=settings.SITE_ID)
        response = self.client.post(
            reverse('admin:sites_site_change', args=[site.pk]),
            {'domain': 'evil.example.org', 'name': 'x'},
        )
        self.assertEqual(response.status_code, 403)
        site.refresh_from_db()
        self.assertEqual(site.domain, expected_domain())
