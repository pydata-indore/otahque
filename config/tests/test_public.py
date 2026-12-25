"""Sign-in by default, and the pages that are public.

Chapter 39: LoginRequiredMiddleware sends a visitor to
sign in unless the view is marked login_not_required.
Chapter 42 adds the media view, which decides per file.
Chapter 47 adds the API's public reads and the page for
developers.

Chapter 48: DRF's views opt out of the middleware and
follow DRF's own default instead, IsAuthenticated, so a
DRF view is public only if it says AllowAny, and refuses
a visitor with a problem instead of a redirect: since
Chapter 50, 401 with WWW-Authenticate: Bearer.
"""
import re
from importlib import import_module

from django.test import TestCase
from django.urls import URLPattern, reverse
from django.utils import translation
from rest_framework.permissions import AllowAny

from config.helpers import save_event

# The pages anyone may open, signed in or not. Chapter 59:
# browsers post CSP reports with no session.
PUBLIC = {'events:home', 'events:about', 'events:list',
          'events:detail', 'media', 'developers',
          'api:event_list', 'api:event_detail', 'api:openapi',
          'api:not_found', 'robots_txt', 'csp_report',
          # Chapter 62: crawlers and calendar apps read these.
          'sitemap', 'events:calendar',
          # Chapter 63: the container health check asks it.
          'ready',
          # Chapter 61: visitors choose a language too.
          'set_language'}


def own_pages():
    """Yield each page of Otahque's apps: name, route, view."""
    for app in ('accounts', 'events', 'registrations', 'api',
                'integrations'):
        urls = import_module(f'{app}.urls')
        for pattern in urls.urlpatterns:
            yield (f'{app}:{pattern.name}', str(pattern.pattern),
                   pattern.callback)
    # The project's own pages; include() lines are skipped.
    for pattern in import_module('config.urls').urlpatterns:
        if isinstance(pattern, URLPattern):
            yield (pattern.name, str(pattern.pattern),
                   pattern.callback)


def drf_view(view):
    """Return the DRF view class behind view, or None."""
    return getattr(view, 'cls', None)


def is_public(view):
    """Return whether a visitor may open view (DRF or 39)."""
    api_view = drf_view(view)
    if api_view is not None:
        return AllowAny in api_view.permission_classes
    return not getattr(view, 'login_required', True)


class LoginByDefaultTests(TestCase):
    """Every page needs sign-in unless it is listed public."""

    def setUp(self):
        # A Hindi request earlier in this process leaves Hindi
        # active in the thread; these addresses are English.
        translation.activate('en')
        self.addCleanup(translation.deactivate)

    def test_exactly_these_pages_are_public(self):
        public = {name for name, _, view in own_pages()
                  if is_public(view)}
        self.assertEqual(public, PUBLIC)

    def test_a_visitor_is_sent_to_sign_in_elsewhere(self):
        sign_in = reverse('account_login')
        for name, route, view in own_pages():
            if name in PUBLIC:
                continue
            # A number for each <int:>, a word for <str:>
            # (Chapter 46's check-in codes); a router's
            # (?P<pk>...) is an event's number (Chapter 49).
            kinds = re.findall(r'<(\w+):', route)
            kinds += ['int'] * route.count('(?P<')
            args = [1 if kind == 'int' else 'x'
                    for kind in kinds]
            with self.subTest(name):
                address = reverse(name, args=args)
                page = self.client.get(address)
                if drf_view(view) is not None:
                    self.assertEqual(page.status_code, 401)
                    self.assertEqual(page['WWW-Authenticate'],
                                     'Bearer realm="api"')
                    self.assertEqual(page['Content-Type'],
                                     'application/problem+json')
                    continue
                self.assertRedirects(
                    page, f'{sign_in}?next={address}',
                    fetch_redirect_response=False,
                )

    def test_public_pages_open_signed_out(self):
        event = save_event()
        for address in (reverse('events:home'),
                        reverse('events:list'),
                        event.get_absolute_url()):
            with self.subTest(address):
                page = self.client.get(address)
                self.assertEqual(page.status_code, 200)
