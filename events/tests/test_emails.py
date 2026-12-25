"""The emails members get about their places (Chapter 43).

A TestCase never commits, so emails sent after commit are
run with captureOnCommitCallbacks(execute=True). Tests send
to Django's locmem backend: mail.outbox, not Mailpit.
"""
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from config.helpers import RUN_TASKS_NOW
from events.emails import place_confirmed
from registrations.tests.test_registrations import (
    soon, verified,
)


def register(client, event):
    """Register the signed-in member through the page."""
    return client.post(
        reverse('registrations:register', args=[event.pk]))


# Chapter 44: emails are sent by tasks; run them at once.
@override_settings(TASKS=RUN_TASKS_NOW)
class PlaceEmailTests(TestCase):
    """Registering and cancelling each send one email."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = verified('sai@example.org')
        cls.event = soon()

    def setUp(self):
        self.client.force_login(self.sai)

    def test_a_new_place_is_confirmed(self):
        with self.captureOnCommitCallbacks(execute=True):
            register(self.client, self.event)
        [email] = mail.outbox
        self.assertEqual(email.to, ['sai@example.org'])
        self.assertEqual(email.subject,
                         '[Otahque] You have a place: '
                         'Django clinic')
        link = 'http://127.0.0.1:8000' + (
            self.event.get_absolute_url())
        self.assertIn(link, email.body)
        html, kind = email.alternatives[0]
        self.assertEqual(kind, 'text/html')
        self.assertIn(f'href="{link}"', html)

    def test_a_cancelled_place_is_confirmed(self):
        place = self.event.register(self.sai, timezone.now())
        address = reverse('registrations:cancel',
                          args=[place.pk])
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(address)
        [email] = mail.outbox
        self.assertIn('Place cancelled', email.subject)

    def test_nothing_is_sent_before_commit(self):
        with self.captureOnCommitCallbacks() as waiting:
            register(self.client, self.event)
        self.assertEqual(mail.outbox, [])
        # The email, then three live updates (Chapter 54).
        self.assertEqual(len(waiting), 4)

    def test_names_are_escaped_in_html(self):
        self.sai.display_name = '<b>Sai</b>'
        self.sai.save()
        place = self.event.register(self.sai, timezone.now())
        with self.captureOnCommitCallbacks(execute=True):
            place_confirmed(place)
        html = mail.outbox[0].alternatives[0][0]
        self.assertIn('&lt;b&gt;Sai&lt;/b&gt;', html)
        self.assertIn('Hello <b>Sai</b>,', mail.outbox[0].body)

    def test_html_has_preview_and_plain_link(self):
        # The first line is the inbox preview, and the link
        # is written out for when the button does not work.
        place = self.event.register(self.sai, timezone.now())
        with self.captureOnCommitCallbacks(execute=True):
            place_confirmed(place)
        html = mail.outbox[0].alternatives[0][0]
        self.assertIn('display:none', html)
        self.assertIn('You have a place at Django clinic',
                      html)
        link = 'http://127.0.0.1:8000' + (
            self.event.get_absolute_url())
        self.assertEqual(html.count(f'href="{link}"'), 2)
        self.assertIn(f'>{link}</a>', html)
