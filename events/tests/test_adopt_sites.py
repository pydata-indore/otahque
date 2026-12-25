"""A database made before Chapter 62 gains the Sites app."""
from io import StringIO

from allauth.socialaccount.models import SocialApp
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.db import connection
from django.db.migrations.exceptions import (
    InconsistentMigrationHistory,
)
from django.db.migrations.recorder import MigrationRecorder
from django.test import TestCase


def run():
    """Run the command; return what it says."""
    said = StringIO()
    call_command('adopt_sites', stdout=said)
    return said.getvalue().strip()


def columns():
    """Return each column of the two tables, and its type."""
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT table_name, column_name, data_type, '
            'is_nullable, is_identity '
            'FROM information_schema.columns '
            'WHERE table_name IN (%s, %s) ORDER BY 1, 2',
            [Site._meta.db_table,
             SocialApp.sites.through._meta.db_table])
        return cursor.fetchall()


class AdoptSitesTests(TestCase):
    """The command adds the tables once, and only then."""

    def make_old(self):
        """Take the Sites app out, as before Chapter 62."""
        with connection.schema_editor() as editor:
            editor.delete_model(SocialApp.sites.through)
            editor.delete_model(Site)
        recorder = MigrationRecorder(connection)
        recorder.migration_qs.filter(app='sites').delete()

    def test_a_new_database_is_left_alone(self):
        self.assertEqual(run(), 'Nothing to do.')

    def test_an_old_database_can_be_migrated_again(self):
        new = columns()
        self.make_old()
        with self.assertRaises(InconsistentMigrationHistory):
            call_command('migrate', verbosity=0)
        self.assertEqual(run(), 'Added the Sites tables.')
        self.assertEqual(columns(), new)
        call_command('migrate', verbosity=0)
        self.assertTrue(Site.objects.filter(pk=1).exists())
        self.assertEqual(run(), 'Nothing to do.')
