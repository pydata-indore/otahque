"""ensure_groups reports and repairs the groups (Chapter 41)."""
import io

from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase


def run(*args):
    """Run ensure_groups; return what it printed."""
    out = io.StringIO()
    call_command('ensure_groups', *args, stdout=out)
    return out.getvalue()


class EnsureGroupsTests(TestCase):
    """The groups match accounts/roles.py, or are made to."""

    def test_the_migrated_groups_match(self):
        self.assertIn('Both groups match', run('--check'))

    def test_a_changed_group_is_reported_then_fixed(self):
        admins = Group.objects.get(name='Administrators')
        admins.permissions.remove(Permission.objects.get(
            codename='view_registration'))
        admins.permissions.add(Permission.objects.get(
            codename='delete_user'))
        with self.assertRaisesMessage(CommandError,
                                      '2 difference(s)'):
            run('--check')
        out = run()
        self.assertIn('Administrators: missing '
                      'registrations.view_registration', out)
        self.assertIn('Administrators: extra '
                      'accounts.delete_user', out)
        self.assertIn('Both groups match', run('--check'))

    def test_a_missing_group_is_made(self):
        Group.objects.filter(name='Organizers').delete()
        self.assertIn('Organizers: no such group', run())
        self.assertIn('Both groups match', run('--check'))

    def test_running_twice_changes_nothing(self):
        run()
        self.assertIn('Both groups match', run())
