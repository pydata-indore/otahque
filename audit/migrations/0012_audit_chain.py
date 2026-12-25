from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('audit', '0011_close_account_action'),
    ]

    operations = [
        migrations.AddField(
            model_name='auditevent',
            name='previous_hash',
            field=models.CharField(
                blank=True, default='', editable=False,
                max_length=64),
        ),
        migrations.AddField(
            model_name='auditevent',
            name='row_hash',
            field=models.CharField(
                blank=True, default='', editable=False,
                max_length=64),
        ),
    ]
