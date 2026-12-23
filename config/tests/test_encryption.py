"""Secrets stored encrypted, and keys replaced (Chapter 59)."""
import io

from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal import auth as totp
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test import (
    SimpleTestCase, TestCase, override_settings,
)

from config.encryption import decrypt, encrypt
from config.helpers import in_group
from integrations.tests.helpers import endpoint

NEW_KEY = Fernet.generate_key().decode()


def stored_secret(hook):
    """Return the secret column of hook, as the table has it."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT secret FROM '
                       'integrations_webhookendpoint '
                       'WHERE id = %s', [hook.pk])
        return cursor.fetchone()[0]


class EncryptionTests(SimpleTestCase):
    """Fernet tokens, through config.encryption."""

    def test_a_token_reads_back_but_is_not_the_text(self):
        token = encrypt('whsec_abc')
        self.assertNotIn('whsec_abc', token)
        self.assertEqual(decrypt(token), 'whsec_abc')

    def test_the_same_text_never_gives_the_same_token(self):
        self.assertNotEqual(encrypt('a'), encrypt('a'))

    def test_a_changed_token_is_refused(self):
        token = encrypt('whsec_abc')
        changed = token[:-2] + ('A' if token[-2] != 'A'
                                else 'B') + token[-1]
        with self.assertRaises(InvalidToken):
            decrypt(changed)

    def test_a_new_first_key_still_reads_old_tokens(self):
        old = encrypt('whsec_abc')
        keys = [NEW_KEY, *settings.ENCRYPTION_KEYS]
        with override_settings(ENCRYPTION_KEYS=keys):
            self.assertEqual(decrypt(old), 'whsec_abc')
        with override_settings(ENCRYPTION_KEYS=[NEW_KEY]):
            with self.assertRaises(InvalidToken):
                decrypt(old)


class StoredSecretTests(TestCase):
    """What the tables hold, and rotate_encryption_key."""

    def test_the_webhook_column_holds_a_token(self):
        hook = endpoint()
        stored = stored_secret(hook)
        self.assertTrue(hook.secret.startswith('whsec_'))
        self.assertFalse(stored.startswith('whsec_'))
        self.assertEqual(decrypt(stored), hook.secret)

    def test_rotation_moves_every_secret_to_the_new_key(self):
        hook = endpoint()
        hook.rotate()  # a previous secret too
        hook.refresh_from_db()
        sai = in_group('sai@example.org', 'Organizers')
        secret = totp.generate_totp_secret()
        totp.TOTP.activate(sai, secret)
        keys = [NEW_KEY, *settings.ENCRYPTION_KEYS]
        with override_settings(ENCRYPTION_KEYS=keys):
            out = io.StringIO()
            call_command('rotate_encryption_key', stdout=out)
        self.assertIn('1 authenticator secrets, 1 webhook',
                      out.getvalue())
        # The old key can now go: the new one reads all.
        with override_settings(ENCRYPTION_KEYS=[NEW_KEY]):
            again = type(hook).objects.get(pk=hook.pk)
            self.assertEqual(
                again.secrets_now(),
                [hook.secret, hook.previous_secret])
            app = Authenticator.objects.get(user=sai)
            self.assertEqual(decrypt(app.data['secret']),
                             secret)
