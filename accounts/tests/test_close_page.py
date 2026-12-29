"""The closure page: sign in, confirm, and close (66)."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from config.helpers import save_event
from events.models import OrganizerAssignment
from registrations.tests.test_registrations import verified


class CloseAccountPageTests(TestCase):
    """What the page says, refuses, and does."""

    def setUp(self):
        self.member = verified('sai@example.org')
        self.member.set_password('correct horse')
        self.member.save()
        Profile.objects.update_or_create(
            user=self.member, defaults={'phone': '+14155550100'})
        self.url = reverse('accounts:close_account')

    def post(self, password, understand=True):
        """Send the form; understand ticks the box."""
        data = {'password': password}
        if understand:
            data['understand'] = 'on'
        return self.client.post(self.url, data)

    def test_the_page_needs_a_sign_in(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response['Location'])

    def test_the_page_says_what_closing_does(self):
        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertContains(response, 'removes your name')
        self.assertContains(response, 'cannot be undone')

    def test_a_wrong_password_keeps_the_account(self):
        self.client.force_login(self.member)
        response = self.post('wrong')
        self.assertContains(
            response, 'The password does not match.')
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)
        self.assertEqual(self.member.email, 'sai@example.org')

    def test_the_box_must_be_ticked(self):
        self.client.force_login(self.member)
        self.post('correct horse', understand=False)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_the_right_password_closes_and_signs_out(self):
        self.client.force_login(self.member)
        response = self.post('correct horse')
        self.assertRedirects(response, reverse('events:home'))
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)
        self.assertEqual(self.member.display_name,
                         'Closed member')
        # Signed out: the security page asks for a sign-in again.
        after = self.client.get(reverse('accounts:security'))
        self.assertEqual(after.status_code, 302)

    def test_a_last_organizer_is_refused(self):
        event = save_event(
            title='Only mine',
            starts_at=timezone.now() + timedelta(days=3),
            capacity=10)
        OrganizerAssignment.objects.create(
            event=event, member=self.member)
        self.client.force_login(self.member)
        response = self.post('correct horse')
        self.assertContains(
            response, 'Assign another organizer to your open '
                      'events first.')
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_guessing_the_password_is_limited(self):
        self.client.force_login(self.member)
        for _ in range(10):
            self.post('wrong')
        response = self.post('correct horse')
        self.assertContains(response, 'Too many attempts.')
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_active)

    def test_a_member_without_a_password_sets_one_first(self):
        self.member.set_unusable_password()
        self.member.save()
        self.client.force_login(self.member)
        response = self.client.get(self.url)
        self.assertContains(response, 'Set a password first')
        self.assertNotContains(response, 'name="understand"')
