"""Pages of events, by cursor (Chapter 51)."""
from rest_framework.pagination import CursorPagination


class EventCursor(CursorPagination):
    """Twenty events a page, soonest first, by cursor.

    next and previous are full addresses holding an opaque
    cursor: where the last page ended, not a page number,
    so an event added meanwhile never repeats or hides one.
    The order ends with id, which no two events share.
    """

    page_size = 20
    ordering = ('starts_at', 'id')
