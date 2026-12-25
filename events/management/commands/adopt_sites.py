"""Give an older database the Sites app (Chapter 62)."""
# allauth's first migration depends on the Sites app once it
# is installed. A database migrated before Chapter 62 has
# allauth's tables but not that one, so migrate stops with
# InconsistentMigrationHistory. This adds what a new database
# gets, and records it; members, events, and places are not
# touched.
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder

ALLAUTH = ('socialaccount', '0001_initial')
SITES = ('0001_initial', '0002_alter_domain_unique')


class Command(BaseCommand):
    """Run it before migrate; a second run changes nothing."""

    help = 'Add the Sites tables to a database made without them.'

    def handle(self, *args, **options):
        """Create the two tables, unless migrate will."""
        recorder = MigrationRecorder(connection)
        applied = recorder.applied_migrations()
        if (ALLAUTH not in applied
                or ('sites', SITES[0]) in applied):
            self.stdout.write('Nothing to do.')
            return
        # The models as the migrations make them, so each
        # column is the one a new database has.
        state = MigrationLoader(None).project_state(
            [ALLAUTH, ('sites', SITES[-1])])
        site = state.apps.get_model('sites', 'Site')
        app = state.apps.get_model('socialaccount', 'SocialApp')
        with transaction.atomic():
            with connection.schema_editor() as editor:
                editor.create_model(site)
                editor.create_model(app.sites.through)
            for name in SITES:
                recorder.record_applied('sites', name)
        self.stdout.write('Added the Sites tables.')
