"""Members' places at Otahque's events."""
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.functions import RowNumber
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent, record
from events import emails
from live import groups as live

Action = AuditEvent.Action


def new_ref():
    """Return a new check-in reference (Chapter 46).

    16 random bytes, as 22 characters that are safe in an
    address: nobody can guess one or work it out from
    another.
    """
    return secrets.token_urlsafe(16)


class RegistrationQuerySet(models.QuerySet):
    """Named questions about registrations."""

    def active(self):
        """Return the places that members currently hold."""
        return self.filter(status=Registration.Status.ACTIVE)

    def showing(self, parts, now):
        """Return the ticked parts; none ticked is all.

        parts holds 'registered', 'cancelled', or 'past';
        a place at an ended event counts only as past.
        """
        ended = models.Q(event__ends_at__lte=now)
        wanted = models.Q()
        if 'registered' in parts:
            wanted |= models.Q(status='active') & ~ended
        if 'cancelled' in parts:
            wanted |= models.Q(status='cancelled') & ~ended
        if 'past' in parts:
            wanted |= ended
        return self.filter(wanted)

    def in_list_order(self, now):
        """Order places: held ones to come first, then the rest.

        Held places at events not yet ended come soonest
        first; the rest follow, the latest first.
        """
        current = (models.Q(status='active')
                   & models.Q(event__ends_at__gt=now))
        return self.annotate(
            earlier=models.Case(
                models.When(current, then=0), default=1
            ),
            soon=models.Case(models.When(
                current, then=models.F('event__starts_at'))),
            late=models.Case(models.When(
                ~current, then=models.F('event__starts_at'))),
        ).order_by(
            'earlier',
            models.F('soon').asc(nulls_last=True),
            models.F('late').desc(nulls_last=True),
            '-registered_at', '-id',
        )

    def with_questions(self):
        """Add asks: whether the place's event asks questions."""
        asked = RegistrationQuestion.objects.filter(
            event=models.OuterRef('event'), archived=False,
        )
        return self.annotate(asks=models.Exists(asked))

    def with_people(self):
        """Fetch each place's member and profile at once."""
        return self.select_related('member', 'member__profile')

    def attendance(self):
        """Count places held, and how many came (Chapter 46)."""
        came = models.Q(checkin__isnull=False,
                        checkin__undone_at=None)
        return self.active().aggregate(
            held=models.Count('pk'),
            came=models.Count('pk', filter=came),
        )

    def came(self):
        """Places whose member came (Chapter 55).

        Active, with a check-in that was not undone
        (docs/design/reports.md).
        """
        return self.active().filter(checkin__isnull=False,
                                    checkin__undone_at=None)

    def came_back(self, within=None):
        """Came, having come to a strictly earlier event.

        within holds the events whose visits count, such as
        an organizer's own; None counts every event.
        """
        earlier = Registration.objects.came().filter(
            member=models.OuterRef('member'),
            event__starts_at__lt=models.OuterRef(
                'event__starts_at'),
        )
        if within is not None:
            earlier = earlier.filter(event__in=within)
        return self.came().filter(models.Exists(earlier))

    def with_visits(self):
        """Came, with visit: 1 for each member's first.

        A window numbers each member's places in start
        order; events that start together go in id order.
        """
        return self.came().annotate(visit=models.Window(
            RowNumber(),
            partition_by=models.F('member'),
            order_by=[models.F('event__starts_at').asc(),
                      models.F('event').asc()],
        ))

    def cancellation_counts(self):
        """Count cancelled places, and how many were late."""
        cancelled = models.Q(status='cancelled')
        late = cancelled & models.Q(
            cancelled_at__gte=models.F(
                'event__cancellation_deadline'
            )
        )
        return self.aggregate(
            cancelled=models.Count('pk', filter=cancelled),
            late=models.Count('pk', filter=late),
        )


class Registration(models.Model):
    """A member's place in an event, from the ERD."""

    class Status(models.TextChoices):
        """Whether the place is held: active or cancelled."""

        ACTIVE = 'active', 'Active'
        CANCELLED = 'cancelled', 'Cancelled'

    class Source(models.TextChoices):
        """How the place was made (Chapter 41)."""

        SITE = 'site', 'On the site'
        IMPORT = 'import', 'Imported by an operator'
        WAITLIST = 'waitlist', 'From the waitlist'

    event = models.ForeignKey(
        'events.Event',
        on_delete=models.PROTECT,
        related_name='registrations',
    )
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='registrations',
    )
    status = models.CharField(
        max_length=20,
        choices=Status,
        default=Status.ACTIVE,
    )
    registered_at = models.DateTimeField(
        default=timezone.now
    )
    cancelled_at = models.DateTimeField(
        null=True, blank=True
    )
    # The event's own questions, answered when registering
    # (Chapter 38): {q_<id>: value}.
    answers = models.JSONField(default=dict, blank=True)
    source = models.CharField(
        max_length=10,
        choices=Source,
        default=Source.SITE,
    )
    # Chapter 46: what the member's check-in code stands for.
    # A key to look the place up, not a password: only an
    # organizer who has signed in can use it (N46.8).
    checkin_ref = models.CharField(max_length=32, unique=True,
                                   default=new_ref)

    objects = RegistrationQuerySet.as_manager()

    class Meta:
        ordering = ['registered_at']
        constraints = [
            models.UniqueConstraint(
                fields=['event', 'member'],
                condition=models.Q(status='active'),
                name='registration_one_active',
                violation_error_code='already_registered',
                violation_error_message=(
                    'This member already has a place at '
                    'this event.'
                ),
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=[
                    'active', 'cancelled',
                ]),
                name='registration_status_valid',
                violation_error_message=(
                    'Status must be active or cancelled.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status='active',
                             cancelled_at__isnull=True)
                    | models.Q(status='cancelled',
                               cancelled_at__isnull=False)
                ),
                name='cancelled_at_matches_status',
                violation_error_message=(
                    'A cancelled registration needs a '
                    'cancellation time; an active one has '
                    'none.'
                ),
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(cancelled_at__isnull=True)
                    | models.Q(cancelled_at__gte=models.F(
                        'registered_at'
                    ))
                ),
                name='cancelled_after_registered',
                violation_error_message=(
                    'A registration cannot be cancelled '
                    'before it was made.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.member} at {self.event}'

    def cancel(self, now):
        """Release this place at now; return True if it did.

        A place already cancelled stays as it is, so a
        repeated request changes nothing. Since Chapter 46
        it runs under the event's lock and gives the freed
        place to the first waiting member, in the same
        transaction, so it can be refused as busy.
        """
        if self.status == self.Status.CANCELLED:
            return False
        if now >= self.event.starts_at:
            raise ValidationError(
                'The event has started, so this place can '
                'no longer be cancelled.', code='started',
            )
        with transaction.atomic():
            event = self.event.locked()
            # One UPDATE that only matches an active row: of
            # two requests, at most one changes it.
            changed = Registration.objects.filter(
                pk=self.pk, status=self.Status.ACTIVE
            ).update(status=self.Status.CANCELLED,
                     cancelled_at=now)
            self.refresh_from_db(fields=['status',
                                         'cancelled_at'])
            if changed:
                event.fill_from_waitlist(now)
                # Chapter 54: after commit, the count on open
                # pages, and this member's access.
                live.places_changed(event)
                live.access_changed(self.member_id)
        return changed == 1

    def is_late(self):
        """Return whether it was cancelled after the deadline."""
        deadline = self.event.cancellation_deadline
        return (self.cancelled_at is not None
                and deadline is not None
                and self.cancelled_at >= deadline)

    def checkin_or_none(self):
        """Return the current CheckIn, or None."""
        checkin = getattr(self, 'checkin', None)
        if checkin is not None and checkin.is_current():
            return checkin
        return None

    def checkin_url(self):
        """Return the address the member's QR code holds."""
        return settings.SITE_URL + reverse(
            'registrations:scan', args=[self.checkin_ref])

    def new_checkin_ref(self):
        """Give the place a new reference; the old one stops."""
        self.checkin_ref = new_ref()
        self.save(update_fields=['checkin_ref'])

    def can_check_in(self, now):
        """Raise ValidationError if check-in is not possible."""
        if self.status != self.Status.ACTIVE:
            raise ValidationError(
                'This place is no longer held.',
                code='not_held')
        if not self.event.is_checkin_open(now):
            raise ValidationError(
                'Check-in is not open for this event now.',
                code='checkin_closed')

    def check_in(self, by, method, now):
        """Record that the member came; return the CheckIn.

        The place's row is locked first, so two organizers
        who scan one code at once take turns, and the second
        is told it is done. Raises ValidationError if the
        place is not held, check-in is not open, or the
        member is checked in already. Recorded (N46.11).
        The event's row is locked before the place's, as
        cancelling and editing lock it (AGENTS.md rule 8).
        """
        with transaction.atomic():
            event = self.event.locked()
            place = Registration.objects.select_for_update(
                of=('self',),
            ).get(pk=self.pk)
            place.event = event
            place.can_check_in(now)
            checkin = CheckIn.objects.filter(
                registration=place).first()
            if checkin is not None and checkin.is_current():
                raise ValidationError(
                    'Already checked in.',
                    code='already_checked_in')
            if checkin is None:
                checkin = CheckIn(registration=place)
            checkin.checked_in_at = now
            checkin.checked_in_by = by
            checkin.method = method
            checkin.undone_at = checkin.undone_by = None
            checkin.save()
            record(by, Action.CHECK_IN, place, method=method)
            live.door_changed(place.event)
        return checkin


class RegistrationQuestion(models.Model):
    """One question an event asks when members register.

    Removing a question archives it: its answers are kept,
    and it is no longer asked (Chapter 38, D38.3).
    """

    class Kind(models.TextChoices):
        """How a question is answered."""

        SHORT = 'short', 'Short text'
        LONG = 'long', 'Long text'
        SINGLE = 'single', 'One choice'
        SEVERAL = 'several', 'Several choices'
        YES_NO = 'yes_no', 'Yes or no'
        NUMBER = 'number', 'Number'
        LINK = 'link', 'Link'
        AGREEMENT = 'agreement', 'Agreement (must tick)'

    event = models.ForeignKey(
        'events.Event',
        on_delete=models.PROTECT,
        related_name='questions',
    )
    label = models.CharField(max_length=200)
    help_text = models.CharField(max_length=300, blank=True)
    kind = models.CharField(max_length=20, choices=Kind,
                            default=Kind.SHORT)
    required = models.BooleanField(default=False)
    choices = models.TextField(
        blank=True, help_text='One choice on each line.'
    )
    position = models.PositiveSmallIntegerField(default=0)
    archived = models.BooleanField(default=False)
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return self.label

    @property
    def key(self):
        """Name the answer and the form field: q_<id>.

        A key that is only digits would be read by JSON
        lookups as a position in a list, not a name.
        """
        return f'q_{self.pk}'

    def choice_list(self):
        """Return the choices, one per non-empty line."""
        return [line.strip() for line
                in self.choices.splitlines() if line.strip()]


class WaitlistQuerySet(models.QuerySet):
    """Named questions about waitlist entries."""

    def waiting(self):
        """Entries still waiting, first come first."""
        return self.filter(
            status=WaitlistEntry.Status.WAITING
        ).order_by('joined_at', 'pk')


class WaitlistEntry(models.Model):
    """A member waiting for a place at a full event (46).

    Kept when it ends: given a place, left by the member,
    or closed when registration closed (D46.2).
    """

    class Status(models.TextChoices):
        """Where an entry is."""

        WAITING = 'waiting', 'Waiting'
        PROMOTED = 'promoted', 'Given a place'
        LEFT = 'left', 'Left the waitlist'
        CLOSED = 'closed', 'Closed: no place came up'

    event = models.ForeignKey(
        'events.Event', on_delete=models.PROTECT,
        related_name='waitlist',
    )
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='waitlist_entries',
    )
    status = models.CharField(max_length=10, choices=Status,
                              default=Status.WAITING)
    joined_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    # The event's questions, answered when joining, so a
    # promotion has them (N46.9): {q_<id>: value}.
    answers = models.JSONField(default=dict, blank=True)
    # When a promotion first passed this member over, as the
    # event asked something new; cleared when answered.
    skipped_at = models.DateTimeField(null=True, blank=True)
    place = models.OneToOneField(
        Registration, on_delete=models.PROTECT, null=True,
        blank=True, related_name='waitlist_entry',
    )

    objects = WaitlistQuerySet.as_manager()

    class Meta:
        ordering = ['joined_at', 'pk']
        verbose_name_plural = 'waitlist entries'
        constraints = [
            models.UniqueConstraint(
                fields=['event', 'member'],
                condition=models.Q(status='waiting'),
                name='waitlist_one_waiting',
                violation_error_code='already_waiting',
                violation_error_message=(
                    'This member is already waiting for '
                    'this event.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.member} waiting for {self.event}'

    def position(self):
        """Return this entry's place in line, from 1."""
        ahead = WaitlistEntry.objects.waiting().filter(
            event_id=self.event_id
        ).filter(
            models.Q(joined_at__lt=self.joined_at)
            | models.Q(joined_at=self.joined_at,
                       pk__lt=self.pk)
        )
        return ahead.count() + 1

    def promote(self, place, now):
        """Record the place this entry became; email once."""
        self.status = self.Status.PROMOTED
        self.place = place
        self.ended_at = now
        self.save(update_fields=['status', 'place',
                                 'ended_at'])
        if place.source == Registration.Source.WAITLIST:
            emails.place_from_waitlist(place)

    def skip(self, now):
        """Note that a promotion passed this member over.

        The member keeps their turn, and is emailed the
        first time only.
        """
        if self.skipped_at is None:
            self.skipped_at = now
            self.save(update_fields=['skipped_at'])
            emails.waitlist_skipped(self)

    def leave(self, now):
        """Leave the waitlist; return True if this did it.

        Under the event's lock, as promotion takes it, so a
        member who leaves is never given a place meanwhile
        (AGENTS.md rule 8).
        """
        with transaction.atomic():
            self.event.locked()
            changed = WaitlistEntry.objects.filter(
                pk=self.pk, status=self.Status.WAITING,
            ).update(status=self.Status.LEFT, ended_at=now)
        self.refresh_from_db(fields=['status', 'ended_at'])
        return changed == 1

    def save_answers(self, answers, now):
        """Keep new answers; return the entry, or None.

        Under the event's lock, read again: None if it no
        longer waits. Answers to questions not on the form
        stay. The member keeps their turn, and a place left
        free when they were skipped goes to them now.
        """
        with transaction.atomic():
            event = self.event.locked()
            entry = WaitlistEntry.objects.select_for_update(
            ).get(pk=self.pk)
            if entry.status != self.Status.WAITING:
                return None
            entry.answers = entry.answers | answers
            entry.skipped_at = None
            entry.save(update_fields=['answers', 'skipped_at'])
            event.fill_from_waitlist(now)
        entry.refresh_from_db()
        return entry

    def close(self, now):
        """End the entry: no place came up. Email the member."""
        self.status = self.Status.CLOSED
        self.ended_at = now
        self.save(update_fields=['status', 'ended_at'])
        emails.waitlist_closed(self)


class CheckIn(models.Model):
    """That a member came to the event, and who said so (46).

    One per place. An undo is recorded on the row, and a
    later check-in replaces it; every check-in and undo is
    also an AuditEvent, so no step is lost (N46.11).
    """

    class Method(models.TextChoices):
        """How the organizer found the place."""

        CODE = 'code', 'Scanned code'
        NAME = 'name', 'Found by name'

    registration = models.OneToOneField(
        Registration, on_delete=models.PROTECT,
        related_name='checkin',
    )
    checked_in_at = models.DateTimeField()
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='+',
    )
    method = models.CharField(max_length=10, choices=Method)
    undone_at = models.DateTimeField(null=True, blank=True)
    undone_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name='+',
    )

    def __str__(self):
        return f'Check-in of {self.registration}'

    def is_current(self):
        """Return whether the member counts as checked in."""
        return self.undone_at is None

    def undo(self, by, now):
        """Undo a mistaken check-in; the row stays, recorded.

        The event's row is locked first, as check_in() does,
        and the place read again under it (AGENTS.md rule 8).
        """
        with transaction.atomic():
            event = self.registration.event.locked()
            checkin = CheckIn.objects.select_for_update(
                of=('self',),
            ).select_related('registration').get(pk=self.pk)
            checkin.registration.event = event
            checkin.registration.can_check_in(now)
            if not checkin.is_current():
                raise ValidationError(
                    'This check-in was already undone.',
                    code='already_undone')
            checkin.undone_at = now
            checkin.undone_by = by
            checkin.save(update_fields=['undone_at',
                                        'undone_by'])
            record(by, Action.UNDO_CHECK_IN,
                   checkin.registration)
            live.door_changed(checkin.registration.event)
        return checkin
