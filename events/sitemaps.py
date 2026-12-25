"""What the sitemap lists (Chapter 62).

Only published events not yet over are listed: drafts,
cancelled events, and past events are left out, and so
are pages a visitor cannot open. Each entry lists its
Hindi and English addresses (alternates), so a search
engine can offer the right language. The scheme comes from
SITE_URL, as the other links do, not from the request.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone

from .models import Event

SCHEME = urlsplit(settings.SITE_URL).scheme


class EventSitemap(Sitemap):
    """Published events that have not ended."""

    changefreq = 'daily'
    priority = 0.8
    i18n = True
    alternates = True
    protocol = SCHEME

    def items(self):
        """Published events whose end is still ahead."""
        return (
            Event.objects.published()
            .filter(ends_at__gt=timezone.now())
            .order_by('starts_at', 'pk')
        )

    def location(self, event):
        """The event's page, in the active language."""
        return event.get_absolute_url()


class PageSitemap(Sitemap):
    """The front page and the events list."""

    changefreq = 'daily'
    priority = 1.0
    i18n = True
    alternates = True
    protocol = SCHEME

    def items(self):
        return ['events:home', 'events:list']

    def location(self, name):
        return reverse(name)
