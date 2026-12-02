"""What a program may ask the event list for (Chapter 51)."""
# django-filter reads the query string into a form, so a bad
# value is a field error; its DRF backend raises DRF's
# ValidationError, which Otahque's handler answers as a 422
# pointing at the parameter, such as #/starts_after.
import re

import django_filters as filters
from django import forms
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_datetime

from events.models import Event

# A + in an address means a space (HTML forms' rule), so an
# unencoded +05:30 arrives as " 05:30", after the time: a
# space between the date and the time is something else.
SPACE_FOR_PLUS = re.compile(
    r'\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)? \d{2}:\d{2}$')


class OffsetDateTimeField(forms.DateTimeField):
    """A time with its offset, never guessed (Chapter 48)."""

    def to_python(self, value):
        """Return an aware datetime, or say what to fix."""
        if value in self.empty_values:
            return None
        if SPACE_FOR_PLUS.search(value):
            raise ValidationError(
                'A + in an address arrives as a space. Encode '
                'it as %%2B, or give the time in UTC with Z.')
        try:
            moment = parse_datetime(value)
        except ValueError:
            moment = None
        if moment is None:
            raise ValidationError(
                'Enter a time such as 2026-12-10T18:00:00Z.')
        if moment.tzinfo is None:
            raise ValidationError(
                'Add an offset to the time: Z or +05:30.')
        return moment


class OffsetDateTimeFilter(filters.Filter):
    """Filter on a time that must carry its offset."""

    field_class = OffsetDateTimeField


class EventFilter(filters.FilterSet):
    """The public list's four filters; all are optional."""

    starts_after = OffsetDateTimeFilter(
        field_name='starts_at', lookup_expr='gte',
        label='Starts at or after this time.')
    starts_before = OffsetDateTimeFilter(
        field_name='starts_at', lookup_expr='lt',
        label='Starts before this time.')
    has_places = filters.ChoiceFilter(
        choices=[('true', 'true'), ('false', 'false')],
        method='by_places',
        label='true: places left; false: full.')
    status = filters.ChoiceFilter(
        choices=[(s, s) for s in ('published', 'cancelled')],
        label='published or cancelled.')

    class Meta:
        model = Event
        fields = []

    def by_places(self, queryset, name, value):
        """Keep events with places left, or only full ones."""
        if value == 'true':
            return queryset.filter(places_left__gt=0)
        return queryset.filter(places_left__lte=0)
