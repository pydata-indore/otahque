"""What Otahque does when a cache table is missing (58)."""
from datetime import UTC, datetime

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase

from accounts.models import User
from config.checks import check_cache_tables
from config.helpers import SAI_PASSWORD, save_event


def drop(table):
    """Drop a cache table, as a failed deploy might leave it.

    Inside a TestCase the drop is part of the test's
    transaction, so it is undone after the test.
    """
    with connection.cursor() as cursor:
        cursor.execute(f'DROP TABLE {table}')


class ForgivingTests(TestCase):
    """Without 'pages', pages are slower, not broken."""

    def setUp(self):
        self.event = save_event(
            starts_at=datetime(2030, 1, 10, 18, 0, tzinfo=UTC))

    def test_the_event_page_works_without_its_cache(self):
        drop('otahque_pages')
        with self.assertLogs('otahque.cache', 'WARNING') as logs:
            page = self.client.get(
                self.event.get_absolute_url())
        self.assertContains(page, 'Leeds Central Library')
        self.assertIn('otahque_pages', logs.output[0])


class StrictTests(TransactionTestCase):
    """Without 'default' or 'throttles': the busy page.

    A strict cache's error spoils the transaction it is in,
    so these tests commit, as a real request does. A
    committed drop lasts, so each test makes the tables
    again afterwards.
    """

    # Put back the rows migrations made, such as the groups,
    # for the tests that run after these (Chapter 41).
    serialized_rollback = True

    def setUp(self):
        self.addCleanup(call_command, 'createcachetable',
                        verbosity=0)

    def test_sign_in_is_busy_without_its_records(self):
        User.objects.create_user('sai@example.com',
                                 SAI_PASSWORD)
        drop('otahque_cache')
        with self.assertLogs('otahque.cache', 'ERROR'):
            page = self.client.post('/accounts/login/', {
                'login': 'sai@example.com',
                'password': SAI_PASSWORD,
            })
        self.assertContains(page, 'Otahque is busy',
                            status_code=503)
        self.assertContains(page, 'Nothing was lost',
                            status_code=503)
        self.assertEqual(page['Retry-After'], '60')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_the_api_is_busy_without_its_counts(self):
        drop('otahque_throttles')
        with self.assertLogs('otahque.cache', 'ERROR'):
            answer = self.client.get('/api/v1/events/')
        self.assertEqual(answer.status_code, 503)
        self.assertEqual(answer['Content-Type'],
                         'application/problem+json')
        self.assertEqual(answer.json()['title'],
                         'Service Unavailable')
        self.assertEqual(answer['Retry-After'], '60')


class TableCheckTests(TestCase):
    """otahque.E006 names a cache whose table is missing."""

    def test_quiet_when_every_table_exists(self):
        self.assertEqual(
            check_cache_tables(None, databases=['default']), [])

    def test_a_missing_table_is_an_error(self):
        drop('otahque_pages')
        errors = check_cache_tables(None,
                                    databases=['default'])
        self.assertEqual([e.id for e in errors],
                         ['otahque.E006'])
        self.assertIn('otahque_pages', errors[0].msg)

    def test_it_waits_to_be_asked_about_a_database(self):
        drop('otahque_pages')
        self.assertEqual(check_cache_tables(None), [])
