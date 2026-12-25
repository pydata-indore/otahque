"""Personal access tokens, for programs (Chapter 50)."""
import hashlib
import hmac
import re
import secrets
import string
from contextlib import contextmanager
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import (
    OperationalError, connection, models, transaction,
)
from django.utils import timezone

from audit.models import AuditEvent, record
from events.models import (
    LOCK_NOT_AVAILABLE, LOCK_TIMEOUT, REASONS,
)

# otq_, an id of 8, then a secret of 32: about 190 random
# bits. The prefix lets secret scanners spot a leaked one.
TEXT = re.compile(r'otq_([a-z0-9]{8})_([A-Za-z0-9]{32})')
MOST_ACTIVE = 5
DAYS = [7, 30, 90]
# Who may make tokens: organizers, who may add and change
# events (Chapter 30's group), not administrators.
ORGANIZER = ['events.add_event', 'events.change_event']


def random_text(length, alphabet):
    """Return length characters chosen by secrets."""
    return ''.join(secrets.choice(alphabet)
                   for _ in range(length))


def digest(secret):
    """Return the SHA-256 of secret, in hexadecimal.

    A slow password hash protects guessable secrets; this
    one is random and long, so a fast hash is enough.
    """
    return hashlib.sha256(secret.encode()).hexdigest()


@contextmanager
def waits_limited():
    """Wait for a row lock at most LOCK_TIMEOUT, then say busy.

    As Event.locked() does (Chapter 33, AGENTS.md rule 8);
    use it inside the transaction that takes the lock.
    """
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SET LOCAL lock_timeout = %s',
                           [LOCK_TIMEOUT])
    try:
        yield
    except OperationalError as error:
        code = getattr(error.__cause__, 'sqlstate', None)
        if code != LOCK_NOT_AVAILABLE:
            raise
        raise ValidationError(REASONS['busy']) from None

class TokenQuerySet(models.QuerySet):
    """Ways to narrow a set of tokens."""

    def active(self):
        """Return tokens not revoked and not yet expired."""
        return self.filter(revoked_at__isnull=True,
                           expires_at__gt=timezone.now())


class PersonalAccessToken(models.Model):
    """A credential a member gives a program, not a password.

    Only a hash of its secret is stored; the full text is
    shown once, when it is made. It acts for its owner,
    never with more than the owner may do now, and only
    for the scopes it carries.
    """

    class Scope(models.TextChoices):
        """What a token may be used for, one per action."""

        READ = 'read', 'Read your events'
        WRITE = 'write', 'Create drafts and change events'
        PUBLISH = 'publish', 'Publish and cancel events'
        DELETE = 'delete', 'Delete drafts'

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='tokens',
    )
    name = models.CharField(max_length=60)
    key = models.CharField(max_length=8, unique=True)
    secret_hash = models.CharField(max_length=64)
    scopes = models.JSONField(default=list)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    objects = TokenQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.name} ({self.shown})'

    @property
    def shown(self):
        """Return the part of the token safe to show."""
        return f'otq_{self.key}_…'

    def is_active(self):
        """Return whether the token may still be used."""
        return (self.revoked_at is None
                and self.expires_at > timezone.now())

    def allows(self, scope):
        """Return whether the token carries scope."""
        return scope in self.scopes

    @classmethod
    def issue(cls, owner, name, scopes, days=90):
        """Make a token for owner; return it and its text.

        Only organizers may, and at most five active each.
        The owner's row is locked while counting, so two
        requests at once cannot both make the fifth.
        """
        if not owner.has_perms(ORGANIZER):
            raise ValidationError(
                'Only organizers may create tokens.')
        with transaction.atomic(), waits_limited():
            get_user_model().objects.select_for_update(
                no_key=True).get(pk=owner.pk)
            if cls.objects.filter(
                    owner=owner).active().count() >= MOST_ACTIVE:
                raise ValidationError(
                    'You have five active tokens. Revoke one '
                    'before you create another.')
            secret = random_text(
                32, string.ascii_letters + string.digits)
            token = cls(
                owner=owner, name=name,
                key=random_text(
                    8, string.ascii_lowercase + string.digits),
                secret_hash=digest(secret),
                scopes=[s for s in cls.Scope.values
                        if s in scopes],
                expires_at=timezone.now() + timedelta(days=days),
            )
            token.full_clean()
            token.save()
            record(owner, AuditEvent.Action.CREATE_TOKEN, token,
                   name=name, scopes=token.scopes, days=days)
        return token, f'otq_{token.key}_{secret}'

    @classmethod
    def find(cls, text):
        """Return the token text names, or None.

        The key finds the row; the secret's hash is compared
        in constant time, so timing says nothing about it.
        """
        found = TEXT.fullmatch(text)
        if found is None:
            return None
        token = cls.objects.select_related('owner').filter(
            key=found[1]).first()
        if token is None or not hmac.compare_digest(
                token.secret_hash, digest(found[2])):
            return None
        return token

    def touch(self):
        """Note that the token was used, at most each minute.

        One write per minute is enough to see a token in use,
        and spares the database a write on every request.
        """
        now = timezone.now()
        minute_ago = now - timedelta(minutes=1)
        if (self.last_used_at is None
                or self.last_used_at < minute_ago):
            self.last_used_at = now
            type(self).objects.filter(pk=self.pk).update(
                last_used_at=now)

    def revoke(self, by):
        """Stop the token working from now; record who did.

        One UPDATE that matches only a token still working:
        of two revokes at once, one changes it and is
        recorded (AGENTS.md rule 8).
        """
        with transaction.atomic(), waits_limited():
            changed = type(self).objects.filter(
                pk=self.pk, revoked_at__isnull=True,
            ).update(revoked_at=timezone.now())
            self.refresh_from_db(fields=['revoked_at'])
            if changed:
                record(by, AuditEvent.Action.REVOKE_TOKEN, self,
                       name=self.name)
