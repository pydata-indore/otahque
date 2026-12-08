"""How often each kind of caller may use the API (Chapter 51)."""
# The rates are in REST_FRAMEWORK's DEFAULT_THROTTLE_RATES.
# Counts live in the cache named throttles (Chapter 57): a
# table of its own in PostgreSQL, shared by every process, so
# two server processes no longer each allow the full rate,
# and throttle keys never crowd out the default cache's
# security records. A limit slows a runaway program; it is
# not protection against an attack.
from django.core.cache import caches
from rest_framework.permissions import SAFE_METHODS
from rest_framework.throttling import (
    AnonRateThrottle, SimpleRateThrottle,
)

from .models import PersonalAccessToken


class SharedCounts:
    """Count in the throttles cache, not the default one."""

    @property
    def cache(self):
        """Return the throttles cache, looked up on each use."""
        return caches['throttles']


def by_token(request):
    """Return the request's token, or None for a session."""
    if isinstance(request.auth, PersonalAccessToken):
        return request.auth
    return None


class VisitorRate(SharedCounts, AnonRateThrottle):
    """Visitors, counted by address: NUM_PROXIES says how."""

    scope = 'visitor'


class MemberRate(SharedCounts, SimpleRateThrottle):
    """Signed-in members using the site's session."""

    scope = 'member'

    def get_cache_key(self, request, view):
        """Count per member; tokens and visitors are not ours."""
        user = request.user
        if by_token(request) or not user.is_authenticated:
            return None
        return self.cache_format % {
            'scope': self.scope, 'ident': user.pk}


class TokenReadRate(SharedCounts, SimpleRateThrottle):
    """Programs with a token: their reads, GET and HEAD."""

    scope = 'token_read'
    counts_reads = True

    def get_cache_key(self, request, view):
        """Count per token; other requests are not ours."""
        token = by_token(request)
        is_read = request.method in SAFE_METHODS
        if token is None or is_read != self.counts_reads:
            return None
        return self.cache_format % {
            'scope': self.scope, 'ident': token.pk}


class TokenWriteRate(TokenReadRate):
    """Programs with a token: their writes, at a lower rate."""

    scope = 'token_write'
    counts_reads = False
