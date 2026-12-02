"""Registration.check_in() and CheckIn.undo() (Chapter 46)."""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from audit.models import AuditEvent
from config.helpers import in_group
from registrations.models import CheckIn, Registration

from .test_registrations import soon, verified


def tonight(**changes):
    """Create a clinic starting in an hour: check-in is open."""
    starts = timezone.now() + timedelta(hours=1)
    return soon(**{
        'starts_at': starts,
        'ends_at': starts + timedelta(hours=2),
        'registration_closes_at': starts,
        'cancellation_deadline': starts,
    } | changes)


class CheckInRuleTests(TestCase):
    """Registration.check_in() and CheckIn.undo()."""

    @classmethod
    def setUpTestData(cls):
        cls.event = tonight()
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.sai = verified('sai@example.org')
        cls.place = cls.event.register(cls.sai, timezone.now())

    @skipUnlessDBFeature('has_select_for_update')
    def test_an_undo_locks_the_event_first(self):
        checkin = self.check_in()
        with CaptureQueriesContext(connection) as queries:
            checkin.undo(self.sam, timezone.now())
        locks = [q['sql'] for q in queries
                 if 'FOR UPDATE' in q['sql']]
        self.assertIn('FROM "events_event"', locks[0])

    @skipUnlessDBFeature('has_select_for_update')
    def test_the_events_row_is_locked_first(self):
        with CaptureQueriesContext(connection) as queries:
            self.check_in()
        locks = [q['sql'] for q in queries
                 if 'FOR UPDATE' in q['sql']]
        self.assertIn('FROM "events_event"', locks[0])

    def check_in(self, at=None):
        """Check Sai in, as Sam, by name."""
        return self.place.check_in(self.sam, 'name',
                                   at or timezone.now())

    def test_a_check_in_is_kept_and_recorded(self):
        checkin = self.check_in()
        self.assertEqual(checkin.checked_in_by, self.sam)
        self.assertTrue(AuditEvent.objects.filter(
            action='check_in', target_id=self.place.pk,
            outcome='allowed').exists())

    def test_twice_is_refused(self):
        self.check_in()
        with self.assertRaises(ValidationError) as caught:
            self.check_in()
        self.assertEqual(caught.exception.code,
                         'already_checked_in')

    def test_undo_then_again_one_row_three_records(self):
        self.check_in().undo(self.sam, timezone.now())
        self.check_in()
        self.assertEqual(CheckIn.objects.count(), 1)
        self.assertTrue(CheckIn.objects.get().is_current())
        actions = AuditEvent.objects.filter(
            target_id=self.place.pk,
            action__in=['check_in', 'undo_check_in'],
        ).order_by('pk').values_list('action', flat=True)
        self.assertEqual(list(actions), [
            'check_in', 'undo_check_in', 'check_in'])

    def test_outside_the_window_is_refused(self):
        late = self.event.ends_at
        with self.assertRaises(ValidationError) as caught:
            self.check_in(at=late)
        self.assertEqual(caught.exception.code,
                         'checkin_closed')

    def test_a_cancelled_place_is_refused(self):
        Registration.objects.filter(pk=self.place.pk).update(
            status='cancelled', cancelled_at=timezone.now())
        with self.assertRaises(ValidationError) as caught:
            self.check_in()
        self.assertEqual(caught.exception.code, 'not_held')
