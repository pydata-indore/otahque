"""The Ledger rails: an event's pages, and an account's."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from config.helpers import in_group, save_event
from events.models import Event


class EventRailTests(TestCase):
    """One event's pages link to each other, as allowed."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = save_event(status=Event.Status.PUBLISHED)
        cls.event.add_organizer(cls.sam)

    def page(self, name):
        """Return the named page of the event."""
        return self.client.get(
            reverse(name, args=[self.event.pk]))

    def link(self, name):
        """Return the href attribute of the named page."""
        return f'href="{reverse(name, args=[self.event.pk])}"'

    def test_an_organizer_sees_the_event_pages(self):
        self.client.force_login(self.sam)
        page = self.page('events:pictures')
        self.assertContains(page, 'aria-label="This event"')
        for name in ['events:edit', 'events:announcements',
                     'registrations:attendees',
                     'registrations:door']:
            with self.subTest(name):
                self.assertContains(page, self.link(name))
        self.assertNotContains(
            page, self.link('events:organizers'))

    def test_the_page_shown_is_marked(self):
        self.client.force_login(self.sam)
        page = self.page('registrations:attendees')
        here = reverse('registrations:attendees',
                       args=[self.event.pk])
        self.assertContains(
            page, f'href="{here}" aria-current="page"')

    def test_no_link_to_a_page_that_would_refuse(self):
        admin = in_group('ada@example.org', 'Organizers',
                         is_superuser=True)
        self.client.force_login(admin)
        page = self.page('registrations:attendees')
        self.assertContains(
            page, self.link('events:organizers'))
        for name in ['events:edit', 'events:pictures',
                     'registrations:door']:
            with self.subTest(name):
                self.assertNotContains(page, self.link(name))


class AccountRailTests(TestCase):
    """The account pages link to each other."""

    def page(self, member):
        """Return the profile page as member sees it."""
        self.client.force_login(member)
        return self.client.get(reverse('accounts:profile'))

    def test_a_member_has_no_token_link(self):
        member = get_user_model().objects.create_user(
            'mo@example.org', display_name='Mo')
        page = self.page(member)
        self.assertContains(page, 'aria-label="Your account"')
        self.assertNotContains(
            page, f'href="{reverse("tokens")}"')

    def test_an_organizer_has_the_token_link(self):
        page = self.page(
            in_group('sam@example.org', 'Organizers'))
        self.assertContains(page, f'href="{reverse("tokens")}"')
