"""Chapter 65: rows where location and venue differ."""
from django.db.models import F

from events.models import Event

count = Event.objects.exclude(venue=F('location')).count()
print('rows that differ:', count)
