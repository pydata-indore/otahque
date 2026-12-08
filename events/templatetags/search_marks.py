"""Show search matches in a title (Chapter 56)."""
from django import template
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

from events.models import MARK, UNMARK

register = template.Library()


@register.filter
def marked(headline):
    """Escape a headline, then turn its marks into <mark>.

    The title is an organizer's text, so it is escaped
    first; only the marks PostgreSQL added become HTML.
    """
    text = conditional_escape(headline)
    return mark_safe(text.replace(MARK, '<mark>')
                     .replace(UNMARK, '</mark>'))
