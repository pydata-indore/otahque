"""Chapter 65: write one event, then read every event back.

Run inside a release's container, to show that the release can
still write and read the database it is pointed at.
"""
from datetime import timedelta

from django.utils import timezone

from events.models import Event

now = timezone.now()
Event.objects.create(
    title='Rollback probe', starts_at=now,
    ends_at=now + timedelta(hours=1), timezone='UTC',
    location='Delhi hall', capacity=10)
for event in Event.objects.order_by('pk'):
    venue = getattr(event, 'venue', '(no field)')
    print(event.pk, event.location, '| venue:', repr(venue))
