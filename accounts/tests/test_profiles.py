"""At most one profile per member, made on first use.

Chapter 40: Otahque makes a profile when something first
needs it (Profile.of), not with a signal. These tests are
the evidence that every way of making a user agrees.
"""
import io
import tempfile
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase

from accounts.models import Profile, User

from .test_accounts import signup_data


def profiles(email):
    """Count the profiles of the member with this email."""
    return Profile.objects.filter(user__email=email).count()


class OneProfileTests(TestCase):
    """Sign-up, the shell, createsuperuser, and loaddata."""

    def test_sign_up_makes_one(self):
        cache.clear()
        self.client.post('/accounts/signup/', signup_data())
        self.assertEqual(profiles('sai@example.org'), 1)

    def test_a_new_user_has_none_until_first_use(self):
        raj = User.objects.create_user('raj@example.org',
                                       display_name='Raj')
        self.assertEqual(profiles('raj@example.org'), 0)
        Profile.of(raj)
        Profile.of(raj)
        self.assertEqual(profiles('raj@example.org'), 1)

    def test_createsuperuser_makes_at_most_one(self):
        call_command('createsuperuser', interactive=False,
                     email='soni@example.org',
                     display_name='Soni', stdout=io.StringIO())
        self.assertLessEqual(profiles('soni@example.org'), 1)

    def test_loaddata_keeps_one(self):
        sam = User.objects.create_user('sam@example.org',
                                       display_name='Sam')
        Profile.of(sam)
        dumped = io.StringIO()
        call_command('dumpdata', 'accounts.user',
                     'accounts.profile', stdout=dumped)
        Profile.objects.all().delete()
        User.objects.all().delete()
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'members.json'
            fixture.write_text(dumped.getvalue(),
                               encoding='utf-8')
            call_command('loaddata', fixture, verbosity=0)
        self.assertEqual(profiles('sam@example.org'), 1)
