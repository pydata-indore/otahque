"""The form for a partner's webhook endpoint (Chapter 52)."""
from django import forms

from . import addresses
from .models import EVENT_KINDS, WebhookEndpoint


class EndpointForm(forms.ModelForm):
    """An address, what it is for, and what it hears about."""

    kinds = forms.MultipleChoiceField(
        label='Send',
        choices=[(kind.value, kind.label)
                 for kind in EVENT_KINDS],
        widget=forms.CheckboxSelectMultiple,
        initial=EVENT_KINDS)

    class Meta:
        model = WebhookEndpoint
        fields = ['url', 'description', 'kinds']
        labels = {'url': 'Address',
                  'description': 'Partner'}
        help_texts = {
            'url': 'https:// only; it must lead to a public '
                   'address.',
        }

    def clean_url(self):
        """Refuse an address Otahque may not call."""
        url = self.cleaned_data['url']
        addresses.check(url)
        return url
