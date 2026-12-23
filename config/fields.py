"""Otahque's own model fields (Chapter 59)."""
from django.db import models

from config.encryption import decrypt, encrypt


class EncryptedCharField(models.CharField):
    """Text that Python reads plainly and the table encrypted.

    Each save encrypts again with a new random start, so
    the same text never gives the same column value: never
    filter or order on this field. max_length is for the
    stored token, which is longer than the text. dumpdata
    writes the plain text, so treat a dump as a secret.
    """

    def from_db_value(self, value, expression, connection):
        """Decrypt a value read from the database."""
        if not value:
            return value
        return decrypt(value)

    def get_prep_value(self, value):
        """Encrypt a value on its way to the database."""
        value = super().get_prep_value(value)
        if not value:
            return value
        return encrypt(value)
