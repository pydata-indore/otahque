"""Encrypt every stored secret again with the first key (59).

Usage, after putting a new key first in
OTAHQUE_ENCRYPTION_KEYS (docs/runbooks/encryption-keys.md):
    uv run python manage.py rotate_encryption_key
"""
from allauth.mfa.models import Authenticator
from django.core.management.base import BaseCommand
from django.db import transaction

from config.encryption import rotate
from integrations.models import WebhookEndpoint

# What each kind of authenticator keeps secret (allauth
# 65.22), as in accounts/migrations/0009.
SECRET_FIELDS = {'totp': ['secret'], 'recovery_codes': ['seed']}


class Command(BaseCommand):
    """Read each secret with any key; store it with the first."""

    help = ('Encrypt stored secrets again with the first key '
            'in OTAHQUE_ENCRYPTION_KEYS.')

    @transaction.atomic
    def handle(self, *args, **options):
        """Rotate authenticators, then webhook endpoints."""
        authenticators = Authenticator.objects.filter(
            type__in=SECRET_FIELDS).select_for_update()
        for authenticator in authenticators:
            data = authenticator.data
            for name in SECRET_FIELDS[authenticator.type]:
                data[name] = rotate(data[name])
            authenticator.save(update_fields=['data'])
        endpoints = WebhookEndpoint.objects.select_for_update()
        for endpoint in endpoints:
            # Reading decrypts with any key; saving encrypts
            # with the first.
            endpoint.save(update_fields=['secret',
                                         'previous_secret'])
        self.stdout.write(
            f'Encrypted again: {len(authenticators)} '
            f'authenticator secrets, {len(endpoints)} webhook '
            'endpoints.')
