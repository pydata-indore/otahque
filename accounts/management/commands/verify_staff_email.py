"""Mark a staff member's email address verified (59).

Usage, after createsuperuser, by whoever runs the server:
    uv run python manage.py verify_staff_email EMAIL
"""
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    """Give one staff member a verified, primary address."""

    help = ("Mark a staff member's email address as "
            'verified, so they can set up two-factor sign-in.')

    def add_arguments(self, parser):
        """Take the staff member's email address."""
        parser.add_argument('email')

    def handle(self, *args, email, **options):
        """Find the staff member; verify their address."""
        user = get_user_model().objects.filter(
            email=email.lower(), is_staff=True,
        ).first()
        if user is None:
            raise CommandError(
                f'No staff member has the email {email}.')
        address, _ = EmailAddress.objects.get_or_create(
            user=user, email=user.email)
        address.verified = True
        address.save(update_fields=['verified'])
        address.set_as_primary()
        self.stdout.write(f'Verified {user.email}.')
