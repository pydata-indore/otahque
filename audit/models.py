"""The audit trail: who did what, and whether allowed."""
import logging
from contextvars import ContextVar

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .chain import stamp


class AuditEvent(models.Model):
    """Who did what to which record, and whether allowed.

    Rows are added, never changed.
    """

    class Action(models.TextChoices):
        """What the person tried to do."""

        CREATE_EVENT = 'create_event', 'Create an event'
        VIEW_EVENT = 'view_event', 'View an event'
        EDIT_EVENT = 'edit_event', 'Edit an event'
        PUBLISH_EVENT = 'publish_event', 'Publish an event'
        CANCEL_EVENT = 'cancel_event', 'Cancel an event'
        DELETE_EVENT = 'delete_event', 'Delete a draft'
        COPY_EVENT = 'copy_event', 'Copy an event'
        MANAGE_ORGANIZERS = (
            'manage_organizers', 'Open organizer access'
        )
        ADD_ORGANIZER = 'add_organizer', 'Add an organizer'
        REMOVE_ORGANIZER = (
            'remove_organizer', 'Remove an organizer'
        )
        JOIN_ORGANIZERS = (
            'join_organizers', 'Join the Organizers group'
        )
        LEAVE_ORGANIZERS = (
            'leave_organizers', 'Leave the Organizers group'
        )
        VIEW_ATTENDEES = (
            'view_attendees', 'Open an attendee list'
        )
        CANCEL_REGISTRATION = (
            'cancel_registration', 'Cancel a registration'
        )
        CHANGE_ANSWERS = (
            'change_answers', 'Change registration answers'
        )
        DOWNLOAD_ATTENDEES = (
            'download_attendees', 'Download an attendee list'
        )
        ANNOUNCE = 'announce', 'Send an announcement'
        # Chapter 46: the waitlist and check-in.
        LEAVE_WAITLIST = 'leave_waitlist', 'Leave a waitlist'
        VIEW_CODE = 'view_code', 'Open a check-in code'
        CHECK_IN = 'check_in', 'Check a member in'
        UNDO_CHECK_IN = 'undo_check_in', 'Undo a check-in'
        # Chapter 50: tokens for programs.
        MANAGE_TOKENS = 'manage_tokens', 'Open API tokens'
        CREATE_TOKEN = 'create_token', 'Create an API token'
        REVOKE_TOKEN = 'revoke_token', 'Revoke an API token'
        # Chapter 52: partners' webhook endpoints.
        MANAGE_WEBHOOKS = 'manage_webhooks', 'Manage webhooks'
        # Chapter 66: a member closes the account for good.
        CLOSE_ACCOUNT = 'close_account', 'Close an account'

    class Outcome(models.TextChoices):
        """Whether Otahque allowed it."""

        ALLOWED = 'allowed', 'Allowed'
        REFUSED = 'refused', 'Refused'

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True, blank=True,
        related_name='audit_events',
    )
    action = models.CharField(max_length=40, choices=Action)
    outcome = models.CharField(
        max_length=10, choices=Outcome,
        default=Outcome.ALLOWED,
    )
    target_type = models.CharField(max_length=40, blank=True)
    target_id = models.BigIntegerField(null=True, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    # Chapter 50: the token a program used, if any, so
    # "Sam via token clinic-agent" can be told from Sam.
    token = models.ForeignKey(
        'api.PersonalAccessToken', on_delete=models.PROTECT,
        null=True, blank=True, related_name='audit_events',
    )
    created_at = models.DateTimeField(default=timezone.now)
    # Chapter 66: the hash chain (audit/chain.py). Empty for
    # rows written before the chain existed.
    previous_hash = models.CharField(
        max_length=64, blank=True, default='',
        editable=False)
    row_hash = models.CharField(
        max_length=64, blank=True, default='',
        editable=False)

    class Meta:
        ordering = ['-created_at', '-id']
        default_permissions = ['view']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(outcome__in=[
                    'allowed', 'refused',
                ]),
                name='audit_outcome_valid',
                violation_error_message=(
                    'Outcome must be allowed or refused.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.get_action_display()}: {self.outcome}'


# Chapter 50: the token the current request used, set by
# the API's authentication and cleared when the request
# ends (CredentialMiddleware). A context variable belongs to
# one request, even with threads or async code.
acting_token = ContextVar('acting_token', default=None)
# Chapter 66: refusals also go to the security log.
security = logging.getLogger('otahque.security')


def record(actor, action, target=None,
           outcome=AuditEvent.Outcome.ALLOWED, **detail):
    """Add one audit row.

    Call it inside the action's own transaction, so a failed
    action leaves no row. Since Chapter 50 the row also
    names the token the request used, read from
    acting_token, so no caller has to pass it. A refused row
    also writes one security line (Chapter 66).
    """
    if actor is not None and not actor.is_authenticated:
        actor = None
    row = AuditEvent(
        actor=actor,
        action=action,
        outcome=outcome,
        target_type=(target._meta.model_name
                     if target is not None else ''),
        target_id=target.pk if target is not None else None,
        detail=detail,
        token=acting_token.get(),
    )
    with transaction.atomic():
        stamp(row)
        row.save()
    if outcome == AuditEvent.Outcome.REFUSED:
        security.warning('refused', extra={
            'user_id': actor.pk if actor else None,
        })
    return row


class CspReport(models.Model):
    """A browser's report of what the CSP blocked (59).

    One row per kind of violation: the same page, blocked
    address, directive, file, line, and browser counts up
    in seen instead of adding rows. No IP address and no
    query string are kept. prune_csp_reports deletes rows
    not seen for 30 days.
    """

    page = models.CharField(max_length=300)
    blocked = models.CharField(max_length=300)
    directive = models.CharField(max_length=60)
    source_file = models.CharField(max_length=300,
                                   blank=True)
    line = models.PositiveIntegerField(default=0)
    browser = models.CharField(max_length=20)
    seen = models.PositiveIntegerField(default=1)
    first_seen = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-last_seen', '-id']
        default_permissions = ['view']
        verbose_name = 'CSP report'
        constraints = [
            models.UniqueConstraint(
                fields=['page', 'blocked', 'directive',
                        'source_file', 'line', 'browser'],
                name='csp_report_once_per_kind',
            ),
        ]

    def __str__(self):
        return f'{self.directive}: {self.blocked}'


class FailedSignIn(models.Model):
    """One failed sign-in, for check_refusals to count (66).

    member_id is set only when the email is a member's; any
    other guess is kept without one and counts for nobody. No
    email address and no password is stored.
    """

    created_at = models.DateTimeField(default=timezone.now,
                                      db_index=True)
    member_id = models.BigIntegerField(null=True, blank=True,
                                       db_index=True)
    path = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']
        default_permissions = ['view']
        verbose_name = 'failed sign-in'

    def __str__(self):
        when = f'{self.created_at:%Y-%m-%d %H:%M}'
        return f'Failed sign-in at {when}'
