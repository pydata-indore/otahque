"""Tokens for programs (Chapter 50).

A token is made on the API tokens page, shown once, and
stored as a hash. Sent as Authorization: Bearer, it acts
for its owner within its scopes, and a bad one is 401.
The audit trail names the token behind each change.
"""
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import (
    RequestFactory, TestCase, skipUnlessDBFeature,
)
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.views.debug import SafeExceptionReporterFilter
from rest_framework.test import APIClient

from api.models import PersonalAccessToken as Token
from api.models import digest
from api.tests.test_mine import ready
from api.tests.test_writes import MINE
from audit.models import AuditEvent
from events.models import REASONS
from config.helpers import SAI_PASSWORD, in_group
from registrations.tests.test_registrations import verified

ALL = ['read', 'write', 'publish', 'delete']
BAD = 'otq_aaaaaaaa_' + 'b' * 32


def bearer(text):
    """Return an API client that sends text as its token."""
    api = APIClient()
    api.credentials(HTTP_AUTHORIZATION=f'Bearer {text}')
    return api


class Tokens(TestCase):
    """Sam, an organizer, with a draft of his own."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.raj = in_group('raj@example.org', 'Organizers')

    def setUp(self):
        self.event = ready(title='Clinic')
        self.event.add_organizer(self.sam)
        self.address = f'{MINE}{self.event.pk}/'

    def token(self, scopes=ALL, user=None):
        """Issue a token; return it and a client sending it."""
        token, text = Token.issue(user or self.sam, 'agent',
                                  scopes)
        return token, bearer(text)


class IssueTests(Tokens):
    """Making a token."""

    def test_shown_once_and_stored_as_a_hash(self):
        token, text = Token.issue(self.sam, 'agent', ['read'])
        prefix, key, secret = text.split('_')
        self.assertEqual((prefix, key), ('otq', token.key))
        self.assertEqual(len(secret), 32)
        self.assertEqual(token.secret_hash, digest(secret))
        stored = str(list(Token.objects.values()))
        self.assertNotIn(secret, stored)

    def test_only_organizers_may(self):
        for user in (verified('sai@example.org'),
                     in_group('ann@example.org',
                              'Administrators')):
            with self.subTest(user.email):
                with self.assertRaises(ValidationError):
                    Token.issue(user, 'agent', ['read'])

    def test_at_most_five_active(self):
        made = [Token.issue(self.sam, f't{n}', ['read'])[0]
                for n in range(5)]
        with self.assertRaises(ValidationError):
            Token.issue(self.sam, 'sixth', ['read'])
        made[0].revoke(self.sam)
        Token.issue(self.sam, 'sixth', ['read'])

    @skipUnlessDBFeature('has_select_for_update')
    def test_issuing_and_revoking_wait_a_limited_time(self):
        with CaptureQueriesContext(connection) as queries:
            token, _ = Token.issue(self.sam, 'agent', ['read'])
            token.revoke(self.sam)
        sql = [q['sql'] for q in queries]
        limits = [n for n, s in enumerate(sql)
                  if 'lock_timeout' in s]
        locks = [n for n, s in enumerate(sql)
                 if 'FOR UPDATE' in s or s.startswith('UPDATE')]
        self.assertEqual(len(limits), 2)
        self.assertLess(limits[0], locks[0])

    def test_a_second_revoke_records_nothing(self):
        token, _ = Token.issue(self.sam, 'agent', ['read'])
        stale = Token.objects.get(pk=token.pk)
        token.revoke(self.sam)
        # Read before the first revoke, in another request.
        stale.revoke(self.sam)
        self.assertEqual(AuditEvent.objects.filter(
            action='revoke_token').count(), 1)

    def test_making_one_is_recorded(self):
        token, _ = Token.issue(self.sam, 'agent', ['read'])
        row = AuditEvent.objects.get(action='create_token')
        self.assertEqual((row.actor, row.target_id),
                         (self.sam, token.pk))


class BearerTests(Tokens):
    """Authorization: Bearer, and what is refused."""

    def assertRefused(self, page):
        """Check page is 401, asking for a Bearer token."""
        self.assertEqual(page.status_code, 401)
        self.assertEqual(page['WWW-Authenticate'],
                         'Bearer realm="api"')
        self.assertEqual(page['Content-Type'],
                         'application/problem+json')

    def test_a_token_reads_my_events(self):
        token, api = self.token(['read'])
        page = api.get(MINE)
        self.assertEqual(page.status_code, 200)
        titles = [e['title'] for e in page.json()['results']]
        self.assertEqual(titles, ['Clinic'])
        token.refresh_from_db()
        self.assertIsNotNone(token.last_used_at)

    def test_no_credentials_is_401(self):
        self.assertRefused(APIClient().get(MINE))

    def test_an_unknown_token_is_401(self):
        self.assertRefused(bearer(BAD).get(MINE))

    def test_the_right_id_with_a_wrong_secret_is_401(self):
        token, _ = self.token()
        self.assertRefused(bearer(
            f'otq_{token.key}_' + 'b' * 32).get(MINE))

    def test_expired_and_revoked_tokens_are_401(self):
        expired, api_expired = self.token()
        Token.objects.filter(pk=expired.pk).update(
            expires_at=timezone.now())
        revoked, api_revoked = self.token()
        revoked.revoke(self.sam)
        for api in (api_expired, api_revoked):
            self.assertRefused(api.get(MINE))

    def test_an_inactive_owner_is_401(self):
        _, api = self.token()
        get_user_model().objects.filter(pk=self.sam.pk).update(
            is_active=False)
        self.assertRefused(api.get(MINE))

    def test_a_bad_token_is_not_passed_to_the_session(self):
        api = bearer(BAD)
        api.force_login(self.sam)
        self.assertRefused(api.get(MINE))

    def test_a_token_in_the_address_is_400_unchecked(self):
        token, _ = self.token()
        text = Token.issue(self.sam, 'leak', ALL)[1]
        for address in (f'{MINE}?access_token={text}',
                        f'/api/v1/events/?token={text}'):
            with self.subTest(address.split('?')[0]):
                page = APIClient().get(address)
                self.assertEqual(page.status_code, 400)
                self.assertIn('never in the address',
                              page.json()['detail'])
        self.assertFalse(Token.objects.filter(
            last_used_at__isnull=False).exists())


class ScopeTests(Tokens):
    """Each action needs its scope."""

    # The action, its scope, and the request; all dry runs.
    ACTIONS = [
        ('list', 'read', 'get', ''),
        ('retrieve', 'read', 'get', '{id}/'),
        ('partial_update', 'write', 'patch', '{id}/'),
        ('publish', 'publish', 'post', '{id}/publish/'),
        ('destroy', 'delete', 'delete', '{id}/'),
    ]

    def send(self, api, method, path):
        """Send one action as a dry run; return the answer."""
        address = MINE + path.format(id=self.event.pk)
        return getattr(api, method)(
            f'{address}?dry_run=true', {'title': 'New'},
            format='json', headers={'If-Match': '"v1"'})

    def test_each_action_needs_its_scope(self):
        for action, scope, method, path in self.ACTIONS:
            with self.subTest(action):
                _, without = self.token(
                    [s for s in ALL if s != scope])
                page = self.send(without, method, path)
                self.assertEqual(page.status_code, 403)
                self.assertIn(f'the {scope} scope',
                              page.json()['detail'])
                Token.objects.update(revoked_at=timezone.now())
                _, only = self.token([scope])
                page = self.send(only, method, path)
                self.assertIn(page.status_code, (200, 204))
                Token.objects.update(revoked_at=timezone.now())

    def test_a_refusal_is_recorded_with_the_token(self):
        token, api = self.token(['read'])
        self.send(api, 'patch', '{id}/')
        row = AuditEvent.objects.get(outcome='refused')
        self.assertEqual(
            (row.action, row.token, row.detail),
            ('edit_event', token, {'scope': 'write'}))

    def test_a_token_never_exceeds_its_owner(self):
        _, raj = self.token(ALL, user=self.raj)
        self.assertEqual(raj.get(self.address).status_code,
                         404)
        _, sam = self.token(ALL)
        self.sam.groups.clear()
        self.assertEqual(sam.get(MINE).status_code, 403)


class AuditTests(Tokens):
    """The audit trail names the token behind a change."""

    def patch(self, api, title, version):
        """Change the title, as version; return the answer."""
        return api.patch(self.address, {'title': title},
                         format='json',
                         headers={'If-Match': f'"v{version}"'})

    def test_a_change_names_the_token(self):
        token, api = self.token(['write'])
        self.assertEqual(self.patch(api, 'Agent', 1)
                         .status_code, 200)
        row = AuditEvent.objects.get(action='edit_event')
        self.assertEqual((row.actor, row.token),
                         (self.sam, token))

    def test_the_next_request_forgets_the_token(self):
        _, api = self.token(['write'])
        self.patch(api, 'By the agent', 1)
        session = APIClient()
        session.force_login(self.sam)
        self.patch(session, 'By Sam', 2)
        rows = AuditEvent.objects.filter(
            action='edit_event').order_by('id')
        self.assertIsNotNone(rows[0].token)
        self.assertIsNone(rows[1].token)


class SecrecyTests(Tokens):
    """A token never reaches logs or error reports."""

    def test_logs_never_hold_the_token(self):
        text = Token.issue(self.sam, 'agent', ALL)[1]
        with self.assertLogs('django.request') as logs:
            bearer(BAD).get(MINE)
            APIClient().get(f'{MINE}?token={text}')
        self.assertEqual(len(logs.output), 2)
        for secret in (BAD, text):
            self.assertNotIn(secret, '\n'.join(logs.output))

    def test_error_reports_hide_the_header_only(self):
        request = RequestFactory().get(
            '/api/v1/my/events/?token=SECRET',
            headers={'Authorization': 'Bearer SECRET'})
        meta = SafeExceptionReporterFilter(
            ).get_safe_request_meta(request)
        self.assertNotIn('SECRET', meta['HTTP_AUTHORIZATION'])
        self.assertIn('SECRET', meta['QUERY_STRING'])


class PageTests(Tokens):
    """The API tokens page, behind a fresh password."""

    def setUp(self):
        super().setUp()
        self.url = reverse('tokens')

    def confirm(self, user):
        """Sign in, then give the password again."""
        self.client.force_login(user)
        self.client.post(reverse('account_reauthenticate'),
                         {'password': SAI_PASSWORD})

    def test_members_get_403_recorded(self):
        self.client.force_login(verified('sai@example.org'))
        self.assertEqual(self.client.get(self.url).status_code,
                         403)
        self.assertTrue(AuditEvent.objects.filter(
            action='manage_tokens', outcome='refused').exists())

    def test_the_password_is_asked_first(self):
        self.client.force_login(self.sam)
        page = self.client.get(self.url)
        self.assertTrue(page.url.startswith(
            reverse('account_reauthenticate')))

    def test_a_new_token_is_shown_once(self):
        self.confirm(self.sam)
        page = self.client.post(self.url, {
            'name': 'nightly', 'scopes': ['read', 'write'],
            'days': '30'})
        token = Token.objects.get(name='nightly')
        text = page.context['new']
        self.assertTrue(text.startswith(f'otq_{token.key}_'))
        self.assertContains(page, text)
        self.assertIn('no-store', page['Cache-Control'])
        self.assertEqual(token.scopes, ['read', 'write'])
        again = self.client.get(self.url)
        self.assertNotContains(again, text)
        self.assertContains(again, token.shown)

    def test_the_sixth_is_refused_on_the_page(self):
        for n in range(5):
            Token.issue(self.sam, f't{n}', ['read'])
        self.confirm(self.sam)
        page = self.client.post(self.url, {
            'name': 'sixth', 'scopes': ['read'], 'days': '7'})
        self.assertContains(page, 'five active tokens')
        self.assertIsNone(page.context['new'])

    def test_revoking_asks_the_password_and_only_mine(self):
        token, _ = self.token()
        revoke = reverse('revoke_token', args=[token.pk])
        self.client.force_login(self.sam)
        self.assertTrue(self.client.post(revoke).url.startswith(
            reverse('account_reauthenticate')))
        token.refresh_from_db()
        self.assertTrue(token.is_active())
        self.confirm(self.raj)
        self.assertEqual(self.client.post(revoke).status_code,
                         404)
        self.confirm(self.sam)
        self.assertRedirects(self.client.post(revoke),
                             self.url,
                             fetch_redirect_response=False)
        token.refresh_from_db()
        self.assertFalse(token.is_active())
        self.assertTrue(AuditEvent.objects.filter(
            action='revoke_token', token=None).exists())

    def test_a_busy_revoke_says_so(self):
        token, _ = self.token()
        self.confirm(self.sam)
        busy = ValidationError(REASONS['busy'])
        with mock.patch.object(Token, 'revoke',
                               side_effect=busy):
            page = self.client.post(
                reverse('revoke_token', args=[token.pk]),
                follow=True)
        self.assertContains(page, REASONS['busy'])

    def test_security_page_links_it_for_organizers(self):
        # Chapter 59: on the account security page.
        security = reverse('accounts:security')
        self.client.force_login(self.sam)
        self.assertContains(self.client.get(security),
                            self.url)
        self.client.force_login(verified('sai@example.org'))
        self.assertNotContains(self.client.get(security),
                               self.url)


class MatrixTests(TestCase):
    """The permission matrix's API rows: Sam's draft."""

    # Who asks: list, read the draft as its organizer,
    # change it (a dry run). The detail is the organizer's
    # view, so an administrator gets 403, as on the edit page.
    ROWS = {
        'visitor': (401, 401, 401),
        'member': (403, 404, 404),
        'other organizer': (200, 404, 404),
        'administrator': (200, 403, 403),
        'superuser': (200, 403, 403),
        'organizer': (200, 200, 200),
        'organizer, read token': (200, 200, 403),
        'organizer, full token': (200, 200, 200),
    }

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = ready(title='Clinic')
        cls.event.add_organizer(cls.sam)
        cls.people = {
            'member': verified('sai@example.org'),
            'other organizer': in_group('raj@example.org',
                                        'Organizers'),
            'administrator': in_group('ann@example.org',
                                      'Administrators'),
            'superuser': get_user_model().objects
            .create_superuser('root@example.org', 'x' * 20,
                              display_name='Root'),
            'organizer': cls.sam,
        }

    def client_for(self, who):
        """Return an API client acting as who."""
        if who.startswith('organizer, '):
            scopes = ['read'] if 'read' in who else ALL
            return bearer(Token.issue(self.sam, who, scopes)[1])
        api = APIClient()
        if who in self.people:
            api.force_login(self.people[who])
        return api

    def test_each_row(self):
        address = f'{MINE}{self.event.pk}/'
        for who, expected in self.ROWS.items():
            api = self.client_for(who)
            got = (
                api.get(MINE).status_code,
                api.get(address).status_code,
                api.patch(f'{address}?dry_run=true',
                          {'title': 'New'}, format='json',
                          headers={'If-Match': '"v1"'})
                .status_code,
            )
            with self.subTest(who):
                self.assertEqual(got, expected)
