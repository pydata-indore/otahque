"""Delete CSP reports not seen for 30 days (Chapter 59).

Usage, daily from Chapter 63's schedule:
    uv run python manage.py prune_csp_reports
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from audit.models import CspReport

KEEP = timedelta(days=30)


class Command(BaseCommand):
    """Delete each kind of report last seen too long ago."""

    help = 'Delete CSP reports not seen for 30 days.'

    def handle(self, *args, **options):
        """Delete, then say how many rows went."""
        cutoff = timezone.now() - KEEP
        deleted, _ = CspReport.objects.filter(
            last_seen__lt=cutoff).delete()
        self.stdout.write(f'Deleted {deleted} CSP reports.')
