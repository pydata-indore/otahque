"""Each member's language, and Hindi's own forms (Chapter 61)."""
from datetime import UTC, datetime, timedelta

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone, translation

from accounts.models import Profile
from config.helpers import SAI_PASSWORD, save_event
from events import emails


def member(email, language='en'):
    """Return a confirmed member with a profile in language."""
    user = get_user_model().objects.create_user(
        email, SAI_PASSWORD,
        display_name=email.split('@')[0].title())
    EmailAddress.objects.create(user=user, email=email,
                                verified=True, primary=True)
    Profile.objects.create(user=user, language=language)
    return user


class LanguageTests(TestCase):
    """The language a member chose, kept and used."""

    def setUp(self):
        # Hindi pages leave Hindi active in this thread.
        self.addCleanup(translation.deactivate)

    def test_english_keeps_every_address(self):
        response = self.client.get('/events/')
        self.assertEqual(response['Content-Language'], 'en')

    def test_hindi_is_under_hi(self):
        response = self.client.get('/hi/events/')
        self.assertEqual(response['Content-Language'], 'hi')
        self.assertContains(response, 'कार्यक्रम')

    def test_the_api_stays_english(self):
        response = self.client.get('/api/v1/events/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Language'], 'en')

    def test_a_visitor_can_switch(self):
        response = self.client.post('/language/', {
            'language': 'hi', 'next': '/events/'})
        self.assertRedirects(response, '/hi/events/',
                             fetch_redirect_response=False)

    def test_switching_keeps_a_members_choice(self):
        sai = member('sai@example.org')
        self.client.force_login(sai)
        self.client.post('/language/', {
            'language': 'hi', 'next': '/registrations/'})
        sai.profile.refresh_from_db()
        self.assertEqual(sai.profile.language, 'hi')

    def test_sign_up_on_a_hindi_page_starts_in_hindi(self):
        self.client.post('/hi/accounts/signup/', {
            'email': 'raj@example.org',
            'password1': SAI_PASSWORD,
            'password2': SAI_PASSWORD,
            'display_name': 'Raj', 'timezone': ''})
        raj = get_user_model().objects.get(
            email='raj@example.org')
        self.assertEqual(raj.profile.language, 'hi')

    def test_the_profile_saves_the_language(self):
        sai = member('sai@example.org')
        self.client.force_login(sai)
        self.client.post('/accounts/profile/', {
            'display_name': 'Sai', 'timezone': '',
            'language': 'hi', 'announcement_emails': 'on'})
        sai.profile.refresh_from_db()
        self.assertEqual(sai.profile.language, 'hi')

    def test_sign_in_lands_in_the_members_language(self):
        member('sai@example.org', language='hi')
        response = self.client.post('/accounts/login/', {
            'login': 'sai@example.org',
            'password': SAI_PASSWORD})
        self.assertRedirects(response, '/hi/accounts/profile/',
                             fetch_redirect_response=False)

    def test_a_next_link_still_wins(self):
        member('sai@example.org', language='hi')
        response = self.client.post(
            '/accounts/login/?next=/events/', {
                'login': 'sai@example.org',
                'password': SAI_PASSWORD})
        self.assertRedirects(response, '/events/',
                             fetch_redirect_response=False)


class EmailLanguageTests(TestCase):
    """The worker writes each email in its reader's language."""

    def setUp(self):
        self.event = save_event(
            title='Python clinic',
            starts_at=timezone.now() + timedelta(days=1))

    def test_a_hindi_member_gets_a_hindi_reminder(self):
        sai = member('sai@example.org', language='hi')
        delivery, _ = emails.reminder(self.event, sai, 24)
        self.assertEqual(delivery.subject,
                         'याद दिलाना: Python clinic कल है')
        self.assertTrue(delivery.path.startswith('/hi/'))

    def test_an_english_member_gets_english(self):
        raj = member('raj@example.org')
        delivery, _ = emails.reminder(self.event, raj, 24)
        self.assertEqual(delivery.subject,
                         'Reminder: Python clinic is tomorrow')
        self.assertFalse(delivery.path.startswith('/hi/'))


class HindiFormTests(TestCase):
    """Dates and plurals in Hindi's own forms."""

    def setUp(self):
        self.addCleanup(translation.deactivate)

    def test_dates_name_the_day_and_month_in_hindi(self):
        event = save_event(
            starts_at=datetime(2027, 1, 14, 18, tzinfo=UTC),
            timezone='UTC')
        with translation.override('hi'):
            self.assertIn('जनवरी', emails.when(event))
            self.assertIn('गुरूवार', emails.when(event))

    def test_one_match_and_two_matches(self):
        save_event(title='Python clinic')
        one = self.client.get('/hi/events/?q=clinic')
        self.assertContains(one, '1 कार्यक्रम मिलता है')
        save_event(title='Python clinic again')
        two = self.client.get('/hi/events/?q=clinic')
        self.assertContains(two, '2 कार्यक्रम मिलते हैं')
