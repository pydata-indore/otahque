"""The API's first endpoints, written by hand (Chapter 47).

Each view is public, like the event page: anyone may read
published and cancelled events. Each answers only GET and
HEAD, only in JSON, and says what went wrong in a problem
body. Chapter 48 rebuilds the same answers with Django
REST framework.
"""
from functools import wraps

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import FileResponse, JsonResponse
from django.middleware.http import ConditionalGetMiddleware
from django.shortcuts import render
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.utils.decorators import decorator_from_middleware
from django.views.decorators.http import require_safe

from .problems import problem
from .representation import (absolute, event_data, listed,
                             upcoming)

JSON = 'application/json'
# Adds an ETag made from the body, and answers a matching
# If-None-Match with 304 Not Modified and no body.
conditional = decorator_from_middleware(
    ConditionalGetMiddleware)


def read_only(view):
    """Let view answer GET and HEAD, in JSON; refuse others.

    Public, like the event page; a client must revalidate
    a stored copy before using it (no-cache).
    """
    @login_not_required
    @wraps(view)
    def checked(request, *args, **kwargs):
        if request.method not in ('GET', 'HEAD'):
            response = problem(
                405, f'{request.method} is not allowed here.')
            response['Allow'] = 'GET, HEAD'
            return response
        if not request.accepts(JSON):
            return problem(406, 'This address answers only '
                           'in application/json.')
        response = view(request, *args, **kwargs)
        patch_cache_control(response, no_cache=True)
        return response
    return checked


@read_only
@conditional
def event_list(request):
    """Send published and cancelled events not yet ended."""
    events = [event_data(event) for event in upcoming()]
    return JsonResponse({'results': events})


@read_only
@conditional
def event_detail(request, event_id):
    """Send one published or cancelled event, or 404."""
    event = listed().filter(pk=event_id).first()
    if event is None:
        return problem(404, 'No published event has this '
                       'id.')
    return JsonResponse(event_data(event))


@read_only
def openapi(request):
    """Send the contract for programs, openapi.yaml."""
    path = settings.BASE_DIR / 'docs/api/openapi.yaml'
    return FileResponse(open(path, 'rb'),
                        content_type='application/yaml')


@login_not_required
def not_found(request, rest):
    """Answer any other address under /api/v1/ with 404."""
    return problem(404, 'No such address. Addresses end '
                   'with a slash, as /api/v1/events/ does.')


@login_not_required
@require_safe
def developers(request):
    """Show the page for people who write programs."""
    events = absolute(reverse('api:event_list'))
    return render(request, 'api/developers.html', {
        'example': f'curl {events}',
    })
