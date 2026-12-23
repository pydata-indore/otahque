"""Otahque's changes to allauth: sign-up and two-factor."""
from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from disposable_email_domains import blocklist
from django import forms
from django.conf import settings

from config import encryption

DISPOSABLE = 'Please use a permanent email address.'


class AccountAdapter(DefaultAccountAdapter):
    """Otahque's choices inside allauth's sign-up."""

    def clean_email(self, email):
        """Refuse disposable domains unless allowed.

        The allowed domains are compared in lower case and
        without spaces, whatever the operator typed.
        """
        email = super().clean_email(email)
        domain = email.rsplit('@', 1)[-1].lower()
        allowed = {
            name.strip().lower()
            for name in settings.EMAIL_DOMAINS_ALLOWED
        }
        if domain in blocklist and domain not in allowed:
            raise forms.ValidationError(DISPOSABLE)
        return email


class MFAAdapter(DefaultMFAAdapter):
    """Store two-factor secrets encrypted (Chapter 59).

    allauth passes each authenticator secret and recovery
    code seed through these two methods; its defaults
    return the text unchanged.
    """

    def encrypt(self, text):
        """Encrypt a secret before allauth stores it."""
        return encryption.encrypt(text)

    def decrypt(self, encrypted_text):
        """Decrypt a secret allauth has read."""
        return encryption.decrypt(encrypted_text)
