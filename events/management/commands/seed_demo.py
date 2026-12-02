"""Make the same sample community on every reader's machine."""
# Chapter 41. Usage:
#     uv run python manage.py seed_demo
#     uv run python manage.py seed_demo --size large
#
# Every name comes from fixed lists, and every choice from
# random.Random(seed), so two runs with the same seed make
# the same members, events, and places. Demo members have
# addresses at demo.otahque.example and no password: they
# cannot sign in.
import random
from datetime import timedelta

from allauth.account.models import EmailAddress
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from events.models import Event

DOMAIN = 'demo.otahque.example'
NAMES = ['Aarav', 'Bea', 'Chen', 'Dara', 'Elif', 'Farah',
         'Gus', 'Hana', 'Ines', 'Jomo', 'Kai', 'Lena', 'Mo',
         'Nia', 'Omar', 'Pia', 'Quinn', 'Ravi', 'Sofia', 'Tom']
TOPICS = ['Python clinic', 'Django evening', 'Testing workshop',
          'Data meetup', 'Beginners night', 'Code review circle']
PLACES = [('Leeds Central Library', 'Europe/London'),
          ('Manchester Hub', 'Europe/London'),
          ('Pune Tech Park', 'Asia/Kolkata'),
          ('Online', 'UTC')]
# Members, events, and organizers for each size.
SIZES = {'small': (20, 6, 2), 'large': (1000, 120, 10)}


def demo_member(number, name):
    """Create one demo member with a confirmed address."""
    email = f'{name.lower()}.{number}@{DOMAIN}'
    member = User.objects.create_user(
        email, display_name=f'{name} {number}'
    )
    EmailAddress.objects.create(user=member, email=email,
                                verified=True, primary=True)
    return member


class Command(BaseCommand):
    """Create demo members, events, and places, or refuse."""

    help = 'Create the sample community used in later chapters.'

    def add_arguments(self, parser):
        """Add --size and --seed."""
        parser.add_argument('--size', choices=SIZES,
                            default='small')
        parser.add_argument('--seed', type=int, default=41)

    def handle(self, *args, size='small', seed=41, **options):
        """Refuse if demo data exists; otherwise make it."""
        if User.objects.filter(
                email__endswith=f'@{DOMAIN}').exists():
            raise CommandError('Demo data exists already.')
        members_wanted, events_wanted, organizers = SIZES[size]
        chance = random.Random(seed)
        today = timezone.now().replace(hour=18, minute=0,
                                       second=0, microsecond=0)
        with transaction.atomic():
            members = [demo_member(n, NAMES[n % len(NAMES)])
                       for n in range(1, members_wanted + 1)]
            group = Group.objects.get(name='Organizers')
            for member in members[:organizers]:
                member.groups.add(group)
            places = 0
            for n in range(events_wanted):
                location, zone = PLACES[n % len(PLACES)]
                starts = today + timedelta(
                    days=chance.randint(-60, 60))
                event = Event.objects.create(
                    title=f'{TOPICS[n % len(TOPICS)]} {n + 1}',
                    starts_at=starts,
                    ends_at=starts + timedelta(hours=2),
                    timezone=zone, location=location,
                    capacity=chance.choice([10, 20, 40]),
                    status=Event.Status.PUBLISHED,
                    registration_closes_at=starts,
                    cancellation_deadline=starts,
                )
                event.add_organizer(members[n % organizers])
                taken = chance.sample(
                    members[organizers:],
                    k=min(event.capacity - 2,
                          members_wanted - organizers),
                )
                event.registrations.bulk_create([
                    event.registrations.model(
                        event=event, member=member,
                        registered_at=starts - timedelta(
                            days=chance.randint(2, 20)),
                    )
                    for member in taken
                ])
                places += len(taken)
        self.stdout.write(
            f'Made {len(members)} members, {events_wanted} '
            f'events, and {places} places (seed {seed}).'
        )
