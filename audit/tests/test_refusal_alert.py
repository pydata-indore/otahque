"""Five refusals by one member raise one alert (66)."""
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from audit.models import AuditEvent, record
from registrations.tests.test_registrations import verified


@override_settings(ADMINS=['ops@example.com'])
class RefusalAlertTests(TestCase):
    """check_refusals, on both sides of its limit."""

    def refuse(self, times):
        """Record that many refusals by one member."""
        self.member = verified('sai@example.org')
        for _ in range(times):
            record(self.member, AuditEvent.Action.VIEW_EVENT,
                   outcome=AuditEvent.Outcome.REFUSED)

    def test_five_refusals_raise_one_alert(self):
        self.refuse(5)
        with self.assertRaises(CommandError):
            call_command('check_refusals')
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertIn(f'Member {self.member.pk}', body)
        self.assertNotIn(self.member.email, body)

    def test_four_refusals_stay_quiet(self):
        self.refuse(4)
        call_command('check_refusals')
        self.assertEqual(len(mail.outbox), 0)
