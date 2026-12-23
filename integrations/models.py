"""Webhooks: partners' addresses, and each message sent."""
import base64
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from config.fields import EncryptedCharField

# How long the old secret still signs after a rotation, so
# a partner can change secrets without missing a message.
OVERLAP = timedelta(hours=24)
# An endpoint is turned off after this many messages in a
# row have failed every attempt.
MOST_FAILURES = 20


def new_secret():
    """Return a secret as Standard Webhooks writes them.

    whsec_, then 32 random bytes in base64: the key itself,
    not a hash of it, because signing needs the key.
    """
    key = base64.b64encode(secrets.token_bytes(32)).decode()
    return f'whsec_{key}'


def new_message_id():
    """Return a message id, the same for every attempt."""
    return f'msg_{uuid.uuid4().hex}'


class Kind(models.TextChoices):
    """What happened to an event, as a message's type."""

    PUBLISHED = 'event.published', 'Published'
    CHANGED = 'event.changed', 'Changed'
    CANCELLED = 'event.cancelled', 'Cancelled'
    # Chapter 53: the Send test button's message. It is
    # about no event, and no endpoint asks for it.
    TEST = 'webhook.test', 'Test'


# What an endpoint may choose to hear about.
EVENT_KINDS = [Kind.PUBLISHED, Kind.CHANGED, Kind.CANCELLED]


class WebhookEndpoint(models.Model):
    """A partner's address, told when events change.

    Administrators add, rotate, and turn endpoints off on
    the Webhooks page. Every message is signed with the
    secret, so it must be read back: since Chapter 59 it is
    stored encrypted, not hashed (ADR-011).
    """

    url = models.URLField(max_length=500)
    description = models.CharField(max_length=100)
    kinds = models.JSONField(default=list)
    # A 50-character secret is a 164-character token.
    secret = EncryptedCharField(max_length=200,
                                default=new_secret)
    previous_secret = EncryptedCharField(max_length=200,
                                         blank=True)
    previous_until = models.DateTimeField(null=True,
                                          blank=True)
    active = models.BooleanField(default=True)
    failures_in_a_row = models.PositiveIntegerField(default=0)
    stopped_because = models.CharField(max_length=200,
                                       blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='+',
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['description', 'id']
        permissions = [
            ('manage_webhooks', 'Manage webhook endpoints'),
        ]

    def __str__(self):
        return self.description

    def wants(self, kind):
        """Return whether this endpoint hears about kind."""
        return self.active and kind in self.kinds

    def secrets_now(self):
        """Return the secrets to sign with: new, then old."""
        found = [self.secret]
        if (self.previous_secret and self.previous_until
                and self.previous_until > timezone.now()):
            found.append(self.previous_secret)
        return found

    def rotate(self):
        """Make a new secret; the old one signs for a day.

        Read again under the row's lock (AGENTS.md rule 8).
        While an earlier rotation's day is still running, a
        new one is refused: there is room for one old secret,
        and a partner may still be moving off it.
        """
        with transaction.atomic():
            saved = type(self).objects.select_for_update().get(
                pk=self.pk)
            now = timezone.now()
            until = saved.previous_until
            if until is not None and until > now:
                raise ValidationError(
                    'The last new secret still overlaps the old '
                    'one. Rotate again once that day is over.')
            saved.previous_secret = saved.secret
            saved.previous_until = now + OVERLAP
            saved.secret = new_secret()
            saved.save(update_fields=[
                'secret', 'previous_secret', 'previous_until'])
        self.refresh_from_db()

    def stop(self, because):
        """Turn the endpoint off, saying why."""
        self.active = False
        self.stopped_because = because
        self.save(update_fields=['active', 'stopped_because'])

    def start(self):
        """Turn the endpoint on again, with a clean count."""
        self.active = True
        self.stopped_because = ''
        self.failures_in_a_row = 0
        self.save(update_fields=['active', 'stopped_because',
                                 'failures_in_a_row'])


class WebhookDelivery(models.Model):
    """One message to one endpoint, and how sending went.

    The body is kept exactly as signed and sent, so every
    attempt sends the same bytes under the same id.
    """

    class Status(models.TextChoices):
        """Where the message is."""

        QUEUED = 'queued', 'Queued'
        SENT = 'sent', 'Sent'
        FAILED = 'failed', 'Failed'
        SKIPPED = 'skipped', 'Skipped'

    endpoint = models.ForeignKey(
        WebhookEndpoint, on_delete=models.CASCADE,
        related_name='deliveries',
    )
    message_id = models.CharField(
        max_length=40, unique=True, default=new_message_id,
    )
    kind = models.CharField(max_length=30, choices=Kind)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status,
                              default=Status.QUEUED)
    attempts = models.PositiveIntegerField(default=0)
    due_at = models.DateTimeField(default=timezone.now)
    last_code = models.PositiveIntegerField(null=True,
                                            blank=True)
    last_error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']
        verbose_name_plural = 'webhook deliveries'

    def __str__(self):
        return f'{self.kind} to {self.endpoint}'
