# Chapter 65, expand: a new column beside the old one. The
# database keeps the default, so a release that does not know
# the column can still add events.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0018_meeting_url'),
    ]

    operations = [
        migrations.AddField(
            model_name='event',
            name='venue',
            field=models.CharField(
                blank=True, db_default='', editable=False,
                max_length=200),
        ),
    ]
