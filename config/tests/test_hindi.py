"""No English on the member journey's Hindi pages (Chapter 61).

A string left unmarked stays English on a Hindi page. The
test reads each page's visible text, takes out the data
(the event's title, the member's name and email, Otahque's
name, time zones) and fails if a Latin word is left: a
word someone forgot to mark, or a translation missing.
"""
import html
import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone, translation

from allauth.account.models import EmailAddress
from config.helpers import SAI_PASSWORD, save_event
from registrations.models import Registration

# Words that are data, names, or the same in Hindi.
DATA = {'Python', 'clinic', 'Leeds', 'Central', 'Library',
        'Sai', 'Otahque', 'English', 'UTC', 'GMT', 'BST',
        'support', 'otahque', 'example', 'org', 'sai',
        # Company names on the sign-in pages.
        'Google', 'GitHub'}
HIDDEN = re.compile(
    r'<(script|style|select|code|svg)\b.*?</\1>', re.S)
WORD = re.compile(r'[A-Za-z]{3,}')


def left_in_english(page):
    """Return the Latin words a page shows that are not data."""
    text = HIDDEN.sub(' ', page)
    text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
    # Email addresses and the request's hex reference.
    text = re.sub(r'\S+@\S+|\b[0-9a-f]{32}\b', ' ', text)
    return sorted({word for word in WORD.findall(text)
                   if word not in DATA})


class HindiJourneyTests(TestCase):
    """Each page a member reads, in Hindi."""

    def setUp(self):
        # A Hindi page leaves Hindi active in the test's own
        # thread; switch it off, so later tests read English.
        self.addCleanup(translation.deactivate)

    @classmethod
    def setUpTestData(cls):
        cls.event = save_event(
            title='Python clinic',
            starts_at=timezone.now() + timedelta(days=7))
        cls.sai = get_user_model().objects.create_user(
            'sai@example.org', SAI_PASSWORD,
            display_name='Sai')
        EmailAddress.objects.create(
            user=cls.sai, email=cls.sai.email, verified=True,
            primary=True)
        cls.place = Registration.objects.create(
            event=cls.event, member=cls.sai)

    def check(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, path)
        self.assertEqual(
            left_in_english(response.content.decode()), [],
            path)

    def test_public_pages(self):
        for path in ('/hi/', '/hi/events/',
                     f'/hi/events/{self.event.pk}/',
                     '/hi/accounts/login/',
                     '/hi/accounts/signup/',
                     '/hi/accounts/password/reset/'):
            with self.subTest(path=path):
                self.check(path)

    def test_member_pages(self):
        self.client.force_login(self.sai)
        pk = self.place.pk
        for path in ('/hi/registrations/',
                     f'/hi/events/{self.event.pk}/',
                     f'/hi/registrations/{pk}/cancel/',
                     f'/hi/registrations/{pk}/code/',
                     '/hi/accounts/profile/'):
            with self.subTest(path=path):
                self.check(path)

    def test_not_found(self):
        response = self.client.get('/hi/no-such-page/')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            left_in_english(response.content.decode()), [])
