"""Models for Otahque's events."""
from zoneinfo import ZoneInfo, available_timezones

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent, record


def validate_timezone_name(value):
    """Refuse names missing from the time-zone database."""
    if value not in available_timezones():
        raise ValidationError(
            '%(value)s is not a known time zone.',
            code='unknown_timezone',
            params={'value': value},
        )


CAPACITY_MESSAGE = 'Capacity must be more than 0.'
ORGANIZERS = 'Organizers'
ADDED = AuditEvent.Action.ADD_ORGANIZER
REMOVED = AuditEvent.Action.REMOVE_ORGANIZER
REFUSED = AuditEvent.Outcome.REFUSED


def organizer_problem(member):
    """Why member cannot organize events, or None."""
    if not member.is_active:
        return 'This member’s account is not active.'
    if not member.groups.filter(name=ORGANIZERS).exists():
        return ('Only members of the Organizers group can '
                'organize events.')
    return None


class EventQuerySet(models.QuerySet):
    """Named questions about events."""

    def published(self):
        """Return the events that visitors may see."""
        return self.filter(status=Event.Status.PUBLISHED)

    def upcoming(self, now):
        """Return events not yet ended at now, soonest first."""
        return self.filter(ends_at__gt=now).order_by(
            'starts_at'
        )

    def past(self, now):
        """Return events ended by now, the latest first."""
        return self.filter(ends_at__lte=now).order_by(
            '-ends_at'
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
        ).order_by('rank', 'starts_at')

    def with_places(self):
        """Add places_left: capacity minus active places."""
        taken = models.Count(
            'registrations',
            filter=models.Q(registrations__status='active'),
        )
        return self.annotate(
            places_left=models.F('capacity') - taken
        )


class Event(models.Model):
    """A proposed Otahque event, from the Chapter 15 ERD."""

    class Status(models.TextChoices):
        """Where an event is: draft, published, or cancelled."""

        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'
        CANCELLED = 'cancelled', 'Cancelled'

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(
        max_length=64, validators=[validate_timezone_name]
    )
    location = models.CharField(max_length=200)
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=Status,
        default=Status.DRAFT,
    )

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ['starts_at']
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
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        """Return the address of the event's own page."""
        return reverse('events:detail', args=[self.pk])

    def add_organizer(self, member):
        """Make member a current organizer of this event."""
        return self.organizer_assignments.create(
            member=member
        )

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
        if self.has_organizer(member):
            raise ValidationError(
                'This member already organizes this event.'
            )
        with transaction.atomic():
            assignment = self.add_organizer(member)
            record(by, ADDED, self, member=member.pk)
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

    def readiness_problems(self):
        """List what stops this draft being published."""
        problems = []
        if not self.description.strip():
            problems.append('Add a description.')
        if self.starts_at <= timezone.now():
            problems.append(
                'Move the start to a time in the future.'
            )
        if not self.organizer_assignments.filter(
                revoked_at__isnull=True).exists():
            problems.append(
                'Assign at least one current organizer.'
            )
        return problems

    def publish(self):
        """Publish a draft, or raise ValidationError."""
        if self.status != self.Status.DRAFT:
            raise ValidationError(
                'Only a draft can be published.'
            )
        problems = self.readiness_problems()
        if problems:
            raise ValidationError(problems)
        self.status = self.Status.PUBLISHED
        self.save(update_fields=['status'])

    def cancel(self):
        """Cancel if published, or raise ValidationError."""
        if self.status != self.Status.PUBLISHED:
            raise ValidationError(
                'Only a published event can be cancelled.'
            )
        self.status = self.Status.CANCELLED
        self.save(update_fields=['status'])

    def delete_draft(self):
        """Delete a draft nobody registered for."""
        if self.status != self.Status.DRAFT:
            raise ValidationError(
                'Only a draft can be deleted.'
            )
        if self.registrations.exists():
            raise ValidationError(
                'This draft has registrations, so it '
                'is kept.'
            )
        with transaction.atomic():
            self.organizer_assignments.all().delete()
            self.delete()

    def copy_as_draft(self, member, starts_at):
        """Return a new draft with this event's details.

        It starts at starts_at, organized by member.
        """
        with transaction.atomic():
            copy = Event.objects.create(
                title=self.title,
                description=self.description,
                timezone=self.timezone,
                location=self.location,
                capacity=self.capacity,
                starts_at=starts_at,
                ends_at=starts_at + (
                    self.ends_at - self.starts_at
                ),
            )
            copy.add_organizer(member)
        return copy

    def places_taken(self):
        """Return how many members hold a place now."""
        return self.registrations.active().count()

    def clean(self):
        """Check a saved event keeps room for its places.

        Zero is left to the event_capacity_gt_0 rule.
        """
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

    def revoke(self, by):
        """End this assignment now at by's request.

        Otherwise raise ValidationError. Both are recorded.
        """
        event = self.event
        others = event.organizer_assignments.filter(
            revoked_at__isnull=True
        ).exclude(pk=self.pk)
        if (event.status != Event.Status.CANCELLED
                and not others.exists()):
            record(by, REMOVED, event, REFUSED,
                   member=self.member_id)
            raise ValidationError(
                'Assign another organizer before removing '
                'the last one.'
            )
        with transaction.atomic():
            self.revoked_at = timezone.now()
            self.save(update_fields=['revoked_at'])
            record(by, REMOVED, event, member=self.member_id)

    def validate_constraints(self, exclude=None):
        """Check every rule, even for fields a form omits."""
        super().validate_constraints(exclude=None)
