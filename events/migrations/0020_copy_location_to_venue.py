# Chapter 65, data step: copy the old column into the new one.
# One statement is enough here; copy a large table in batches.
from django.db import migrations
from django.db.models import F


def copy_location(apps, schema_editor):
    """Fill venue where nothing has written it yet."""
    Event = apps.get_model('events', 'Event')
    Event.objects.filter(venue='').update(venue=F('location'))


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0019_event_venue'),
    ]

    operations = [
        migrations.RunPython(copy_location,
                             migrations.RunPython.noop),
    ]
