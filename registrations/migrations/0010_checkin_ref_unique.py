"""Make checkin_ref unique and required (Chapter 46, 3 of 3)."""
from django.db import migrations, models

import registrations.models


class Migration(migrations.Migration):

    dependencies = [
        ('registrations', '0009_fill_checkin_ref'),
    ]

    operations = [
        migrations.AlterField(
            model_name='registration',
            name='checkin_ref',
            field=models.CharField(
                default=registrations.models.new_ref,
                max_length=32, unique=True,
            ),
        ),
    ]
