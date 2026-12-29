"""Closing an account: anonymize, keep counts, or refuse."""
from datetime import timedelta

from allauth.account.models import EmailAddress
from django.test import TestCase
from django.utils import timezone

from accounts.closing import LastOrganizer, close_account
from accounts.models import Profile
from api.models import PersonalAccessToken
from audit.models import AuditEvent
from config.helpers import save_event
from events.models import Event
from registrations.models import Registration, WaitlistEntry
from registrations.tests.test_registrations import verified

PASSWORD = 'correct horse'


class CloseAccountTests(TestCase):
    """What a closed account loses, keeps, and may refuse."""

    def setUp(self):
        self.member = verified('sai@example.org')
        self.member.set_password(PASSWORD)
        self.member.save()
        Profile.objects.update_or_create(
            user=self.member, defaults={
                'phone': '+14155550100',
                'company': 'Acme',
                'college': 'Indore College',
                'website': 'https://sai.example',
            })
        for index in range(2):
            Registration.objects.create(
                event=self.event(f'Walk {index}'),
                member=self.member, answers={'diet': 'none'})

    def event(self, title):
        """Save a published event three days from now."""
        return save_event(
            title=title, capacity=10,
            starts_at=timezone.now() + timedelta(days=3))

    def close(self):
        """Close the account and read the member again."""
        close_account(self.member, PASSWORD)
        self.member.refresh_from_db()

    def test_closure_anonymizes_and_keeps_counts(self):
        self.close()
        self.assertEqual(
            self.member.email,
            f'closed-{self.member.pk}@closed.invalid')
        self.assertEqual(self.member.display_name,
                         'Closed member')
        self.assertFalse(self.member.is_active)
        places = Registration.objects.filter(member=self.member)
        self.assertEqual([place.answers for place in places],
                         [{}, {}])
        self.assertTrue(AuditEvent.objects.filter(
            actor=self.member,
            action=AuditEvent.Action.CLOSE_ACCOUNT).exists())

    def test_every_fact_on_the_profile_goes(self):
        self.close()
        profile = Profile.objects.get(user=self.member)
        for name in ('phone', 'company', 'college', 'website'):
            with self.subTest(name):
                self.assertEqual(getattr(profile, name), '')
        self.assertFalse(EmailAddress.objects.filter(
            user=self.member).exists())

    def test_waitlist_answers_go_too(self):
        WaitlistEntry.objects.create(
            event=self.event('Full'), member=self.member,
            answers={'diet': 'none'})
        self.close()
        self.assertEqual(WaitlistEntry.objects.get(
            member=self.member).answers, {})

    def test_tokens_are_revoked(self):
        PersonalAccessToken.objects.create(
            owner=self.member, name='script', key='abcd1234',
            secret_hash='x', scopes=[],
            expires_at=timezone.now() + timedelta(days=9))
        self.close()
        self.assertFalse(
            self.member.tokens.active().exists())

    def test_future_places_are_released_and_past_kept(self):
        past = save_event(
            title='Last month', capacity=10,
            starts_at=timezone.now() - timedelta(days=30))
        Registration.objects.create(event=past,
                                    member=self.member)
        self.close()
        self.assertEqual(Registration.objects.active().get(
            member=self.member).event, past)

    def test_a_freed_place_goes_to_the_next_in_line(self):
        now = timezone.now()
        event = save_event(
            title='Full', capacity=1,
            starts_at=now + timedelta(days=3),
            registration_opens_at=now - timedelta(days=1),
            registration_closes_at=now + timedelta(days=2))
        Registration.objects.create(event=event,
                                    member=self.member)
        raj = verified('raj@example.org')
        WaitlistEntry.objects.create(event=event, member=raj)
        self.close()
        self.assertEqual(Registration.objects.active().get(
            event=event).member, raj)

    def test_waiting_entries_end(self):
        entry = WaitlistEntry.objects.create(
            event=self.event('Later'), member=self.member)
        self.close()
        entry.refresh_from_db()
        self.assertEqual(entry.status, entry.Status.LEFT)
        self.assertIsNotNone(entry.ended_at)

    def test_announcement_emails_stop(self):
        Profile.objects.filter(user=self.member).update(
            announcement_emails=True)
        self.close()
        self.assertFalse(Profile.objects.get(
            user=self.member).announcement_emails)

    def test_closed_member_cannot_sign_in(self):
        self.close()
        self.assertFalse(self.client.login(
            username=self.member.email, password=PASSWORD))

    def test_wrong_password_changes_nothing(self):
        with self.assertRaises(PermissionError):
            close_account(self.member, 'wrong')
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_last_organizer_refuses_and_changes_nothing(self):
        event = self.event('Sole')
        event.add_organizer(self.member)
        self.assertEqual(event.status, Event.Status.PUBLISHED)
        with self.assertRaises(LastOrganizer):
            close_account(self.member, PASSWORD)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)
        self.assertTrue(event.has_organizer(self.member))
        # The places it had begun to release are back too.
        self.assertEqual(Registration.objects.active().filter(
            member=self.member).count(), 2)

    def test_one_of_two_organizers_hands_over(self):
        event = self.event('Shared')
        other = verified('raj@example.org')
        for member in (self.member, other):
            event.add_organizer(member)
        self.close()
        self.assertFalse(event.has_organizer(self.member))
        self.assertTrue(event.has_organizer(other))
