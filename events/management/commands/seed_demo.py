"""Make the same sample community on every reader's machine."""
# Chapter 41. Usage:
#     uv run python manage.py seed_demo
#     uv run python manage.py seed_demo --size large
#     uv run python manage.py seed_demo --size measure
#
# Every name comes from fixed lists, and every choice from
# random.Random(seed), so two runs with the same seed make
# the same members, events, and places. Demo members have
# addresses at demo.otahque.example. They sign in with the
# password in OTAHQUE_DEMO_PASSWORD, never printed; without
# it they cannot sign in (#151).
#
# It runs only with DEBUG on, or with --preview on a
# nonproduction preview, such as the Zerops one (#145).
#
# Chapter 55: large and measure also make what reports need
# (events/management/history.py): check-ins, some undone,
# cancelled and imported places, waitlists, drafts, and
# cancelled events. measure (about 20,000 events) is for
# Chapters 56 and 57's timings only; no test uses it.
import random
from datetime import timedelta
from pathlib import Path

from allauth.account.models import EmailAddress
from decouple import config
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from events.management.history import History
from events.models import Event
from live import groups as live
from registrations.models import Registration

DOMAIN = 'demo.otahque.example'
NAMES = ['Aarav', 'Bea', 'Chen', 'Dara', 'Elif', 'Farah',
         'Gus', 'Hana', 'Ines', 'Jomo', 'Kai', 'Lena', 'Mo',
         'Nia', 'Omar', 'Pia', 'Quinn', 'Ravi', 'Sofia', 'Tom']
TOPICS = ['Python clinic', 'Django evening', 'Testing workshop',
          'Data meetup', 'Community picnic',
          'Code review circle']
# Place, time zone, and format: all three formats shown.
PLACES = [('Leeds Central Library', 'Europe/London',
           Event.Format.IN_PERSON),
          ('Manchester Hub', 'Europe/London',
           Event.Format.IN_PERSON),
          ('Pune Tech Park', 'Asia/Kolkata',
           Event.Format.HYBRID),
          ('Online', 'UTC', Event.Format.ONLINE)]
# Members, events, organizers, and the first and last day,
# counted from today, that events start on, for each size.
# small's events are all ahead, for the preview (#151);
# reports need events that have ended (Chapter 55).
SIZES = {'small': (20, 6, 2, 5, 60),
         'large': (1000, 120, 10, -60, 60),
         'measure': (4000, 20000, 50, -720, 720)}
COVERS = {
    'Python clinic': 'community-meetup.jpg',
    'Django evening': 'community-meetup.jpg',
    'Testing workshop': 'data-workshop.jpg',
    'Data meetup': 'data-workshop.jpg',
    'Community picnic': 'garden-gathering.jpg',
    'Code review circle': 'community-meetup.jpg',
}


def demo_member(number, name):
    """Create one demo member with a confirmed address."""
    email = f'{name.lower()}.{number}@{DOMAIN}'
    member = User.objects.create_user(
        email, display_name=f'{name} {number}'
    )
    EmailAddress.objects.create(user=member, email=email,
                                verified=True, primary=True)
    return member


def attach_demo_cover(event, topic):
    """Copy one fictional cover into the event's media file."""
    folder = Path(__file__).resolve().parents[2]
    name = COVERS[topic]
    with (folder / 'demo_covers' / name).open('rb') as image:
        event.cover.save(name, File(image), save=True)


class Command(BaseCommand):
    """Create demo members, events, and places, or refuse."""

    help = 'Create the sample community used in later chapters.'

    def add_arguments(self, parser):
        """Add --size, --seed, and --preview."""
        parser.add_argument('--size', choices=SIZES,
                            default='small')
        parser.add_argument('--seed', type=int, default=41)
        parser.add_argument(
            '--preview', action='store_true',
            help='A nonproduction preview: run with DEBUG off.')

    def handle(self, *args, size='small', seed=41,
               preview=False, **options):
        """Refuse if demo data exists; otherwise make it."""
        if not (settings.DEBUG or preview):
            raise CommandError(
                'seed_demo runs only with DEBUG=True, or with '
                '--preview on a nonproduction preview.')
        if User.objects.filter(
                email__endswith=f'@{DOMAIN}').exists():
            raise CommandError('Demo data exists already.')
        (members_wanted, events_wanted, organizers, first,
         last) = SIZES[size]
        chance = random.Random(seed)
        today = timezone.now().replace(hour=18, minute=0,
                                       second=0, microsecond=0)
        # Its own random numbers, so small stays as it was.
        history = (History(seed, today) if size != 'small'
                   else None)
        # Chapter 56: no live messages; nobody is watching.
        with live.silent(), transaction.atomic():
            members = [demo_member(n, NAMES[n % len(NAMES)])
                       for n in range(1, members_wanted + 1)]
            group = Group.objects.get(name='Organizers')
            for member in members[:organizers]:
                member.groups.add(group)
            places = 0
            made_ids = []
            for n in range(events_wanted):
                location, zone, way = PLACES[n % len(PLACES)]
                starts = today + timedelta(
                    days=chance.randint(first, last))
                topic = TOPICS[n % len(TOPICS)]
                facts = {'title': f'{topic} {n + 1}',
                         'status': Event.Status.PUBLISHED}
                if history:
                    facts = history.event_facts(n)
                event = Event.objects.create(
                    **facts,
                    starts_at=starts,
                    ends_at=starts + timedelta(hours=2),
                    timezone=zone, location=location,
                    format=way,
                    capacity=chance.choice([10, 20, 40]),
                    registration_closes_at=starts,
                    cancellation_deadline=starts,
                )
                organizer = members[n % organizers]
                event.add_organizer(organizer)
                # 20,000 copies of a picture would only slow
                # the timings measure is for.
                if size != 'measure':
                    attach_demo_cover(event, topic)
                made_ids.append(event.pk)
                if event.status == Event.Status.DRAFT:
                    continue
                full = history and history.is_full()
                taken = chance.sample(
                    members[organizers:],
                    k=min(event.capacity - (0 if full else 2),
                          members_wanted - organizers),
                )
                rows = []
                for i, member in enumerate(taken):
                    registered = starts - timedelta(
                        days=chance.randint(2, 20))
                    if n == 0 and i == 0 and starts > today:
                        registered = today - timedelta(days=2)
                    rows.append(event.registrations.model(
                        event=event, member=member,
                        registered_at=registered,
                    ))
                if history:
                    history.shape(rows, full)
                saved = event.registrations.bulk_create(rows)
                places += len(saved)
                if history:
                    history.add(event, saved, organizer,
                                members[organizers:], full)
            # After the loop, so its choices, and so its events,
            # are the same as before these were added (#151).
            made = events_wanted + more_states(
                chance, today, members[0], events_wanted,
                made_ids)
            password = config('OTAHQUE_DEMO_PASSWORD',
                              default='')
            if password:
                # One hash for them all; never printed.
                User.objects.filter(
                    email__endswith=f'@{DOMAIN}').update(
                    password=make_password(password))
        self.stdout.write(
            f'Made {len(members)} members, {made} events, and '
            f'{places} places (seed {seed}).'
        )
        self.stdout.write(
            'Demo members sign in with OTAHQUE_DEMO_PASSWORD.'
            if password else 'Demo members cannot sign in: '
            'set OTAHQUE_DEMO_PASSWORD to let them.')
        if history:
            self.stdout.write(history.summary())


def more_states(chance, today, organizer, count, made):
    """Add a draft, a cancelled event, and cancelled places.

    made holds the ids of the events this run made.

    Return how many events it made. Up to two places are
    given back, so lists show both kinds.
    """
    for status, days in ((Event.Status.DRAFT, 14),
                         (Event.Status.CANCELLED, 21)):
        starts = today + timedelta(days=days)
        count += 1
        event = Event.objects.create(
            title=f'{TOPICS[count % len(TOPICS)]} {count}',
            starts_at=starts,
            ends_at=starts + timedelta(hours=2),
            timezone='Europe/London', location=PLACES[0][0],
            capacity=20, status=status,
            registration_closes_at=starts,
            cancellation_deadline=starts,
        )
        event.add_organizer(organizer)
    # Places given back: only demo members' places on the
    # events this run made, never anyone else's. On the
    # latest such event with places registered by now (by
    # start, then id, so a tie cannot change the choice),
    # each is cancelled between its registration and the
    # earlier of now and the start: a sample place may be
    # dated after today.
    now = timezone.now()
    for event in Event.objects.filter(
            pk__in=made, status=Event.Status.PUBLISHED,
    ).order_by('-starts_at', 'pk'):
        # Only an active place, at an event nobody waits for:
        # a freed place would go to the waitlist (Chapter 46).
        if event.waitlist.exists():
            continue
        places = list(event.registrations.filter(
            registered_at__lt=now,
            status=Registration.Status.ACTIVE,
            member__email__endswith=f'@{DOMAIN}',
        ).order_by('pk'))
        if places:
            break
    else:
        places = []
    for place in chance.sample(places, k=min(2, len(places))):
        end = min(now, place.event.starts_at)
        Registration.objects.filter(pk=place.pk).update(
            status=Registration.Status.CANCELLED,
            cancelled_at=place.registered_at
            + (end - place.registered_at) / 2)
    return 2
