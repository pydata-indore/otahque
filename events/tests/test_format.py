"""An event's format: in person, online, or hybrid."""
from datetime import timedelta
from importlib import import_module

from django.apps import apps
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from config.helpers import RUN_TASKS_NOW, as_sent, in_group
from config.helpers import save_event
from events.forms import EventForm
from events.models import Event
from registrations.tests.test_registrations import (
    soon, verified,
)

Format = Event.Format
STEP = import_module('events.migrations.0017_event_format')


def soon_draft(**changes):
    """Save a draft that starts in a week."""
    start = timezone.now() + timedelta(days=7)
    fields = {'status': Event.Status.DRAFT,
              'starts_at': start}
    return save_event(**fields | changes)


class FormatFieldTests(TestCase):
    """The field, its choices, and its default."""

    def test_an_event_is_in_person_unless_told(self):
        self.assertEqual(save_event().format, Format.IN_PERSON)

    def test_three_formats_in_order(self):
        self.assertEqual(
            [label for _, label in Format.choices],
            ['In person', 'Online', 'Hybrid'])

    def test_the_form_asks_it_before_the_place(self):
        names = list(EventForm().fields)
        self.assertIn('format', names)
        self.assertLess(names.index('format'),
                        names.index('location'))

    def test_an_unknown_format_is_refused(self):
        event = soon_draft()
        form = EventForm(as_sent(event, format='moon'),
                         instance=event)
        self.assertIn('format', form.errors)

    def test_a_copy_keeps_it(self):
        sam = in_group('sam@example.org', 'Organizers')
        event = save_event(format=Format.HYBRID)
        start = timezone.now() + timedelta(days=30)
        copy = event.copy_as_draft(sam, start)
        self.assertEqual(copy.format, Format.HYBRID)


class FormatOnPagesTests(TestCase):
    """Visitors see the format beside the place."""

    def test_the_event_page_says_it(self):
        start = timezone.now() + timedelta(days=7)
        event = save_event(starts_at=start,
                           format=Format.HYBRID)
        page = self.client.get(event.get_absolute_url())
        self.assertContains(page, 'event-format')
        self.assertContains(page, 'Hybrid')

    def test_the_home_page_cards_say_it(self):
        start = timezone.now() + timedelta(days=7)
        save_event(starts_at=start, format=Format.ONLINE,
                   location='Zoom')
        page = self.client.get(reverse('events:home'))
        self.assertContains(page, 'event-format')


class OnlineFromLocationTests(TestCase):
    """The migration marks events whose place was Online."""

    def test_online_locations_become_online(self):
        online = save_event(location=' online ')
        venue = save_event(location='Leeds Central Library')
        STEP.online_from_location(apps, None)
        online.refresh_from_db()
        venue.refresh_from_db()
        self.assertEqual(online.format, Format.ONLINE)
        self.assertEqual(venue.format, Format.IN_PERSON)


@override_settings(TASKS=RUN_TASKS_NOW)
class FormatChangeEmailTests(TestCase):
    """Holders are told when the format changes."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = soon(capacity=5)
        cls.event.add_organizer(cls.sam)
        cls.event.register(verified('sai@example.org'),
                           timezone.now())

    def test_going_online_tells_each_holder(self):
        self.client.force_login(self.sam)
        data = as_sent(self.event, format=Format.ONLINE)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse('events:edit', args=[self.event.pk]),
                data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('It is now online.', mail.outbox[0].body)


class FormatInTheAPITests(TestCase):
    """The API sends the format, and takes it on a write."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        self.api = APIClient()
        self.api.force_login(self.sam)

    def draft(self, **changes):
        start = timezone.now() + timedelta(days=10)
        fields = {'title': 'API clinic', 'location': 'Zoom',
                  'timezone': 'Asia/Kolkata', 'capacity': 20,
                  'starts_at': start.isoformat(),
                  'ends_at': (start + timedelta(hours=2)
                              ).isoformat()}
        return self.api.post('/api/v1/my/events/',
                             fields | changes, format='json')

    def test_it_is_sent(self):
        start = timezone.now() + timedelta(days=7)
        event = save_event(starts_at=start,
                           format=Format.ONLINE)
        page = self.api.get(f'/api/v1/events/{event.pk}/')
        self.assertEqual(page.json()['format'], 'online')

    def test_a_write_may_set_it(self):
        page = self.draft(format='hybrid')
        self.assertEqual(page.status_code, 201, page.content)
        event = Event.objects.get(pk=page.json()['id'])
        self.assertEqual(event.format, Format.HYBRID)

    def test_a_write_without_it_is_in_person(self):
        page = self.draft()
        self.assertEqual(page.status_code, 201, page.content)
        self.assertEqual(page.json()['format'], 'in_person')

    def test_an_unknown_format_is_a_422(self):
        page = self.draft(format='moon')
        self.assertEqual(page.status_code, 422)
        pointers = [e['pointer']
                    for e in page.json()['errors']]
        self.assertIn('#/format', pointers)


class LeftOutTests(TestCase):
    """A form sent without the format keeps the saved one."""

    def test_it_keeps_what_is_saved(self):
        event = soon_draft(format=Format.ONLINE)
        data = as_sent(event)
        del data['format']
        form = EventForm(data, instance=event)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().format, Format.ONLINE)

    def test_a_blank_one_keeps_it_too(self):
        event = soon_draft(format=Format.HYBRID)
        form = EventForm(as_sent(event, format=''),
                         instance=event)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().format, Format.HYBRID)
