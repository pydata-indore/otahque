"""Middleware for the whole project (Chapter 39)."""
import logging
import uuid
from contextvars import ContextVar

# The id of the request being handled, read by log records.
current_id = ContextVar('request_id', default='-')


class RequestIDMiddleware:
    """Give each request an id, for its page and its logs.

    The id goes on the request, into the X-Request-ID
    header, and into log records. It is always new: an id
    a browser sends is not trusted until our own proxy
    sets it (Chapter 63).
    """

    def __init__(self, get_response):
        """Keep the next handler in the chain."""
        self.get_response = get_response

    def __call__(self, request):
        """Set the id, call the rest, then add the header."""
        request.id = uuid.uuid4().hex
        token = current_id.set(request.id)
        try:
            response = self.get_response(request)
        finally:
            current_id.reset(token)
        response['X-Request-ID'] = request.id
        if response.streaming:
            # A streamed body is made after this returns; keep
            # the id for the logs written meanwhile.
            response.streaming_content = with_id(
                response.streaming_content, request.id
            )
        return response


def with_id(content, request_id):
    """Yield content with request_id as the current id."""
    outer = current_id.get()
    current_id.set(request_id)
    try:
        yield from content
    finally:
        current_id.set(outer)


class RequestIDFilter(logging.Filter):
    """Add request_id to each log record a handler sees."""

    def filter(self, record):
        """Copy the current id onto the record; keep it."""
        record.request_id = current_id.get()
        return True
