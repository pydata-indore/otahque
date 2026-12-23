"""The admin's staff gate (Chapter 59)."""
import io
import time
from unittest import mock

from allauth.account.models import EmailAddress
from django.apps import apps
from django.contrib import admin
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse, reverse_lazy

from accounts.models import User
from accounts.tests.test_accounts import (
    PASSWORD, TwoFactorCase, code_at, confirmed, member,
    sign_in, turn_on_totp,
)
from config.checks import check_staff_emails
from config.helpers import admin_url, confirm_email, save_event
from events.models import Event, OrganizerAssignment

GATE = reverse_lazy('accounts:two_factor_required')


def admin_pages():
    """Return the admin's index, and each list and add page."""
    pages = [reverse('admin:index')]
    for model in apps.get_models():
        if admin.site.is_registered(model):
            meta = model._meta
            name = f'admin:{meta.app_label}_{meta.model_name}'
            pages += [reverse(f'{name}_changelist'),
                      reverse(f'{name}_add')]
    return pages


class StaffGateTests(TwoFactorCase):
    """No admin page opens without a second factor."""

    def staff(self):
        """Create Sam, a superuser with a verified email."""
        return confirmed('sam@example.org', is_staff=True,
                         is_superuser=True)

    def test_a_password_alone_opens_no_admin_page(self):
        self.staff()
        sign_in(self.client, 'sam@example.org')
        for page in admin_pages():
            with self.subTest(page=page):
                response = self.client.get(page)
                self.assertEqual(response.status_code, 302)
        index = reverse('admin:index')
        self.assertRedirects(
            self.client.get(index, follow=True), GATE)

    def test_a_second_factor_opens_them(self):
        self.staff()
        sign_in(self.client, 'sam@example.org')
        secret = turn_on_totp(self.client)
        self.client.post(reverse('account_logout'))
        sign_in(self.client, 'sam@example.org')
        later = time.time() + 31
        self.second_factor(
            self.client, code_at(secret, later), at=later)
        login = reverse('admin:login')
        for page in admin_pages():
            with self.subTest(page=page):
                response = self.client.get(page)
                self.assertFalse(response.get(
                    'Location', '').startswith(login))

    def test_setting_it_up_is_not_enough(self):
        self.staff()
        sign_in(self.client, 'sam@example.org')
        secret = turn_on_totp(self.client)
        index = reverse('admin:index')
        self.assertEqual(
            self.client.get(index).status_code, 302)
        page = self.client.get(GATE)
        self.assertContains(page, 'Confirm with a code')
        later = time.time() + 31
        with mock.patch('time.time', return_value=later):
            self.client.post(page.context['confirm_url'], {
                'code': code_at(secret, later)})
        self.assertEqual(
            self.client.get(index).status_code, 200)

    def test_without_one_the_page_offers_set_up(self):
        self.staff()
        sign_in(self.client, 'sam@example.org')
        page = self.client.get(GATE)
        self.assertContains(
            page, reverse('mfa_activate_totp'))
        self.assertNotContains(
            page, reverse('mfa_reauthenticate'))

    def test_the_page_is_for_staff_only(self):
        member()
        sign_in(self.client)
        self.assertEqual(
            self.client.get(GATE).status_code, 403)


class AdminReauthenticationTests(TwoFactorCase):
    """Who may do what changes only after the password."""

    def setUp(self):
        super().setUp()
        sam = confirmed('sam@example.org', is_staff=True,
                        is_superuser=True)
        # A two-factor sign-in, not a re-authentication.
        sign_in(self.client, 'sam@example.org')
        secret = turn_on_totp(self.client)
        self.client.post(reverse('account_logout'))
        sign_in(self.client, 'sam@example.org')
        later = time.time() + 31
        self.second_factor(
            self.client, code_at(secret, later), at=later)
        self.pages = [
            admin_url(User, 'change', sam.pk),
            admin_url(Group, 'add'),
            admin_url(OrganizerAssignment, 'add'),
        ]

    def test_the_form_asks_before_it_opens(self):
        for page in self.pages:
            with self.subTest(page=page):
                response = self.client.get(page)
                self.assertTrue(response.url.startswith(
                    reverse('account_reauthenticate')))

    def test_after_the_password_the_forms_open(self):
        self.client.post(reverse('account_reauthenticate'),
                         {'password': PASSWORD})
        for page in self.pages:
            with self.subTest(page=page):
                self.assertEqual(
                    self.client.get(page).status_code, 200)

    def test_other_pages_do_not_ask(self):
        event = save_event()
        page = admin_url(Event, 'change', event.pk)
        self.assertEqual(
            self.client.get(page).status_code, 200)


class StaffEmailTests(TestCase):
    """otahque.W007 and verify_staff_email."""

    def setUp(self):
        User.objects.create_superuser(
            'sam@example.org', display_name='Sam')

    def warnings(self):
        """Return the ids of W007's warnings."""
        found = check_staff_emails(None, databases=['default'])
        return [w.id for w in found]

    def test_createsuperuser_staff_are_named(self):
        self.assertEqual(self.warnings(), ['otahque.W007'])

    def test_the_command_verifies_the_address(self):
        call_command('verify_staff_email', 'Sam@example.org',
                     stdout=io.StringIO())
        address = EmailAddress.objects.get()
        self.assertTrue(address.verified and address.primary)
        self.assertEqual(self.warnings(), [])

    def test_it_refuses_anyone_but_staff(self):
        with self.assertRaisesMessage(
                CommandError, 'No staff member'):
            call_command('verify_staff_email',
                         'raj@example.org')


class SecurityPageTests(TestCase):
    """The account security page (Chapter 59)."""

    def test_each_way_to_sign_in_has_a_state(self):
        sai = confirm_email(User.objects.create_user(
            'sai@example.org', 'x' * 20, display_name='Sai'))
        self.client.force_login(sai)
        page = self.client.get(reverse('accounts:security'))
        for text in ('Password', 'Set', 'Authenticator app',
                     'Off', 'Set it up', '1 confirmed'):
            self.assertContains(page, text)
        self.assertNotContains(page, 'Recovery codes')
        self.assertNotContains(page, 'API tokens')
