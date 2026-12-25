"""The member dashboard at /dashboard/ (Chapter 62)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.utils import translation
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from config.helpers import (
    SAI_PASSWORD,
    confirm_email,
    in_group,
    save_event,
)
from events.models import Announcement, Event
from registrations.models import Registration

User = get_user_model()


def member(email):
    """Return a confirmed member with no group."""
    return confirm_email(
        User.objects.create_user(
            email,
            SAI_PASSWORD,
            display_name=email.split('@')[0].title(),
        )
    )


def member_with_places(count, email='mei@example.org'):
    """Return a member with places at count events."""
    member_ = member(email)
    now = timezone.now()
    for number in range(count):
        event = save_event(
            title=f'Place {number:02}',
            starts_at=now + timedelta(days=number + 1),
        )
        Registration.objects.create(event=event, member=member_)
    return member_


class DashboardAccessTests(TestCase):
    """Only signed-in members see the dashboard."""

    def test_a_visitor_is_sent_to_sign_in(self):
        response = self.client.get('/dashboard/')
        self.assertRedirects(
            response,
            f"{reverse('account_login')}?next=/dashboard/",
            fetch_redirect_response=False,
        )

    def test_the_home_page_stays_public(self):
        self.assertEqual(self.client.get('/').status_code, 200)


class DashboardLanguageTests(TestCase):
    """The Hindi dashboard shows Hindi, not English."""

    def test_the_empty_state_is_in_hindi(self):
        self.addCleanup(translation.deactivate)
        self.client.force_login(member('hi@example.org'))
        response = self.client.get('/hi/dashboard/')
        self.assertContains(
            response, 'आपकी कोई आने वाली जगह नहीं है।'
        )
        self.assertNotContains(
            response, 'You have no upcoming places.'
        )


class DashboardPanelTests(TestCase):
    """The three panels, bounded, with an empty state."""

    def test_the_empty_state_is_shown(self):
        member_ = member('new@example.org')
        self.client.force_login(member_)
        response = self.client.get('/dashboard/')
        self.assertContains(
            response, 'You have no upcoming places.'
        )

    def test_places_are_listed_next_first(self):
        member = member_with_places(3)
        self.client.force_login(member)
        shown = [
            place.event.title
            for place in self.client.get('/dashboard/').context[
                'places'
            ]
        ]
        self.assertEqual(
            shown, ['Place 00', 'Place 01', 'Place 02']
        )

    def test_cancelled_and_past_places_are_left_out(self):
        member = member_with_places(1)
        past = save_event(
            title='Last week',
            starts_at=timezone.now() - timedelta(days=7),
        )
        Registration.objects.create(event=past, member=member)
        cancelled = save_event(
            title='Cancelled',
            starts_at=timezone.now() + timedelta(days=9),
        )
        place = Registration.objects.create(
            event=cancelled,
            member=member,
        )
        Registration.objects.filter(pk=place.pk).update(
            status=Registration.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )
        self.client.force_login(member)
        shown = [
            place.event.title
            for place in self.client.get('/dashboard/').context[
                'places'
            ]
        ]
        self.assertEqual(shown, ['Place 00'])

    def test_each_list_stops_at_five_with_a_see_all_link(self):
        member = member_with_places(7)
        self.client.force_login(member)
        response = self.client.get('/dashboard/')
        self.assertEqual(len(response.context['places']), 5)
        self.assertContains(
            response, reverse('registrations:mine')
        )

    def test_events_i_organize_are_listed(self):
        member_ = in_group('org@example.org', 'Organizers')
        event = save_event(
            title='Mine to run',
            starts_at=timezone.now() + timedelta(days=3),
        )
        event.add_organizer(member_)
        self.client.force_login(member_)
        response = self.client.get('/dashboard/')
        self.assertEqual(
            [e.title for e in response.context['organized']],
            ['Mine to run'],
        )
        self.assertContains(
            response,
            reverse('events:manage'),
        )

    def test_announcements_only_for_events_i_hold_or_run(self):
        member = member_with_places(1)
        held = Event.objects.get(title='Place 00')
        other = save_event(title='Elsewhere')
        Announcement.objects.create(
            event=held, body='Bring a pen'
        )
        Announcement.objects.create(
            event=other, body='Not for you'
        )
        self.client.force_login(member)
        bodies = [
            a.body
            for a in self.client.get('/dashboard/').context[
                'news'
            ]
        ]
        self.assertEqual(bodies, ['Bring a pen'])


class DashboardQueryTests(TestCase):
    """The number of queries does not grow with the places."""

    def test_query_count_is_fixed(self):
        small = member_with_places(1)
        self.client.force_login(small)
        with CaptureQueriesContext(connection) as few:
            self.client.get('/dashboard/')
        big = member_with_places(6, 'big@example.org')
        self.client.force_login(big)
        with CaptureQueriesContext(connection) as many:
            self.client.get('/dashboard/')
        self.assertEqual(len(few), len(many))
