"""Give each place its own reference (Chapter 46, 2 of 3)."""
import secrets

from django.db import migrations


def fill(apps, schema_editor):
    """Give every place that has none its own reference."""
    Registration = apps.get_model('registrations',
                                  'Registration')
    places = Registration.objects.filter(checkin_ref=None)
    for place in places.iterator():
        place.checkin_ref = secrets.token_urlsafe(16)
        place.save(update_fields=['checkin_ref'])


class Migration(migrations.Migration):

    dependencies = [
        ('registrations', '0008_checkin_ref'),
    ]

    operations = [
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
