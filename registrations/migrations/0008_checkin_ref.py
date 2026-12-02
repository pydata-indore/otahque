"""Add checkin_ref, empty for now (Chapter 46, 1 of 3).

A unique field cannot be added in one step to a table
that has rows: its default is worked out once, so every
row would get the same value. Django's documentation
adds it empty, fills it, then makes it unique.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('registrations', '0007_waitlist'),
    ]

    operations = [
        migrations.AddField(
            model_name='registration',
            name='checkin_ref',
            field=models.CharField(max_length=32, null=True),
        ),
    ]
