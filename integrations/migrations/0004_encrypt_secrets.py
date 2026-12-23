"""Encrypt webhook secrets, in wider columns (59)."""
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import migrations, models

import config.fields
import integrations.models


def keys():
    """Return the keys in settings, as Otahque uses them."""
    return MultiFernet(
        [Fernet(key) for key in settings.ENCRYPTION_KEYS])


def change_each(apps, change):
    """Pass both secrets of each endpoint through change."""
    Endpoint = apps.get_model('integrations',
                              'WebhookEndpoint')
    for endpoint in Endpoint.objects.all():
        for name in ('secret', 'previous_secret'):
            value = getattr(endpoint, name)
            if value:
                setattr(endpoint, name,
                        change(value.encode()).decode())
        endpoint.save(update_fields=['secret',
                                     'previous_secret'])


def encrypt(apps, schema_editor):
    """Encrypt the secrets stored as text before 59."""
    change_each(apps, keys().encrypt)


def decrypt(apps, schema_editor):
    """Store them as text again, if this is undone."""
    change_each(apps, keys().decrypt)


class Migration(migrations.Migration):
    """Widen the columns, encrypt, then use the new field.

    In the middle step the fields are still plain text
    fields, so the function reads and writes the column
    exactly as it is.
    """

    dependencies = [
        ('integrations', '0003_test_message'),
    ]

    operations = [
        migrations.AlterField(
            model_name='webhookendpoint',
            name='secret',
            field=models.CharField(
                default=integrations.models.new_secret,
                max_length=200),
        ),
        migrations.AlterField(
            model_name='webhookendpoint',
            name='previous_secret',
            field=models.CharField(blank=True,
                                   max_length=200),
        ),
        migrations.RunPython(encrypt, decrypt),
        migrations.AlterField(
            model_name='webhookendpoint',
            name='secret',
            field=config.fields.EncryptedCharField(
                default=integrations.models.new_secret,
                max_length=200),
        ),
        migrations.AlterField(
            model_name='webhookendpoint',
            name='previous_secret',
            field=config.fields.EncryptedCharField(
                blank=True, max_length=200),
        ),
    ]
