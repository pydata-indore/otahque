"""How the six editing pages answer every method (37)."""

# Written while they were functions; the rows that changed
# when they became classes are declared in the tables.

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from config.helpers import answers, in_group, save_event
from registrations.models import Registration
from registrations.tests.test_registrations import verified

EVERY = ['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE',
         'OPTIONS', 'TRACE']
SENT = ('GET', 'POST')
ONLY = '405 GET, POST'

# As classes (Chapter 37): sign-in first for every method;
# then GET and POST only, for everyone.
EDITING = [
    (method, 'sign in', 'ok' if method in SENT else ONLY)
    for method in EVERY
]
NOT_THEIRS = [
    (method, 'sign in',
     '403 recorded' if method in SENT else ONLY)
    for method in EVERY
]
NO_ADD_PERMISSION = [
    (method, 'sign in', '403 recorded') for method in EVERY
]


class EditingMethodTests(TestCase):
    """The editing pages' answers to each method, pinned."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')
        cls.sai = verified('sai@example.org')
        cls.event = save_event(
            starts_at=timezone.now() + timedelta(days=7)
        )
        cls.event.add_organizer(cls.sam)
        save_event().add_organizer(cls.raj)

    def check(self, path, member, table):
        """Compare the page's answers with each row."""
        for method, signed_out, signed_in in table:
            with self.subTest(path=path, method=method):
                self.assertEqual(
                    answers(path, member, method),
                    (signed_out, signed_in),
                )

    def test_create(self):
        self.check('/events/new/', self.sam, EDITING)

    def test_create_without_permission(self):
        self.check('/events/new/', self.sai, NO_ADD_PERMISSION)

    def test_each_event_page_for_its_organizer(self):
        for page in ('edit', 'delete', 'copy'):
            self.check(f'/events/{self.event.pk}/{page}/',
                       self.sam, EDITING)

    def test_each_event_page_for_another_organizer(self):
        for page in ('edit', 'delete', 'copy'):
            self.check(f'/events/{self.event.pk}/{page}/',
                       self.raj, NOT_THEIRS)

    def test_cancel_registration(self):
        place = Registration.objects.create(event=self.event,
                                            member=self.sai)
        self.check(f'/registrations/{place.pk}/cancel/',
                   self.sai, EDITING)

    def test_profile(self):
        self.check('/accounts/profile/', self.sai, EDITING)
