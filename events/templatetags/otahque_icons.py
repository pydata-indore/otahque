"""Icons drawn inline from the SVG files Otahque ships."""
import re
from functools import cache
from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# An icon's name is its file name: letters, digits, dashes.
NAME = re.compile(r'[a-z0-9-]+')
SVG = ('<svg class="{}" viewBox="0 0 24 24" fill="none" '
       'stroke="currentColor" stroke-width="1.5" '
       'aria-hidden="true" focusable="false">{}</svg>')


@cache
def drawing(name):
    """Return the paths inside one icon's SVG file.

    Only a plain name is accepted, so only the files in
    static/otahque/icons/ can be read; a typo raises.
    """
    if not NAME.fullmatch(name):
        raise ValueError(f'Not an icon name: {name!r}')
    found = finders.find(f'otahque/icons/{name}.svg')
    if found is None:
        raise ValueError(f'No icon called {name!r}')
    text = Path(found).read_text(encoding='utf-8')
    return text[text.index('>') + 1:text.rindex('</svg>')]


@register.simple_tag
def icon(name, css='icon'):
    """Return an icon as inline SVG, hidden from screen readers.

    The paths come from files in the repository, never from
    a request, so they are marked safe (AGENTS.md rule 3);
    format_html escapes the class.
    """
    return format_html(SVG, css, mark_safe(drawing(name)))
