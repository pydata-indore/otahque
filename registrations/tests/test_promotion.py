"""A freed place goes to the first member waiting (46)."""
from django.test import TestCase, override_settings
from django.utils import timezone

from config.helpers import as_sent, in_group
from events.models import Delivery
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

    def test_answering_keeps_the_turn(self):
        question = Question.objects.create(
            event=self.event, label='Level', required=True)
        self.raj_place.cancel(timezone.now())
        self.client.force_login(self.sai)
        self.client.post(url('waitlist_details', self.event.pk),
                         {question.key: 'New'})
        sai = WaitlistEntry.objects.get(member=self.sai)
        self.assertEqual(sai.position(), 1)
        self.assertIsNone(sai.skipped_at)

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
