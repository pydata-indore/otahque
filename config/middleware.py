"""Middleware for the whole project (Chapter 39)."""
import logging
import re
import time
import uuid
from contextvars import ContextVar

from asgiref.sync import (
    iscoroutinefunction, markcoroutinefunction,
)
from django.conf import settings
from django.middleware.csp import (
    ContentSecurityPolicyMiddleware)
from django.utils.csp import CSP
from django.utils.deprecation import MiddlewareMixin
from django.utils.functional import empty

from .caches import CacheUnavailable

logger = logging.getLogger('otahque.cache')

# The id of the request being handled, read by log records.
current_id = ContextVar('request_id', default='-')


class RequestIDMiddleware:
    """Give each request an id, for its page and its logs.

    The id goes on the request, into the X-Request-ID
    header, and into log records. A browser's own id is
    never trusted; the proxy's id is, when the setting
    REQUEST_ID_FROM_PROXY is on (Chapter 64).
    """

    # Chapter 53: one class for both kinds of server. Under
    # ASGI, Django hands it an async get_response and calls
    # it without a thread in between.
    sync_capable = True
    async_capable = True

    def __init__(self, get_response):
        """Keep the next handler; match its kind."""
        self.get_response = get_response
        self.is_async = iscoroutinefunction(get_response)
        if self.is_async:
            markcoroutinefunction(self)

    def __call__(self, request):
        """Set the id, call the rest, then add the header."""
        if self.is_async:
            return self.__acall__(request)
        token = current_id.set(new_id(request))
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

    async def __acall__(self, request):
        """Do the same, awaiting the rest of the chain."""
        token = current_id.set(new_id(request))
        try:
            response = await self.get_response(request)
        finally:
            current_id.reset(token)
        response['X-Request-ID'] = request.id
        if response.streaming and response.is_async:
            # As in __call__: the body is made after this
            # returns, under ASGI by async for.
            response.streaming_content = awith_id(
                response.streaming_content, request.id
            )
        return response


PROXY_ID = re.compile(r'[0-9a-fA-F-]{32,36}')


def new_id(request):
    """Give request an id; return it.

    Chapter 64: when REQUEST_ID_FROM_PROXY is on, the id our
    proxy set is kept (Caddy replaces any id a browser sends).
    Anything else is refused and a new id is made.
    """
    sent = request.headers.get('X-Request-ID', '')
    if (settings.REQUEST_ID_FROM_PROXY
            and PROXY_ID.fullmatch(sent)):
        request.id = sent
    else:
        request.id = uuid.uuid4().hex
    return request.id


def with_id(content, request_id):
    """Yield content with request_id as the current id."""
    outer = current_id.get()
    current_id.set(request_id)
    try:
        yield from content
    finally:
        current_id.set(outer)


async def awith_id(content, request_id):
    """Yield async content, made with request_id current.

    The id is set only while each part is made, never across
    a yield: a reader who stops early leaves the generator
    waiting, and its id must not stay behind meanwhile.
    """
    parts = aiter(content)
    while True:
        token = current_id.set(request_id)
        try:
            part = await anext(parts)
        except StopAsyncIteration:
            return
        finally:
            current_id.reset(token)
        yield part


class RequestIDFilter(logging.Filter):
    """Add request_id to each log record a handler sees."""

    def filter(self, record):
        """Copy the current id onto the record; keep it."""
        record.request_id = current_id.get()
        return True


class BusyMiddleware(MiddlewareMixin):
    """Turn an unavailable strict cache into the busy page.

    Without it, CacheUnavailable is a 500 like any other
    error. MiddlewareMixin makes it work under both kinds
    of server (Chapter 53).
    """

    def process_exception(self, request, exception):
        """Answer 503 for CacheUnavailable; else, nothing."""
        if not isinstance(exception, CacheUnavailable):
            return None
        # Imported here: the settings load this module for
        # its log filter, before the models are ready.
        from .views import busy
        logger.error('Cache %s is unavailable; answered 503.',
                     exception)
        return busy(request)


class CSPMiddleware(ContentSecurityPolicyMiddleware):
    """Django's CSP, and where browsers send reports (59).

    The policy's report-to names an endpoint, csp; the
    Reporting-Endpoints header says where it is. Browsers
    that know only report-uri use the policy's address.
    """

    def process_response(self, request, response):
        """Add the policy, then the reporting endpoint."""
        response = super().process_response(request, response)
        if (CSP.HEADER_ENFORCE in response
                or CSP.HEADER_REPORT_ONLY in response):
            response.headers.setdefault(
                'Reporting-Endpoints', 'csp="/csp-report/"')
        return response


request_log = logging.getLogger('otahque.request')


def user_id(request):
    """Return the member's id if the page looked at the user.

    It never loads the user itself: that would add a query to
    a public page, and Vary: Cookie to an answer shared by
    every visitor.
    """
    user = getattr(request, 'user', None)
    if getattr(user, '_wrapped', None) is empty:
        user = getattr(request, '_acached_user', None)
    if user is None or not user.is_authenticated:
        return None
    return user.pk


class RequestLogMiddleware:
    """Write one INFO line per request (Chapter 66).

    It names the member by id only. Placed after the
    authentication middleware, so request.user is set; async
    as well as sync, like the others (Chapter 53).
    """

    sync_capable = True
    async_capable = True

    def __init__(self, get_response):
        """Keep the next handler; match its kind."""
        self.get_response = get_response
        self.is_async = iscoroutinefunction(get_response)
        if self.is_async:
            markcoroutinefunction(self)

    def __call__(self, request):
        """Time the request, then write its line."""
        if self.is_async:
            return self.__acall__(request)
        started = time.perf_counter()
        response = self.get_response(request)
        self.write(request, response, started)
        return response

    async def __acall__(self, request):
        """Do the same, awaiting the rest of the chain."""
        started = time.perf_counter()
        response = await self.get_response(request)
        self.write(request, response, started)
        return response

    def write(self, request, response, started):
        """Write the fields the formatter keeps."""
        took = (time.perf_counter() - started) * 1000
        request_log.info('request finished', extra={
            'user_id': user_id(request),
            'method': request.method,
            'path': request.path,
            'status': response.status_code,
            'duration_ms': round(took, 1),
        })
