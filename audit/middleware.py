"""Middleware for the audit trail (Chapter 50)."""
from .models import acting_token


class CredentialMiddleware:
    """Forget the request's token when the request ends.

    The API's authentication sets acting_token; without
    this, the next request on the same thread would be
    recorded as made with that token.
    """

    def __init__(self, get_response):
        """Keep the next handler in the chain."""
        self.get_response = get_response

    def __call__(self, request):
        """Start with no token; restore the old value after."""
        reset = acting_token.set(None)
        try:
            return self.get_response(request)
        finally:
            acting_token.reset(reset)
