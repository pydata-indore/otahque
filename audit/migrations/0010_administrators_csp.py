"""Administrators may read CSP reports (Chapter 59)."""
from django.contrib.auth.management import create_permissions
from django.db import migrations

APP, CODENAME = 'audit', 'view_cspreport'


def grant(apps, schema_editor):
    """Let Administrators read CSP reports."""
    # A new model's permissions are made after the last
    # migration, so make them first, as integrations 0002
    # does.
    config = apps.get_app_config(APP)
    config.models_module = True
    create_permissions(config, apps=apps, verbosity=0)
    config.models_module = None
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    group = Group.objects.filter(name='Administrators')
    if group.exists():
        group.get().permissions.add(Permission.objects.get(
            content_type__app_label=APP, codename=CODENAME,
        ))


def revoke(apps, schema_editor):
    """Take the permission away again."""
    Group = apps.get_model('auth', 'Group')
    for group in Group.objects.filter(name='Administrators'):
        group.permissions.remove(*group.permissions.filter(
            content_type__app_label=APP, codename=CODENAME,
        ))


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0010_confirm_existing_members'),
        ('audit', '0009_csp_reports'),
    ]

    operations = [
        migrations.RunPython(grant, revoke),
    ]
