"""Who sees an online event's meeting link (Chapter 62).

Organizers and members who hold a place see it. Visitors,
people who are only on the waitlist, and members whose place
was cancelled do not. The public API never carries it.
Changes to it are audited.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent
from config.helpers import (
    confirm_email,
    event_form,
    in_group,
    save_event,
)
from events.models import Event
from registrations.models import Registration, WaitlistEntry

User = get_user_model()
LINK = 'https://meet.example.org/clinic-42'


def online_event(**changes):
    """Return a published, online event with a meeting link."""
    fields = {
        'title': 'Clinic online',
        'format': Event.Format.ONLINE,
        'meeting_url': LINK,
        'starts_at': timezone.now() + timedelta(days=3),
    }
    fields.update(changes)
    return save_event(**fields)


def member(email):
    """Return a confirmed member with no group."""
    return confirm_email(
        User.objects.create_user(
            email,
            'a-long-test-password-1',
            display_name=email.split('@')[0].title(),
        )
    )


class PageVisibilityTests(TestCase):
    """The event page shows the link to the right people only."""

    def setUp(self):
        self.event = online_event()
        self.holder = member('holder@example.org')
        Registration.objects.create(
            event=self.event, member=self.holder
        )

    def page_for(self, user=None):
        """Return the event page for a user, or for a visitor."""
        if user:
            self.client.force_login(user)
        else:
            self.client.logout()
        return self.client.get(self.event.get_absolute_url())

    def test_a_visitor_does_not_see_the_link(self):
        self.assertNotContains(self.page_for(), LINK)

    def test_a_signed_in_non_member_does_not_see_it(self):
        outsider = member('out@example.org')
        self.assertNotContains(self.page_for(outsider), LINK)

    def test_a_member_with_a_place_sees_it(self):
        self.assertContains(self.page_for(self.holder), LINK)

    def test_an_organizer_sees_it_without_a_place(self):
        sam = in_group('sam@example.org', 'Organizers')
        self.event.add_organizer(sam)
        self.assertContains(self.page_for(sam), LINK)

    def test_a_waitlisted_member_does_not_see_it(self):
        waiting = member('wait@example.org')
        WaitlistEntry.objects.create(
            event=self.event,
            member=waiting,
            status=WaitlistEntry.Status.WAITING,
        )
        self.assertNotContains(self.page_for(waiting), LINK)

    def test_a_cancelled_place_loses_it_at_once(self):
        self.assertContains(self.page_for(self.holder), LINK)
        Registration.objects.filter(member=self.holder).update(
            status=Registration.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )
        self.assertNotContains(self.page_for(self.holder), LINK)

    def test_an_in_person_event_shows_no_link(self):
        self.event.format = Event.Format.IN_PERSON
        self.event.save()
        self.assertNotContains(self.page_for(self.holder), LINK)


class ApiVisibilityTests(TestCase):
    """The public API hides it; an organizer's shows it."""

    def setUp(self):
        self.event = online_event(status=Event.Status.PUBLISHED)
        self.sam = in_group('sam@example.org', 'Organizers')
        self.event.add_organizer(self.sam)

    def test_the_public_api_never_has_the_link(self):
        response = self.client.get(
            f'/api/v1/events/{self.event.pk}/'
        )
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertNotIn('meeting_url', body)
        self.assertNotIn(LINK, body)
        self.assertIn('"format":"online"', body)

    def test_the_organizer_api_has_the_link(self):
        self.client.force_login(self.sam)
        response = self.client.get(
            f'/api/v1/my/events/{self.event.pk}/'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['meeting_url'], LINK)


class ChangeAuditTests(TestCase):
    """Changing the link is recorded with the other changes."""

    def test_a_new_link_is_audited(self):
        sam = in_group('sam@example.org', 'Organizers')
        start = timezone.now() + timedelta(days=5)
        event = save_event(
            status=Event.Status.DRAFT,
            description='A talk.',
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )
        event.add_organizer(sam)
        self.client.force_login(sam)
        self.client.post(
            f'/events/{event.pk}/edit/',
            event_form(
                event,
                format=Event.Format.ONLINE,
                meeting_url=LINK,
                version=event.version,
                starts_at=f'{event.starts_at:%Y-%m-%dT%H:%M}',
                ends_at=f'{event.ends_at:%Y-%m-%dT%H:%M}',
            ),
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.EDIT_EVENT,
                detail__fields__contains=['meeting_url'],
            ).exists()
        )


class ReminderLinkTests(TestCase):
    """A reminder to a place holder has the link once."""

    def setUp(self):
        self.holder = member('remind@example.org')

    def test_an_online_reminder_has_the_link(self):
        from events import emails

        event = online_event()
        Registration.objects.create(
            event=event, member=self.holder
        )
        delivery, new = emails.reminder(event, self.holder, 24)
        self.assertTrue(new)
        self.assertIn(LINK, ' '.join(delivery.lines))

    def test_an_in_person_reminder_has_no_link(self):
        from events import emails

        event = online_event(format=Event.Format.IN_PERSON)
        Registration.objects.create(
            event=event, member=self.holder
        )
        delivery, new = emails.reminder(event, self.holder, 24)
        self.assertNotIn(LINK, ' '.join(delivery.lines))
