"""The audit admin refuses change and delete (Chapter 66)."""
from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase

from audit.admin import AuditEventAdmin
from audit.models import AuditEvent
from registrations.tests.test_registrations import verified


class AuditAdminReadOnlyTests(TestCase):
    """Nobody edits the record from the admin."""

    def test_change_and_delete_are_refused(self):
        request = RequestFactory().get('/')
        page = AuditEventAdmin(AuditEvent, admin.site)
        for user in (verified('sai@example.org'),
                     AnonymousUser()):
            request.user = user
            with self.subTest(user=str(user)):
                self.assertFalse(
                    page.has_add_permission(request))
                self.assertFalse(
                    page.has_change_permission(request))
                self.assertFalse(
                    page.has_delete_permission(request))
