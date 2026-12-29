"""Chapter 67: a fresh 100-place event and signed-in members.

Run it only on a staging copy. It creates one published event
and a session for each of 500 demo members, and writes what
the load test needs to /tmp/load.json.
"""
import json
import os
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from events.models import Event

if os.environ.get('OTAHQUE_LOAD_TEST') != 'staging':
    raise SystemExit('Set OTAHQUE_LOAD_TEST=staging first.')

now = timezone.now()
event = Event.objects.create(
    title='Load test workshop', location='Delhi hall',
    timezone='UTC', capacity=100,
    starts_at=now + timedelta(days=7),
    ends_at=now + timedelta(days=7, hours=2),
    registration_opens_at=now - timedelta(minutes=1),
    registration_closes_at=now + timedelta(days=6),
    status=Event.Status.PUBLISHED)

members = get_user_model().objects.filter(
    email__endswith='@demo.otahque.example').order_by('pk')
sessions = []
for member in members[:500]:
    client = Client()
    client.force_login(member)
    cookie = client.cookies[settings.SESSION_COOKIE_NAME]
    sessions.append(cookie.value)

with open('/tmp/load.json', 'w') as handle:
    json.dump({'event': event.pk, 'sessions': sessions}, handle)
print('event', event.pk, 'sessions', len(sessions))
