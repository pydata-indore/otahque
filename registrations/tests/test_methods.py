"""How Register and the details page answer every method.

Written before the details page became a class (Chapter
35). Register stays a function; its table pins it for the
chapters that change how sign-in works (37 and 39).
"""
from django.test import TestCase

from config.helpers import answers, in_group
from events.models import Event
from events.tests.test_methods import SIGNED_OUT_FIRST

from .test_registrations import soon, url, verified

# A method, then the answer signed out and the answer
# signed in as a member with no phone number yet. Since
# Chapter 39 the middleware answers a visitor first:
# sign in, whatever the method.
DETAILS = [
    ('GET', 'sign in', 'ok'),
    ('HEAD', 'sign in', '405 GET, POST'),
    ('POST', 'sign in', 'ok'),
    ('PUT', 'sign in', '405 GET, POST'),
    ('PATCH', 'sign in', '405 GET, POST'),
    ('DELETE', 'sign in', '405 GET, POST'),
    ('OPTIONS', 'sign in', '405 GET, POST'),
    ('TRACE', 'sign in', '405 GET, POST'),
]
DETAILS_HIDDEN = [
    ('GET', 'sign in', '404 recorded'),
    ('POST', 'sign in', '404 recorded'),
    ('PUT', 'sign in', '405 GET, POST'),
]
REGISTER = [
    ('GET', 'sign in', '405 POST'),
    ('HEAD', 'sign in', '405 POST'),
    ('POST', 'sign in', 'ok'),
    ('PUT', 'sign in', '405 POST'),
    ('OPTIONS', 'sign in', '405 POST'),
]


class MethodTableTests(TestCase):
    """Each page's answer to each method, pinned."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon(phone_required=True)
        cls.draft = soon(phone_required=True,
                         status=Event.Status.DRAFT)
        cls.open = soon()
        cls.sai = verified('sai@example.org')

    def check(self, path, table):
        """Compare the page's answers with each row."""
        for method, signed_out, signed_in in table:
            with self.subTest(method):
                self.assertEqual(
                    answers(path, self.sai, method),
                    (signed_out, signed_in),
                )

    def test_the_details_page(self):
        self.check(url('details', self.event.pk), DETAILS)

    def test_the_details_page_of_a_hidden_draft(self):
        self.check(url('details', self.draft.pk),
                   DETAILS_HIDDEN)

    def test_register(self):
        self.check(url('register', self.open.pk), REGISTER)


class MyRegistrationsMethodTests(TestCase):
    """My registrations' answer to each method, pinned."""

    def test_my_registrations(self):
        sai = verified('sai@example.org')
        for method, signed_out, signed_in in SIGNED_OUT_FIRST:
            with self.subTest(method):
                self.assertEqual(
                    answers('/registrations/', sai, method),
                    (signed_out, signed_in),
                )


# The attendee list (Chapter 38), as a ListView: sign-in
# first; then GET and HEAD for the event's organizers, and
# 403, recorded, for anyone else.
ALLOW = 'GET, HEAD, OPTIONS'
ATTENDEES_OTHER = [
    (method, 'sign in',
     '403 recorded' if method in ('GET', 'HEAD')
     else f'ok {ALLOW}' if method == 'OPTIONS'
     else f'405 {ALLOW}')
    for method, _, _ in SIGNED_OUT_FIRST
]


class AttendeesMethodTests(TestCase):
    """The attendee list's answer to each method, pinned."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.sai = verified('sai@example.org')

    def check(self, member, table):
        """Compare the list's answers with each row."""
        path = url('attendees', self.event.pk)
        for method, signed_out, signed_in in table:
            with self.subTest(method):
                self.assertEqual(
                    answers(path, member, method),
                    (signed_out, signed_in),
                )

    def test_for_an_organizer(self):
        self.check(self.sam, SIGNED_OUT_FIRST)

    def test_for_anyone_else(self):
        self.check(self.sai, ATTENDEES_OTHER)
