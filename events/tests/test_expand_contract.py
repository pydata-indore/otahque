"""Renaming Event.location to venue in steps (Chapter 65).

The first class moves the database one migration at a time and
checks what a release that only knows location can do on it.
"""
from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from config.helpers import save_event
from events.models import Event

# A new database starts from the squash of 0001 to 0018.
BEFORE = '0001_initial_squashed_0018_meeting_url'
EXPANDED = '0019_event_venue'
COPIED = '0020_copy_location_to_venue'


def event_at(name):
    """Move events to a migration; return Event as it was."""
    target = ('events', name)
    executor = MigrationExecutor(connection)
    executor.migrate([target])
    apps = executor.loader.project_state([target]).apps
    return apps.get_model('events', 'Event')


def old_release_adds(model, location):
    """Add an event as the release before 65 does."""
    now = timezone.now()
    return model.objects.create(
        title='Clinic', starts_at=now,
        ends_at=now + timedelta(hours=1),
        timezone='UTC', location=location, capacity=10)


class ExpandStepTests(TransactionTestCase):
    """The old release keeps working at every step."""

    # Put back the rows migrations made, as every class that
    # commits does. If one leaves this out, Django makes the
    # rows again under new ids, and the next class to put
    # them back in the same process fails (Chapter 58).
    serialized_rollback = True

    def setUp(self):
        self.old = event_at(BEFORE)

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_expanding_keeps_old_reads_and_writes(self):
        old_release_adds(self.old, 'Delhi hall')
        new = event_at(EXPANDED)
        old_release_adds(self.old, 'Room 2')
        self.assertEqual(
            list(new.objects.order_by('pk').values_list(
                'location', 'venue')),
            [('Delhi hall', ''), ('Room 2', '')])

    def test_the_data_step_copies_location(self):
        old_release_adds(self.old, 'Delhi hall')
        new = event_at(COPIED)
        self.assertEqual(new.objects.get().venue, 'Delhi hall')

    def test_an_old_write_after_the_copy_goes_stale(self):
        """Why the contract step waits for the old release."""
        event = old_release_adds(self.old, 'Delhi hall')
        new = event_at(COPIED)
        self.old.objects.filter(pk=event.pk).update(
            location='Room 2')
        saved = new.objects.get()
        self.assertEqual(saved.location, 'Room 2')
        self.assertEqual(saved.venue, 'Delhi hall')


class WriteBothTests(TestCase):
    """Today's code writes both columns."""

    def test_adding_and_editing_keep_the_two_the_same(self):
        event = save_event(location='Delhi hall')
        event.refresh_from_db()
        self.assertEqual(event.venue, 'Delhi hall')
        event.location = 'Room 2'
        event.save()
        event.location = 'Room 3'
        event.save(update_fields=['location'])
        saved = Event.objects.get(pk=event.pk)
        self.assertEqual(saved.venue, 'Room 3')
