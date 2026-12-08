"""The report's numbers, against the Python reference (55)."""
import io
from datetime import UTC, datetime, timedelta

from django.core.management import call_command
from django.test import TestCase

from config.helpers import (
    TemporaryMedia, in_group, save_event,
)
from events import reference
from events.models import Event
from registrations.models import (
    CheckIn, Registration, WaitlistEntry,
)
from registrations.tests.test_registrations import verified

NOV_8 = datetime(2026, 11, 8, 18, tzinfo=UTC)


def place(event, member, came=False, undone=False, **fields):
    """Give member a place; check them in if they came."""
    fields.setdefault('registered_at',
                      event.starts_at - timedelta(days=10))
    registration = Registration.objects.create(
        event=event, member=member, **fields)
    if came:
        organizer = event.organizer_assignments.get().member
        CheckIn.objects.create(
            registration=registration,
            checked_in_at=event.starts_at,
            checked_in_by=organizer, method='code',
            undone_at=event.starts_at if undone else None,
            undone_by=organizer if undone else None,
        )
    return registration


def numbers(events, within=None):
    """with_attendance()'s numbers, shaped like reference's."""
    names = ['places', 'cancelled', 'imported', 'came',
             'waiting', 'returning', 'rate']
    return {row['pk']: {n: row[n] for n in names}
            for row in events.with_attendance(within).values(
                'pk', *names)}


class ReportData(TestCase):
    """Sam's three events, and one of Ola's before them."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.ola = in_group('ola@example.org', 'Organizers')
        cls.soni = in_group('soni@example.org',
                            'Administrators')
        cls.first = cls.event('Clinic 1', NOV_8 - timedelta(
            days=7), cls.sam)
        cls.second = cls.event('Clinic 2', NOV_8, cls.sam)
        cls.twin = cls.event('Twin clinic', NOV_8, cls.sam)
        cls.olas = cls.event('Ola meetup', NOV_8 - timedelta(
            days=14), cls.ola)
        cls.bea, cls.chen, cls.dara, cls.elif_, cls.farah, \
            cls.gus, cls.hana = [
                verified(f'{name}@example.org') for name in (
                    'bea', 'chen', 'dara', 'elif', 'farah',
                    'gus', 'hana')]
        # Bea came to all three of Sam's events.
        for event in (cls.first, cls.second, cls.twin):
            place(event, cls.bea, came=True)
        place(cls.second, cls.chen, came=True, undone=True)
        place(cls.second, cls.dara)
        place(cls.second, cls.elif_, status='cancelled',
              cancelled_at=NOV_8 - timedelta(days=2))
        place(cls.second, cls.farah, came=True,
              source='import')
        # Gus came to Sam's two events that start together.
        place(cls.second, cls.gus, came=True)
        place(cls.twin, cls.gus, came=True)
        # Hana came to Ola's event, then to Sam's first.
        place(cls.olas, cls.hana, came=True)
        place(cls.first, cls.hana, came=True)
        for member, status in ((cls.chen, 'waiting'),
                               (cls.dara, 'waiting'),
                               (cls.gus, 'left')):
            WaitlistEntry.objects.create(
                event=cls.twin, member=member, status=status)

    @classmethod
    def event(cls, title, starts, organizer):
        """Save a published event that organizer organizes."""
        event = save_event(title=title, starts_at=starts,
                           capacity=10)
        event.add_organizer(organizer)
        return event

    def sams(self):
        """Return the events Sam organizes."""
        return Event.objects.filter(
            pk__in=Event.objects.organized_by(self.sam)
            .values('pk'))


class NumberTests(ReportData):
    """Each number, as docs/design/reports.md defines it."""

    def test_one_event_counted(self):
        got = numbers(Event.objects.filter(pk=self.second.pk))
        self.assertEqual(got[self.second.pk], {
            'places': 5, 'cancelled': 1, 'imported': 1,
            'came': 3, 'waiting': 0, 'returning': 1,
            'rate': 0.6})

    def test_waiting_is_not_multiplied_by_places(self):
        got = numbers(Event.objects.filter(pk=self.twin.pk))
        self.assertEqual(got[self.twin.pk]['waiting'], 2)
        self.assertEqual(got[self.twin.pk]['places'], 2)

    def test_no_places_means_no_rate(self):
        empty = self.event('Empty', NOV_8, self.sam)
        got = numbers(Event.objects.filter(pk=empty.pk))
        self.assertIsNone(got[empty.pk]['rate'])

    def test_events_that_start_together_are_not_earlier(self):
        got = numbers(Event.objects.filter(pk=self.twin.pk))
        # Bea came to Clinic 1 first; Gus only to the twins.
        self.assertEqual(got[self.twin.pk]['returning'], 1)

    def test_returning_counts_only_the_readers_events(self):
        first = self.first.pk
        mine = numbers(Event.objects.filter(pk=first),
                       within=self.sams())
        everyone = numbers(Event.objects.filter(pk=first))
        self.assertEqual(mine[first]['returning'], 0)
        self.assertEqual(everyone[first]['returning'], 1)

    def test_equal_to_the_python_reference(self):
        events = Event.objects.all()
        within = set(self.sams().values_list('pk', flat=True))
        self.assertEqual(numbers(events),
                         reference.attendance(events))
        self.assertEqual(
            numbers(events, self.sams()),
            reference.attendance(events, within))


class SeedTests(TemporaryMedia, TestCase):
    """On the large seed, every event equals the reference."""

    def test_the_seed_equals_the_reference(self):
        call_command('seed_demo', size='large', preview=True,
                     stdout=io.StringIO())
        events = Event.objects.exclude(status='draft')
        organizer = events.first().organizer_assignments.get(
        ).member
        own = events.filter(pk__in=Event.objects.organized_by(
            organizer).values('pk'))
        within = set(own.values_list('pk', flat=True))
        self.assertEqual(numbers(events),
                         reference.attendance(events))
        self.assertEqual(numbers(own, own),
                         reference.attendance(own, within))


class VisitTests(ReportData):
    """Visit numbers from a window (Chapter 55)."""

    def test_visit_numbers_equal_the_python_reference(self):
        places = Registration.objects.filter(
            event__in=self.sams())
        got = dict(places.with_visits().values_list(
            'pk', 'visit'))
        self.assertEqual(got, reference.visits(places))
        bea = places.filter(member=self.bea).with_visits()
        self.assertEqual(
            [(p.event.title, p.visit) for p in bea.order_by(
                'visit')],
            [('Clinic 1', 1), ('Clinic 2', 2),
             ('Twin clinic', 3)])
