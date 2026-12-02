"""Values every template may use (Chapter 39)."""
# A context processor runs for every page, so these read
# settings and the request only: no database queries.
from django.conf import settings


def site(request):
    """Return the site's name, support address, request id."""
    return {
        'site_name': settings.SITE_NAME,
        'support_email': settings.SUPPORT_EMAIL,
        'request_id': getattr(request, 'id', ''),
    }
