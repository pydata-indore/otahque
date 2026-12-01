"""seed_demo makes the same community each time (Chapter 41)."""
import io

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction
from django.test import TestCase

from accounts.models import User
from events.models import Event
from registrations.models import Registration


def seeded(seed=41):
    """Seed in a transaction, describe what was made, undo it."""
    with transaction.atomic():
        call_command('seed_demo', seed=seed,
                     stdout=io.StringIO())
        made = (
            sorted(User.objects.values_list('email', flat=True)),
            sorted(Event.objects.values_list('title',
                                             'capacity')),
            sorted(Registration.objects.values_list(
                'event__title', 'member__email')),
        )
        transaction.set_rollback(True)
    return made


class SeedDemoTests(TestCase):
    """Small by default; deterministic; never twice."""

    def test_the_same_data_twice(self):
        first, second = seeded(), seeded()
        self.assertEqual(first, second)
        members, events, places = first
        self.assertEqual((len(members), len(events)), (20, 6))
        self.assertTrue(places)

    def test_another_seed_gives_other_places(self):
        self.assertNotEqual(seeded(41)[2], seeded(7)[2])

    def test_it_refuses_to_run_twice(self):
        call_command('seed_demo', stdout=io.StringIO())
        with self.assertRaisesMessage(CommandError,
                                      'Demo data exists'):
            call_command('seed_demo', stdout=io.StringIO())

    def test_demo_members_cannot_sign_in(self):
        call_command('seed_demo', stdout=io.StringIO())
        member = User.objects.filter(
            email__endswith='@demo.otahque.example').first()
        self.assertFalse(member.has_usable_password())
