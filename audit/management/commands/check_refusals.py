"""Alert when one member is refused too often (66).

Usage, from a scheduler or cron:
    uv run python manage.py check_refusals
"""
from datetime import timedelta

from django.core.mail import mail_admins
from django.core.management.base import (
    BaseCommand, CommandError,
)
from django.db.models import Count
from django.utils import timezone

from audit.models import AuditEvent


class Command(BaseCommand):
    """Mail the admins and fail when the limit is reached."""

    help = 'Alert when one actor is refused too often.'

    def add_arguments(self, parser):
        """Set the window in minutes and the limit."""
        parser.add_argument('--minutes', type=int, default=10)
        parser.add_argument('--limit', type=int, default=5)

    def handle(self, *args, **options):
        """Count refusals per member in the window."""
        since = timezone.now() - timedelta(
            minutes=options['minutes'])
        busy = list(
            AuditEvent.objects
            .filter(outcome=AuditEvent.Outcome.REFUSED,
                    created_at__gte=since)
            .exclude(actor=None)
            .values('actor_id')
            .annotate(total=Count('id'))
            .filter(total__gte=options['limit']))
        if not busy:
            return
        # Ids only: no name and no email in the alert.
        lines = [f'Member {row["actor_id"]} was refused '
                 f'{row["total"]} times in the last '
                 f'{options["minutes"]} minutes.'
                 for row in busy]
        mail_admins('Repeated refusals', '\n'.join(lines))
        raise CommandError(
            f'{len(lines)} member(s) over the limit')
