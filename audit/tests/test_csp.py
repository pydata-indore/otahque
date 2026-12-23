"""The CSP header and its report endpoint (Chapter 59)."""
import io
import json
from datetime import timedelta

from django.core.cache import caches
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from audit.models import CspReport
from config.helpers import admin_url, in_group, staff_sign_in

URL = reverse('csp_report')
CHROME = 'Mozilla/5.0 Chrome/146.0 Safari/537.36'

# A report as report-uri sends it.
OLD_STYLE = {'csp-report': {
    'document-uri': 'http://127.0.0.1:8000/events/?q=sai',
    'blocked-uri': 'data',
    'effective-directive': 'img-src',
    'source-file': 'http://127.0.0.1:8000/static/x.css',
    'line-number': 1,
}}
# The same, as report-to sends it.
NEW_STYLE = [{'type': 'csp-violation', 'body': {
    'documentURL': 'http://127.0.0.1:8000/events/?q=sai',
    'blockedURL': 'data',
    'effectiveDirective': 'img-src',
    'sourceFile': 'http://127.0.0.1:8000/static/x.css',
    'lineNumber': 1,
}}]


class ReportTests(TestCase):
    """What the endpoint stores, and what it refuses."""

    def setUp(self):
        caches['throttles'].clear()

    def send(self, data, kind='application/csp-report'):
        """Post data as a browser does: no token, no sign-in."""
        if not isinstance(data, str):
            data = json.dumps(data)
        return self.client.post(URL, data, content_type=kind,
                                HTTP_USER_AGENT=CHROME)

    def test_a_report_is_stored_without_the_query(self):
        self.assertEqual(self.send(OLD_STYLE).status_code, 204)
        row = CspReport.objects.get()
        self.assertEqual(row.page,
                         'http://127.0.0.1:8000/events/')
        self.assertEqual((row.directive, row.blocked,
                          row.browser), ('img-src', 'data',
                                         'Chrome'))

    def test_both_formats_count_as_one_kind(self):
        self.send(OLD_STYLE)
        self.send(NEW_STYLE, 'application/reports+json')
        self.assertEqual(CspReport.objects.get().seen, 2)

    def test_what_is_not_a_report_is_refused(self):
        cases = [
            (self.send(OLD_STYLE, 'text/plain'), 415),
            (self.send('x' * 9000), 413),
            (self.send('{not json'), 400),
            (self.client.get(URL), 405),
        ]
        for response, code in cases:
            self.assertEqual(response.status_code, code)
        self.assertFalse(CspReport.objects.exists())

    def test_one_address_may_send_thirty_a_minute(self):
        codes = [self.send(OLD_STYLE).status_code
                 for _ in range(31)]
        self.assertEqual(codes[29], 204)
        self.assertEqual(codes[30], 429)
        self.assertEqual(CspReport.objects.get().seen, 30)


class ReportAdminTests(TestCase):
    """Administrators read reports; old ones are pruned."""

    def test_administrators_may_only_read(self):
        CspReport.objects.create(page='/', blocked='data',
                                 directive='img-src',
                                 browser='Chrome')
        soni = in_group('soni@example.org', 'Administrators',
                        is_staff=True)
        staff_sign_in(self.client, soni)
        page = self.client.get(admin_url(CspReport,
                                         'changelist'))
        self.assertContains(page, 'img-src')
        self.assertEqual(self.client.get(admin_url(
            CspReport, 'add')).status_code, 403)

    def test_rows_not_seen_for_30_days_are_deleted(self):
        old = timezone.now() - timedelta(days=31)
        CspReport.objects.create(page='/a', blocked='data',
                                 directive='img-src',
                                 browser='Chrome',
                                 last_seen=old)
        CspReport.objects.create(page='/b', blocked='data',
                                 directive='img-src',
                                 browser='Chrome')
        out = io.StringIO()
        call_command('prune_csp_reports', stdout=out)
        self.assertEqual(out.getvalue(),
                         'Deleted 1 CSP reports.\n')
        self.assertEqual(CspReport.objects.get().page, '/b')


class HeaderTests(TestCase):
    """Every page carries the policy and its endpoint."""

    def test_pages_send_the_policy(self):
        page = self.client.get(reverse('events:list'))
        policy = page['Content-Security-Policy']
        self.assertIn("script-src 'self';", policy)
        self.assertIn('report-to csp', policy)
        self.assertEqual(page['Reporting-Endpoints'],
                         'csp="/csp-report/"')

    def test_pages_send_the_other_security_headers(self):
        # docs/security/headers.md: Django's defaults, kept.
        page = self.client.get(reverse('events:list'))
        expected = {
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'DENY',
            'Referrer-Policy': 'same-origin',
            'Cross-Origin-Opener-Policy': 'same-origin',
        }
        for name, value in expected.items():
            self.assertEqual(page[name], value)
        self.assertIn("frame-ancestors 'none'",
                      page['Content-Security-Policy'])
