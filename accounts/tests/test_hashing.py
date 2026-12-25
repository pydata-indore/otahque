"""Argon2 first; older hashes upgraded (Chapter 59)."""
from django.contrib.auth.hashers import make_password
from django.test import TestCase

from accounts.tests.test_accounts import (
    PASSWORD, confirmed, sign_in,
)


class HashUpgradeTests(TestCase):
    """A member's PBKDF2 hash becomes Argon2 at sign-in."""

    def test_an_older_hash_is_rewritten_at_sign_in(self):
        sai = confirmed()
        sai.password = make_password(PASSWORD,
                                     hasher='pbkdf2_sha256')
        sai.save(update_fields=['password'])
        sign_in(self.client)
        sai.refresh_from_db()
        self.assertTrue(sai.password.startswith('argon2$'))
        self.assertIn('_auth_user_id', self.client.session)
