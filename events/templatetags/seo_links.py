"""Canonical and language links for each page (Chapter 62).

A page's canonical address is its own address in the
language it is shown in. A page that is served in every
language also lists each address (hreflang), with the
English one as the default; a page in no language, such as
/developers/, does not. Addresses come from SITE_URL, so
they match the sitemap.
"""
from django import template
from django.conf import settings
from django.urls import is_valid_path
from django.utils import translation
from django.utils.html import format_html, format_html_join

register = template.Library()


def address_in(code, bare):
    """Return the address of a bare path in one language."""
    origin = settings.SITE_URL.rstrip('/')
    prefix = '' if code == settings.LANGUAGE_CODE else f'/{code}'
    return f'{origin}{prefix}{bare}'


def in_every_language(bare):
    """Return whether each language's address is a page."""
    for code, _ in settings.LANGUAGES:
        prefix = ('' if code == settings.LANGUAGE_CODE
                  else f'/{code}')
        with translation.override(code):
            if not is_valid_path(prefix + bare):
                return False
    return True


@register.simple_tag(takes_context=True)
def seo_links(context):
    """Return the canonical and hreflang link elements."""
    request = context.get('request')
    if request is None:
        return ''
    path = request.path_info
    current = translation.get_language_from_path(path)
    bare = path[len(current) + 1:] if current else path
    bare = bare or '/'
    shown = current or settings.LANGUAGE_CODE
    canonical = format_html(
        '<link rel="canonical" href="{}">',
        address_in(shown, bare))
    if not in_every_language(bare):
        return canonical
    links = [(code, address_in(code, bare))
             for code, _ in settings.LANGUAGES]
    links.append(('x-default', address_in(
        settings.LANGUAGE_CODE, bare)))
    return canonical + format_html_join(
        '', '\n<link rel="alternate" hreflang="{}" href="{}">',
        links)
