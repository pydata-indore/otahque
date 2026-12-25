# Chapter 65: the two branches after 0018 become one again.
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0019_event_notes'),
        ('events', '0020_copy_location_to_venue'),
    ]

    operations = []
