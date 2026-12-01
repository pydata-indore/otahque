"""Views for the whole project (Chapter 39)."""
from django.conf import settings
from django.http import HttpResponseServerError
from django.template import loader


def server_error(request):
    """Show the 500 page, with the request's reference.

    Like Django's own, it renders without a RequestContext:
    context processors may need the database, which may be
    what failed. So it passes the few values it shows.
    """
    template = loader.get_template('500.html')
    return HttpResponseServerError(template.render({
        'site_name': settings.SITE_NAME,
        'support_email': settings.SUPPORT_EMAIL,
        'request_id': getattr(request, 'id', ''),
    }))
