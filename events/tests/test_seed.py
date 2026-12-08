"""seed_demo makes the same community each time (Chapter 41)."""
import io
import os
from datetime import timedelta
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import User
from config.helpers import TemporaryMedia
from events.models import Event
from registrations.models import (
    CheckIn, Registration, WaitlistEntry,
)
from registrations.tests.test_registrations import (
    soon, verified,
)

PASSWORD = 'not-a-real-demo-password-41'


def seeded(seed=41):
    """Seed in a transaction, describe what was made, undo it."""
    with transaction.atomic():
        call_command('seed_demo', seed=seed, preview=True,
                     stdout=io.StringIO())
        made = (
            sorted(User.objects.values_list('email', flat=True)),
            sorted(Event.objects.values_list('title', 'status',
                                             'capacity')),
            sorted(Registration.objects.values_list(
                'event__title', 'member__email', 'status')),
        )
        transaction.set_rollback(True)
    return made


def seed(**options):
    """Run seed_demo; return what it printed."""
    out = io.StringIO()
    call_command('seed_demo', stdout=out, **options)
    return out.getvalue()


class SeedDemoTests(TestCase):
    """Small by default; deterministic; never twice."""

    def test_the_same_data_twice(self):
        first, second = seeded(), seeded()
        self.assertEqual(first, second)
        members, events, places = first
        self.assertEqual((len(members), len(events)), (20, 8))
        self.assertTrue(places)

    def test_another_seed_gives_other_places(self):
        self.assertNotEqual(seeded(41)[2], seeded(7)[2])

    def test_it_refuses_to_run_twice(self):
        seed(preview=True)
        with self.assertRaisesMessage(CommandError,
                                      'Demo data exists'):
            seed(preview=True)

    @mock.patch.dict(os.environ, {'OTAHQUE_DEMO_PASSWORD': ''})
    def test_without_a_password_members_cannot_sign_in(self):
        seed(preview=True)
        member = User.objects.filter(
            email__endswith='@demo.otahque.example').first()
        self.assertFalse(member.has_usable_password())

    def test_the_seed_sends_nothing_live(self):
        # Chapter 56: no message waits for the commit.
        with self.captureOnCommitCallbacks() as waiting:
            seed(preview=True)
        self.assertEqual(len(waiting), 0)


class ReportHistoryTests(TemporaryMedia, TestCase):
    """large adds the history reports need (Chapter 55)."""

    def test_small_has_no_history(self):
        seed(preview=True)
        self.assertFalse(CheckIn.objects.exists())
        self.assertFalse(WaitlistEntry.objects.exists())

    def test_large_has_what_reports_need(self):
        # Chapter 55: check-ins, some undone, cancelled and
        # imported places, waitlists, drafts, cancellations.
        out = seed(size='large', preview=True)
        self.assertIn(
            'Made 1000 members, 122 events, and 2806 places',
            out)
        self.assertIn('With 1171 check-ins (70 undone), 158 '
                      'cancelled and 127 imported places, 51 '
                      'on waitlists, 2 drafts, and 2 cancelled '
                      'events.', out)


class DemoStatesTests(TestCase):
    """Every state a showcase needs, within each capacity."""

    @classmethod
    def setUpTestData(cls):
        seed(preview=True)

    def test_a_draft_and_a_cancelled_event(self):
        statuses = set(Event.objects.values_list('status',
                                                 flat=True))
        self.assertEqual(statuses,
                         {'draft', 'published', 'cancelled'})

    def test_active_and_cancelled_places(self):
        statuses = set(Registration.objects.values_list(
            'status', flat=True))
        self.assertEqual(statuses, {'active', 'cancelled'})

    def test_no_place_is_cancelled_in_the_future(self):
        now = timezone.now()
        for place in Registration.objects.filter(
                status='cancelled'):
            with self.subTest(place.pk):
                self.assertLessEqual(place.cancelled_at, now)
                self.assertGreaterEqual(place.cancelled_at,
                                        place.registered_at)

    def test_no_event_holds_more_than_it_has(self):
        for event in Event.objects.all():
            with self.subTest(event.title):
                self.assertLessEqual(event.places_taken(),
                                     event.capacity)


class SafetyTests(TestCase):
    """Only where it belongs, and the password never shown."""

    def test_real_members_places_are_left_alone(self):
        # A real event, later than every demo one, with a
        # place taken before now.
        starts = timezone.now() + timedelta(days=90)
        event = soon(starts_at=starts,
                     ends_at=starts + timedelta(hours=2),
                     registration_closes_at=starts,
                     cancellation_deadline=starts)
        place = event.register(verified('sai@example.org'),
                               timezone.now())
        seed(preview=True)
        place.refresh_from_db()
        self.assertEqual(place.status, 'active')

    @override_settings(DEBUG=False)
    def test_refused_with_debug_off(self):
        with self.assertRaisesMessage(CommandError, 'DEBUG'):
            seed()
        self.assertFalse(Event.objects.exists())

    @override_settings(DEBUG=True)
    def test_allowed_with_debug_on(self):
        seed()
        self.assertTrue(Event.objects.exists())

    @mock.patch.dict(os.environ,
                     {'OTAHQUE_DEMO_PASSWORD': PASSWORD})
    def test_the_password_signs_in_and_is_never_shown(self):
        out = seed(preview=True)
        self.assertNotIn(PASSWORD, out)
        member = User.objects.filter(
            email__endswith='@demo.otahque.example').first()
        self.assertTrue(member.check_password(PASSWORD))
