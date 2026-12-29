"""Close a member's account and anonymize it (Chapter 66).

The member confirms with the password, and the last current
organizer of a live event cannot close (Chapter 30). What
names the member goes: contact details, the photo, answers,
linked sign-ins, and tokens. Places at events still to come
go to the next waiting member. Past registrations and
attendance stay, so an event's counts do not change.
"""
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile
from audit.models import AuditEvent, record
from events.models import Event
from registrations.models import Registration, WaitlistEntry


class LastOrganizer(Exception):
    """The member is a live event's only current organizer."""


def lock_events_of(member, now):
    """Lock every event the closure changes, lowest id first.

    The ones the member runs, holds a place at, or waits for.
    One order for everybody, and before the first record(),
    so two closures cannot wait for each other.
    """
    ids = {
        *member.organizer_assignments.filter(
            revoked_at__isnull=True,
        ).values_list('event_id', flat=True),
        *future_places(member, now).values_list(
            'event_id', flat=True),
        *member.waitlist_entries.waiting().values_list(
            'event_id', flat=True),
    }
    for event in Event.objects.filter(
            pk__in=ids).order_by('pk'):
        event.locked()


def future_places(member, now):
    """Return the member's places at events still to come."""
    return member.registrations.active().filter(
        event__starts_at__gt=now)


def close_account(member, password):
    """Anonymize the member; refuse if the password is wrong."""
    if not member.check_password(password):
        raise PermissionError('wrong password')
    with transaction.atomic():
        get_user_model().objects.select_for_update(
            no_key=True).get(pk=member.pk)
        now = timezone.now()
        lock_events_of(member, now)
        # The waitlists first: a place freed below must not
        # go to this member's own entry.
        for entry in member.waitlist_entries.waiting():
            entry.leave(now)
        for place in future_places(member, now):
            place.cancel(now)
        # revoke() locks the event and refuses the last one,
        # so two organizers closing at once cannot both go.
        for held in member.organizer_assignments.filter(
                revoked_at__isnull=True).select_related('event'):
            try:
                held.revoke(member)
            except ValidationError as error:
                raise LastOrganizer(
                    'assign another organizer first') from error
        Registration.objects.filter(member=member).update(
            answers={})
        WaitlistEntry.objects.filter(member=member).update(
            answers={})
        forget_profile(member)
        for token in member.tokens.active():
            token.revoke(member)
        for model in (EmailAddress, SocialAccount,
                      Authenticator):
            model.objects.filter(user=member).delete()
        member.email = f'closed-{member.pk}@closed.invalid'
        member.display_name = 'Closed member'
        member.is_active = False
        member.set_unusable_password()
        member.save()
        record(member, AuditEvent.Action.CLOSE_ACCOUNT, member)


def forget_profile(member):
    """Empty the facts events may ask for; delete the photo."""
    profile = Profile.of(member)
    photo = profile.photo.name
    storage = profile.photo.storage
    for name in ('phone', 'company', 'college', 'website',
                 'photo'):
        setattr(profile, name, '')
    profile.announcement_emails = False
    profile.save()
    if photo:
        # After commit: a closure that fails keeps the file.
        transaction.on_commit(lambda: storage.delete(photo))
