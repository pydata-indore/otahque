"""A freed place goes to the first member waiting (46)."""
from unittest import mock

from django.db import connection
from django.test import (
    TestCase, override_settings, skipUnlessDBFeature,
)
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from config.helpers import as_sent, in_group
from events.models import REASONS, Delivery, Event, refusal
from events.tests.test_tasks import QUEUE_ONLY
from registrations.models import Registration
from registrations.models import RegistrationQuestion as Question
from registrations.models import WaitlistEntry

from .test_waitlist import full
from .test_registrations import url, verified


@override_settings(TASKS=QUEUE_ONLY)
class PromotionTests(TestCase):
    """A freed place goes to the first member waiting."""

    @classmethod
    def setUpTestData(cls):
        cls.event = full()
        cls.raj_place = cls.event.registrations.get()
        cls.sai = verified('sai@example.org')
        cls.soni = verified('soni@example.org')
        now = timezone.now()
        cls.event.join_waitlist(cls.sai, now)
        cls.event.join_waitlist(cls.soni, now)

    def test_a_cancel_gives_the_place_to_the_first(self):
        self.raj_place.cancel(timezone.now())
        place = self.event.place_of(self.sai)
        self.assertEqual(place.source, 'waitlist')
        entry = WaitlistEntry.objects.get(member=self.sai)
        self.assertEqual((entry.status, entry.place),
                         ('promoted', place))
        self.assertIsNone(self.event.place_of(self.soni))
        self.assertEqual(self.event.places_taken(), 1)

    def test_the_promoted_member_is_emailed(self):
        self.raj_place.cancel(timezone.now())
        delivery = Delivery.objects.get(
            key__startswith='promoted')
        self.assertEqual(delivery.member, self.sai)
        self.assertEqual(delivery.subject,
                         'A place came up: Django clinic')

    def test_the_next_one_moves_up(self):
        self.raj_place.cancel(timezone.now())
        soni = WaitlistEntry.objects.get(member=self.soni)
        self.assertEqual(soni.position(), 1)

    def test_a_member_who_owes_an_answer_is_skipped(self):
        Question.objects.create(event=self.event, label='Level',
                                required=True)
        self.raj_place.cancel(timezone.now())
        self.assertIsNone(self.event.place_of(self.sai))
        sai = WaitlistEntry.objects.get(member=self.sai)
        self.assertEqual(sai.status, 'waiting')
        self.assertIsNotNone(sai.skipped_at)
        self.assertTrue(Delivery.objects.filter(
            key=f'skipped:{sai.pk}:{self.sai.pk}').exists())
        # Soni owes the answer too: nobody is promoted, and
        # the place stays free for anyone who registers.
        self.assertEqual(self.event.places_taken(), 0)

    def test_answering_takes_the_free_place(self):
        question = Question.objects.create(
            event=self.event, label='Level', required=True)
        self.raj_place.cancel(timezone.now())
        self.client.force_login(self.sai)
        self.client.post(url('waitlist_details', self.event.pk),
                         {question.key: 'New'})
        sai = WaitlistEntry.objects.get(member=self.sai)
        self.assertEqual(sai.status, 'promoted')
        self.assertEqual(sai.place.answers[question.key], 'New')

    def test_an_answer_keeps_answers_not_on_the_form(self):
        entry = WaitlistEntry.objects.get(member=self.sai)
        WaitlistEntry.objects.filter(pk=entry.pk).update(
            answers={'q_old': 'Kept'})
        self.client.force_login(self.sai)
        self.client.post(url('waitlist_details', self.event.pk),
                         {})
        entry.refresh_from_db()
        self.assertEqual(entry.answers, {'q_old': 'Kept'})

    def test_an_entry_promoted_meanwhile_is_not_changed(self):
        entry = WaitlistEntry.objects.get(member=self.sai)
        WaitlistEntry.objects.filter(pk=entry.pk).update(
            status=WaitlistEntry.Status.CLOSED)
        self.assertIsNone(entry.save_answers({}, timezone.now()))
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'closed')

    def test_an_entry_that_left_is_not_promoted(self):
        stale = WaitlistEntry.objects.get(member=self.sai)
        stale.leave(timezone.now())
        self.raj_place.cancel(timezone.now())
        stale.refresh_from_db()
        self.assertEqual(stale.status, 'left')
        self.assertEqual(self.event.place_of(self.soni).source,
                         'waitlist')

    def test_a_skipped_note_is_not_sent_once_placed(self):
        Question.objects.create(event=self.event, label='Level',
                                required=True)
        self.raj_place.cancel(timezone.now())
        delivery = Delivery.objects.get(
            key__startswith='skipped', member=self.sai)
        WaitlistEntry.objects.filter(member=self.sai).update(
            status=WaitlistEntry.Status.PROMOTED)
        self.assertFalse(delivery.still_wanted())

    def test_a_busy_event_says_so(self):
        entry = WaitlistEntry.objects.get(member=self.sai)
        self.client.force_login(self.sai)
        busy = refusal(['busy'])
        with mock.patch.object(Event, 'locked',
                               side_effect=busy):
            left = self.client.post(
                url('leave_waitlist', entry.pk), follow=True)
            answered = self.client.post(
                url('waitlist_details', self.event.pk), {},
                follow=True)
        for page in (left, answered):
            self.assertContains(page, REASONS['busy'])
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'waiting')

    @skipUnlessDBFeature('has_select_for_update')
    def test_leaving_locks_the_event_first(self):
        entry = WaitlistEntry.objects.get(member=self.sai)
        with CaptureQueriesContext(connection) as queries:
            entry.leave(timezone.now())
        locks = [q['sql'] for q in queries
                 if 'FOR UPDATE' in q['sql']]
        self.assertIn('FROM "events_event"', locks[0])

    def test_nobody_is_promoted_once_closed(self):
        closed = self.event.registration_closes_at
        self.raj_place.cancel(closed)
        self.assertEqual(self.event.places_taken(), 0)
        self.assertFalse(WaitlistEntry.objects.filter(
            status='promoted').exists())

    def test_a_higher_capacity_promotes_in_order(self):
        sam = in_group('sam@example.org', 'Organizers')
        self.event.add_organizer(sam)
        self.client.force_login(sam)
        response = self.client.post(
            f'/events/{self.event.pk}/edit/',
            as_sent(self.event, capacity=3), follow=True)
        self.assertContains(response,
                            '2 waiting members given places.')
        self.assertEqual(self.event.places_taken(), 3)
        self.assertEqual(
            Registration.objects.filter(source='waitlist')
            .count(), 2)
