"""Chapter 67: a 10:00 rush beside ordinary browsing.

The numbers are assumptions, not measurements: 500 members
try for 100 places within one minute, while 50 visitors read
pages.
"""
import json
import queue
import random
from pathlib import Path

import urllib3
from locust import HttpUser, between, constant, events, task
from locust.exception import StopUser

urllib3.disable_warnings()  # the laptop's own certificate

DATA = json.loads(
    (Path(__file__).parent / 'load.json').read_text())
EVENT = DATA['event']
SESSIONS = queue.Queue()
for value in DATA['sessions']:
    SESSIONS.put(value)

OUTCOMES = {
    'You have a place.': 'place',
    'This event is full.': 'full',
    'Otahque is busy.': 'busy',
}


class Member(HttpUser):
    """Opens the event page, asks for a place once, leaves."""

    fixed_count = 500
    wait_time = constant(1)

    def on_start(self):
        """Sign in with a prepared session."""
        self.client.verify = False
        self.client.cookies.set('sessionid', SESSIONS.get())

    @task
    def register(self):
        """Ask for one place, then leave."""
        self.client.get(f'/events/{EVENT}/', name='event page')
        token = self.client.cookies.get('csrftoken', '')
        headers = {
            'X-CSRFToken': token, 'HX-Request': 'true',
            'Origin': self.host,
        }
        with self.client.post(
                f'/events/{EVENT}/register/', name='register',
                headers=headers, catch_response=True) as reply:
            found = [name for text, name in OUTCOMES.items()
                     if text in reply.text]
            if reply.status_code == 200 and found:
                self.environment.outcomes[found[0]] += 1
                reply.success()
            else:
                self.environment.outcomes['other'] += 1
                reply.failure(f'status {reply.status_code}')
        raise StopUser()


class Visitor(HttpUser):
    """Reads public pages while the rush happens."""

    fixed_count = 50
    wait_time = between(1, 5)

    def on_start(self):
        """Accept the laptop's own certificate."""
        self.client.verify = False

    @task(2)
    def home(self):
        """Read the home page."""
        self.client.get('/', name='home')

    @task(3)
    def event_list(self):
        """Read the event list."""
        self.client.get('/events/', name='event list')

    @task(2)
    def event(self):
        """Read one event page."""
        number = random.choice([EVENT, EVENT, 1, 2, 3])
        with self.client.get(
                f'/events/{number}/', name='event page',
                catch_response=True) as reply:
            if reply.status_code in (200, 404):
                reply.success()  # some demo events are drafts


@events.init.add_listener
def count_outcomes(environment, **kwargs):
    """Start the counts before the run."""
    environment.outcomes = {
        'place': 0, 'full': 0, 'busy': 0, 'other': 0}


@events.quitting.add_listener
def print_outcomes(environment, **kwargs):
    """Print what the members were told."""
    print('OUTCOMES', environment.outcomes)
