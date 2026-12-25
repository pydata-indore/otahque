"""The calendar file of an event (Chapter 62, RFC 5545).

Times are UTC, text is escaped and folded at 75 octets, a
draft has no file, and the meeting link is in the file only
for a member holding a place.
"""

from datetime import UTC, datetime

from django.test import TestCase
from django.urls import reverse

from config.helpers import save_event
from events.models import Event
from registrations.models import Registration

from .test_meeting_visibility import member

START = datetime(2027, 1, 20, 13, 0, tzinfo=UTC)


def unfold(body):
    """Return the .ics lines with folds joined back together."""
    text = body.replace('\r\n ', '')
    return text.split('\r\n')


class CalendarFileTests(TestCase):
    """What the file says, for anyone who may see the event."""

    @classmethod
    def setUpTestData(cls):
        cls.event = save_event(
            title='Python, Django; intro',
            starts_at=START,
            timezone='Asia/Kolkata',
            location='Hall A',
            description='Bring a laptop.\nTea at four.',
        )

    def fetch(self, event=None, user=None):
        if user:
            self.client.force_login(user)
        return self.client.get(
            reverse(
                'events:calendar',
                args=[(event or self.event).pk],
            )
        )

    def test_the_file_is_utc_and_names_the_event(self):
        response = self.fetch()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'text/calendar; charset=utf-8',
        )
        self.assertIn(
            'attachment; filename="event-%d.ics"'
            % self.event.pk,
            response['Content-Disposition'],
        )
        lines = unfold(response.content.decode())
        self.assertIn('DTSTART:20270120T130000Z', lines)
        self.assertIn('DTEND:20270120T150000Z', lines)
        self.assertIn(
            f'UID:event-{self.event.pk}@127.0.0.1:8000', lines
        )
        self.assertIn('STATUS:CONFIRMED', lines)
        self.assertIn('LOCATION:Hall A', lines)
        self.assertIn(
            'URL:http://127.0.0.1:8000/events/%d/'
            % self.event.pk,
            lines,
        )

    def test_text_is_escaped(self):
        lines = unfold(self.fetch().content.decode())
        self.assertIn(r'SUMMARY:Python\, Django\; intro', lines)
        self.assertIn(
            r'DESCRIPTION:Bring a laptop.\nTea at four.', lines
        )

    def test_long_lines_fold_at_75_octets(self):
        event = save_event(title='é' * 60, starts_at=START)
        raw = self.fetch(event).content.decode()
        for line in raw.split('\r\n'):
            self.assertLessEqual(len(line.encode('utf-8')), 75)
        summary = [
            l for l in unfold(raw) if l.startswith('SUMMARY:')
        ][0]
        self.assertEqual(summary, 'SUMMARY:' + 'é' * 60)

    def test_a_cancelled_event_says_so(self):
        event = save_event(
            title='Off',
            starts_at=START,
            status=Event.Status.CANCELLED,
        )
        lines = unfold(self.fetch(event).content.decode())
        self.assertIn('STATUS:CANCELLED', lines)

    def test_a_draft_has_no_file(self):
        event = save_event(
            title='Later',
            starts_at=START,
            status=Event.Status.DRAFT,
        )
        self.assertEqual(self.fetch(event).status_code, 404)

    def test_a_visitor_gets_no_meeting_link(self):
        event = save_event(
            title='Online',
            starts_at=START,
            format=Event.Format.ONLINE,
            meeting_url='https://meet.example.org/room-9',
        )
        self.assertNotIn(
            'room-9', self.fetch(event).content.decode()
        )


class MeetingLinkInFileTests(TestCase):
    """The file carries the link for a member holding a place."""

    @classmethod
    def setUpTestData(cls):
        cls.event = save_event(
            title='Online',
            starts_at=START,
            format=Event.Format.ONLINE,
            meeting_url='https://meet.example.org/room-9',
        )
        cls.holder = member('holder@example.org')
        cls.stranger = member('stranger@example.org')
        Registration.objects.create(
            event=cls.event, member=cls.holder
        )

    def test_a_holder_gets_the_link(self):
        self.client.force_login(self.holder)
        body = self.client.get(
            reverse('events:calendar', args=[self.event.pk])
        ).content.decode()
        # A long link is folded across lines; read it unfolded.
        self.assertIn(
            'Join online: https://meet.example.org/room-9',
            ''.join(unfold(body)),
        )

    def test_a_signed_in_non_holder_does_not(self):
        self.client.force_login(self.stranger)
        body = self.client.get(
            reverse('events:calendar', args=[self.event.pk])
        ).content.decode()
        self.assertNotIn('room-9', body)

    def test_the_cache_keeps_viewers_apart(self):
        response = self.client.get(
            reverse('events:calendar', args=[self.event.pk])
        )
        self.assertIn('Cookie', response['Vary'])
