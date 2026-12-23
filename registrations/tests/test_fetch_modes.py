"""A lazy load made into an error (Chapter 58)."""
from django.core.exceptions import FieldFetchBlocked
from django.db.models import FETCH_RAISE
from django.test import TestCase
from django.utils import timezone

from .test_registrations import soon, verified


class FetchModeTests(TestCase):
    """with_people() fetches all the attendee list reads."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        for email in ('sai@example.org', 'raj@example.org'):
            cls.event.register(verified(email),
                               timezone.now())

    def names(self, places):
        """Read what the attendee list shows of each member."""
        return sorted((place.member.display_name,
                       hasattr(place.member, 'profile'))
                      for place in places)

    def test_with_people_loads_nothing_lazily(self):
        places = (self.event.registrations.active()
                  .with_people().fetch_mode(FETCH_RAISE))
        self.assertEqual(self.names(places),
                         [('Raj', False), ('Sai', False)])

    def test_without_it_a_lazy_load_is_refused(self):
        places = (self.event.registrations.active()
                  .fetch_mode(FETCH_RAISE))
        with self.assertRaises(FieldFetchBlocked):
            self.names(places)
