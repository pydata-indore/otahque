"""The site nav's links, each marked when it is the page."""
from django import template
from django.urls import reverse

from events.models import initials

register = template.Library()


@register.inclusion_tag('includes/nav_link.html',
                        takes_context=True)
def nav_link(context, view_name, label):
    """Return one nav link: its address, label, and place.

    here is True on the page the link names, so the link
    is marked aria-current="page" and drawn as current.
    """
    return {
        'address': reverse(view_name),
        'label': label,
        'here': is_here(context, view_name),
    }


@register.simple_tag(takes_context=True)
def is_here(context, view_name):
    """Return whether the page shown is view_name."""
    match = getattr(context.get('request'), 'resolver_match',
                    None)
    return match is not None and match.view_name == view_name


@register.filter
def initials_of(name):
    """Return up to two capital letters for a name."""
    return initials(name or '')
