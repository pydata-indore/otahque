"""The public event page: draft banner, tools, and jump."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.helpers import in_group, save_event
from events.models import Event
from events.tests.test_editor import ready_draft, soon_draft


class DraftBannerTests(TestCase):
    """A draft's page says what is left, for its editors."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        self.client.force_login(self.sam)

    def test_counts_what_is_left_and_links_the_editor(self):
        draft = soon_draft()
        draft.add_organizer(self.sam)
        page = self.client.get(draft.get_absolute_url())
        self.assertContains(page, 'Draft: only its organizers')
        self.assertContains(
            page, '3 things left before it can be published.')
        edit = reverse('events:edit', args=[draft.pk])
        self.assertContains(page, f'href="{edit}"')
        self.assertContains(page, 'Back to the editor')

    def test_a_ready_draft_says_so(self):
        draft = ready_draft()
        draft.add_organizer(self.sam)
        page = self.client.get(draft.get_absolute_url())
        self.assertContains(page, 'Ready to publish.')
        self.assertNotContains(page, 'left before it can be')


class OrganizerToolsTests(TestCase):
    """The organizer links are one card, for editors only."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        start = timezone.now() + timedelta(days=7)
        cls.event = save_event(starts_at=start)
        cls.event.add_organizer(cls.sam)

    def test_an_organizer_sees_the_tools(self):
        self.client.force_login(self.sam)
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, 'Organizer tools')
        self.assertContains(page, 'Edit event')

    def test_a_visitor_does_not(self):
        page = self.client.get(self.event.get_absolute_url())
        self.assertNotContains(page, 'Organizer tools')
        self.assertNotContains(page, 'Edit event')


class RegisterJumpTests(TestCase):
    """Phones get a link down to registration while it can

    matter: a published event that has not ended.
    """

    jump = 'Go to registration'

    def test_an_upcoming_event_has_the_link(self):
        start = timezone.now() + timedelta(days=7)
        event = save_event(starts_at=start)
        page = self.client.get(event.get_absolute_url())
        self.assertContains(page, 'href="#register"')
        self.assertContains(page, self.jump)

    def test_an_ended_event_does_not(self):
        start = timezone.now() - timedelta(days=7)
        event = save_event(starts_at=start)
        page = self.client.get(event.get_absolute_url())
        self.assertNotContains(page, self.jump)

    def test_a_cancelled_event_does_not(self):
        start = timezone.now() + timedelta(days=7)
        event = save_event(starts_at=start,
                           status=Event.Status.CANCELLED)
        page = self.client.get(event.get_absolute_url())
        self.assertNotContains(page, self.jump)
        self.assertNotContains(page, 'data-live=')
        self.assertContains(page, 'Event cancelled')
        self.assertContains(
            page, 'Registration is\n      closed.')


class OnlineCardTests(TestCase):
    """The online format does not repeat as a location."""

    def test_an_online_card_has_one_online_label(self):
        start = timezone.now() + timedelta(days=7)
        save_event(
            title='Remote clinic', starts_at=start,
            location='Online', format=Event.Format.ONLINE)
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, 'Remote clinic')
        self.assertContains(page, 'event-format-online')
        self.assertNotContains(page, '<span>Online</span>')
