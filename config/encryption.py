"""Encrypt the secrets Otahque must read back (Chapter 59).

Fernet, from the cryptography package: AES with a check
that the text was not changed. MultiFernet takes several
keys: it encrypts with the first and decrypts with any,
which is what lets a key be replaced.
"""
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


def keys():
    """Return a MultiFernet with the keys in settings."""
    return MultiFernet(
        [Fernet(key) for key in settings.ENCRYPTION_KEYS])


def encrypt(text):
    """Return text encrypted with the first key."""
    return keys().encrypt(text.encode()).decode()


def decrypt(token):
    """Return the text in token, encrypted with any key."""
    return keys().decrypt(token.encode()).decode()


def rotate(token):
    """Return token encrypted again with the first key."""
    return keys().rotate(token.encode()).decode()
