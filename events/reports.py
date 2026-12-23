"""Attendance reports (Chapter 55)."""
# Organizers see their own events, and who came to them;
# administrators see every event, as numbers only. What each
# number means, and who may see it: docs/design/reports.md.
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.cache import caches
from django.db import models
from django.utils import timezone
from django.views.generic import ListView

from registrations.models import Registration

from .models import Event
from .views import page_numbers

# Columns a reader may sort by, and the field each sorts.
SORTS = {'starts': 'starts_at', 'places': 'places',
         'came': 'came', 'rate': 'rate'}
# The counts the totals row adds up.
COUNTS = ['places', 'came', 'cancelled', 'imported',
          'waiting', 'returning']
# A breakdown by member hides groups smaller than this.
SMALL = 5
# Chapter 57: the administrators' totals add up every event,
# seconds of work at 20,000 events, so they are kept in the
# cache for five minutes. They are the same for every
# administrator; an organizer's own totals are not cached.
ALL_TOTALS_KEY = 'report:all-events:totals'
ALL_TOTALS_FOR = 5 * 60


def mine(user):
    """Return the events user organizes now, as a subquery."""
    return Event.objects.organized_by(user).order_by(
    ).values('pk')


def split(came, returning):
    """Return (returning, first time), or None if small.

    Both are hidden when either is 1 to 4, because the
    other and the total would give the small one away.
    """
    first = came - returning
    if any(0 < n < SMALL for n in (returning, first)):
        return None
    return returning, first


class ReportView(PermissionRequiredMixin, ListView):
    """Attendance at the events this member organizes."""

    permission_required = 'events.change_event'
    template_name = 'events/report.html'
    paginate_by = 25
    everyone = False

    def get_queryset(self):
        """Events with their numbers, in the chosen order."""
        sort = self.request.GET.get('sort', '')
        self.sort = (sort if sort.lstrip('-') in SORTS
                     else '-starts')
        field = models.F(SORTS[self.sort.lstrip('-')])
        order = (field.desc(nulls_last=True)
                 if self.sort.startswith('-')
                 else field.asc(nulls_last=True))
        events, within = Event.objects.all(), None
        if not self.everyone:
            within = mine(self.request.user)
            events = events.filter(pk__in=within)
        return events.exclude(
            status=Event.Status.DRAFT,
        ).with_attendance(within).order_by(order, 'id')

    def get_context_data(self, **kwargs):
        """Add the totals, and the groups shown to all."""
        context = super().get_context_data(**kwargs)
        if self.everyone:
            totals = caches['pages'].get_or_set(
                ALL_TOTALS_KEY, self.add_up, ALL_TOTALS_FOR)
        else:
            totals = self.add_up()
        totals['rate'] = (totals['came'] / totals['places']
                          if totals['places'] else None)
        totals['split'] = self.groups(totals['came'],
                                      totals['returning'])
        for event in context['page_obj']:
            event.split = self.groups(event.came,
                                      event.returning)
        return context | {
            'everyone': self.everyone,
            'sort': self.sort,
            'sortable': [('Date', 'starts'),
                         ('Places', 'places'),
                         ('Came', 'came'), ('Rate', 'rate')],
            'totals': totals,
            'page_numbers': page_numbers(
                context['page_obj']),
        }

    def add_up(self):
        """Return the totals row, and when it was counted."""
        # A total may not reuse the name of the annotation it
        # adds up: Django would leave that column out.
        summed = self.object_list.aggregate(
            all_events=models.Count('pk'), **{
                f'all_{name}': models.Sum(name, default=0)
                for name in COUNTS})
        totals = {name: summed[f'all_{name}']
                  for name in ['events', *COUNTS]}
        return totals | {'counted_at': timezone.now()}

    def groups(self, came, returning):
        """Return returning and first time; split() for all."""
        if self.everyone:
            return split(came, returning)
        return returning, came - returning


class AllEventsReportView(ReportView):
    """Every event's numbers, for administrators: no names."""

    permission_required = 'registrations.view_registration'
    everyone = True


class VisitsView(PermissionRequiredMixin, ListView):
    """Who came to this organizer's events, visit by visit."""

    permission_required = 'events.change_event'
    template_name = 'events/report_visits.html'
    context_object_name = 'places'
    paginate_by = 50

    def get_queryset(self):
        """Places at my events, numbered per member."""
        return Registration.objects.filter(
            event__in=mine(self.request.user),
        ).with_visits().select_related(
            'event', 'member',
        ).order_by('-event__starts_at', '-event',
                   'member__display_name', 'id')

    def get_context_data(self, **kwargs):
        """Add the page links."""
        context = super().get_context_data(**kwargs)
        return context | {'page_numbers': page_numbers(
            context['page_obj'])}
