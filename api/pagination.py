"""Pages of events, by cursor (Chapter 51)."""
from django.db.models import CharField, Value
from django.db.models.functions import Cast, Concat, LPad
from rest_framework.pagination import CursorPagination


class EventCursor(CursorPagination):
    """Twenty events a page, soonest first, by cursor.

    next and previous are full addresses holding an opaque
    cursor: where the last page ended, not a page number,
    so an event added meanwhile never repeats or hides one.
    """

    page_size = 20
    # DRF's cursor keeps only the first ordering field and
    # counts past equal values, so events at the same time
    # could be skipped. position is the start, then the id:
    # no two events share it, and it sorts in start order.
    ordering = ('position',)

    def paginate_queryset(self, queryset, request, view=None):
        """Add each event's position, then take one page."""
        queryset = queryset.annotate(position=Concat(
            Cast('starts_at', CharField()), Value('|'),
            LPad(Cast('id', CharField()), 12, Value('0')),
            output_field=CharField(),
        ))
        return super().paginate_queryset(queryset, request,
                                         view)
