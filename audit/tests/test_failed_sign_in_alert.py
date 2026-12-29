"""The alert counts failed sign-ins on one account (66)."""
from datetime import timedelta
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent, FailedSignIn, record
from registrations.tests.test_registrations import verified


@override_settings(ADMINS=['ops@example.com'])
class FailedSignInAlertTests(TestCase):
    """What counts, for whom, and what the email says."""

    def setUp(self):
        self.member = verified('raj@example.org')

    def fail(self, email, times):
        """Try to sign in with a wrong password, many times."""
        for _ in range(times):
            self.client.login(username=email, password='wrong')

    def assert_quiet(self):
        """Run the command; it must not send an email."""
        call_command('check_refusals')
        self.assertEqual(len(mail.outbox), 0)

    def test_the_sign_in_page_leaves_a_row(self):
        self.client.post(reverse('account_login'), {
            'login': 'raj@example.org', 'password': 'wrong'})
        row = FailedSignIn.objects.get()
        self.assertEqual(row.member_id, self.member.pk)
        self.assertEqual(row.path, reverse('account_login'))

    def test_five_raise_one_alert_without_the_email(self):
        self.fail('raj@example.org', 5)
        with self.assertRaises(CommandError):
            call_command('check_refusals')
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertIn(f'Member {self.member.pk}', body)
        self.assertIn('5 failed sign-ins', body)
        self.assertNotIn('raj@example.org', body)

    def test_four_stay_quiet(self):
        self.fail('raj@example.org', 4)
        self.assert_quiet()

    def test_unknown_addresses_count_for_nobody(self):
        self.fail('nobody@example.org', 6)
        self.assertEqual(FailedSignIn.objects.filter(
            member_id=None).count(), 6)
        self.assert_quiet()

    def test_refusals_and_failed_sign_ins_add_up(self):
        for _ in range(3):
            record(self.member, AuditEvent.Action.VIEW_EVENT,
                   outcome=AuditEvent.Outcome.REFUSED)
        self.fail('raj@example.org', 2)
        with self.assertRaises(CommandError):
            call_command('check_refusals')

    def test_rows_go_after_thirty_days(self):
        self.fail('raj@example.org', 2)
        old = FailedSignIn.objects.first()
        FailedSignIn.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=31))
        call_command('prune_records', apply=True,
                     stdout=StringIO())
        self.assertFalse(FailedSignIn.objects.filter(
            pk=old.pk).exists())
        self.assertEqual(FailedSignIn.objects.count(), 1)
