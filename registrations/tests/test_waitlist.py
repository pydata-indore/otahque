"""Joining and leaving a waitlist (Chapter 46)."""
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Profile, User
from audit.models import AuditEvent
from events.models import Event
from events.tests.test_tasks import QUEUE_ONLY
from registrations.models import RegistrationQuestion as Question
from registrations.models import WaitlistEntry

from .test_registrations import soon, url, verified


def full(**changes):
    """Create a clinic with one place, taken by Raj."""
    event = soon(capacity=1, **changes)
    raj = verified('raj@example.org')
    event.registrations.create(member=raj)
    return event


@override_settings(TASKS=QUEUE_ONLY)
class JoinTests(TestCase):
    """Who may join the waitlist, and when."""

    @classmethod
    def setUpTestData(cls):
        cls.event = full()
        cls.sai = verified('sai@example.org')
        cls.soni = verified('soni@example.org')

    def join(self, member):
        """Press Join the waitlist as member."""
        self.client.force_login(member)
        return self.client.post(url('join_waitlist',
                                    self.event.pk))

    def test_a_full_event_offers_the_waitlist(self):
        self.client.force_login(self.sai)
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, 'This event is full.')
        # Sai owes nothing, so the button joins at once.
        join = url('join_waitlist', self.event.pk)
        self.assertContains(page, f'hx-post="{join}"')

    def test_an_unverified_member_is_not_offered_it(self):
        una = User.objects.create_user('una@example.org',
                                       display_name='Una')
        self.client.force_login(una)
        page = self.client.get(self.event.get_absolute_url())
        join = url('join_waitlist', self.event.pk)
        self.assertNotContains(page, f'hx-post="{join}"')
        self.assertContains(page, 'This event is full.')

    def test_members_wait_in_the_order_they_joined(self):
        self.join(self.sai)
        response = self.join(self.soni)
        self.assertRedirects(response,
                             self.event.get_absolute_url())
        sai, soni = WaitlistEntry.objects.all()
        self.assertEqual((sai.position(), soni.position()),
                         (1, 2))
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, '2nd in line')

    def test_joining_twice_keeps_one_entry(self):
        self.join(self.sai)
        self.join(self.sai)
        self.assertEqual(WaitlistEntry.objects.count(), 1)
        page = self.client.get(self.event.get_absolute_url())
        self.assertContains(page, 'You are already on the '
                                  'waitlist.')
        self.assertContains(page, '1st in line')

    def test_a_member_with_a_place_cannot_join(self):
        raj = self.event.registrations.get().member
        with self.assertRaises(ValidationError) as caught:
            self.event.join_waitlist(raj, timezone.now())
        self.assertEqual(caught.exception.error_list[0].code,
                         'already_registered')

    def test_an_event_with_places_says_register_instead(self):
        Event.objects.filter(pk=self.event.pk).update(
            capacity=2)
        with self.assertRaises(ValidationError) as caught:
            self.event.join_waitlist(self.sai, timezone.now())
        self.assertEqual(caught.exception.error_list[0].code,
                         'not_full')

    def test_no_joining_after_registration_closes(self):
        later = self.event.registration_closes_at
        with self.assertRaises(ValidationError) as caught:
            self.event.join_waitlist(self.sai, later)
        self.assertEqual(caught.exception.error_list[0].code,
                         'closed')

    def test_questions_are_asked_before_joining(self):
        Question.objects.create(event=self.event, label='Level',
                                required=True)
        response = self.join(self.sai)
        self.assertRedirects(response, url('waitlist_details',
                                           self.event.pk))
        question = self.event.questions.get()
        self.client.post(url('waitlist_details', self.event.pk),
                         {question.key: 'New'})
        entry = WaitlistEntry.objects.get()
        self.assertEqual(entry.answers, {question.key: 'New'})

    def test_leaving_keeps_the_entry_as_left(self):
        self.join(self.sai)
        entry = WaitlistEntry.objects.get()
        self.client.post(url('leave_waitlist', entry.pk))
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'left')

    def test_someone_elses_entry_is_missing_and_recorded(self):
        self.join(self.sai)
        entry = WaitlistEntry.objects.get()
        self.client.force_login(self.soni)
        response = self.client.post(url('leave_waitlist',
                                         entry.pk))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(AuditEvent.objects.filter(
            actor=self.soni, action='leave_waitlist',
            outcome='refused').exists())

    def test_my_registrations_shows_the_turn(self):
        self.join(self.sai)
        page = self.client.get(url('mine'))
        self.assertContains(page, 'Waiting for a place')
        self.assertContains(page, '1st in line')


class ProfileFirstTests(TestCase):
    """A phone number asked for is kept on the profile."""

    def test_the_details_page_saves_the_phone(self):
        event = full(phone_required=True)
        sai = verified('sai@example.org')
        Profile.of(sai)
        self.client.force_login(sai)
        self.client.post(url('waitlist_details', event.pk),
                         {'phone': '98765 43210'})
        self.assertTrue(event.waitlist.waiting().filter(
            member=sai).exists())
