"""Fixtures with natural keys: dump, empty, load (Chapter 41)."""
import io
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TransactionTestCase

from accounts.models import Profile, User
from events.models import Event, OrganizerAssignment
from registrations.models import Registration

# Left out: secrets (mfa), sessions, the admin's log, and
# the rows Django and migrations make for themselves.
EXCLUDE = ['mfa', 'sessions', 'admin.logentry', 'contenttypes',
           'auth.permission', 'auth.group']
MODELS = [User, Profile, Event, OrganizerAssignment,
          Registration]


def counts():
    """Count the rows of the models a fixture carries."""
    return {model.__name__: model.objects.count()
            for model in MODELS}


class FixtureRoundTripTests(TransactionTestCase):
    """seed_demo, dumpdata, flush, ensure_groups, loaddata."""

    # Put back what migrations made (the groups) afterwards.
    serialized_rollback = True

    def test_a_round_trip_keeps_every_row(self):
        call_command('seed_demo', preview=True,
                     stdout=io.StringIO())
        before = counts()
        dumped = io.StringIO()
        call_command('dumpdata', '--natural-foreign',
                     '--natural-primary', '--indent', '1',
                     *[f'--exclude={name}' for name in EXCLUDE],
                     stdout=dumped)
        self.assertNotIn('"model": "mfa.', dumped.getvalue())
        call_command('flush', '--no-input', verbosity=0)
        self.assertEqual(User.objects.count(), 0)
        call_command('ensure_groups', stdout=io.StringIO())
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'demo.json'
            fixture.write_text(dumped.getvalue(),
                               encoding='utf-8')
            call_command('loaddata', fixture, verbosity=0)
        self.assertEqual(counts(), before)
        self.assertTrue(User.objects.filter(
            groups__name='Organizers').exists())
