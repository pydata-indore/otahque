"""Remove audit rows and failed sign-ins past their period.

Dry run unless --apply is given. CSP reports keep their own
command, prune_csp_reports (Chapter 59), so they are not here.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from audit.models import AuditEvent, FailedSignIn

AUDIT_KEEP = timedelta(days=730)
SIGN_IN_KEEP = timedelta(days=30)


class Command(BaseCommand):
    """Count or delete the rows past their period."""

    help = ('Remove audit rows after two years, and failed '
            'sign-ins after 30 days. '
            'Dry run unless --apply.')

    def add_arguments(self, parser):
        """Add --apply; without it the command only counts."""
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        """Count, or delete, the rows of each kind."""
        for name, model, keep in [
                ('audit', AuditEvent, AUDIT_KEEP),
                ('failed sign-ins', FailedSignIn,
                 SIGN_IN_KEEP)]:
            old = model.objects.filter(
                created_at__lt=timezone.now() - keep)
            if options['apply']:
                deleted, _ = old.delete()
                self.stdout.write(f'{name}: deleted {deleted}')
            else:
                self.stdout.write(
                    f'{name}: would delete {old.count()}')
