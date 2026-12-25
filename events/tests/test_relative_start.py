"""Relative start text on an event page (Chapter 62).

The text shows from 24 hours before the start until the end,
and never for a cancelled event. It sits outside the cached
facts fragment, so a
second visit shows the time as it is now.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.test import TestCase

from config.helpers import save_event

START = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


class RelativeStartTests(TestCase):
    """The text at fixed times around one event."""

    def setUp(self):
        self.event = save_event(
            title='Relative talk',
            starts_at=START,
            ends_at=START + timedelta(hours=2),
        )

    def page_at(self, moment, event=None):
        """Return the event page as it looks at moment."""
        event = event or self.event
        with patch(
            'django.utils.timezone.now', return_value=moment
        ):
            response = self.client.get(event.get_absolute_url())
        # Django joins number and unit with a no-break space.
        return response.content.decode().replace('\xa0', ' ')

    def test_nothing_shows_before_the_window(self):
        page = self.page_at(START - timedelta(hours=25))
        self.assertNotIn('Starts in', page)
        self.assertNotIn('Started', page)

    def test_the_window_opens_a_day_before(self):
        page = self.page_at(START - timedelta(hours=24))
        self.assertIn('Starts in 1 day.', page)

    def test_one_hour_before(self):
        page = self.page_at(START - timedelta(hours=1))
        self.assertIn('Starts in 1 hour.', page)

    def test_at_the_start(self):
        page = self.page_at(START)
        self.assertIn('Started 0 minutes ago.', page)

    def test_during_the_event(self):
        page = self.page_at(START + timedelta(minutes=30))
        self.assertIn('Started 30 minutes ago.', page)

    def test_nothing_shows_after_the_end(self):
        page = self.page_at(START + timedelta(hours=2))
        self.assertNotIn('Started', page)

    def test_a_clock_change_counts_real_hours(self):
        # UK clocks went forward at 01:00 UTC, 29 March 2026.
        # The gap is 23 real hours, not 24 wall-clock hours.
        event = save_event(
            title='Spring talk',
            starts_at=datetime(2026, 3, 29, 12, 0, tzinfo=UTC),
            ends_at=datetime(2026, 3, 29, 14, 0, tzinfo=UTC),
        )
        page = self.page_at(
            datetime(2026, 3, 28, 13, 0, tzinfo=UTC),
            event,
        )
        self.assertIn('Starts in 23 hours.', page)

    def test_cancelled_events_never_show_it(self):
        self.event.status = self.event.Status.CANCELLED
        self.event.save()
        page = self.page_at(START - timedelta(hours=1))
        self.assertNotIn('Starts in', page)

    def test_the_text_is_not_frozen_by_the_cache(self):
        first = self.page_at(START - timedelta(hours=2))
        second = self.page_at(START - timedelta(hours=1))
        self.assertIn('Starts in 2 hours.', first)
        self.assertIn('Starts in 1 hour.', second)
