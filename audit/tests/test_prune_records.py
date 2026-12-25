"""prune_records: a dry run deletes nothing (Chapter 66)."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent, record

VIEW = AuditEvent.Action.VIEW_EVENT


class PruneRecordsTests(TestCase):
    """Three rows past their two years, and a new one."""

    def setUp(self):
        old = [record(None, VIEW).pk for _ in range(3)]
        self.new = record(None, VIEW)
        AuditEvent.objects.filter(pk__in=old).update(
            created_at=timezone.now() - timedelta(days=900))

    def prune(self, *args):
        """Run the command; return what it wrote."""
        out = StringIO()
        call_command('prune_records', *args, stdout=out)
        return out.getvalue()

    def test_dry_run_deletes_nothing(self):
        self.assertIn('would delete 3', self.prune())
        self.assertEqual(AuditEvent.objects.count(), 4)

    def test_apply_deletes_only_old_rows(self):
        self.assertIn('deleted 3', self.prune('--apply'))
        self.assertEqual(AuditEvent.objects.get(), self.new)
