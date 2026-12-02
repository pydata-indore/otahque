"""Settings for the Zerops demo, behind its proxy."""
# Not book code. Chapters 62 and 63 teach deployment; until
# then this module adds only what a nonproduction demo on
# Zerops needs, and changes nothing in config/settings.py.
from urllib.parse import urlsplit

from decouple import config
from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F401,F403
from config.settings import BASE_DIR, MIDDLEWARE


def _host_of(url):
    """Return the host of an address, with or without https."""
    if '://' not in url:
        url = f'https://{url}'
    return urlsplit(url).hostname


# The zerops.app address Zerops gives the service, such as
# https://app-1234-8000.prg1.zerops.app. DEMO_URL, set in
# the GUI, names a domain of its own, such as
# https://app.otahque.tech; links in emails use it.
_subdomain = _host_of(config('PREVIEW_SUBDOMAIN', default=''))
_host = _host_of(config('DEMO_URL', default='')) or _subdomain
if not _host:
    raise ImproperlyConfigured(
        'Set DEMO_URL or PREVIEW_SUBDOMAIN for the preview.')
_also = [h for h in (_subdomain,) if h and h != _host]

ALLOWED_HOSTS = [_host, *_also]
SITE_URL = f'https://{_host}'
CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in ALLOWED_HOSTS]

# Zerops ends HTTPS at its balancer, which sends the
# protocol the visitor used in X-Forwarded-Proto and
# overwrites any value the visitor sent.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# With DEBUG off Django serves no static files: collectstatic
# copies them here, and WhiteNoise serves them.
STATIC_ROOT = BASE_DIR / 'staticfiles'
_after = MIDDLEWARE.index(
    'django.middleware.security.SecurityMiddleware'
) + 1
MIDDLEWARE = [
    *MIDDLEWARE[:_after],
    'whitenoise.middleware.WhiteNoiseMiddleware',
    *MIDDLEWARE[_after:],
]
