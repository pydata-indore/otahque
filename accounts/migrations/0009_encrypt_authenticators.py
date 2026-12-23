"""Encrypt the two-factor secrets stored before 59."""
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import migrations

# What each kind of authenticator keeps secret (allauth
# 65.22): the app's secret, and the recovery codes' seed.
SECRET_FIELDS = {'totp': ['secret'], 'recovery_codes': ['seed']}


def keys():
    """Return the keys in settings, as Otahque uses them."""
    return MultiFernet(
        [Fernet(key) for key in settings.ENCRYPTION_KEYS])


def change_each(apps, change):
    """Pass each stored secret through change; save it."""
    Authenticator = apps.get_model('mfa', 'Authenticator')
    for authenticator in Authenticator.objects.all():
        data = authenticator.data
        for name in SECRET_FIELDS.get(authenticator.type, []):
            data[name] = change(data[name].encode()).decode()
        authenticator.save(update_fields=['data'])


def encrypt(apps, schema_editor):
    """Encrypt the secrets stored before Chapter 59."""
    change_each(apps, keys().encrypt)


def decrypt(apps, schema_editor):
    """Store them as text again, if this is undone."""
    change_each(apps, keys().decrypt)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0008_opt_out'),
        ('mfa', '0003_authenticator_type_uniq'),
    ]

    operations = [
        migrations.RunPython(encrypt, decrypt),
    ]
