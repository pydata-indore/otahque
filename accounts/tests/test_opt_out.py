"""Turning organizers' announcements off (Chapter 43)."""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile
from registrations.tests.test_registrations import verified


class OptOutTests(TestCase):
    """A member turns announcements off on their profile."""

    def test_announcements_are_on_by_default(self):
        sai = verified('sai@example.org')
        self.assertTrue(Profile.of(sai).announcement_emails)

    def test_the_profile_saves_the_choice(self):
        sai = verified('sai@example.org')
        self.client.force_login(sai)
        self.client.post(reverse('accounts:profile'), {
            'display_name': 'Sai',
        })
        self.assertFalse(Profile.of(sai).announcement_emails)
