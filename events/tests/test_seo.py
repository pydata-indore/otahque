"""Search and sharing: sitemap, robots, links, JSON-LD.

Chapter 62: a sitemap lists only published events not yet
over; each page names its own address and its Hindi and
English addresses; structured data carries offsets and never
the meeting link.
"""

import json
import re
from datetime import UTC, datetime, timedelta

from django.test import TestCase
from django.utils import translation
from django.urls import reverse
from django.utils import timezone

from config.helpers import save_event
from events.models import Event
from registrations.models import Registration

from .test_meeting_visibility import member

ORIGIN = 'http://127.0.0.1:8000'


def future(days=10):
    return timezone.now() + timedelta(days=days)


class SitemapTests(TestCase):
    """Only published events that have not ended are listed."""

    @classmethod
    def setUpTestData(cls):
        cls.open = save_event(title='Open', starts_at=future())
        cls.draft = save_event(
            title='Draft',
            starts_at=future(),
            status=Event.Status.DRAFT,
        )
        cls.cancelled = save_event(
            title='Cancelled',
            starts_at=future(),
            status=Event.Status.CANCELLED,
        )
        cls.past = save_event(
            title='Past',
            starts_at=timezone.now() - timedelta(days=3),
        )

    def locations(self):
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        return response, re.findall(
            r'<loc>([^<]+)</loc>', response.content.decode()
        )

    def test_only_open_published_events_are_listed(self):
        _, locs = self.locations()
        event_locs = [
            loc
            for loc in locs
            if '/events/' in loc
            and loc.rstrip('/').split('/')[-1].isdigit()
        ]
        self.assertIn(
            f'{ORIGIN}/events/{self.open.pk}/', event_locs
        )
        for event in (self.draft, self.cancelled, self.past):
            self.assertNotIn(
                f'{ORIGIN}/events/{event.pk}/', event_locs
            )

    def test_each_entry_names_both_languages(self):
        response, _ = self.locations()
        body = response.content.decode()
        self.assertIn('hreflang="hi"', body)
        self.assertIn('hreflang="en"', body)
        self.assertIn(
            f'{ORIGIN}/hi/events/{self.open.pk}/', body
        )

    def test_the_front_page_and_list_are_listed(self):
        _, locs = self.locations()
        self.assertIn(f'{ORIGIN}/', locs)
        self.assertIn(f'{ORIGIN}/events/', locs)

    def test_addresses_use_the_scheme_of_site_url(self):
        _, locs = self.locations()
        self.assertTrue(locs)
        self.assertTrue(
            all(loc.startswith(ORIGIN + '/') for loc in locs),
            locs,
        )


class RobotsTests(TestCase):
    """robots.txt names the sitemap and skips members' pages."""

    def test_names_the_sitemap_and_skips_sign_in(self):
        response = self.client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'], 'text/plain; charset=utf-8'
        )
        body = response.content.decode()
        self.assertIn('Disallow: /accounts/', body)
        self.assertIn('Disallow: /dashboard/', body)
        self.assertIn(f'Sitemap: {ORIGIN}/sitemap.xml', body)


class LanguageLinkTests(TestCase):
    """Each page names its canonical and language addresses."""

    @classmethod
    def setUpTestData(cls):
        cls.event = save_event(title='Links', starts_at=future())

    def test_english_page(self):
        body = self.client.get(
            reverse('events:detail', args=[self.event.pk])
        ).content.decode()
        pk = self.event.pk
        self.assertIn(
            f'<link rel="canonical" '
            f'href="{ORIGIN}/events/{pk}/">',
            body,
        )
        self.assertIn(
            f'<link rel="alternate" hreflang="hi" '
            f'href="{ORIGIN}/hi/events/{pk}/">',
            body,
        )
        self.assertIn(
            f'<link rel="alternate" hreflang="x-default" '
            f'href="{ORIGIN}/events/{pk}/">',
            body,
        )

    def test_hindi_page_names_its_own_address(self):
        self.addCleanup(translation.deactivate)
        pk = self.event.pk
        body = self.client.get(
            f'/hi/events/{pk}/'
        ).content.decode()
        self.assertIn(
            f'<link rel="canonical" '
            f'href="{ORIGIN}/hi/events/{pk}/">',
            body,
        )
        self.assertIn(
            f'<link rel="alternate" hreflang="en" '
            f'href="{ORIGIN}/events/{pk}/">',
            body,
        )

    def test_a_page_in_no_language_lists_none(self):
        """The developers page is served at one address."""
        body = self.client.get('/developers/').content.decode()
        self.assertIn(
            f'<link rel="canonical" '
            f'href="{ORIGIN}/developers/">',
            body,
        )
        self.assertNotIn('hreflang', body)


class StructuredDataTests(TestCase):
    """The JSON-LD block: times, status, and no link."""

    def jsonld(self, path):
        body = self.client.get(path).content.decode()
        found = re.search(
            r'<script type="application/ld\+json">(.*?)'
            r'</script>',
            body,
            re.S,
        )
        self.assertIsNotNone(found, 'no JSON-LD block')
        return json.loads(found.group(1)), found.group(1)

    def test_times_carry_the_event_zone_offset(self):
        event = save_event(
            title='Kolkata',
            timezone='Asia/Kolkata',
            starts_at=datetime(2027, 1, 20, 13, 0, tzinfo=UTC),
        )
        data, _ = self.jsonld(
            reverse('events:detail', args=[event.pk])
        )
        self.assertEqual(data['@type'], 'Event')
        self.assertEqual(
            data['startDate'], '2027-01-20T18:30+05:30'
        )
        self.assertEqual(
            data['endDate'], '2027-01-20T20:30+05:30'
        )
        self.assertEqual(
            data['eventStatus'],
            'https://schema.org/EventScheduled',
        )
        self.assertEqual(
            data['eventAttendanceMode'],
            'https://schema.org/OfflineEventAttendanceMode',
        )

    def test_online_event_never_carries_the_meeting_link(self):
        event = save_event(
            title='Online',
            format=Event.Format.ONLINE,
            meeting_url='https://meet.example.org/secret-room',
            starts_at=future(),
        )
        data, raw = self.jsonld(
            reverse('events:detail', args=[event.pk])
        )
        self.assertNotIn('secret-room', raw)
        self.assertEqual(
            data['eventAttendanceMode'],
            'https://schema.org/OnlineEventAttendanceMode',
        )
        self.assertEqual(
            data['location'][0]['@type'], 'VirtualLocation'
        )
        self.assertEqual(
            data['location'][0]['url'],
            f'{ORIGIN}/events/{event.pk}/',
        )

    def test_markup_in_text_cannot_end_the_script(self):
        event = save_event(
            title='Quiz </script><b>x', starts_at=future()
        )
        _, raw = self.jsonld(
            reverse('events:detail', args=[event.pk])
        )
        self.assertNotIn('</script><b>', raw)
        self.assertIn('\\u003c/script', raw)

    def test_a_cancelled_event_says_so(self):
        event = save_event(
            title='Off',
            starts_at=future(),
            status=Event.Status.CANCELLED,
        )
        data, _ = self.jsonld(
            reverse('events:detail', args=[event.pk])
        )
        self.assertEqual(
            data['eventStatus'],
            'https://schema.org/EventCancelled',
        )

    def test_the_meeting_link_on_the_page_is_for_members_only(
        self,
    ):
        event = save_event(
            title='Members',
            format=Event.Format.HYBRID,
            meeting_url='https://meet.example.org/members-room',
            starts_at=future(),
        )
        holder = member('holder@example.org')
        Registration.objects.create(event=event, member=holder)
        self.client.force_login(holder)
        body = self.client.get(
            reverse('events:detail', args=[event.pk])
        ).content.decode()
        self.assertIn('members-room', body)
        self.assertNotIn(
            'members-room',
            re.search(
                r'<script type="application/ld\+json">(.*?)'
                r'</script>',
                body,
                re.S,
            ).group(1),
        )
