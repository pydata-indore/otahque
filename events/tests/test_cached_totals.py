"""The administrators' report totals, cached (Chapter 57)."""
from django.core.cache import cache

from events.reports import ALL_TOTALS_KEY
from registrations.models import Registration

from .test_report_numbers import ReportData
from .test_report_pages import report


class TotalsTests(ReportData):
    """Administrators' totals: kept five minutes; yours not."""

    def place_for_bea(self):
        """Give Bea a place at Ola's meetup, after a look."""
        Registration.objects.filter(
            event=self.olas, member=self.bea).delete()
        Registration.objects.create(event=self.olas,
                                    member=self.bea)

    def test_administrators_totals_come_from_the_cache(self):
        self.client.force_login(self.soni)
        first = self.client.get(report('report_all'))
        self.assertContains(first, 'Totals counted at')
        self.place_for_bea()
        again = self.client.get(report('report_all'))
        self.assertEqual(again.context['totals']['places'],
                         first.context['totals']['places'])
        cache.delete(ALL_TOTALS_KEY)  # five minutes later
        later = self.client.get(report('report_all'))
        self.assertEqual(later.context['totals']['places'],
                         first.context['totals']['places'] + 1)

    def test_an_organizers_totals_are_counted_each_time(self):
        self.client.force_login(self.ola)
        first = self.client.get(report())
        self.assertNotContains(first, 'Totals counted at')
        self.place_for_bea()
        again = self.client.get(report())
        self.assertEqual(again.context['totals']['places'],
                         first.context['totals']['places'] + 1)
