"""The accounts app's forms."""
from django import forms

from events.forms import ZONE_CHOICES

from .models import Profile

NAME_HELP = ('Shown to other members, and on the pages of '
             'events you organize.')


class SignupForm(forms.Form):
    """What Otahque asks at sign-up, beside the email."""

    display_name = forms.CharField(
        max_length=100, help_text=NAME_HELP,
    )
    timezone = forms.ChoiceField(
        choices=ZONE_CHOICES, required=False,
        label='Time zone (optional)',
    )

    def signup(self, request, user):
        """Save the extra answers once the account exists."""
        user.display_name = self.cleaned_data['display_name']
        user.save(update_fields=['display_name'])
        profile = Profile.of(user)
        profile.timezone = self.cleaned_data['timezone']
        profile.save()


class ProfileForm(forms.Form):
    """The signed-in member's own name and time zone."""

    display_name = forms.CharField(
        max_length=100, help_text=NAME_HELP,
    )
    timezone = forms.ChoiceField(
        choices=ZONE_CHOICES, required=False,
        label='Time zone (optional)',
    )

    def save(self, user):
        """Save the name to the user, the zone to Profile."""
        user.display_name = self.cleaned_data['display_name']
        user.save(update_fields=['display_name'])
        profile = Profile.of(user)
        profile.timezone = self.cleaned_data['timezone']
        profile.full_clean()
        profile.save()
