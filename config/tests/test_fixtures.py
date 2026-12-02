"""Fixtures with natural keys: dump, empty, load (Chapter 41)."""
import io
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import Profile, User
from events.models import Event, OrganizerAssignment
from registrations.models import Registration

# Left out: secrets (mfa), sessions, the admin's log, and
# the rows Django and migrations make for themselves.
EXCLUDE = ['mfa', 'sessions', 'admin.logentry', 'contenttypes',
           'auth.permission', 'auth.group']
MODELS = [User, Profile, Event, OrganizerAssignment,
          Registration]


def counts():
    """Count the rows of the models a fixture carries."""
    return {model.__name__: model.objects.count()
            for model in MODELS}


class FixtureRoundTripTests(TransactionTestCase):
    """seed_demo, dumpdata, flush, ensure_groups, loaddata."""

    # Put back what migrations made (the groups) afterwards.
    serialized_rollback = True

    @override_settings(
        MEDIA_ROOT=settings.BASE_DIR / 'build' / 'fixture-media'
    )
    def test_a_round_trip_keeps_every_row(self):
        call_command('seed_demo', preview=True,
                     stdout=io.StringIO())
        published = Event.objects.filter(status='published')
        self.assertEqual(published.count(), 6)
        self.assertTrue(all(
            event.starts_at > timezone.now()
            for event in published
        ))
        covers = list(published.exclude(cover=''))
        self.assertEqual(len(covers), 6)
        for event in covers:
            self.addCleanup(
                Path.unlink, Path(event.cover.path),
                missing_ok=True,
            )
        self.assertTrue(all(
            Path(event.cover.path).is_file()
            for event in covers
        ))
        home = self.client.get('/')
        for event in published.order_by('starts_at')[:3]:
            self.assertContains(home, event.cover.url)
            picture = self.client.get(event.cover.url)
            self.assertEqual(picture.status_code, 200)
            picture.close()
        before = counts()
        dumped = io.StringIO()
        call_command('dumpdata', '--natural-foreign',
                     '--natural-primary', '--indent', '1',
                     *[f'--exclude={name}' for name in EXCLUDE],
                     stdout=dumped)
        self.assertNotIn('"model": "mfa.', dumped.getvalue())
        call_command('flush', '--no-input', verbosity=0)
        self.assertEqual(User.objects.count(), 0)
        call_command('ensure_groups', stdout=io.StringIO())
        fixture = settings.BASE_DIR / 'build' / 'demo.json'
        fixture.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(Path.unlink, fixture, missing_ok=True)
        fixture.write_text(dumped.getvalue(), encoding='utf-8')
        call_command('loaddata', fixture, verbosity=0)
        self.assertEqual(counts(), before)
        self.assertTrue(User.objects.filter(
            groups__name='Organizers').exists())
