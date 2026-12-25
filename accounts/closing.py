"""Close a member's account and anonymize it (Chapter 66).

The member confirms with the password, and the last current
organizer of a live event cannot close (Chapter 30). What
names the member goes: contact details, the photo, answers,
linked sign-ins, and tokens. Registrations and attendance
stay, so an event's counts do not change.
"""
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.socialaccount.models import SocialAccount
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.models import Profile
from audit.models import AuditEvent, record
from events.models import lock_events_run_by
from registrations.models import Registration, WaitlistEntry


class LastOrganizer(Exception):
    """The member is a live event's only current organizer."""


def close_account(member, password):
    """Anonymize the member; refuse if the password is wrong."""
    if not member.check_password(password):
        raise PermissionError('wrong password')
    with transaction.atomic():
        type(member).objects.select_for_update(
            no_key=True).get(pk=member.pk)
        lock_events_run_by(member)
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
    profile.save()
    if photo:
        # After commit: a closure that fails keeps the file.
        transaction.on_commit(lambda: storage.delete(photo))
