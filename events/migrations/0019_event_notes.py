# Chapter 65: a second 0019, as from a teammate's branch;
# 0021 joins the two.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0018_meeting_url'),
    ]

    operations = [
        migrations.AddField(
            model_name='event',
            name='notes',
            field=models.TextField(
                blank=True, db_default='', editable=False),
        ),
    ]
