"""Middleware for the audit trail (Chapter 50)."""
from asgiref.sync import (
    iscoroutinefunction, markcoroutinefunction,
)

from .models import acting_token


class CredentialMiddleware:
    """Forget the request's token when the request ends.

    The API's authentication sets acting_token; without
    this, the next request on the same thread would be
    recorded as made with that token.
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
        """Start with no token; restore the old value after."""
        if self.is_async:
            return self.__acall__(request)
        reset = acting_token.set(None)
        try:
            return self.get_response(request)
        finally:
            acting_token.reset(reset)

    async def __acall__(self, request):
        """Do the same, awaiting the rest of the chain."""
        reset = acting_token.set(None)
        try:
            return await self.get_response(request)
        finally:
            acting_token.reset(reset)
