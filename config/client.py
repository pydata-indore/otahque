"""The address of the visitor, behind our proxy (Chapter 64).

With NUM_PROXIES set to the number of proxies in front of
Otahque, the visitor's address is the entry that the nearest
proxy added to X-Forwarded-For. Entries before it were sent
by the client itself, so they are never trusted.
"""
from django.conf import settings


def client_address(request):
    """Return the visitor's address, as DRF sees it."""
    proxies = settings.REST_FRAMEWORK.get('NUM_PROXIES') or 0
    if proxies > 0:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
        hops = [hop.strip() for hop in forwarded.split(',')
                if hop.strip()]
        if len(hops) >= proxies:
            return hops[-proxies]
    return request.META.get('REMOTE_ADDR', '')
