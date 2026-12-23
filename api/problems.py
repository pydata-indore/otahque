"""Errors as problem details (RFC 9457), not HTML pages."""
# A client reads the status code first, then this body: a
# title for the kind of problem, a detail for this time.
# Since Chapter 48, DRF's errors come here too, through
# exception_handler().
from http import HTTPStatus

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.exceptions import (
    ValidationError as ModelError,
)
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status, views
from rest_framework.serializers import as_serializer_error

PROBLEM = 'application/problem+json'

# The status phrases RFC 9110 gives each code: with type
# about:blank, the title is the phrase (RFC 9457 4.2.1).
TITLES = {
    404: 'Not Found',
    405: 'Method Not Allowed',
    406: 'Not Acceptable',
    503: 'Service Unavailable',
}


def problem(status, detail, **extra):
    """Return a problem-details response for status."""
    body = {'type': 'about:blank', 'title': TITLES[status],
            'status': status, 'detail': detail, **extra}
    return JsonResponse(body, status=status,
                        content_type=PROBLEM)


class PreconditionRequired(exceptions.APIException):
    """A write without If-Match (RFC 6585: 428)."""

    status_code = status.HTTP_428_PRECONDITION_REQUIRED
    default_detail = ('Send the ETag you read in If-Match, '
                      'so a change made since is not lost.')


class PreconditionFailed(exceptions.APIException):
    """A write with an old ETag (RFC 9110: 412)."""

    status_code = status.HTTP_412_PRECONDITION_FAILED
    default_detail = ('The event changed after you read '
                      'it. Read it again, then send its new '
                      'ETag in If-Match.')


def pointers(errors, prefix='#'):
    """Turn DRF's error dictionary into RFC 9457's list.

    Each item names the field with a JSON Pointer, such as
    #/capacity; errors about the whole request point at #.
    """
    found = []
    for name, messages in errors.items():
        if isinstance(messages, str):
            messages = [messages]
        where = prefix
        if name not in ('non_field_errors', '__all__'):
            # RFC 6901: ~ and / in a name are escaped.
            key = name.replace('~', '~0').replace('/', '~1')
            where = f'{prefix}/{key}'
        for message in messages:
            found.append({'pointer': where,
                          'detail': str(message)})
    return found


def detail_of(exc, request):
    """Return the detail to show, in Otahque's words."""
    if isinstance(exc, exceptions.MethodNotAllowed):
        return f'{request.method} is not allowed here.'
    if isinstance(exc, exceptions.NotAcceptable):
        return 'This address answers only in application/json.'
    return str(exc.detail)


class Busy(exceptions.APIException):
    """The event's row stayed locked (Chapter 33): retry."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'Otahque is busy. Please try again.'


def is_busy(exc):
    """Return whether exc is Event.locked()'s busy refusal."""
    return (isinstance(exc, ModelError)
            and getattr(exc, 'error_list', None) is not None
            and [e.code for e in exc.error_list] == ['busy'])


def exception_handler(exc, context):
    """Answer every error in a DRF view as problem details.

    Django's own errors, from the views the site and the
    API share, become DRF's first: Http404, PermissionDenied,
    and a model's ValidationError, from full_clean(). Then
    DRF's handler makes the response, and this rewrites its
    body. Every invalid request is 422 Unprocessable
    Content, with a list of errors.
    """
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()
    elif is_busy(exc):
        exc = Busy()
    elif isinstance(exc, ModelError):
        exc = exceptions.ValidationError(
            as_serializer_error(exc))
    response = views.exception_handler(exc, context)
    if response is None:
        return None
    request = context['request']
    if isinstance(exc, exceptions.ValidationError):
        errors = exc.detail
        if not isinstance(errors, dict):
            errors = {'__all__': errors}
        response.status_code = 422
        response.data = {
            'type': f'{settings.SITE_URL}/developers/#invalid',
            'title': 'Invalid fields',
            'status': 422,
            'detail': 'Some fields are invalid; see errors.',
            'errors': pointers(errors),
        }
    else:
        code = response.status_code
        response.data = {
            'type': 'about:blank',
            'title': HTTPStatus(code).phrase,
            'status': code,
            'detail': detail_of(exc, request),
        }
    if isinstance(exc, Busy):
        # The lock waits LOCK_TIMEOUT, three seconds.
        response['Retry-After'] = '3'
    response.content_type = PROBLEM
    return response
