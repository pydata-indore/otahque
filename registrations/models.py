"""Members' places at Otahque's events."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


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
        repeated request changes nothing.
        """
        if self.status == self.Status.CANCELLED:
            return False
        if now >= self.event.starts_at:
            raise ValidationError(
                'The event has started, so this place can '
                'no longer be cancelled.', code='started',
            )
        # One UPDATE that only matches an active row: of two
        # requests, at most one changes it.
        changed = Registration.objects.filter(
            pk=self.pk, status=self.Status.ACTIVE
        ).update(status=self.Status.CANCELLED,
                 cancelled_at=now)
        self.refresh_from_db(fields=['status', 'cancelled_at'])
        return changed == 1

    def is_late(self):
        """Return whether it was cancelled after the deadline."""
        deadline = self.event.cancellation_deadline
        return (self.cancelled_at is not None
                and deadline is not None
                and self.cancelled_at >= deadline)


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
