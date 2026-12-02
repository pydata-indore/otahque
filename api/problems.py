"""Errors as problem details (RFC 9457), not HTML pages.

A client reads the status code first, then this body: a
title for the kind of problem, a detail for this time.
"""
from django.http import JsonResponse

PROBLEM = 'application/problem+json'

# The status phrases RFC 9110 gives each code: with type
# about:blank, the title is the phrase (RFC 9457 4.2.1).
TITLES = {
    404: 'Not Found',
    405: 'Method Not Allowed',
    406: 'Not Acceptable',
}


def problem(status, detail, **extra):
    """Return a problem-details response for status."""
    body = {'type': 'about:blank', 'title': TITLES[status],
            'status': status, 'detail': detail, **extra}
    return JsonResponse(body, status=status,
                        content_type=PROBLEM)
