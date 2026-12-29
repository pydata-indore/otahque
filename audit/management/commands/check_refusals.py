"""Alert on one member's refusals and failed sign-ins (66).

Refused actions and failed sign-ins on the same account are
added together, because an attack can be either.

Usage, from a scheduler or cron:
    uv run python manage.py check_refusals
"""
from collections import Counter
from datetime import timedelta

from django.core.mail import mail_admins
from django.core.management.base import (
    BaseCommand, CommandError,
)
from django.db.models import Count
from django.utils import timezone

from audit.models import AuditEvent, FailedSignIn


class Command(BaseCommand):
    """Mail the admins and fail when the limit is reached."""

    help = ('Alert when one member is refused, or fails to '
            'sign in, too often.')

    def add_arguments(self, parser):
        """Set the window in minutes and the limit."""
        parser.add_argument('--minutes', type=int, default=10)
        parser.add_argument('--limit', type=int, default=5)

    def handle(self, *args, **options):
        """Count both for each member in the window."""
        since = timezone.now() - timedelta(
            minutes=options['minutes'])
        refused = Counter(dict(
            AuditEvent.objects
            .filter(outcome=AuditEvent.Outcome.REFUSED,
                    created_at__gte=since)
            .exclude(actor=None)
            .order_by().values_list('actor_id')
            .annotate(total=Count('id'))))
        failed = Counter(dict(
            FailedSignIn.objects
            .filter(created_at__gte=since)
            .exclude(member_id=None)
            .order_by().values_list('member_id')
            .annotate(total=Count('id'))))
        busy = sorted(
            member for member, total
            in (refused + failed).items()
            if total >= options['limit'])
        if not busy:
            return
        # Ids only: no name and no email in the alert.
        lines = [f'Member {member}: {refused[member]} '
                 f'refused actions and {failed[member]} '
                 f'failed sign-ins in the last '
                 f'{options["minutes"]} minutes.'
                 for member in busy]
        mail_admins('Repeated refusals or failed sign-ins',
                    '\n'.join(lines))
        raise CommandError(
            f'{len(lines)} member(s) over the limit')
