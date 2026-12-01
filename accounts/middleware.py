"""Middleware for the viewer's zone and for sign-in."""
from django.contrib.auth import middleware
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import resolve_url
from django.urls import reverse
from django.utils import timezone
from django_htmx.http import HttpResponseClientRedirect

from .timezones import resolve_timezone


class TimezoneMiddleware:
    """Show every page in the viewer's zone.

    The admin is the exception: it stays in UTC (Chapter 23).
    """

    def __init__(self, get_response):
        """Keep the next handler in the chain."""
        self.get_response = get_response

    def __call__(self, request):
        """Turn on the viewer's zone for this request."""
        if request.path.startswith(reverse('admin:index')):
            timezone.deactivate()
        else:
            timezone.activate(resolve_timezone(request))
        return self.get_response(request)


class LoginRequiredMiddleware(
    middleware.LoginRequiredMiddleware
):
    """Sign-in by default, for pages and for htmx (45).

    After signing in, the browser asks for next with GET.
    A POST to an event's address goes back to the event's
    page instead, which answers GET. An htmx request is told
    to load the sign-in page in the whole window.
    """

    def handle_no_permission(self, request, view_func):
        """Send the visitor to sign in, then back to a page."""
        event_id = request.resolver_match.kwargs.get('event_id')
        if request.method == 'POST' and event_id:
            back = reverse('events:detail', args=[event_id])
            response = redirect_to_login(
                back, resolve_url(self.get_login_url(view_func)),
                self.get_redirect_field_name(view_func),
            )
        else:
            response = super().handle_no_permission(request,
                                                    view_func)
        if request.htmx:
            # htmx would follow a redirect itself and swap the
            # sign-in page into the panel. HX-Redirect makes
            # the browser open it as a whole page.
            return HttpResponseClientRedirect(response.url)
        return response
