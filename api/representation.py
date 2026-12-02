"""Which events the API shows, and their full addresses."""
# The fields and their names are listed in
# docs/api/contract.md; a test compares them with
# docs/api/openapi.yaml. Nothing here names a member.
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
