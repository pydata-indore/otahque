"""Remove audit rows past their period (Chapter 66).

Dry run unless --apply is given. CSP reports keep their own
command, prune_csp_reports (Chapter 59), so they are not here.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from audit.models import AuditEvent

AUDIT_KEEP = timedelta(days=730)


class Command(BaseCommand):
    """Count or delete audit rows older than two years."""

    help = ('Remove audit rows past their period. '
            'Dry run unless --apply.')

    def add_arguments(self, parser):
        """Add --apply; without it the command only counts."""
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        """Count, or delete, rows created before the cutoff."""
        cutoff = timezone.now() - AUDIT_KEEP
        old = AuditEvent.objects.filter(created_at__lt=cutoff)
        if options['apply']:
            deleted, _ = old.delete()
            self.stdout.write(f'audit: deleted {deleted}')
        else:
            self.stdout.write(
                f'audit: would delete {old.count()}')
