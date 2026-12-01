"""The event list and My events, a page at a time (36)."""
import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import TestCase
from django.utils import timezone

from config.helpers import in_group, save_event, save_events
from events.models import Event

User = get_user_model()


def titles(response):
    """Return the event titles a page shows, in order."""
    return re.findall(r'Event \d{3}|Now on|Ended \w+',
                      response.content.decode())


class PageTests(TestCase):
    """Thirty upcoming events make three pages."""

    @classmethod
    def setUpTestData(cls):
        first = timezone.now() + timedelta(days=1)
        save_events(30, first)

    def test_each_page(self):
        for page, first, count in [(1, 'Event 001', 12),
                                   (2, 'Event 013', 12),
                                   (3, 'Event 025', 6),
                                   ('last', 'Event 025', 6)]:
            with self.subTest(page):
                shown = titles(self.client.get(
                    f'/events/?page={page}'
                ))
                self.assertEqual(shown[0], first)
                self.assertEqual(len(shown), count)

    def test_bad_page_numbers_are_not_found(self):
        for page in ['abc', '0', '-1', '4', '999', '2.0']:
            with self.subTest(page):
                response = self.client.get(
                    f'/events/?page={page}'
                )
                self.assertEqual(response.status_code, 404)

    def test_the_current_page_is_marked(self):
        response = self.client.get('/events/?page=2')
        self.assertContains(response, 'aria-label="Pages"')
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, '?page=3')

    def test_a_fixed_number_of_queries(self):
        for page in [1, 3]:
            with self.subTest(page):
                with self.assertNumQueries(2):
                    self.client.get(f'/events/?page={page}')


class OrderTests(TestCase):
    """One order: not ended, soonest first; then ended."""

    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        save_event(title='Ended early',
                   starts_at=now - timedelta(days=9))
        save_event(title='Ended late',
                   starts_at=now - timedelta(days=2))
        save_event(title='Now on',
                   starts_at=now - timedelta(hours=1))
        save_events(2, now + timedelta(days=3))

    def test_the_order(self):
        self.assertEqual(
            titles(self.client.get('/events/')),
            ['Now on', 'Event 001', 'Event 002',
             'Ended late', 'Ended early'],
        )

    def test_ended_events_are_faded(self):
        html = self.client.get('/events/').content.decode()
        self.assertLess(html.index('Event 002'),
                        html.index('event-past'))
        self.assertLess(html.index('event-past'),
                        html.index('Ended late'))


class TieTests(TestCase):
    """Thirteen events at one moment, over two pages."""

    def test_no_event_repeats_or_goes_missing(self):
        start = timezone.now() + timedelta(days=2)
        save_events(13, start, gap=timedelta(0))
        shown = (titles(self.client.get('/events/?page=1'))
                 + titles(self.client.get('/events/?page=2')))
        self.assertEqual(
            shown, [f'Event {n:03}' for n in range(1, 14)]
        )


class FilterTests(TestCase):
    """Show: On now, Upcoming, Past; and places left."""

    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        save_event(title='Ended early',
                   starts_at=now - timedelta(days=9))
        save_event(title='Now on',
                   starts_at=now - timedelta(hours=1))
        full = save_events(2, now + timedelta(days=3),
                           capacity=1)[1]
        sai = User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        full.registrations.create(member=sai)

    def shown(self, address):
        """Return the titles the list shows at address."""
        return titles(self.client.get(address))

    def test_each_part(self):
        for show, expected in [
                ('ongoing', ['Now on']),
                ('upcoming', ['Event 001', 'Event 002']),
                ('past', ['Ended early'])]:
            with self.subTest(show):
                self.assertEqual(
                    self.shown(f'/events/?show={show}'),
                    expected,
                )

    def test_two_parts(self):
        self.assertEqual(
            self.shown('/events/?show=ongoing&show=past'),
            ['Now on', 'Ended early'],
        )

    def test_places_left_leaves_out_full_and_ended(self):
        self.assertEqual(
            self.shown('/events/?places=0&places=1'),
            ['Now on', 'Event 001'],
        )

    def test_a_bad_value_shows_everything(self):
        response = self.client.get('/events/?show=soon')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(titles(response)), 4)
        self.assertFalse(Session.objects.exists())

    def test_the_choice_is_remembered(self):
        self.client.get('/events/?show=past&places=0')
        self.assertEqual(self.shown('/events/'),
                         ['Ended early'])

    def test_page_links_keep_the_filter(self):
        save_events(14, timezone.now() + timedelta(days=5))
        response = self.client.get('/events/?show=upcoming')
        self.assertContains(response,
                            '?show=upcoming&amp;page=2')

    def test_nothing_matches(self):
        Event.objects.filter(title='Ended early').delete()
        response = self.client.get('/events/?show=past')
        self.assertContains(response,
                            'No events match these filters.')


class MyEventsTests(TestCase):
    """My events lists only this member's, by part."""

    @classmethod
    def setUpTestData(cls):
        now = timezone.now()
        cls.sam = in_group('sam@example.org', 'Organizers')
        raj = in_group('raj@example.org', 'Organizers')
        events = save_events(14, now + timedelta(days=1))
        for event in events[:13]:
            event.add_organizer(cls.sam)
        events[13].add_organizer(raj)
        draft = save_event(title='Event 900',
                           status=Event.Status.DRAFT,
                           starts_at=now + timedelta(days=30))
        draft.add_organizer(cls.sam)
        ended = save_event(title='Ended early',
                           starts_at=now - timedelta(days=9))
        ended.add_organizer(cls.sam)

    def setUp(self):
        self.client.force_login(self.sam)

    def test_only_this_members_events(self):
        shown = (titles(self.client.get('/events/manage/'))
                 + titles(self.client.get(
                     '/events/manage/?page=2')))
        self.assertEqual(len(shown), 15)
        self.assertNotIn('Event 014', shown)

    def test_each_part(self):
        for show, expected in [
                ('draft', ['Event 900']),
                ('past', ['Ended early'])]:
            with self.subTest(show):
                self.assertEqual(
                    titles(self.client.get(
                        f'/events/manage/?show={show}'
                    )),
                    expected,
                )
