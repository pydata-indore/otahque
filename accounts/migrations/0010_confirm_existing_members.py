"""Confirm the addresses members signed up with (59)."""
from django.db import migrations


def confirm(apps, schema_editor):
    """Mark the addresses members signed up with confirmed.

    Chapter 27 decided that when verification becomes
    mandatory, members who joined while it was optional
    keep their access. Only each member's own sign-up
    address is marked; accounts with no address row, such
    as createsuperuser's, are left to otahque.W007.
    """
    EmailAddress = apps.get_model('account', 'EmailAddress')
    for address in EmailAddress.objects.filter(
            verified=False).select_related('user'):
        if address.email == address.user.email:
            address.verified = True
            address.save(update_fields=['verified'])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0009_encrypt_authenticators'),
        ('account', '0009_emailaddress_unique_primary_email'),
    ]

    operations = [
        migrations.RunPython(confirm, migrations.RunPython.noop),
    ]
