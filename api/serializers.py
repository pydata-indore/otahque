"""Events in and out of the API, with DRF (Chapter 48)."""
# A serializer is to the API what a form is to a page: it
# turns an event into the contract's fields, and checks and
# converts what a client sends. The rules themselves stay on
# the model, which full_clean() runs, as the edit page does.
from datetime import UTC

from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import (
    ValidationError as ModelError,
)
from django.db import models
from rest_framework import serializers

from events.models import Event

from .representation import absolute

# The fields a client may set, on a new draft or an edit.
WRITABLE = [
    'title', 'description', 'starts_at', 'ends_at',
    'timezone', 'location', 'format', 'capacity',
    'registration_opens_at', 'registration_closes_at',
    'cancellation_deadline', 'meeting_url',
]
# A rule on two fields, checked by the database, belongs to
# the field a person would change to fix it.
CONSTRAINT_FIELDS = {
    'event_capacity_gt_0': 'capacity',
    'event_ends_after_start': 'ends_at',
    'event_opens_before_closes': 'registration_opens_at',
    'event_closes_by_start': 'registration_closes_at',
    'event_deadline_by_start': 'cancellation_deadline',
}
FIELD_OF_MESSAGE = {
    str(rule.violation_error_message): CONSTRAINT_FIELDS[
        rule.name]
    for rule in Event._meta.constraints
    if rule.name in CONSTRAINT_FIELDS
}


class UTCDateTimeField(serializers.DateTimeField):
    """A time sent in UTC, ending in Z, whoever asks.

    DRF would show times in the active zone, which Otahque
    sets to the viewer's own (Chapter 23).
    """

    def __init__(self, **kwargs):
        """Use UTC, not the viewer's zone."""
        super().__init__(default_timezone=UTC, **kwargs)


class OffsetDateTimeField(UTCDateTimeField):
    """A time from a client, which must carry its offset.

    Without one, DRF would read it in the active zone: the
    sender's profile zone, not the event's (N48.4).
    """

    default_error_messages = {
        'offset': 'Include an offset, such as Z or +05:30.',
    }

    def enforce_timezone(self, value):
        """Refuse a naive time; keep an aware one, in UTC."""
        if value.tzinfo is None:
            self.fail('offset')
        return super().enforce_timezone(value)


# ModelSerializer picks a serializer field for each model
# field from this table; times get Otahque's own.
UTC_MAPPING = {
    **serializers.ModelSerializer.serializer_field_mapping,
    models.DateTimeField: UTCDateTimeField,
}
SHOWN = {'id', 'status', 'places_left', 'organizers',
         'cover', 'url', 'version'}


class EventSerializer(serializers.ModelSerializer):
    """An event as the public API shows it (Chapter 47)."""

    serializer_field_mapping = UTC_MAPPING
    places_left = serializers.SerializerMethodField()
    organizers = serializers.SerializerMethodField()
    cover = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'description', 'starts_at',
            'ends_at', 'timezone', 'location', 'format',
            'status',
            'capacity', 'places_left',
            'registration_opens_at',
            'registration_closes_at',
            'cancellation_deadline', 'organizers', 'cover',
            'url',
        ]
        # Only ever sent, so every field is always there
        # (Chapter 49: the OpenAPI file lists them required).
        read_only_fields = fields

    def get_places_left(self, event) -> int:
        """Return the places left, never below 0."""
        return max(event.places_left, 0)

    def get_organizers(self, event) -> list[str]:
        """Return the current organizers' display names."""
        return [assignment.member.display_name
                for assignment in event.current_organizers]

    def get_cover(self, event) -> str | None:
        """Return the cover's full address, or None."""
        return absolute(event.cover.url) if event.cover else None

    def get_url(self, event) -> str:
        """Return the full address of the event's page."""
        return absolute(event.get_absolute_url())


class MyEventSerializer(serializers.ModelSerializer):
    """An organizer's own event: what they may change.

    Every field here changes only through an edit, a
    publish, or a cancel, and each of those is a new
    version, so "v{version}" is a true ETag for it.
    """

    serializer_field_mapping = UTC_MAPPING
    url = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ['id', 'status', *WRITABLE, 'url']
        read_only_fields = fields

    def get_url(self, event) -> str:
        """Return the full address of the event's page."""
        return absolute(event.get_absolute_url())


class EventWriteSerializer(serializers.ModelSerializer):
    """What a client may send to create or change an event.

    Unknown and read-only fields are refused by name, not
    ignored as DRF would; times need an offset; and a new
    time zone must come with the times it changes.
    """

    serializer_field_mapping = {
        **UTC_MAPPING,
        models.DateTimeField: OffsetDateTimeField,
    }
    # Declared, not built from the model: a model's integer
    # gets its database's own limit, which differs between
    # SQLite and PostgreSQL, and so would the OpenAPI file
    # (Chapter 49). The model's rule still checks it.
    capacity = serializers.IntegerField()

    class Meta:
        model = Event
        fields = WRITABLE

    def to_internal_value(self, data):
        """Refuse fields this serializer does not take."""
        if not isinstance(data, dict):
            raise serializers.ValidationError(
                'Send a JSON object.')
        refused = {}
        for name in data:
            if name in WRITABLE:
                continue
            refused[name] = (
                'This field cannot be set through the API.'
                if name in SHOWN
                else 'Events have no field with this name.')
        if refused:
            raise serializers.ValidationError(refused)
        return super().to_internal_value(data)

    def validate(self, attrs):
        """Refuse a new zone without the times it moves."""
        event = self.instance
        zone = attrs.get('timezone')
        if (event is not None and zone
                and zone != event.timezone
                and not {'starts_at', 'ends_at'} <= set(attrs)):
            raise serializers.ValidationError({
                'timezone': 'Send starts_at and ends_at with '
                            'a new time zone, so its times '
                            'are what you mean.'})
        return attrs


def model_checked(event):
    """Run the model's rules on event, as the edit page does.

    A rule the database checks (end after start, capacity
    above 0) is reported on its field, not the request.
    """
    try:
        event.full_clean()
    except ModelError as error:
        errors = error.message_dict
        for message in errors.pop(NON_FIELD_ERRORS, []):
            name = FIELD_OF_MESSAGE.get(message,
                                        NON_FIELD_ERRORS)
            errors.setdefault(name, []).append(message)
        raise serializers.ValidationError(errors)


class ProblemSerializer(serializers.Serializer):
    """A problem-details body, for the OpenAPI file only."""

    type = serializers.CharField()
    title = serializers.CharField()
    status = serializers.IntegerField()
    detail = serializers.CharField()


class FieldErrorSerializer(serializers.Serializer):
    """One item of a 422 problem's errors list."""

    pointer = serializers.CharField(
        help_text='A JSON Pointer, such as #/capacity.')
    detail = serializers.CharField()


class InvalidSerializer(ProblemSerializer):
    """A 422 problem: invalid fields, each one pointed at."""

    errors = FieldErrorSerializer(many=True)
