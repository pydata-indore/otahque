"""What the event page keeps in the cache (Chapter 57)."""
from datetime import UTC, datetime

from django.core.cache import caches
from django.core.cache.utils import make_template_fragment_key
from django.test import TestCase, override_settings
from django.utils import translation

from accounts.models import Profile
from config.helpers import in_group, save_event
from registrations.models import Registration

NOT_CACHED = {
    name: {'BACKEND': 'django.core.cache.backends.dummy.'
                      'DummyCache'}
    for name in ('default', 'throttles', 'pages')}


class FactsTests(TestCase):
    """The facts block: cached, never stale, per zone."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')
        cls.sai = in_group('sai@example.org', 'Organizers')
        Profile.objects.create(user=cls.raj,
                               timezone='Asia/Kolkata')
        Profile.objects.create(user=cls.sai,
                               timezone='Europe/London')
        cls.event = save_event(
            starts_at=datetime(2027, 1, 14, 18, tzinfo=UTC),
            timezone='Europe/London')
        cls.event.add_organizer(cls.sam)

    def page(self, member=None):
        """Return the event's page, signed in as member."""
        if member:
            self.client.force_login(member)
        return self.client.get(self.event.get_absolute_url())

    def test_the_facts_are_kept(self):
        self.page()
        key = make_template_fragment_key('facts', [
            self.event.id, self.event.version, 'UTC', 'en'])
        self.assertIn('Leeds Central',
                      caches['pages'].get(key))

    def test_a_changed_event_shows_new_facts_at_once(self):
        self.assertContains(self.page(), 'Leeds Central')

        def move(event):
            """Move the event to another room."""
            event.location = 'Room 2, Leeds Central Library'
            return []
        self.event.edit(self.sam, self.event.version, move)
        self.assertContains(self.page(), 'Room 2, Leeds')

    def test_each_time_zone_has_its_own_facts(self):
        self.assertContains(self.page(self.raj), 'Your time')
        self.assertNotContains(self.page(self.sai),
                               'Your time')

    def test_each_language_has_its_own_facts(self):
        # A Hindi page leaves Hindi active in this thread, so
        # the next reverse() would build a /hi/ address.
        self.addCleanup(translation.deactivate)
        self.page()
        hindi = self.client.get(
            '/hi' + self.event.get_absolute_url())
        self.assertContains(hindi, 'शुरू')
        self.assertNotContains(hindi, '<dt>Starts</dt>')

    def test_places_left_are_not_cached(self):
        self.assertContains(self.page(),
                            '40 of 40 places left')
        Registration.objects.create(event=self.event,
                                    member=self.raj)
        self.assertContains(self.page(),
                            '39 of 40 places left')

    @override_settings(CACHES=NOT_CACHED)
    def test_the_site_works_without_a_cache(self):
        self.assertContains(self.page(self.sai), 'Leeds')
        self.assertEqual(
            self.client.get('/api/v1/events/').status_code, 200)
