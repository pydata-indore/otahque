"""Promotion and check-in at the same moment (Chapter 46).

PostgreSQL only, like Chapter 33's RaceTests: each test
commits its rows, so other threads see them.
"""
from datetime import timedelta
from unittest import mock

from django.test import TransactionTestCase, skipUnlessDBFeature
from django.utils import timezone

from audit.models import AuditEvent
from events.models import Event
from registrations.models import CheckIn, Registration

from .test_registrations import at_once, soon, verified


@skipUnlessDBFeature('has_select_for_update')
class PromotionRaceTests(TransactionTestCase):
    """Cancels, a promotion, and a new registration at once."""

    # Put back the rows migrations made, as every class that
    # commits does. If one leaves this out, Django makes the
    # rows again under new ids, and the next class to put
    # them back in the same process fails (Chapter 58).
    serialized_rollback = True

    def test_two_cancels_and_a_newcomer(self):
        now = timezone.now()
        event = soon(capacity=2)
        raj = event.register(verified('raj@example.org'), now)
        ana = event.register(verified('ana@example.org'), now)
        sai = verified('sai@example.org')
        soni = verified('soni@example.org')
        event.join_waitlist(sai, now)
        event.join_waitlist(soni, now)
        newcomer = verified('new@example.org')

        def cancel(place):
            return lambda: Registration.objects.get(
                pk=place.pk).cancel(now)

        def register():
            fresh = Event.objects.get(pk=event.pk)
            fresh.register(newcomer, now)
            return 'place'

        with mock.patch('events.models.LOCK_TIMEOUT', '30s'):
            outcomes = at_once(cancel(raj), cancel(ana),
                               register)
        # Each freed place went straight to a waiting member,
        # under the lock, so the newcomer always found it full.
        self.assertEqual(outcomes, [True, True, ['full']])
        self.assertEqual(event.places_taken(), 2)
        for member in (sai, soni):
            self.assertEqual(
                event.registrations.active().filter(
                    member=member).count(), 1)


@skipUnlessDBFeature('has_select_for_update')
class ScanRaceTests(TransactionTestCase):
    """Two organizers scan one code at the same moment."""

    # As in PromotionRaceTests.
    serialized_rollback = True

    def test_two_scans_check_in_once(self):
        starts = timezone.now() + timedelta(hours=1)
        event = soon(starts_at=starts,
                     ends_at=starts + timedelta(hours=2),
                     registration_closes_at=starts,
                     cancellation_deadline=starts)
        # check_in() records who did it; the permission check
        # is the view's. A plain member keeps this test free of
        # the permissions a serialized_rollback test empties.
        sam = verified('sam@example.org')
        place = event.register(verified('sai@example.org'),
                               timezone.now())

        def scan():
            fresh = Registration.objects.get(pk=place.pk)
            fresh.check_in(sam, 'code', timezone.now())
            return 'checked in'

        outcomes = at_once(scan, scan)
        self.assertCountEqual(outcomes, ['checked in',
                                         ['already_checked_in']])
        self.assertEqual(CheckIn.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.filter(
            action='check_in').count(), 1)
