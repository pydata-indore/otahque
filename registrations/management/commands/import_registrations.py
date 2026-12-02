"""Give existing members places in an event, from a CSV file."""
# Chapter 41. Usage:
#     uv run python manage.py import_registrations 7 people.csv
#     ... --dry-run    to see each row's outcome, saving nothing
#
# The file needs an email column; other columns are read
# but not used. Each address must belong to a member with
# a confirmed email: no account is ever created. Every
# rule of Event.register() holds except the registration
# window, and each place made is marked source=import.
import csv
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from events.models import Event

MAX_BYTES = 1_000_000
MAX_ROWS = 2_000


def read_rows(path):
    """Return the file's rows as dictionaries, or refuse.

    utf-8-sig reads files with or without the BOM that
    Excel writes at the start.
    """
    if not path.is_file():
        raise CommandError(f'No such file: {path}')
    if path.stat().st_size > MAX_BYTES:
        raise CommandError('The file is larger than 1 MB.')
    try:
        with path.open(encoding='utf-8-sig', newline='') as f:
            # strict: an unclosed quote is an error, not a
            # field that swallows the lines after it.
            reader = csv.DictReader(f, strict=True)
            fields = [n.strip().lower()
                      for n in reader.fieldnames or []]
            if 'email' not in fields:
                raise CommandError('The file has no email '
                                   'column.')
            # Two columns with one name: the later cell would
            # silently replace the earlier one.
            if len(set(fields)) != len(fields):
                raise CommandError('Two columns have the same '
                                   'name.')
            reader.fieldnames = fields
            rows = list(reader)
    except UnicodeDecodeError:
        raise CommandError('Save the file as UTF-8.') from None
    except csv.Error as error:
        raise CommandError(
            f'The file is not readable CSV: {error}'
        ) from None
    if len(rows) > MAX_ROWS:
        raise CommandError(f'More than {MAX_ROWS} rows.')
    return rows


class Command(BaseCommand):
    """Import places row by row, and report each outcome."""

    help = 'Give existing members places in an event.'

    def add_arguments(self, parser):
        """Add the event, the file, and --dry-run."""
        parser.add_argument('event_id', type=int)
        parser.add_argument('csv_file', type=Path)
        parser.add_argument(
            '--dry-run', action='store_true',
            help="Show each row's outcome; save nothing.",
        )

    def handle(self, event_id, csv_file, dry_run=False,
               **options):
        """Run every row in one transaction; report; exit."""
        event = Event.objects.filter(pk=event_id).first()
        if event is None:
            raise CommandError(f'No event with id {event_id}.')
        rows = read_rows(csv_file)
        totals = {'imported': 0, 'skipped': 0, 'refused': 0}
        with transaction.atomic():
            for number, row in enumerate(rows, start=2):
                email = (row.get('email') or '').strip().lower()
                outcome, reason = self.place(event, email)
                totals[outcome] += 1
                self.stdout.write(
                    f'row {number}: {email or "(empty)"}: '
                    f'{outcome}{reason}'
                )
            if dry_run:
                # Every row ran for real, under the same
                # locks; now undo all of it.
                transaction.set_rollback(True)
        verb = 'Would import' if dry_run else 'Imported'
        self.stdout.write(
            f"{verb} {totals['imported']}, skipped "
            f"{totals['skipped']}, refused {totals['refused']}."
            + (' Dry run: nothing saved.' if dry_run else '')
        )
        if totals['refused']:
            raise CommandError(
                f"{totals['refused']} row(s) refused; see above."
            )

    def place(self, event, email):
        """Try one row; return its outcome and a reason."""
        member = User.objects.filter(email=email).first()
        if member is None:
            return 'refused', ': no member has this email'
        try:
            event.register(member, timezone.now(), answers={},
                           source='import')
        except ValidationError as error:
            codes = [e.code for e in error.error_list]
            if codes == ['already_registered']:
                return 'skipped', ': already has a place'
            return 'refused', ': ' + ', '.join(codes)
        return 'imported', ''
