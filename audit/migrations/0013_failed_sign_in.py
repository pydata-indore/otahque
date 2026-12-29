import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('audit', '0012_audit_chain'),
    ]

    operations = [
        migrations.CreateModel(
            name='FailedSignIn',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True, primary_key=True,
                    serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(
                    db_index=True,
                    default=django.utils.timezone.now)),
                ('member_id', models.BigIntegerField(
                    blank=True, db_index=True, null=True)),
                ('path', models.CharField(
                    blank=True, max_length=200)),
            ],
            options={
                'verbose_name': 'failed sign-in',
                'ordering': ['-created_at', '-id'],
                'default_permissions': ['view'],
            },
        ),
    ]
