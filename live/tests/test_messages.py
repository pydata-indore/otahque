"""What each change tells open pages, after commit (54)."""
from unittest import mock

from django.db import transaction
from django.test import TestCase
from django.utils import timezone

from config.helpers import in_group
from registrations.models import CheckIn
from registrations.tests.test_checkin import tonight
from registrations.tests.test_registrations import (
    soon, verified,
)


class MessageTests(TestCase):
    """Every path that changes places, access, or news."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = soon(capacity=1)
        cls.event.add_organizer(cls.sam)
        cls.sai = verified('sai@example.org')
        cls.raj = verified('raj@example.org')

    def sent(self, action):
        """Run action; return (group, type) sent after commit."""
        with mock.patch('live.groups.send') as send:
            with self.captureOnCommitCallbacks(execute=True):
                action()
        return [(group, message['type'])
                for (group, message), _ in send.call_args_list]

    def test_a_place_taken(self):
        event, sai = self.event, self.sai
        sent = self.sent(
            lambda: event.register(sai, timezone.now()))
        self.assertEqual(sent, [
            (f'event.{event.pk}.public', 'places'),
            (f'event.{event.pk}.organizers', 'door'),
            (f'member.{sai.pk}', 'access.changed'),
        ])

    def test_a_rollback_tells_nobody(self):
        def taken_then_undone():
            with transaction.atomic():
                self.event.register(self.sai, timezone.now())
                transaction.set_rollback(True)
        self.assertEqual(self.sent(taken_then_undone), [])

    def test_the_public_message_holds_counts_only(self):
        with mock.patch('live.groups.send') as send:
            with self.captureOnCommitCallbacks(execute=True):
                self.event.register(self.sai, timezone.now())
        message = send.call_args_list[0].args[1]
        self.assertEqual(message, {
            'type': 'places', 'left': 0, 'capacity': 1,
            'status': 'published'})

    def test_a_cancel_promotes_and_tells_both(self):
        place = self.event.register(self.sai, timezone.now())
        self.event.waitlist.create(member=self.raj)
        sent = self.sent(lambda: place.cancel(timezone.now()))
        self.assertIn((f'member.{self.sai.pk}',
                       'access.changed'), sent)
        self.assertIn((f'member.{self.raj.pk}',
                       'access.changed'), sent)
        self.assertIn((f'event.{self.event.pk}.public',
                       'places'), sent)

    def test_an_edit_and_a_cancelled_event(self):
        event = self.event

        def bigger(locked):
            locked.capacity = 5
            return []
        sent = self.sent(lambda: event.edit(
            self.sam, event.version, bigger))
        self.assertIn((f'event.{event.pk}.public', 'places'),
                      sent)
        event.refresh_from_db()
        sent = self.sent(lambda: event.cancel_by(self.sam))
        self.assertIn((f'event.{event.pk}.public', 'places'),
                      sent)

    def test_an_announcement_goes_to_holders(self):
        sent = self.sent(lambda: self.event.announce(
            self.sam, 'We moved to Room 2.', public=False))
        self.assertEqual(sent, [
            (f'event.{self.event.pk}.holders', 'announcement'),
        ])

    def test_losing_the_organizer_role(self):
        sai = in_group('sai2@example.org', 'Organizers')
        assignment = self.event.add_organizer(sai)
        sent = self.sent(lambda: assignment.revoke(self.sam))
        self.assertEqual(sent, [(f'member.{sai.pk}',
                                 'access.changed')])

    def test_a_check_in_and_its_undo(self):
        event = tonight()
        place = event.register(self.sai, timezone.now())
        door = (f'event.{event.pk}.organizers', 'door')
        sent = self.sent(lambda: place.check_in(
            self.sam, CheckIn.Method.NAME, timezone.now()))
        self.assertEqual(sent, [door])
        checkin = place.checkin
        sent = self.sent(lambda: checkin.undo(self.sam,
                                              timezone.now()))
        self.assertEqual(sent, [door])

    def test_signing_out_closes_the_pages(self):
        self.client.force_login(self.sai)
        with mock.patch('live.groups.send') as send:
            self.client.post('/accounts/logout/')
        send.assert_called_once_with(
            f'member.{self.sai.pk}', {'type': 'signed.out'})
