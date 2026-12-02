"""import_registrations: places from a file (Chapter 41)."""
import io
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from registrations.models import Registration
from registrations.models import RegistrationQuestion as Question

from .test_registrations import soon, verified


def run(event, text, *args, encoding='utf-8'):
    """Import text as a CSV file; return what was printed."""
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'people.csv'
        path.write_text(text, encoding=encoding)
        try:
            call_command('import_registrations', event.pk, path,
                         *args, stdout=out)
        except CommandError as error:
            out.write(f'CommandError: {error}\n')
    return out.getvalue()


ROWS = ('Name,Email\n'
        'Sai,sai@example.org\n'
        'Raj,RAJ@example.org\n'
        'Nobody,nobody@example.org\n'
        'Una,una@example.org\n'
        'Sai again,sai@example.org\n')


class ImportTests(TestCase):
    """Each row gets a reason; nothing is invented."""

    def setUp(self):
        self.event = soon(capacity=3)
        verified('sai@example.org')
        verified('raj@example.org')
        User.objects.create_user('una@example.org',
                                 display_name='Una')

    def test_each_row_gets_its_reason(self):
        out = run(self.event, ROWS)
        self.assertIn('row 2: sai@example.org: imported', out)
        self.assertIn('row 3: raj@example.org: imported', out)
        self.assertIn('row 4: nobody@example.org: refused: '
                      'no member has this email', out)
        self.assertIn('row 5: una@example.org: refused: '
                      'unverified', out)
        self.assertIn('row 6: sai@example.org: skipped', out)
        self.assertIn('Imported 2, skipped 1, refused 2.', out)
        self.assertIn('CommandError: 2 row(s) refused', out)
        self.assertFalse(User.objects.filter(
            email='nobody@example.org').exists())

    def test_two_email_columns_are_refused(self):
        out = run(self.event, 'Email,email\n'
                  'sai@example.org,raj@example.org\n')
        self.assertIn('Two columns have the same name.', out)
        self.assertEqual(Registration.objects.count(), 0)

    def test_an_overlong_field_is_refused_cleanly(self):
        out = run(self.event, 'email,note\nsai@example.org,'
                  + 'x' * 200_000 + '\n')
        self.assertIn('The file is not readable CSV', out)

    def test_a_dry_run_saves_nothing(self):
        out = run(self.event, ROWS, '--dry-run')
        self.assertIn('Would import 2', out)
        self.assertIn('Dry run: nothing saved.', out)
        self.assertEqual(Registration.objects.count(), 0)

    def test_imported_places_are_marked(self):
        run(self.event, ROWS)
        self.assertEqual(
            set(Registration.objects.values_list('source',
                                                 flat=True)),
            {Registration.Source.IMPORT},
        )

    def test_a_rerun_imports_nothing_new(self):
        run(self.event, ROWS)
        out = run(self.event, ROWS)
        self.assertIn('Imported 0, skipped 3, refused 2.', out)
        self.assertEqual(Registration.objects.count(), 2)

    def test_capacity_holds_and_the_window_does_not(self):
        closed = soon(capacity=1,
                      registration_closes_at=timezone.now())
        out = run(closed, ROWS)
        self.assertIn('row 2: sai@example.org: imported', out)
        self.assertIn('row 3: raj@example.org: refused: full',
                      out)

    def test_an_event_that_has_started_is_refused(self):
        past = timezone.now() - timedelta(days=30)
        over = soon(starts_at=past,
                    ends_at=past + timedelta(hours=2),
                    registration_closes_at=past,
                    cancellation_deadline=past)
        out = run(over, ROWS)
        self.assertIn('row 2: sai@example.org: refused: '
                      'started', out)
        self.assertEqual(Registration.objects.count(), 0)

    def test_a_rerun_after_the_start_skips(self):
        run(self.event, ROWS)
        past = timezone.now() - timedelta(minutes=5)
        type(self.event).objects.filter(
            pk=self.event.pk
        ).update(starts_at=past, registration_closes_at=past,
                 cancellation_deadline=past)
        out = run(self.event, ROWS)
        self.assertIn('row 2: sai@example.org: skipped', out)
        self.assertIn('Imported 0, skipped 3, refused 2.', out)

    def test_an_unclosed_quote_is_refused(self):
        # Without strict parsing the quote swallows Raj's line.
        out = run(self.event, 'email,note\n'
                  'sai@example.org,"no end\n'
                  'raj@example.org,hello\n')
        self.assertIn('The file is not readable CSV', out)
        self.assertEqual(Registration.objects.count(), 0)

    def test_an_event_that_asks_questions(self):
        Question.objects.create(event=self.event, label='Level',
                                kind=Question.Kind.SHORT)
        out = run(self.event, 'email\nsai@example.org\n')
        self.assertIn('imported', out)
        Question.objects.create(event=self.event,
                                label='Laptop?',
                                kind=Question.Kind.YES_NO,
                                required=True)
        out = run(self.event, 'email\nraj@example.org\n')
        self.assertIn('refused: answers_needed', out)

    def test_a_file_from_excel_with_a_bom(self):
        out = run(self.event, 'Email\nsai@example.org\n',
                  encoding='utf-8-sig')
        self.assertIn('Imported 1', out)

    def test_a_file_without_an_email_column(self):
        out = run(self.event, 'Name\nSai\n')
        self.assertIn('CommandError: The file has no email '
                      'column.', out)
