"""The registrations app's forms."""
from events.forms import PartsForm


class MyPlacesForm(PartsForm):
    """My registrations' filters (Chapter 36)."""

    def __init__(self, *args, **kwargs):
        """Name My registrations' parts."""
        super().__init__(*args, **kwargs)
        self.fields['show'].choices = [
            ('registered', 'Registered'),
            ('cancelled', 'Cancelled'),
            ('past', 'Past'),
        ]
