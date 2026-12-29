"""The accounts app's forms."""
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.forms import ActivateTOTPForm
from allauth.mfa.totp.internal.auth import TOTP
from django import forms
from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from phonenumber_field.formfields import PhoneNumberField

from events.forms import ZONE_CHOICES

from .models import Profile

NAME_HELP = _('Shown to other members, and on the pages of '
              'events you organize.')
PHONE_HELP = _('Shown only to the organizers of events you '
               'register for. Without +, read as an Indian '
               'number.')
# Chapter 61: each language named in its own script, so a
# member finds theirs whatever language the page is in.
LANGUAGE_CHOICES = [
    (code, translation.get_language_info(code)['name_local'])
    for code, name in settings.LANGUAGES
]


class SignupForm(forms.Form):
    """What Otahque asks at sign-up, beside the email."""

    display_name = forms.CharField(
        max_length=100, label=_('Display name'),
        help_text=NAME_HELP,
    )
    timezone = forms.ChoiceField(
        choices=ZONE_CHOICES, required=False,
        label=_('Time zone (optional)'),
    )

    def signup(self, request, user):
        """Save the extra answers once the account exists.

        Chapter 61: a member who signs up on a Hindi page
        starts with Hindi as their language.
        """
        user.display_name = self.cleaned_data['display_name']
        user.save(update_fields=['display_name'])
        profile = Profile.of(user)
        profile.timezone = self.cleaned_data['timezone']
        profile.language = translation.get_language()
        profile.save()


class ProfileForm(forms.Form):
    """The member's name, zone, phone, and facts."""

    display_name = forms.CharField(
        max_length=100, label=_('Display name'),
        help_text=NAME_HELP,
    )
    timezone = forms.ChoiceField(
        choices=ZONE_CHOICES, required=False,
        label=_('Time zone (optional)'),
    )
    # Chapter 61: the language of emails and of the page
    # after sign-in.
    language = forms.ChoiceField(
        choices=LANGUAGE_CHOICES, required=False,
        label=_('Preferred language'),
        help_text=_('Used for your emails and for the page '
                    'you see after signing in.'),
    )
    phone = PhoneNumberField(
        required=False, label=_('Phone number (optional)'),
        help_text=PHONE_HELP,
    )
    # Facts an event may ask for (Chapter 38).
    company = forms.CharField(
        max_length=100, required=False,
        label=_('Company (optional)'),
    )
    college = forms.CharField(
        max_length=100, required=False,
        label=_('College (optional)'),
    )
    website = forms.URLField(
        required=False, label=_('Website (optional)'),
        assume_scheme='https',
    )
    announcement_emails = forms.BooleanField(
        required=False,
        label=_("Email me organizers' announcements"),
        help_text=_('Emails about your own places, and '
                    'changes to their events, are always '
                    'sent.'),
    )

    def save(self, user):
        """Save the name to the user, the rest to Profile."""
        user.display_name = self.cleaned_data['display_name']
        user.save(update_fields=['display_name'])
        profile = Profile.of(user)
        for name in ('timezone', 'phone', 'company',
                     'college', 'website',
                     'announcement_emails'):
            setattr(profile, name, self.cleaned_data[name])
        # Chapter 61: a form sent without it keeps the one
        # chosen before.
        if self.cleaned_data['language']:
            profile.language = self.cleaned_data['language']
        profile.full_clean()
        profile.save()


class OneUseActivateTOTPForm(ActivateTOTPForm):
    """allauth's form for turning on an authenticator app.

    The code is marked as used, so it cannot sign in again
    within its 30 seconds (NIST SP 800-63B-4).
    """

    def clean_code(self):
        """Mark the activation code as used."""
        code = super().clean_code()
        # A private allauth method: TwoFactorTests fails
        # if an upgrade changes it.
        unsaved = Authenticator(
            user=self.user, type=Authenticator.Type.TOTP,
        )
        TOTP(unsaved)._mark_code_used(code)
        return code


class CloseAccountForm(forms.Form):
    """The password again, and a box to say it is understood."""

    password = forms.CharField(
        label=_('Your password'), strip=False,
        widget=forms.PasswordInput(
            attrs={'autocomplete': 'current-password'}))
    understand = forms.BooleanField(
        label=_('I understand that closing removes my name and '
                'email, and cannot be undone by me.'))
