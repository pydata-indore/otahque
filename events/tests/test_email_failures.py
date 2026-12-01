"""When an email cannot be sent (Chapter 43)."""
import smtplib

from django.core.mail.backends.base import BaseEmailBackend
from unittest import mock

from django.test import TestCase, override_settings

from config.helpers import RUN_TASKS_NOW
from events.tests.test_emails import register
from registrations.models import Registration
from registrations.tests.test_registrations import (
    soon, verified,
)


class RefusingBackend(BaseEmailBackend):
    """A mail server that refuses the recipient."""

    def send_messages(self, messages):
        """Refuse, naming the address, as SMTP servers do."""
        raise smtplib.SMTPRecipientsRefused(
            {messages[0].to[0]: (550, b'No such mailbox')}
        )


class BrokenBackend(BaseEmailBackend):
    """A mail server that is not there."""

    def send_messages(self, messages):
        """Refuse, as a stopped Mailpit does."""
        raise ConnectionRefusedError('nothing on port 1025')


REFUSING = {'default': {
    'BACKEND': 'events.tests.test_email_failures.'
               'RefusingBackend',
}}

BROKEN = {'default': {
    'BACKEND': 'events.tests.test_email_failures.'
               'BrokenBackend',
}}


# Chapter 44: emails are sent by tasks; run them at once.
@override_settings(TASKS=RUN_TASKS_NOW)
class FailureTests(TestCase):
    """A failed send is logged, and undoes nothing."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = verified('sai@example.org')
        cls.event = soon()

    def setUp(self):
        self.client.force_login(self.sai)

    @override_settings(MAILERS=BROKEN)
    def test_a_failed_send_keeps_the_place(self):
        with self.assertLogs('otahque.email', 'ERROR') as logs:
            with self.captureOnCommitCallbacks(execute=True):
                register(self.client, self.event)
        self.assertTrue(Registration.objects.filter(
            event=self.event, member=self.sai).exists())
        self.assertIn(f'member {self.sai.pk}', logs.output[0])
        self.assertNotIn('sai@example.org', logs.output[0])

    @override_settings(MAILERS=REFUSING)
    def test_a_refused_address_is_not_logged(self):
        with self.assertLogs('otahque.email', 'ERROR') as logs:
            with self.captureOnCommitCallbacks(execute=True):
                register(self.client, self.event)
        self.assertIn('SMTPRecipientsRefused', logs.output[0])
        self.assertNotIn('sai@example.org',
                         '\n'.join(logs.output))

    def test_no_place_without_its_email(self):
        with mock.patch('events.emails.place_confirmed',
                        side_effect=RuntimeError('crash')):
            with self.assertRaises(RuntimeError):
                register(self.client, self.event)
        self.assertFalse(Registration.objects.exists())
