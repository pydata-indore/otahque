"""The hash chain: an edited or removed row breaks it (66)."""
from io import StringIO
from threading import Barrier, Thread

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase

from audit.chain import verify
from audit.models import AuditEvent, record
from registrations.tests.test_registrations import verified

VIEW = AuditEvent.Action.VIEW_EVENT


class ChainTests(TestCase):
    """What verify() reports for a stored chain."""

    def setUp(self):
        self.member = verified('chain@example.org')
        self.rows = [record(self.member, VIEW, note=note)
                     for note in ('one', 'two', 'three')]

    def change(self, row, **values):
        """Change a stored row, as nobody should."""
        AuditEvent.objects.filter(pk=row.pk).update(**values)

    def test_untouched_chain_verifies(self):
        self.assertEqual(verify(), (3, None))

    def test_edited_row_is_reported_at_that_row(self):
        middle = self.rows[1]
        self.change(middle, detail={'note': 'changed'})
        self.assertEqual(verify(), (1, middle.pk))

    def test_blaming_another_member_is_reported(self):
        middle = self.rows[1]
        self.change(middle, actor=verified('raj@example.org'))
        self.assertEqual(verify(), (1, middle.pk))

    def test_removed_middle_row_is_reported_at_the_next(self):
        _, middle, last = self.rows
        middle.delete()
        self.assertEqual(verify(), (1, last.pk))

    def test_removing_the_oldest_rows_breaks_nothing(self):
        self.rows[0].delete()
        self.assertEqual(verify(), (2, None))

    def test_command_names_the_broken_row(self):
        middle = self.rows[1]
        self.change(middle, detail={'note': 'changed'})
        with self.assertRaisesMessage(
                CommandError,
                f'broken at row {middle.pk} after 1 rows'):
            call_command('verify_audit_chain')

    def test_command_reports_ok_for_an_untouched_chain(self):
        out = StringIO()
        call_command('verify_audit_chain', stdout=out)
        self.assertEqual(out.getvalue().strip(),
                         'OK: 3 rows in the chain')


class ChainRaceTests(TransactionTestCase):
    """Requests at the same moment still make one chain."""

    # Put back the rows migrations made, as every class that
    # commits does. If one leaves this out, Django makes the
    # rows again under new ids, and the next class to put
    # them back in the same process fails (Chapter 58).
    serialized_rollback = True

    def test_rows_written_at_once_follow_one_another(self):
        together = Barrier(4)

        def write():
            """Record twice in one transaction."""
            try:
                together.wait(timeout=10)
                with transaction.atomic():
                    record(None, VIEW)
                    record(None, VIEW)
            finally:
                connection.close()

        threads = [Thread(target=write) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(verify(), (8, None))
