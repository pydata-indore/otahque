"""The form for a new API token (Chapter 50)."""
from django import forms

from .models import DAYS, PersonalAccessToken


class TokenForm(forms.Form):
    """Name a token, choose its scopes and how long it lasts."""

    name = forms.CharField(
        max_length=60,
        help_text='What uses it, such as "nightly import".')
    scopes = forms.MultipleChoiceField(
        choices=PersonalAccessToken.Scope.choices,
        widget=forms.CheckboxSelectMultiple,
        initial=[PersonalAccessToken.Scope.READ],
        help_text='Give it only what the program needs.')
    days = forms.TypedChoiceField(
        label='Expires after', coerce=int, initial=90,
        choices=[(d, f'{d} days') for d in DAYS])
