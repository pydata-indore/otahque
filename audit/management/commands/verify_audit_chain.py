"""Walk the audit hash chain and report the first broken row.

Usage:
    uv run python manage.py verify_audit_chain
"""
from django.core.management.base import (
    BaseCommand, CommandError,
)

from audit.chain import verify


class Command(BaseCommand):
    """Print OK, or name the first row that is wrong."""

    help = 'Walk the audit hash chain.'

    def handle(self, *args, **options):
        """Exit with an error when a row fails to match."""
        checked, bad = verify()
        if bad is None:
            self.stdout.write(f'OK: {checked} rows in the chain')
            return
        raise CommandError(
            f'broken at row {bad} after {checked} rows checked')
