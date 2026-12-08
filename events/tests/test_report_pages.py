"""Who may open which report, and what it shows (55)."""
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .test_report_numbers import NOV_8, ReportData


def report(name='report', **query):
    """Return a report page's address, with its query."""
    return reverse(f'events:{name}') + (
        '?' + '&'.join(f'{k}={v}' for k, v in query.items())
        if query else '')


class PageTests(ReportData):
    """Who may open which report, and what it shows."""

    def test_a_visitor_is_sent_to_sign_in(self):
        for name in ('report', 'visits', 'report_all'):
            page = self.client.get(report(name))
            self.assertEqual(page.status_code, 302, name)

    def test_a_member_is_refused(self):
        self.client.force_login(self.bea)
        for name in ('report', 'visits', 'report_all'):
            page = self.client.get(report(name))
            self.assertEqual(page.status_code, 403, name)

    def test_an_organizer_sees_only_their_events(self):
        self.client.force_login(self.sam)
        page = self.client.get(report())
        self.assertContains(page, 'Clinic 2')
        self.assertNotContains(page, 'Ola meetup')
        visits = self.client.get(report('visits'))
        self.assertContains(visits, 'Hana')
        self.assertNotContains(visits, 'Ola meetup')
        self.assertEqual(
            self.client.get(report('report_all')).status_code,
            403)

    def test_administrators_see_numbers_not_names(self):
        self.client.force_login(self.soni)
        page = self.client.get(report('report_all'))
        self.assertContains(page, 'Ola meetup')
        self.assertContains(page, 'fewer than 5')
        for name in ('Bea', 'Gus', 'Hana'):
            self.assertNotContains(page, name)

    def test_sorted_by_rate_then_back_to_dates(self):
        self.client.force_login(self.sam)
        page = self.client.get(report(sort='-rate'))
        titles = [e.title for e in page.context['page_obj']]
        self.assertEqual(titles[0], 'Clinic 1')
        self.assertContains(page, 'aria-sort="descending"')
        odd = self.client.get(report(sort='title'))
        self.assertEqual(odd.context['sort'], '-starts')

    def test_query_count_does_not_grow_with_events(self):
        self.client.force_login(self.sam)
        counts = []
        for more in (0, 20):
            for n in range(more):
                self.event(f'Extra {n}', NOV_8, self.sam)
            with CaptureQueriesContext(connection) as seen:
                self.client.get(report())
            counts.append(len(seen))
        self.assertEqual(counts[0], counts[1])
