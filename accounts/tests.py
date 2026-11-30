"""Tests for the accounts app."""
import base64
import time
from datetime import UTC, datetime
from unittest import mock
from zoneinfo import ZoneInfo

from allauth.account.models import EmailAddress
from allauth.core.context import request_context
from allauth.socialaccount.adapter import (
    get_adapter as get_social_adapter,
)
from allauth.socialaccount.helpers import (
    complete_social_login,
)
from allauth.socialaccount.models import (
    SocialAccount, SocialLogin,
)
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import (
    AnonymousUser, Group, Permission,
)
from django.contrib.messages.storage.fallback import (
    FallbackStorage,
)
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail, signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import (
    Client, RequestFactory, SimpleTestCase, TestCase,
    override_settings,
)
from django.urls import reverse

from events.models import Event
from events.tests import admin_url, event_form, save_event
from .adapter import DISPOSABLE
from .models import Profile, User
from .timezones import (
    COOKIE, resolve_timezone, to_user_time,
)


class UserModelTests(SimpleTestCase):
    """The custom user: email, password hash, required fields."""

    def test_user_model_is_accounts_user(self):
        self.assertIs(get_user_model(), User)
        self.assertEqual(User.USERNAME_FIELD, 'email')

    def test_password_is_stored_as_a_hash(self):
        user = User(email='sai@example.org',
                    display_name='Sai')
        user.set_password('correct horse')
        self.assertNotEqual(user.password, 'correct horse')
        self.assertTrue(
            user.password.startswith('pbkdf2_sha256$')
        )
        self.assertTrue(user.check_password('correct horse'))
        self.assertFalse(user.check_password('wrong horse'))

    def test_email_and_display_name_are_required(self):
        user = User()
        user.set_password('correct horse')
        with self.assertRaises(ValidationError) as caught:
            user.full_clean(validate_unique=False)
        self.assertEqual(
            sorted(caught.exception.message_dict),
            ['display_name', 'email'],
        )


class UserManagerTests(SimpleTestCase):
    """The manager's rules for members and superusers."""

    def test_create_user_requires_an_email(self):
        with self.assertRaisesMessage(
            ValueError, 'An email address is required.'
        ):
            User.objects.create_user(
                email='', password='correct horse',
                display_name='Sai',
            )

    def test_superuser_flags_must_be_true(self):
        with self.assertRaisesMessage(
            ValueError, 'needs is_superuser=True.'
        ):
            User.objects.create_superuser(
                email='sam@example.org',
                password='correct horse',
                display_name='Sam',
                is_superuser=False,
            )


class UserCreationTests(TestCase):
    """Members saved through the manager, in the database."""

    def test_create_user_saves_a_member(self):
        user = User.objects.create_user(
            email='Sai@EXAMPLE.org',
            password='correct horse',
            display_name='Sai',
        )
        saved = User.objects.get(pk=user.pk)
        self.assertEqual(saved.email, 'sai@example.org')
        self.assertTrue(
            saved.check_password('correct horse')
        )
        self.assertTrue(saved.is_active)
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.is_superuser)

    def test_create_superuser_saves_both_flags(self):
        user = User.objects.create_superuser(
            email='sam@example.org',
            password='correct horse',
            display_name='Sam',
        )
        saved = User.objects.get(pk=user.pk)
        self.assertTrue(saved.is_staff)
        self.assertTrue(saved.is_superuser)

    def test_email_is_unique_in_the_database(self):
        User.objects.create_user(
            email='raj@example.org',
            password='correct horse',
            display_name='Raj',
        )
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email='raj@example.org',
                password='another horse',
                display_name='Raj K.',
            )

    def test_email_differing_in_case_is_refused(self):
        User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    'SAI@example.org', display_name='Sai'
                )

    def test_upper_case_email_cannot_be_saved(self):
        user = User(
            email='Sai@example.org', display_name='Sai'
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                user.save()

    def test_full_clean_lower_cases_the_email(self):
        user = User(
            email='Sai@Example.ORG', display_name='Sai'
        )
        user.set_unusable_password()
        user.full_clean()
        self.assertEqual(user.email, 'sai@example.org')

    def test_sign_in_lookup_ignores_case(self):
        sai = User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        found = User.objects.get_by_natural_key(
            'SAI@Example.org'
        )
        self.assertEqual(found, sai)


class UserAdminTests(TestCase):
    """No adding or deleting; passwords stay hidden."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = User.objects.create_superuser(
            'sam@example.org', display_name='Sam'
        )
        cls.sai = User.objects.create_user(
            'sai@example.org', 'correct horse battery',
            display_name='Sai',
        )

    def setUp(self):
        self.client.force_login(self.sam)
        self.url = admin_url(User, 'change', self.sai.pk)

    def test_no_add_and_no_delete(self):
        add = self.client.get(admin_url(User, 'add'))
        self.assertEqual(add.status_code, 403)
        response = self.client.post(
            admin_url(User, 'delete', self.sai.pk),
            {'post': 'yes'},
        )
        self.assertEqual(response.status_code, 403)

    def test_page_never_shows_or_sets_the_password(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'sai@example.org')
        self.assertNotContains(response, 'name="password"')
        self.assertNotContains(response, self.sai.password)
        self.assertNotContains(response, 'is_superuser')
        self.client.post(self.url, {
            'email': 'sai@example.org',
            'display_name': 'Sai K',
            'is_active': 'on',
            'password': 'a password typed in',
        })
        self.sai.refresh_from_db()
        self.assertEqual(self.sai.display_name, 'Sai K')
        self.assertTrue(
            self.sai.check_password('correct horse battery')
        )

    def staff_helper(self):
        """Sign in a staff member allowed to change members."""
        helper = User.objects.create_user(
            'helper@example.org', display_name='Helper',
            is_staff=True,
        )
        helper.user_permissions.add(*Permission.objects.filter(
            codename__in=['view_user', 'change_user'],
        ))
        self.client.force_login(helper)
        return helper

    def test_only_a_superuser_changes_access(self):
        helper = self.staff_helper()
        url = admin_url(User, 'change', helper.pk)
        response = self.client.get(url)
        self.assertNotContains(response, 'name="groups"')
        self.assertNotContains(
            response, 'name="user_permissions"'
        )
        group = Group.objects.create(name='Organizers')
        delete = Permission.objects.get(codename='delete_event')
        self.client.post(url, {
            'email': 'helper@example.org',
            'display_name': 'Helper K',
            'is_active': 'on',
            'is_staff': 'on',
            'groups': [group.pk],
            'user_permissions': [delete.pk],
        })
        helper.refresh_from_db()
        self.assertEqual(helper.display_name, 'Helper K')
        self.assertFalse(helper.groups.exists())
        self.assertFalse(
            helper.user_permissions.filter(pk=delete.pk).exists()
        )
        self.client.post(self.url, {
            'email': 'sai@example.org',
            'display_name': 'Sai K',
            'is_active': 'on',
            'is_staff': 'on',
        })
        self.sai.refresh_from_db()
        self.assertEqual(self.sai.display_name, 'Sai K')
        self.assertFalse(self.sai.is_staff)

    def test_only_a_superuser_changes_a_superuser(self):
        self.staff_helper()
        response = self.client.post(
            admin_url(User, 'change', self.sam.pk),
            {'email': 'sam@example.org', 'display_name': 'Sam'},
        )
        self.assertEqual(response.status_code, 403)
        self.sam.refresh_from_db()
        self.assertTrue(self.sam.is_active)

PASSWORD = 'a-long-safe-pass-123'


class ProfileTests(TestCase):
    """The profile page: your own name and time zone."""

    url = '/accounts/profile/'

    @classmethod
    def setUpTestData(cls):
        cls.sai = User.objects.create_user(
            'sai@example.org', PASSWORD, display_name='Sai'
        )

    def test_a_visitor_is_sent_to_sign_in(self):
        response = self.client.get(self.url)
        sign_in = reverse('account_login')
        self.assertRedirects(
            response, f'{sign_in}?next={self.url}',
            fetch_redirect_response=False,
        )

    def test_a_profile_is_made_the_first_time(self):
        self.assertFalse(Profile.objects.exists())
        self.client.force_login(self.sai)
        response = self.client.get(self.url)
        self.assertContains(response, 'value="Sai"')
        made = Profile.objects.get()
        self.assertEqual(made.user, self.sai)

    def test_name_and_zone_are_saved(self):
        self.client.force_login(self.sai)
        response = self.client.post(self.url, {
            'display_name': 'Sai K',
            'timezone': 'Europe/London',
        })
        self.assertRedirects(response, self.url,
                             fetch_redirect_response=False)
        self.sai.refresh_from_db()
        self.assertEqual(self.sai.display_name, 'Sai K')
        self.assertEqual(self.sai.profile.timezone,
                         'Europe/London')

    def test_an_unknown_zone_is_refused(self):
        self.client.force_login(self.sai)
        response = self.client.post(self.url, {
            'display_name': 'Sai', 'timezone': 'Mars/Base',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Profile.objects.filter(
            timezone='Mars/Base').exists())

    def test_crafted_fields_change_nothing(self):
        self.client.force_login(self.sai)
        self.client.post(self.url, {
            'display_name': 'Sai', 'timezone': '',
            'email': 'boss@example.org', 'is_staff': 'on',
            'user': '999',
        })
        self.sai.refresh_from_db()
        self.assertEqual(self.sai.email, 'sai@example.org')
        self.assertFalse(self.sai.is_staff)

    def test_profile_csrf_is_checked(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.sai)
        data = {'display_name': 'Forged', 'timezone': ''}
        refused = browser.post(self.url, data)
        self.assertEqual(refused.status_code, 403)
        page = browser.get(self.url)
        token = str(page.context['csrf_token'])
        sent = browser.post(
            self.url, data | {'csrfmiddlewaretoken': token}
        )
        self.assertEqual(sent.status_code, 302)


class SignInTests(TestCase):
    """Signing in with an email and password."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = User.objects.create_user(
            'sai@example.org', PASSWORD, display_name='Sai'
        )

    def sign_in(self, email, password=PASSWORD):
        """Post the sign-in form for email."""
        return self.client.post('/accounts/login/', {
            'login': email, 'password': password,
        })

    def test_any_letter_case_signs_in(self):
        response = self.sign_in('Sai@EXAMPLE.org')
        self.assertRedirects(
            response, reverse('accounts:profile'),
            fetch_redirect_response=False,
        )

    def test_a_wrong_password_is_refused(self):
        response = self.sign_in('sai@example.org', 'wrong')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id',
                         self.client.session)

    def test_the_session_key_changes(self):
        self.client.get('/accounts/login/')
        session = self.client.session
        session['seen'] = True
        session.save()
        before = session.session_key
        self.sign_in('sai@example.org')
        self.assertNotEqual(self.client.session.session_key,
                            before)

    def test_sign_out_needs_a_post(self):
        self.client.force_login(self.sai)
        self.client.get('/accounts/logout/')
        self.assertIn('_auth_user_id', self.client.session)
        self.client.post('/accounts/logout/')
        self.assertNotIn('_auth_user_id',
                         self.client.session)


def signup_data(**changes):
    """Return what the sign-up page sends."""
    return {'email': 'sai@example.org',
            'display_name': 'Sai',
            'timezone': 'Asia/Kolkata',
            'password1': PASSWORD,
            'password2': PASSWORD} | changes


class SignUpTests(TestCase):
    """Signing up: what is asked, and what is saved."""

    url = '/accounts/signup/'

    def test_the_page_asks_for_name_and_zone(self):
        response = self.client.get(self.url)
        for name in ('email', 'display_name', 'timezone',
                     'password1', 'password2'):
            self.assertContains(response, f'name="{name}"')

    def test_sign_up_saves_name_zone_and_lower_case(self):
        response = self.client.post(
            self.url, signup_data(email='SAI@Example.ORG')
        )
        self.assertRedirects(
            response, reverse('accounts:profile'),
            fetch_redirect_response=False,
        )
        sai = User.objects.get()
        self.assertEqual(sai.email, 'sai@example.org')
        self.assertEqual(sai.display_name, 'Sai')
        self.assertEqual(sai.profile.timezone,
                         'Asia/Kolkata')
        self.assertTrue(sai.check_password(PASSWORD))

    def test_a_display_name_is_required(self):
        response = self.client.post(
            self.url, signup_data(display_name='')
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_a_confirmation_email_is_sent(self):
        self.client.post(self.url, signup_data())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to,
                         ['sai@example.org'])

    def test_an_address_in_use_is_refused(self):
        User.objects.create_user('sai@example.org',
                                 display_name='Sai')
        response = self.client.post(
            self.url, signup_data(email='Sai@example.org')
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)


class AddressCheckTests(TestCase):
    """Disposable email domains are refused."""

    url = '/accounts/signup/'

    def errors(self, email):
        """Return the sign-up page's errors for email."""
        response = self.client.post(
            self.url, signup_data(email=email)
        )
        return response.context['form'].errors.get('email')

    def test_an_invalid_address_is_refused(self):
        self.assertEqual(self.errors('not-an-email'),
                         ['Enter a valid email address.'])

    def test_a_disposable_address_is_refused(self):
        self.assertEqual(self.errors('raj@mailinator.com'),
                         [DISPOSABLE])
        self.assertFalse(User.objects.exists())

    @override_settings(
        EMAIL_DOMAINS_ALLOWED=['mailinator.com']
    )
    def test_an_allowed_domain_is_accepted(self):
        self.client.post(
            self.url, signup_data(email='raj@mailinator.com')
        )
        self.assertTrue(User.objects.exists())

    @override_settings(
        EMAIL_DOMAINS_ALLOWED=[' Mailinator.COM']
    )
    def test_allowed_domains_ignore_case_and_spaces(self):
        self.client.post(
            self.url, signup_data(email='raj@mailinator.com')
        )
        self.assertTrue(User.objects.exists())


PROVIDERS = {
    'google': {'APPS': [{'client_id': 'test-id',
                         'secret': 'test-secret'}]},
    'github': {'APPS': [{'client_id': 'test-id',
                         'secret': 'test-secret'}]},
}


def provider_sign_in(provider, email, uid='1'):
    """Sign in as if the provider confirmed this email.

    Returns the response and a client on that session.
    """
    request = RequestFactory().get('/')
    request.session = SessionStore()
    request.session.save()
    request._messages = FallbackStorage(request)
    request.user = AnonymousUser()
    found = get_social_adapter().get_provider(request,
                                              provider)
    login = SocialLogin(
        user=User(email=email),
        account=SocialAccount(provider=provider, uid=uid,
                              extra_data={'email': email}),
        email_addresses=[EmailAddress(
            email=email, verified=True, primary=True,
        )],
        provider=found,
    )
    with request_context(request):
        response = complete_social_login(request, login)
    request.session.save()
    browser = Client()
    key = request.session.session_key
    browser.cookies['sessionid'] = key
    return response, browser


@override_settings(SOCIALACCOUNT_PROVIDERS=PROVIDERS)
class SocialSignInTests(TestCase):
    """Signing in through a provider."""

    def test_buttons_for_configured_providers(self):
        response = self.client.get('/accounts/login/')
        for name in ('Google', 'GitHub'):
            self.assertContains(response, name)

    def test_a_new_member_still_gives_name_and_zone(self):
        response, browser = provider_sign_in(
            'google', 'soni@example.org'
        )
        self.assertEqual(response['Location'],
                         '/accounts/3rdparty/signup/')
        page = browser.get(response['Location'])
        self.assertContains(page, 'name="display_name"')
        browser.post(response['Location'], {
            'email': 'soni@example.org',
            'display_name': 'Soni', 'timezone': '',
        })
        soni = User.objects.get()
        self.assertEqual(soni.display_name, 'Soni')
        account = soni.socialaccount_set.get()
        self.assertEqual(account.provider, 'google')

    def test_a_registered_email_is_asked_to_sign_in(self):
        User.objects.create_user('sam@example.org', PASSWORD,
                                 display_name='Sam')
        response, browser = provider_sign_in(
            'github', 'sam@example.org'
        )
        page = browser.post(response['Location'], {
            'email': 'sam@example.org',
            'display_name': 'Sam', 'timezone': '',
        })
        self.assertContains(
            page, 'An account already exists with this email'
        )
        self.assertEqual(User.objects.count(), 1)
        self.assertFalse(SocialAccount.objects.exists())

    def test_a_signed_in_member_may_connect(self):
        sam = User.objects.create_user(
            'sam@example.org', PASSWORD, display_name='Sam'
        )
        self.client.force_login(sam)
        response = self.client.get('/accounts/3rdparty/')
        self.assertContains(response, 'GitHub')
        self.assertContains(response, 'Google')


def request_with(cookie=None, user=None):
    """Build a request as the middleware sees it."""
    request = RequestFactory().get('/')
    if cookie is not None:
        request.COOKIES[COOKIE] = cookie
    request.user = user or AnonymousUser()
    return request


class BrowserZoneTests(TestCase):
    """Which zone a viewer gets: profile, cookie, UTC."""

    def test_a_real_zone_is_used(self):
        zone = resolve_timezone(request_with('Asia/Kolkata'))
        self.assertEqual(zone, ZoneInfo('Asia/Kolkata'))

    def test_an_alias_is_a_real_zone(self):
        request = request_with('Asia/Calcutta')
        zone = resolve_timezone(request)
        self.assertEqual(str(zone), 'Asia/Calcutta')

    def test_anything_else_means_utc(self):
        for value in (None, '', 'Mars/Base',
                      '../../etc/passwd'):
            with self.subTest(value=value):
                zone = resolve_timezone(request_with(value))
                self.assertEqual(zone, ZoneInfo('UTC'))

    def test_the_profile_zone_comes_first(self):
        sai = User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        Profile.objects.create(user=sai,
                               timezone='Europe/London')
        request = request_with('Asia/Kolkata', sai)
        self.assertEqual(resolve_timezone(request),
                         ZoneInfo('Europe/London'))

    def test_an_unknown_profile_zone_is_skipped(self):
        # A zone saved without validation must not break every
        # page; the cookie, then UTC, is used instead.
        sai = User.objects.create_user(
            'sai@example.org', display_name='Sai'
        )
        Profile.objects.create(user=sai, timezone='Mars/Base')
        request = request_with('Asia/Kolkata', sai)
        self.assertEqual(resolve_timezone(request),
                         ZoneInfo('Asia/Kolkata'))

    def test_to_user_time(self):
        moment = datetime(2026, 12, 3, 12, 30, tzinfo=UTC)
        request = request_with('Asia/Kolkata')
        local = to_user_time(moment, request)
        self.assertEqual(f'{local:%H:%M %Z}', '18:00 IST')


class TimezoneMiddlewareTests(TestCase):
    """Pages in the viewer's zone; the admin in UTC."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = User.objects.create_superuser(
            'sam@example.org', PASSWORD, display_name='Sam'
        )
        Profile.objects.create(user=cls.sam,
                               timezone='Asia/Kolkata')

    def setUp(self):
        self.client.force_login(self.sam)

    def test_it_runs_after_authentication(self):
        names = settings.MIDDLEWARE
        ours = 'accounts.middleware.TimezoneMiddleware'
        auth = ('django.contrib.auth.middleware.'
                'AuthenticationMiddleware')
        self.assertGreater(names.index(ours),
                           names.index(auth))

    def test_pages_use_the_profile_zone(self):
        page = self.client.get('/accounts/profile/')
        self.assertRegex(page.content.decode(),
                         r'shown to you in\s+Asia/Kolkata')

    def test_the_admin_stays_in_utc(self):
        event = save_event(
            starts_at=datetime(2026, 12, 3, 9, tzinfo=UTC),
            timezone='Asia/Kolkata',
        )
        url = admin_url(Event, 'change', event.pk)
        self.client.post(url, event_form(
            event, starts_at_1='15:00', ends_at_1='17:00',
        ))
        event.refresh_from_db()
        typed = datetime(2026, 12, 3, 15, tzinfo=UTC)
        self.assertEqual(event.starts_at, typed)


SALT = 'otahque.demo'


class SigningTests(SimpleTestCase):
    """Signed values: read, refused if changed, expire."""

    def test_a_signed_value_can_be_read(self):
        value = signing.dumps({'places_only': True},
                              salt=SALT)
        data = value.split(':')[0]
        data += '=' * (-len(data) % 4)
        self.assertEqual(base64.urlsafe_b64decode(data),
                         b'{"places_only":true}')

    def test_a_changed_value_is_refused(self):
        value = signing.dumps({'places_only': True},
                              salt=SALT)
        signature = value.split(':', 1)[1]
        forged = base64.urlsafe_b64encode(
            b'{"places_only":false}'
        ).decode().rstrip('=')
        with self.assertRaises(signing.BadSignature):
            signing.loads(f'{forged}:{signature}', salt=SALT)

    def test_an_old_value_expires(self):
        two_minutes_ago = time.time() - 120
        with mock.patch('time.time',
                        return_value=two_minutes_ago):
            value = signing.dumps('x', salt=SALT)
        with self.assertRaises(signing.SignatureExpired):
            signing.loads(value, salt=SALT, max_age=60)
        self.assertEqual(
            signing.loads(value, salt=SALT, max_age=600), 'x'
        )

    def test_a_new_key_needs_the_old_one_as_fallback(self):
        value = signing.dumps('x', salt=SALT)
        old = settings.SECRET_KEY
        new = 'a-new-secret-key-' + 'n' * 40
        with override_settings(SECRET_KEY=new):
            with self.assertRaises(signing.BadSignature):
                signing.loads(value, salt=SALT)
        with override_settings(SECRET_KEY=new,
                               SECRET_KEY_FALLBACKS=[old]):
            self.assertEqual(signing.loads(value, salt=SALT),
                             'x')
