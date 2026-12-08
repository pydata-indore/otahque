"""The history seed_demo adds for reports (Chapter 55)."""
# What happened around each event: places cancelled or
# imported, members checked in (a few undone), waitlists at
# full events. It draws from its own random.Random, so the
# small seed, which never uses it, stays as Chapter 41 made
# it, and two runs with the same seed still agree.
import random
from datetime import timedelta

from events.models import Event
from registrations.models import (
    CheckIn, Registration, WaitlistEntry,
)

KINDS = ['Python clinic', 'Django evening', 'Testing workshop',
         'Data meetup', 'Beginners night', 'Code review circle',
         'Café coding morning', 'Résumé review for developers',
         'Python for data teams', 'Async Python deep dive',
         'Naïve Bayes from scratch', 'Accessibility clinic',
         'Pune Python meetup', 'PostgreSQL for Django users',
         'पायथन कार्यशाला']
ABOUT = ['Bring a laptop with Python installed.',
         'Beginners are paired with a mentor for the evening.',
         'Short talks, then questions over tea and coffee.',
         'We work through real code review comments.',
         'Learn to read a query plan, one line at a time.',
         'We meet at the café on the ground floor.',
         'Bring your CV or résumé for friendly feedback.',
         'No experience needed: we start from the beginning.']
Source, Status = Registration.Source, Registration.Status


class History:
    """Decide and record what happened, event by event."""

    def __init__(self, seed, today):
        self.chance = random.Random(seed + 55)
        # 18:00 today: events before it have ended, whatever
        # the time the seed runs.
        self.today = today
        self.counts = dict.fromkeys(
            ['check-ins', 'undone', 'cancelled', 'imported',
             'waiting', 'drafts', 'cancelled events'], 0)

    def event_facts(self, n):
        """Title, description, and status of event n."""
        status = Event.Status.PUBLISHED
        if n % 60 == 7:
            status = Event.Status.DRAFT
            self.counts['drafts'] += 1
        elif n % 60 == 13:
            status = Event.Status.CANCELLED
            self.counts['cancelled events'] += 1
        kind = self.chance.choice(KINDS)
        return {'title': f'{kind} {n + 1}',
                'description': ' '.join(
                    self.chance.sample(ABOUT, 2)),
                'status': status}

    def is_full(self):
        """Whether the next event fills every place."""
        return self.chance.random() < 0.25

    def shape(self, places, full):
        """Mark a few places imported, and some cancelled.

        A full event keeps every place, so its waitlist
        still has nothing to move into.
        """
        for place in places:
            roll = self.chance.random()
            if roll < 0.05:
                place.source = Source.IMPORT
                self.counts['imported'] += 1
            elif not full and roll < 0.13:
                place.status = Status.CANCELLED
                place.cancelled_at = (place.registered_at
                                      + timedelta(days=1))
                self.counts['cancelled'] += 1

    def add(self, event, places, organizer, members, full):
        """Check members in at ended events; fill waitlists."""
        if event.status == Event.Status.CANCELLED:
            return
        if event.ends_at <= self.today:
            self.check_in(event, places, organizer)
        elif full:
            self.waitlist(event, places, members)

    def check_in(self, event, places, organizer):
        """Most members came; a few check-ins were undone."""
        rows = []
        for place in places:
            if (place.status != Status.ACTIVE
                    or self.chance.random() >= 0.8):
                continue
            came = event.starts_at + timedelta(
                minutes=self.chance.randint(-20, 40))
            row = CheckIn(registration=place,
                          checked_in_at=came,
                          checked_in_by=organizer,
                          method=CheckIn.Method.CODE)
            if self.chance.random() < 0.07:
                row.undone_at = came + timedelta(minutes=3)
                row.undone_by = organizer
                self.counts['undone'] += 1
            rows.append(row)
        CheckIn.objects.bulk_create(rows)
        self.counts['check-ins'] += len(rows)

    def waitlist(self, event, places, members):
        """Put a few members on a full event's waitlist."""
        holders = {place.member_id for place in places}
        others = [member for member in
                  self.chance.sample(members, 12)
                  if member.pk not in holders]
        wanted = self.chance.randint(2, 6)
        WaitlistEntry.objects.bulk_create([
            WaitlistEntry(event=event, member=member,
                          joined_at=event.starts_at
                          - timedelta(days=1, minutes=n))
            for n, member in enumerate(others[:wanted])
        ])
        self.counts['waiting'] += len(others[:wanted])

    def summary(self):
        """One line on what was added, for the command."""
        c = self.counts
        return (f"With {c['check-ins']} check-ins "
                f"({c['undone']} undone), {c['cancelled']} "
                f"cancelled and {c['imported']} imported "
                f"places, {c['waiting']} on waitlists, "
                f"{c['drafts']} drafts, and "
                f"{c['cancelled events']} cancelled events.")
