"""Models for Otahque's events."""
import re
from collections import namedtuple
from datetime import timedelta
from zoneinfo import ZoneInfo, available_timezones

from allauth.account.utils import has_verified_email
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.postgres.indexes import GinIndex, OpClass
from django.contrib.postgres.search import (
    SearchHeadline, SearchQuery, SearchRank, SearchVector,
    SearchVectorField, TrigramWordSimilarity,
)
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import (
    IntegrityError, OperationalError, connection, models,
    transaction,
)
from django.db.models.functions import Cast, Coalesce, NullIf
from django.forms.models import model_to_dict
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from audit.models import AuditEvent, record
from live import groups as live

from .images import cover_name, delete_later, gallery_name


def validate_timezone_name(value):
    """Refuse names missing from the time-zone database."""
    if value not in available_timezones():
        raise ValidationError(
            '%(value)s is not a known time zone.',
            code='unknown_timezone',
            params={'value': value},
        )


CAPACITY_MESSAGE = 'Capacity must be more than 0.'
GALLERY_LIMIT = 12
GALLERY_FULL = ('This gallery has 12 photos, the most it can '
                'hold. Remove one first.')
# Reminders an organizer may choose, in hours before the
# start (Chapter 44); new events have one, a day before.
REMINDER_CHOICES = [(168, '7 days before'),
                    (24, '24 hours before'),
                    (2, '2 hours before')]


def validate_https_link(value):
    """Refuse a meeting link that is not https (Chapter 62)."""
    if value and not value.startswith('https://'):
        raise ValidationError(
            'Use an https address, starting https://.'
        )


def default_reminders():
    """Return the reminders a new event starts with."""
    return [24]


# When check-in opens before the start, and closes after
# the end (Chapter 46); the organizer picks one of each.
CHECKIN_OPENS = [(timedelta(minutes=30), '30 minutes before'),
                 (timedelta(hours=1), '1 hour before'),
                 (timedelta(hours=2), '2 hours before'),
                 (timedelta(hours=4), '4 hours before'),
                 (timedelta(days=1), '1 day before')]
CHECKIN_CLOSES = [(timedelta(0), 'At the end'),
                  (timedelta(hours=1), '1 hour after the end')]

# Announcements per event in any 24 hours (Chapter 43).
ANNOUNCE_LIMIT = 3
ANNOUNCE_FULL = ('This event has sent 3 announcements in the '
                 'last 24 hours, the most it may. Try later.')
ORGANIZERS = 'Organizers'
ADDED = AuditEvent.Action.ADD_ORGANIZER
REMOVED = AuditEvent.Action.REMOVE_ORGANIZER
REFUSED = AuditEvent.Outcome.REFUSED

# Why a member cannot register, by code (Chapter 31).
# Chapter 61: marked lazily, so each is translated when it
# is shown, in the language of that page.
REASONS = {
    'not_published': _('This event is not open for '
                       'registration.'),
    'not_open': _('Registration has not opened yet.'),
    'closed': _('Registration has closed.'),
    'full': _('This event is full.'),
    'already_registered': _('You already have a place.'),
    'unverified': _('Confirm your email address to '
                    'register.'),
    'phone_missing': _('This event asks for your phone '
                       'number.'),
    'busy': _('Otahque is busy. Please try again.'),
    'answers_needed': _('This event asks a few questions '
                        'first.'),
    'started': _('This event has started.'),
    # The waitlist (Chapter 46).
    'already_waiting': _('You are already on the '
                         'waitlist.'),
    'not_full': _('Places are left: register instead.'),
}

# Profile facts an event may ask for (Chapter 38).
FACTS = ['company', 'college', 'website']

# One check that publishing makes: whether it is met, what
# the editor's checklist says when it is and when it is
# not, and the field where an organizer puts it right.
Check = namedtuple('Check', 'met done todo field')

# The refusals an import ignores (Chapter 41, D41.3).
WINDOW = ('not_open', 'closed')

# How long a request waits for an event row that another
# request has locked, before Otahque says it is busy.
LOCK_TIMEOUT = '3s'
# PostgreSQL's error code for "lock not available".
LOCK_NOT_AVAILABLE = '55P03'


def refusal(codes):
    """Return one ValidationError naming every reason."""
    return ValidationError([
        ValidationError(REASONS[code], code=code)
        for code in codes
    ])


def phone_of(member):
    """Return member's phone number, or '' if none."""
    # A member made outside sign-up may have no Profile.
    profile = getattr(member, 'profile', None)
    return profile.phone if profile else ''


def fact_of(member, name):
    """Return one of member's profile facts, or ''."""
    profile = getattr(member, 'profile', None)
    return getattr(profile, name) if profile else ''


def moved(moment, by):
    """Return moment moved by a timedelta; None stays."""
    return None if moment is None else moment + by


def initials(name):
    """Return up to two capital letters for a name."""
    words = name.split()[:2]
    return ''.join(word[0] for word in words).upper()


def organizer_problem(member):
    """Return why member cannot organize events, or None."""
    if not member.is_active:
        return 'This member’s account is not active.'
    if not member.groups.filter(name=ORGANIZERS).exists():
        return ('Only members of the Organizers group can '
                'organize events.')
    return None


class StaleEdit(Exception):
    """The event changed after the editor read it (33, 48)."""


class Edit:
    """What Event.edit() did, or, in a dry run, would do."""

    def __init__(self, event, changed, promoted, emails):
        """Keep the event and the edit's effects."""
        self.event = event
        self.changed = changed
        self.promoted = promoted
        self.emails = emails


class EventQuerySet(models.QuerySet):
    """Named questions about events."""

    def published(self):
        """Return the events that visitors may see."""
        return self.filter(status=Event.Status.PUBLISHED)

    def upcoming(self, now):
        """Return events not yet ended at now, soonest first."""
        return self.filter(ends_at__gt=now).order_by(
            'starts_at', 'id'
        )

    def past(self, now):
        """Return events ended by now, the latest first."""
        return self.filter(ends_at__lte=now).order_by(
            '-ends_at', '-id'
        )

    def showing(self, parts, now):
        """Return the ticked parts; none ticked is all.

        parts holds 'ongoing', 'upcoming', or 'past'.
        """
        wanted = models.Q()
        if 'ongoing' in parts:
            wanted |= models.Q(starts_at__lte=now,
                               ends_at__gt=now)
        if 'upcoming' in parts:
            wanted |= models.Q(starts_at__gt=now)
        if 'past' in parts:
            wanted |= models.Q(ends_at__lte=now)
        return self.filter(wanted)

    def matching(self, words):
        """Return events whose title or place holds words.

        For My events' search box, which lists drafts too;
        icontains ignores case. The public list ranks its
        results with search() instead (Chapter 56).
        """
        return self.filter(models.Q(title__icontains=words)
                           | models.Q(location__icontains=words))

    def in_list_order(self, now, ranked=False):
        """Order not-ended soonest first, then ended latest.

        over is 0 or 1; soon and late hold a time only in
        their own group, so each sort key orders one group.
        ranked puts the best search match first within each
        group (Chapter 56); time then breaks ties.
        """
        ended = models.Q(ends_at__lte=now)
        best = [models.F('rank').desc()] if ranked else []
        return self.annotate(
            over=models.Case(
                models.When(ended, then=1), default=0
            ),
            soon=models.Case(models.When(
                ~ended, then=models.F('starts_at'))),
            late=models.Case(models.When(
                ended, then=models.F('ends_at'))),
        ).order_by(
            'over',
            *best,
            models.F('soon').asc(nulls_last=True),
            models.F('late').desc(nulls_last=True),
            'id',
        )

    def organized_by(self, user):
        """Return the events user organizes now, drafts first."""
        draft_first = models.Case(
            models.When(status=Event.Status.DRAFT, then=0),
            models.When(
                status=Event.Status.PUBLISHED, then=1
            ),
            default=2,
        )
        return self.filter(
            organizer_assignments__member=user,
            organizer_assignments__revoked_at__isnull=True,
        ).annotate(
            rank=draft_first
        ).order_by('rank', 'starts_at', 'id')

    def organized_parts(self, parts, now):
        """Return my events in the ticked parts; none is all.

        parts holds 'draft', 'published', 'cancelled', or
        'past'; an ended event counts only as past.
        """
        ended = models.Q(ends_at__lte=now)
        wanted = models.Q()
        for status in ('draft', 'published', 'cancelled'):
            if status in parts:
                wanted |= models.Q(status=status) & ~ended
        if 'past' in parts:
            wanted |= ended
        return self.filter(wanted)

    def part_counts(self, now):
        """Return how many events each part holds, in one query.

        The parts are counted as organized_parts() reads
        them; 'all' is every event.
        """
        ended = models.Q(ends_at__lte=now)
        counts = {
            status: models.Count('id', distinct=True,
                                 filter=models.Q(status=status)
                                 & ~ended)
            for status in ('draft', 'published', 'cancelled')
        }
        return self.aggregate(
            all=models.Count('id', distinct=True),
            past=models.Count('id', distinct=True, filter=ended),
            **counts,
        )

    def with_places(self):
        """Add places_left: capacity minus active places.

        A subquery per event (Chapter 56), so nothing is
        grouped and PostgreSQL counts only the rows it shows.
        """
        from registrations.models import Registration
        taken = per_event(Registration.objects.active())
        return self.annotate(
            places_left=models.F('capacity') - taken
        )

    def search(self, words):
        """Events whose words match, with rank and headline.

        websearch reads words as a search box does: quotes
        for a phrase, or, and -word to leave a word out;
        any other text is just words, never an error.
        rank reads the stored column, F('search'), and uses
        cover density, which a -word does not flatten.
        headline is the title with each match between
        MARK and UNMARK, for the marked filter to show.
        """
        query = SearchQuery(words, config=SEARCH_CONFIG,
                            search_type='websearch')
        return self.filter(search=query).annotate(
            rank=SearchRank(models.F('search'), query,
                            cover_density=True),
            headline=SearchHeadline(
                'title', query, config=SEARCH_CONFIG,
                start_sel=MARK, stop_sel=UNMARK,
                highlight_all=True,
            ),
        )

    def close_to(self, words):
        """Events with a title word like words, closest first.

        For a misspelling such as "pythn", which full text
        cannot match; word similarity compares the words
        with the closest part of each title.
        """
        return self.alias(
            likeness=TrigramWordSimilarity(words, 'title'),
        ).filter(title__trigram_word_similar=words).order_by(
            '-likeness', 'starts_at', 'id',
        )

    def with_attendance(self, within=None):
        """Add the report's numbers (Chapter 55).

        places, cancelled, imported, came, waiting,
        returning, and rate, as docs/design/reports.md
        defines them; within goes to came_back(). Each
        count is its own subquery, so nothing is grouped.
        """
        from registrations.models import (
            Registration, WaitlistEntry,
        )
        places = Registration.objects.all()
        return self.annotate(
            places=per_event(places.active()),
            cancelled=per_event(places.filter(
                status=Registration.Status.CANCELLED)),
            imported=per_event(places.active().filter(
                source=Registration.Source.IMPORT)),
            came=per_event(places.came()),
            waiting=per_event(WaitlistEntry.objects.waiting()),
            returning=per_event(places.came_back(within)),
        ).annotate(
            rate=Cast('came', models.FloatField())
            / NullIf('places', 0),
        )


# Chapter 56: a text search configuration made by
# migration 0015: simple's words, with accents removed.
SEARCH_CONFIG = 'otahque_search'
# Around each match in a search headline; marked turns
# them into <mark> after escaping the title.
MARK, UNMARK = '\x02', '\x03'


def per_event(rows):
    """Count rows for each event, as one small subquery.

    In a grouped query, Django groups by every subquery
    too, and PostgreSQL then runs each once per joined row;
    alone, each runs once per event (Chapter 55).
    """
    counted = rows.filter(
        event=models.OuterRef('pk'),
    ).order_by().values('event').annotate(
        # Rows, not ids: an index alone can answer (56).
        n=models.Count('*'),
    ).values('n')
    return Coalesce(models.Subquery(counted), 0)


class Event(models.Model):
    """A proposed Otahque event, from the Chapter 15 ERD."""

    class Status(models.TextChoices):
        """Where an event is: draft, published, or cancelled."""

        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        CANCELLED = 'cancelled', 'Cancelled'

    class Format(models.TextChoices):
        """How people take part: in the room, online, both."""

        IN_PERSON = 'in_person', _('In person')
        ONLINE = 'online', _('Online')
        HYBRID = 'hybrid', _('Hybrid')

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(
        max_length=64, validators=[validate_timezone_name]
    )
    location = models.CharField(max_length=200)
    # Chapter 65: location is being renamed to venue, one
    # release at a time. save() writes both; pages, the API,
    # and search still read location.
    venue = models.CharField(
        max_length=200, blank=True, db_default='',
        editable=False)
    # Chapter 65: from the second branch; nothing uses it.
    notes = models.TextField(
        blank=True, db_default='', editable=False)
    format = models.CharField(
        max_length=10,
        choices=Format,
        default=Format.IN_PERSON,
    )
    meeting_url = models.URLField(
        'meeting link',
        max_length=200, blank=True,
        validators=[validate_https_link],
        help_text='For an online or hybrid event. Only members '
                  'with a place, and the organizers, see it.',
    )
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=Status,
        default=Status.DRAFT,
    )
    registration_opens_at = models.DateTimeField(
        'registration opens', null=True, blank=True,
        help_text='Blank: when the event is published.',
    )
    registration_closes_at = models.DateTimeField(
        'registration closes', null=True, blank=True,
        help_text='Needed to publish; by the start.',
    )
    cancellation_deadline = models.DateTimeField(
        null=True, blank=True,
        help_text='Needed to publish; by the start. Later '
                  'cancellations count as late.',
    )
    # Counts saves of the edit page and the admin, so a
    # save from an out-of-date page is refused (Chapter 33).
    version = models.PositiveIntegerField(
        default=1, editable=False
    )
    phone_required = models.BooleanField(
        'ask for a phone number', default=False,
    )
    asks_company = models.BooleanField(
        'ask for their company', default=False
    )
    asks_college = models.BooleanField(
        'ask for their college', default=False
    )
    asks_website = models.BooleanField(
        'ask for their website', default=False
    )
    # Chapter 44: hours before the start when holders are
    # reminded, from REMINDER_CHOICES.
    reminders = models.JSONField(default=default_reminders,
                                 blank=True)
    # Chapter 42: the picture at the top of the event page,
    # always a copy Otahque made (events/images.py).
    cover = models.ImageField(upload_to=cover_name, blank=True)
    # Chapter 46: when organizers may check members in.
    checkin_opens = models.DurationField(
        'check-in opens', choices=CHECKIN_OPENS,
        default=timedelta(hours=2),
    )
    checkin_closes = models.DurationField(
        'check-in closes', choices=CHECKIN_CLOSES,
        default=timedelta(0),
    )

    # Chapter 56: the words search looks in, weighted A for
    # the title and B for the rest. PostgreSQL keeps the
    # column up to date whenever the row is saved.
    search = models.GeneratedField(
        expression=(
            SearchVector('title', weight='A',
                         config=SEARCH_CONFIG)
            + SearchVector('description', 'location',
                           weight='B', config=SEARCH_CONFIG)
        ),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ['starts_at']
        indexes = [
            GinIndex(fields=['search'], name='event_search'),
            GinIndex(OpClass('title', name='gin_trgm_ops'),
                     name='event_title_trgm'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0),
                name='event_capacity_gt_0',
                violation_error_message=CAPACITY_MESSAGE,
            ),
            models.CheckConstraint(
                condition=models.Q(
                    ends_at__gt=models.F('starts_at')
                ),
                name='event_ends_after_start',
                violation_error_message=(
                    'An event must end after it starts.'
                ),
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[
                    'draft', 'published', 'cancelled',
                ]),
                name='event_status_valid',
                violation_error_message=(
                    'Status must be draft, published, '
                    'or cancelled.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(registration_opens_at=None)
                    | models.Q(registration_closes_at=None)
                    | models.Q(registration_opens_at__lt=(
                        models.F('registration_closes_at')
                    ))
                ),
                name='event_opens_before_closes',
                violation_error_message=(
                    'Registration must open before it '
                    'closes.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(registration_closes_at=None)
                    | models.Q(registration_closes_at__lte=(
                        models.F('starts_at')
                    ))
                ),
                name='event_closes_by_start',
                violation_error_message=(
                    'Registration must close by the start.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(cancellation_deadline=None)
                    | models.Q(cancellation_deadline__lte=(
                        models.F('starts_at')
                    ))
                ),
                name='event_deadline_by_start',
                violation_error_message=(
                    'The cancellation deadline must be by '
                    'the start.'
                ),
            ),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        """Return the address of the event's own page."""
        return reverse('events:detail', args=[self.pk])

    def add_organizer(self, member):
        """Make member a current organizer of this event.

        Since Chapter 54, the member's open pages check
        their access again once this commits.
        """
        assignment = self.organizer_assignments.create(
            member=member
        )
        live.access_changed(member.pk)
        return assignment

    def has_organizer(self, user):
        """Return True for an active, current organizer."""
        if not (user.is_authenticated and user.is_active):
            return False
        return self.organizer_assignments.filter(
            member=user, revoked_at__isnull=True
        ).exists()

    def grant_organizer(self, member, by):
        """Make member an organizer at by's request.

        Otherwise raise ValidationError. Both are recorded.
        """
        problem = organizer_problem(member)
        if problem:
            record(by, ADDED, self, REFUSED,
                   member=member.pk)
            raise ValidationError(problem)
        already = ValidationError(
            'This member already organizes this event.'
        )
        if self.has_organizer(member):
            raise already
        try:
            with transaction.atomic():
                # The member's row is locked, as leaving the
                # Organizers group locks it: a grant and a
                # removal take turns, and the group is read
                # again here, after any removal.
                member = type(member).objects.select_for_update(
                    no_key=True).get(pk=member.pk)
                problem = organizer_problem(member)
                if problem:
                    raise ValidationError(problem)
                assignment = self.add_organizer(member)
                record(by, ADDED, self, member=member.pk)
        except IntegrityError:
            # Another request added them first; the database
            # rule refused this one.
            raise already from None
        return assignment

    def is_visible_to(self, user):
        """Return whether user may see this event.

        Published and cancelled: everyone. A draft:
        organizers and holders of view_event.
        """
        if self.status != self.Status.DRAFT:
            return True
        if user.has_perm('events.view_event'):
            return True
        return self.has_organizer(user)

    def organizer_people(self):
        """List current organizers: name, photo, initials."""
        rows = self.organizer_assignments.filter(
            revoked_at__isnull=True
        ).values_list('member__display_name',
                      'member__profile__photo')
        return [{
            'name': name,
            'photo': default_storage.url(photo) if photo else '',
            'initials': initials(name),
        } for name, photo in rows]

    def organizer_names(self):
        """List the current organizers' names, in order."""
        return list(self.organizer_assignments.filter(
            revoked_at__isnull=True
        ).values_list('member__display_name', flat=True))

    def differs_at(self, moment, zone=None):
        """Return whether zone shows moment at another time.

        It is compared with the venue's zone; by default,
        zone is the viewer's.
        """
        if moment is None:
            return False
        zone = zone or timezone.get_current_timezone()
        venue = ZoneInfo(self.timezone)
        return (moment.astimezone(zone).utcoffset()
                != moment.astimezone(venue).utcoffset())

    def differs_for(self, zone=None):
        """Return whether zone shows another start or end time.

        The end is checked too, because a clock change can fall
        between the two.
        """
        return (self.differs_at(self.starts_at, zone)
                or self.differs_at(self.ends_at, zone))

    def start_differs(self):
        """Return whether the viewer sees another start time."""
        return self.differs_at(self.starts_at)

    def end_differs(self):
        """Return whether the viewer sees another end time."""
        return self.differs_at(self.ends_at)

    def can_be_edited_by(self, user):
        """Return whether user organizes it with change_event."""
        return (user.has_perm('events.change_event')
                and self.has_organizer(user))

    def can_check_in(self, user):
        """Return whether user may check members in (46).

        The event's current organizers, as for its other
        pages; volunteers come in Chapter 71 (D46.4).
        """
        return self.has_organizer(user)

    def checkin_window(self):
        """Return when check-in opens, and when it closes."""
        return (self.starts_at - self.checkin_opens,
                self.ends_at + self.checkin_closes)

    def meeting_link_for(self, user):
        """Return the meeting link user may see, or blank.

        Chapter 62: for its organizers, and members with an
        active place. A visitor, a waitlisted member, a
        cancelled place, and an in-person event get nothing.
        """
        if self.format == self.Format.IN_PERSON:
            return ''
        if not self.meeting_url or not user.is_authenticated:
            return ''
        if self.has_organizer(user) or self.registrations.active(
        ).filter(member=user).exists():
            return self.meeting_url
        return ''

    def in_relative_window(self, now):
        """Return whether the page shows relative start text now.

        Chapter 62: from 24 hours before the start until the end.
        A cancelled event never shows it.
        """
        if self.status == self.Status.CANCELLED:
            return False
        opens = self.starts_at - timedelta(hours=24)
        return opens <= now < self.ends_at

    def is_checkin_open(self, now):
        """Return whether members may be checked in now."""
        opens, closes = self.checkin_window()
        return opens <= now < closes

    def can_see_attendees(self, user):
        """Return whether user may open the attendee list.

        Its current organizers may, and the administrator
        (registrations.view_registration).
        """
        if self.has_organizer(user):
            return True
        return user.has_perm(
            'registrations.view_registration'
        )

    def readiness(self):
        """Return each check that publishing makes, met or not.

        The edit page lists them all as a checklist, so an
        organizer sees what is missing before pressing
        Publish. An unsaved event, on the new-event page,
        has no start or organizer yet: those are not met.
        """
        start = self.starts_at
        assigned = self.pk is not None and (
            self.organizer_assignments.filter(
                revoked_at__isnull=True).exists())
        checks = [
            Check(bool(self.description.strip()),
                  'Description added', 'Add a description.',
                  'description'),
            Check(start is not None and start > timezone.now(),
                  'Starts in the future',
                  'Move the start to a time in the future.',
                  'starts_at'),
            Check(assigned, 'At least one organizer',
                  'Assign at least one current organizer.',
                  'organizers'),
            Check(self.registration_closes_at is not None,
                  'Registration closing time set',
                  'Set when registration closes.',
                  'registration_closes_at'),
            Check(self.cancellation_deadline is not None,
                  'Cancellation deadline set',
                  'Set a cancellation deadline.',
                  'cancellation_deadline'),
        ]
        # Chapter 62: only an event people join from home.
        if self.format != self.Format.IN_PERSON:
            checks.append(Check(
                self.meeting_url.startswith('https://'),
                'Meeting link added',
                'Add an https meeting link for an online '
                'or hybrid event.', 'meeting_url'))
        return checks

    def readiness_problems(self):
        """List what stops this draft being published."""
        return [check.todo for check in self.readiness()
                if not check.met]

    def publish(self):
        """Publish a draft, or raise ValidationError.

        Reads the status under the lock, so a copy loaded
        earlier cannot publish twice or publish a change.
        """
        with transaction.atomic():
            event = self.locked()
            if event.status != self.Status.DRAFT:
                raise ValidationError(
                    'Only a draft can be published.'
                )
            problems = event.readiness_problems()
            if problems:
                raise ValidationError(problems)
            event.status = self.Status.PUBLISHED
            # Chapter 48: a new version, as an edit is, so an
            # organizer's If-Match from before is refused.
            event.version += 1
            event.save(update_fields=['status', 'version'])
        self.status, self.version = event.status, event.version

    def cancel(self):
        """Cancel if published, or raise ValidationError.

        Reads the status under the lock, like publish().
        """
        with transaction.atomic():
            event = self.locked()
            if event.status != self.Status.PUBLISHED:
                raise ValidationError(
                    'Only a published event can be '
                    'cancelled.'
                )
            event.status = self.Status.CANCELLED
            event.version += 1
            event.save(update_fields=['status', 'version'])
        self.status, self.version = event.status, event.version

    def save_draft(self, by, dry_run=False):
        """Save this new event as a draft; by organizes it.

        The edit page and the API both create events here
        (Chapter 48): checked as the model's rules say,
        saved, its author made its first organizer, and the
        creation recorded, together. A dry run checks and
        saves, then undoes it all.
        """
        self.status = self.Status.DRAFT
        self.full_clean()
        with transaction.atomic():
            self.save()
            self.add_organizer(by)
            record(by, AuditEvent.Action.CREATE_EVENT, self)
            if dry_run:
                transaction.set_rollback(True)
        return self

    def edit(self, by, version, change, dry_run=False):
        """Change this event under its lock; return an Edit.

        version is the one the editor read: any other raises
        StaleEdit, and nothing changes. change(event) gets
        the locked copy, sets its new values, may save rows
        that belong to it, and returns the names of anything
        else it changed; it raises ValidationError to change
        nothing. Then, as one transaction: a new version is
        saved, the edit recorded (30), waiting members given
        new places (46), and holders told of a new time or
        place (43). The edit page and the API both call it
        (Chapter 48); since Chapter 52, the admin too, and
        partners' webhooks hear of the change. A dry run does
        it all, then undoes it.
        """
        # Imported here: emails imports tasks, which imports
        # this module; so does integrations.tasks.
        from integrations.tasks import announce

        from . import emails
        with transaction.atomic():
            event = self.locked()
            if version != event.version:
                raise StaleEdit
            before = model_to_dict(event)
            extra = change(event)
            event.version += 1
            event.save()
            after = model_to_dict(event)
            changed = [name for name in after
                       if before[name] != after[name]]
            changed += extra
            record(by, AuditEvent.Action.EDIT_EVENT, event,
                   fields=changed)
            queued = event.deliveries.count()
            promoted = event.fill_from_waitlist(timezone.now())
            told = [name for name in changed
                    if name in emails.TOLD]
            if told and event.status == self.Status.PUBLISHED:
                emails.event_changed(event, told)
            queued = event.deliveries.count() - queued
            announce(event, 'event.changed')
            live.places_changed(event)
            if dry_run:
                transaction.set_rollback(True)
        return Edit(event, changed, promoted, queued)

    def publish_by(self, by, dry_run=False):
        """Publish this draft at by's request, recorded.

        The page and the API both publish here (Chapter 49);
        publish() raises ValidationError if it is not ready.
        Webhooks are queued with it (Chapter 52).
        """
        from integrations.tasks import announce

        with transaction.atomic():
            self.publish()
            record(by, AuditEvent.Action.PUBLISH_EVENT, self)
            announce(self, 'event.published')
            if dry_run:
                transaction.set_rollback(True)

    def cancel_by(self, by, dry_run=False):
        """Cancel at by's request; return the emails queued.

        Recorded, and every member holding a place is told,
        in one transaction (Chapters 43 and 49); webhooks too
        (Chapter 52).
        """
        from integrations.tasks import announce

        from . import emails
        with transaction.atomic():
            self.cancel()
            record(by, AuditEvent.Action.CANCEL_EVENT, self)
            queued = self.deliveries.count()
            emails.event_cancelled(self)
            queued = self.deliveries.count() - queued
            announce(self, 'event.cancelled')
            live.places_changed(self)
            if dry_run:
                transaction.set_rollback(True)
        return queued

    def delete_by(self, by, dry_run=False):
        """Delete this draft at by's request, recorded first.

        The record comes first: deleting clears self.pk. The
        event is locked before that, as everywhere else: the
        record holds the audit chain until commit (66).
        """
        with transaction.atomic():
            self.locked()
            record(by, AuditEvent.Action.DELETE_EVENT, self,
                   title=self.title)
            self.delete_draft()
            if dry_run:
                transaction.set_rollback(True)

    def delete_draft(self):
        """Delete a draft nobody registered for.

        The row is locked first, as publishing and adding a
        photo lock it, and read again: it may have been
        published, or given a photo, since this copy was read
        (AGENTS.md rule 8).
        """
        with transaction.atomic():
            event = self.locked()
            if event.status != self.Status.DRAFT:
                raise ValidationError(
                    'Only a draft can be deleted.'
                )
            if event.registrations.exists():
                raise ValidationError(
                    'This draft has registrations, so it '
                    'is kept.'
                )
            delete_later(event.cover)
            for photo in event.photos.all():
                delete_later(photo.image)
            event.organizer_assignments.all().delete()
            event.questions.all().delete()
            event.delete()

    def copy_as_draft(self, member, starts_at):
        """Return a new draft with this event's details.

        It starts at starts_at, organized by member; its
        registration times move with the start.
        """
        shift = starts_at - self.starts_at
        with transaction.atomic():
            copy = Event.objects.create(
                title=self.title,
                description=self.description,
                timezone=self.timezone,
                location=self.location,
                format=self.format,
                capacity=self.capacity,
                phone_required=self.phone_required,
                asks_company=self.asks_company,
                asks_college=self.asks_college,
                asks_website=self.asks_website,
                reminders=list(self.reminders),
                starts_at=starts_at,
                ends_at=self.ends_at + shift,
                registration_opens_at=moved(
                    self.registration_opens_at, shift),
                registration_closes_at=moved(
                    self.registration_closes_at, shift),
                cancellation_deadline=moved(
                    self.cancellation_deadline, shift),
            )
            copy.add_organizer(member)
            if self.cover:
                # Its own file, so either may change later.
                with self.cover.open('rb') as old:
                    copy.cover.save(self.cover.name,
                                    ContentFile(old.read()))
            for question in self.questions.filter(
                    archived=False):
                question.pk = None
                question.event = copy
                question.save()
        return copy

    def add_photo(self, image, alt_text):
        """Add a gallery photo, or raise ValidationError.

        The count is read under the event's lock, so two
        organizers cannot both add the thirteenth photo.
        """
        with transaction.atomic():
            event = self.locked()
            if event.photos.count() >= GALLERY_LIMIT:
                raise ValidationError(GALLERY_FULL)
            return event.photos.create(
                image=image, alt_text=alt_text,
                position=event.photos.count() + 1,
            )

    def holders(self):
        """Return the members who hold an active place."""
        return get_user_model().objects.filter(
            registrations__event=self,
            registrations__status='active',
        ).order_by('pk')

    def announcement_recipients(self):
        """Return the holders who want announcements.

        A member who never opened their profile has no
        Profile row, and gets announcements by default.
        """
        return self.holders().exclude(
            profile__announcement_emails=False,
        )

    def announce(self, author, body, public):
        """Store an announcement, or raise ValidationError.

        Only a published event may announce, at most
        ANNOUNCE_LIMIT times in 24 hours, counted under the
        lock, so two quick sends cannot both be the fourth.
        """
        with transaction.atomic():
            event = self.locked()
            if event.status != self.Status.PUBLISHED:
                raise ValidationError(
                    'Only a published event can send '
                    'announcements.'
                )
            day_ago = timezone.now() - timedelta(days=1)
            recent = event.announcements.filter(
                sent_at__gt=day_ago
            )
            if recent.count() >= ANNOUNCE_LIMIT:
                raise ValidationError(ANNOUNCE_FULL)
            made = event.announcements.create(
                author=author, body=body, public=public,
            )
            live.announced(made)
            return made

    def places_taken(self):
        """Return how many members hold a place now."""
        return self.registrations.active().count()

    def place_of(self, member):
        """Return member's active place here, or None."""
        return self.registrations.active().filter(
            member=member
        ).first()

    def open_problems(self, now):
        """List, by code, what stops anyone registering.

        Opening is inclusive and closing exclusive: at the
        closing instant, registration has closed.
        """
        if self.status != self.Status.PUBLISHED:
            return ['not_published']
        problems = []
        opens = self.registration_opens_at
        if opens is not None and now < opens:
            problems.append('not_open')
        # Publishing needs a closing time; a row saved
        # without one closes at the start.
        closes = self.registration_closes_at or self.starts_at
        if now >= closes:
            problems.append('closed')
        if self.places_taken() >= self.capacity:
            problems.append('full')
        return problems

    def registration_problems(self, member, now,
                              answers=None):
        """List, by code, why member cannot register now.

        An empty list means member may register. answers
        are the event's own questions, answered on the
        details page; None means not asked yet.
        """
        if self.place_of(member):
            return ['already_registered']
        problems = self.open_problems(now)
        if not has_verified_email(member, member.email):
            problems.append('unverified')
        if self.phone_required and not phone_of(member):
            problems.append('phone_missing')
        if self.needs_answers(member, answers):
            problems.append('answers_needed')
        return problems

    def asked_facts(self):
        """Return the profile facts this event asks for."""
        return [name for name in FACTS
                if getattr(self, f'asks_{name}')]

    def needs_answers(self, member, answers):
        """Return whether member still owes an answer.

        A fact the event asks for must be on the profile;
        each required question needs an answer. Questions
        are read here, under the register() lock, so one
        added a moment ago counts.
        """
        if any(not fact_of(member, name)
               for name in self.asked_facts()):
            return True
        questions = self.questions.filter(archived=False)
        if answers is None:
            return questions.exists()
        required = questions.filter(required=True)
        return any(f'q_{pk}' not in answers
                   for pk in required.values_list('pk',
                                                   flat=True))

    def save(self, **kwargs):
        """Save, with venue the same as location (65)."""
        self.venue = self.location
        names = kwargs.get('update_fields')
        if names is not None and 'location' in names:
            kwargs['update_fields'] = {*names, 'venue'}
        super().save(**kwargs)

    def locked(self):
        """Return this event's row, locked until commit.

        Another request that asks for the row waits until
        this transaction ends, for at most LOCK_TIMEOUT;
        then it is told Otahque is busy. Call it inside
        atomic(). SQLite ignores both.
        """
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute('SET LOCAL lock_timeout = %s',
                               [LOCK_TIMEOUT])
        try:
            return Event.objects.select_for_update().get(
                pk=self.pk
            )
        except OperationalError as error:
            # Only the lock timeout means busy; any other
            # database error is raised again.
            code = getattr(error.__cause__, 'sqlstate', None)
            if code != LOCK_NOT_AVAILABLE:
                raise
            raise refusal(['busy']) from None

    def register(self, member, now, answers=None,
                 source='site'):
        """Give member a place, or raise ValidationError.

        The event row is locked first, so requests for it
        take turns, and every check reads the locked row,
        not this copy, which may be out of date. The unique
        rule is still the backstop for the same member.
        The answers are saved with the place, or neither is.
        An import (source='import', Chapter 41) ignores the
        registration window, but not the start: a place at
        an event under way could not be cancelled.
        """
        with transaction.atomic():
            event = self.locked()
            problems = event.registration_problems(
                member, now, answers
            )
            if source == 'import':
                problems = [code for code in problems
                            if code not in WINDOW]
                # A member with a place already is a skip,
                # started or not.
                if (now >= event.starts_at and
                        'already_registered' not in problems):
                    problems.append('started')
            if problems:
                raise refusal(problems)
            try:
                with transaction.atomic():
                    place = event.registrations.create(
                        member=member, registered_at=now,
                        answers=answers or {}, source=source,
                    )
            except IntegrityError:
                # Only the one-active-place rule means a
                # repeat; any other failure is re-raised.
                if event.place_of(member) is None:
                    raise
            else:
                # Chapter 54: open pages hear of it after
                # commit; the member's own pages check again.
                live.places_changed(event)
                live.access_changed(member.pk)
                return place
            raise refusal(['already_registered'])

    def waitlist_problems(self, member, now, answers=None):
        """List, by code, why member cannot join the waitlist.

        An empty list means they may: the event is full,
        registration is open, and the member could take a
        place if one were free (Chapter 46, D46.2).
        """
        if self.place_of(member):
            return ['already_registered']
        waiting = self.waitlist.waiting()
        if waiting.filter(member=member).exists():
            return ['already_waiting']
        problems = self.open_problems(now)
        if 'full' in problems:
            problems.remove('full')
        elif not problems:
            problems.append('not_full')
        if not has_verified_email(member, member.email):
            problems.append('unverified')
        if self.phone_required and not phone_of(member):
            problems.append('phone_missing')
        if self.needs_answers(member, answers):
            problems.append('answers_needed')
        return problems

    def join_waitlist(self, member, now, answers=None):
        """Put member on the waitlist, or raise ValidationError.

        Under the event lock, like register(): a place freed
        a moment ago is offered as a place, not a turn.
        """
        with transaction.atomic():
            event = self.locked()
            problems = event.waitlist_problems(member, now,
                                               answers)
            if problems:
                raise refusal(problems)
            try:
                with transaction.atomic():
                    return event.waitlist.create(
                        member=member, joined_at=now,
                        answers=answers or {},
                    )
            except IntegrityError:
                raise refusal(['already_waiting']) from None

    def fill_from_waitlist(self, now):
        """Give free places to waiting members; return them.

        Call it on the locked row, inside its transaction:
        cancel(), Event.edit(), and save_answers() do. First
        come, first served, each through register(), so
        every rule holds. A member who now owes the event an
        answer is skipped and keeps their turn (N46.9);
        once registration has closed, nobody is promoted.
        """
        made = []
        for entry in self.waitlist.waiting().select_related(
                'member'):
            if self.places_taken() >= self.capacity:
                break
            try:
                place = self.register(entry.member, now,
                                      entry.answers,
                                      source='waitlist')
            except ValidationError as error:
                codes = {e.code for e in error.error_list}
                if codes & {'not_published', *WINDOW}:
                    break
                if codes == {'already_registered'}:
                    entry.promote(self.place_of(entry.member),
                                  now)
                else:
                    entry.skip(now)
                continue
            entry.promote(place, now)
            made.append(place)
        return made

    def clean(self):
        """Check a saved event keeps its deadlines and places.

        A published event needed both deadlines to publish,
        so no form may clear one it has. Zero capacity is
        left to the event_capacity_gt_0 rule.
        """
        if self.pk and self.status == self.Status.PUBLISHED:
            saved = Event.objects.filter(pk=self.pk).values(
                *DEADLINES).first() or {}
            cleared = {
                name: f'A published event needs {label}.'
                for name, label in DEADLINES.items()
                if saved.get(name)
                and getattr(self, name) is None
            }
            if cleared:
                raise ValidationError(cleared)
        if self.pk is None or not self.capacity:
            return
        taken = self.places_taken()
        if self.capacity < taken:
            raise ValidationError({
                'capacity': ValidationError(
                    'Capacity cannot be below the places '
                    'already taken: %(taken)s.',
                    code='below_places_taken',
                    params={'taken': taken},
                ),
            })


# The times an event needs before it is published (Ch. 31).
DEADLINES = {
    'registration_closes_at': 'when registration closes',
    'cancellation_deadline': 'a cancellation deadline',
}


class EventPhoto(models.Model):
    """A photo in an event's gallery, added by an organizer."""

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name='photos',
    )
    image = models.ImageField(upload_to=gallery_name)
    alt_text = models.CharField(
        'description', max_length=200,
        help_text='What the photo shows, for people who '
                  'cannot see it.',
    )
    position = models.PositiveIntegerField(default=0)
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['position', 'pk']

    def __str__(self):
        return self.alt_text

    def remove(self):
        """Delete the photo; its file goes after commit."""
        with transaction.atomic():
            delete_later(self.image)
            self.delete()


class Announcement(models.Model):
    """A short message from an event's organizers."""

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE,
        related_name='announcements',
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='+',
    )
    body = models.TextField(max_length=1000)
    public = models.BooleanField(
        'show on the event page', default=False,
        help_text='Unticked: emailed to members with places '
                  'only.',
    )
    sent_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-sent_at', '-pk']

    def __str__(self):
        return f'Announcement for {self.event}'


# A reminder's key: reminder:<event>h<hours>@<start>:<member>.
REMINDER_KEY = re.compile(r'^reminder:\d+h(\d+)@(\d+):')


def start_stamp(event):
    """Return the event's start in whole seconds."""
    return int(event.starts_at.timestamp())


def reminder_fits(hours, starts_at, now):
    """Return whether a reminder's words fit the time left.

    It is due once at most hours are left, and it says "in
    a week" or "tomorrow", so it is queued only while more
    than half of that time is left.
    """
    left = starts_at - now
    full = timedelta(hours=hours)
    return full / 2 < left <= full


class Delivery(models.Model):
    """One email to one member, and what became of it.

    Written in the same transaction as the change it is
    about (Chapter 44); a task sends it after commit. key
    is unique, so the same email is never queued twice.
    """

    class Status(models.TextChoices):
        """Where a delivery is."""

        QUEUED = 'queued', 'Queued'
        SENT = 'sent', 'Sent'
        FAILED = 'failed', 'Failed'
        SKIPPED = 'skipped', 'Not needed any more'

    key = models.CharField(max_length=120, unique=True)
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='+',
    )
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE,
        related_name='deliveries',
    )
    announcement = models.ForeignKey(
        Announcement, on_delete=models.CASCADE, null=True,
        blank=True, related_name='deliveries',
    )
    # What the email says, fixed when it is queued.
    subject = models.CharField(max_length=200)
    lines = models.JSONField(default=list)
    path = models.CharField(max_length=200)
    # Whether it must still be sent: 'place' checks the
    # member still holds a place in a published event.
    needs = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=10, choices=Status,
                              default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=200, blank=True)
    # When it should next be tried: now, or after a retry's
    # wait; send_due_reminders queues it again if it is
    # still queued ten minutes later.
    due_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['due_at', 'pk']
        verbose_name_plural = 'deliveries'

    def __str__(self):
        return self.key

    def still_wanted(self):
        """Return whether the email should still be sent."""
        if self.needs == 'reminder':
            return self.reminder_wanted()
        if self.needs == 'waiting':
            # Still passed over: not placed, left, or closed.
            return (self.event.status == Event.Status.PUBLISHED
                    and self.event.waitlist.waiting().filter(
                        member=self.member_id,
                        skipped_at__isnull=False).exists())
        if self.needs != 'place':
            return True
        holders = self.event.holders()
        if self.announcement_id:
            # The member may have turned announcements off.
            holders = self.event.announcement_recipients()
        return (self.event.status == Event.Status.PUBLISHED
                and holders.filter(pk=self.member_id).exists())

    def reminder_of(self):
        """Return a reminder's hours and the start it is for."""
        hours, start = REMINDER_KEY.match(self.key).groups()
        return int(hours), int(start)

    def reminder_wanted(self):
        """Return whether this reminder still fits its event.

        The event is still published, at the start the
        reminder was written for, and still asks for it; the
        member held their place before it was due.
        """
        hours, start = self.reminder_of()
        event = self.event
        due = event.starts_at - timedelta(hours=hours)
        return (event.status == Event.Status.PUBLISHED
                and start == start_stamp(event)
                and hours in event.reminders
                and event.registrations.filter(
                    member=self.member_id, status='active',
                    registered_at__lt=due,
                ).exists())


def lock_events_run_by(member):
    """Lock the events member now runs, lowest id first.

    For a change that ends several assignments: taken in one
    order and before the first record(), the locks cannot
    leave two requests waiting for each other (Chapter 66).
    """
    list(Event.objects.select_for_update().filter(
        pk__in=member.organizer_assignments.filter(
            revoked_at__isnull=True).values('event_id'),
    ).order_by('pk').values_list('pk', flat=True))


class OrganizerAssignment(models.Model):
    """Which member organizes which event, from the ERD."""

    event = models.ForeignKey(
        Event,
        on_delete=models.PROTECT,
        related_name='organizer_assignments',
    )
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='organizer_assignments',
    )
    assigned_at = models.DateTimeField(
        default=timezone.now
    )
    revoked_at = models.DateTimeField(
        null=True, blank=True
    )

    class Meta:
        ordering = ['assigned_at']
        permissions = [
            ('manage_organizers',
             'Can manage organizer access'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['event', 'member'],
                condition=models.Q(revoked_at__isnull=True),
                name='assignment_one_current',
                violation_error_message=(
                    'This member already organizes this '
                    'event.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(revoked_at__isnull=True)
                    | models.Q(revoked_at__gte=models.F(
                        'assigned_at'
                    ))
                ),
                name='assignment_revoked_after_assigned',
                violation_error_message=(
                    'An assignment cannot be revoked before '
                    'it starts.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.member} organizes {self.event}'

    def is_last(self):
        """Return whether it is a live event's last organizer."""
        return (self.event.status != Event.Status.CANCELLED
                and not self.event.organizer_assignments.filter(
                    revoked_at__isnull=True,
                ).exclude(pk=self.pk).exists())

    def revoke(self, by):
        """End this assignment now at by's request.

        Otherwise raise ValidationError. Both are recorded.
        """
        event = self.event
        with transaction.atomic():
            # Locked, so two removals of different organizers
            # take turns and cannot both leave the other.
            Event.objects.select_for_update().get(pk=event.pk)
            refused = self.is_last()
            if not refused:
                self.revoked_at = timezone.now()
                self.save(update_fields=['revoked_at'])
                record(by, REMOVED, event, member=self.member_id)
                live.access_changed(self.member_id)
        if refused:
            record(by, REMOVED, event, REFUSED,
                   member=self.member_id)
            raise ValidationError(
                'Assign another organizer before removing '
                'the last one.'
            )

    def validate_constraints(self, exclude=None):
        """Check every rule, even for fields a form omits."""
        super().validate_constraints(exclude=None)
