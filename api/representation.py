"""An event as the API shows it: the contract's fields."""
# The fields and their names are listed in
# docs/api/contract.md; a test compares them with
# docs/api/openapi.yaml. Nothing here names a member.
from datetime import UTC

from django.conf import settings
from django.db.models import Prefetch
from django.utils import timezone

from events.models import Event, OrganizerAssignment


def listed():
    """Events the API shows: published or cancelled.

    Drafts never; places_left and current organizers come
    with the same few queries, however many events.
    """
    current = OrganizerAssignment.objects.filter(
        revoked_at__isnull=True
    ).select_related('member')
    return Event.objects.exclude(
        status=Event.Status.DRAFT
    ).with_places().prefetch_related(Prefetch(
        'organizer_assignments', queryset=current,
        to_attr='current_organizers'))


def upcoming():
    """Return listed events not yet ended, soonest first."""
    now = timezone.now()
    return listed().filter(ends_at__gt=now).order_by(
        'starts_at', 'id')


def absolute(path):
    """Return the full address of a path on Otahque."""
    return settings.SITE_URL + path


def in_utc(moment):
    """Return moment in UTC; an empty time stays None."""
    return moment.astimezone(UTC) if moment else None


def event_data(event):
    """Return the contract's fields for one event.

    Times stay aware datetimes: JsonResponse writes them in
    ISO 8601, and UTC ones end in Z.
    """
    return {
        'id': event.pk,
        'title': event.title,
        'description': event.description,
        'starts_at': in_utc(event.starts_at),
        'ends_at': in_utc(event.ends_at),
        'timezone': event.timezone,
        'location': event.location,
        'status': event.status,
        'capacity': event.capacity,
        'places_left': max(event.places_left, 0),
        'registration_opens_at': in_utc(
            event.registration_opens_at),
        'registration_closes_at': in_utc(
            event.registration_closes_at),
        'cancellation_deadline': in_utc(
            event.cancellation_deadline),
        'organizers': [assignment.member.display_name
                       for assignment
                       in event.current_organizers],
        'cover': (absolute(event.cover.url)
                  if event.cover else None),
        'url': absolute(event.get_absolute_url()),
    }
