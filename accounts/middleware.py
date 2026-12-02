"""Middleware for the viewer's zone and for sign-in."""
from asgiref.sync import (
    iscoroutinefunction, markcoroutinefunction,
)
from django.contrib.auth import middleware
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import resolve_url
from django.urls import reverse
from django.utils import timezone
from django_htmx.http import HttpResponseClientRedirect

from .timezones import aresolve_timezone, resolve_timezone


class TimezoneMiddleware:
    """Show every page in the viewer's zone.

    The admin is the exception: it stays in UTC (Chapter 23).
    """

    sync_capable = True
    async_capable = True

    def __init__(self, get_response):
        """Keep the next handler; match its kind (53)."""
        self.get_response = get_response
        self.is_async = iscoroutinefunction(get_response)
        if self.is_async:
            markcoroutinefunction(self)

    def __call__(self, request):
        """Turn on the viewer's zone for this request."""
        if self.is_async:
            return self.__acall__(request)
        if in_admin(request):
            timezone.deactivate()
        else:
            timezone.activate(resolve_timezone(request))
        return self.get_response(request)

    async def __acall__(self, request):
        """Do the same, reading the profile with await."""
        if in_admin(request):
            timezone.deactivate()
        else:
            timezone.activate(
                await aresolve_timezone(request))
        return await self.get_response(request)


def in_admin(request):
    """Return whether request is for the admin."""
    return request.path.startswith(reverse('admin:index'))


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
