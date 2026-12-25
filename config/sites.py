"""The Sites framework follows SITE_URL (Chapter 62).

Django's sites app keeps one row that names the domain of
the site. allauth and the sitemap read it. Otahque sets
that row from SITE_URL after every migrate, so the two
cannot drift apart silently; config/checks.py warns when a
release finds them apart anyway.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sites.models import Site


def site_domain():
    """Return the host of SITE_URL, for the Site row."""
    return urlsplit(settings.SITE_URL).netloc


def sync_site(using='default', **kwargs):
    """Set the Site row from SITE_URL; create it if missing.

    Connected to post_migrate (config/apps.py), so every
    migrate, and every test database, starts with the
    right domain. Accepts the signal's keyword arguments.
    """
    Site.objects.db_manager(using).update_or_create(
        pk=settings.SITE_ID,
        defaults={'domain': site_domain(), 'name': 'Otahque'},
    )
