"""Settings for the Zerops demo, behind its proxy."""
# Not book code. Chapters 63 and 64 teach deployment with
# containers and config/settings/production.py; this module
# adds only what a nonproduction demo on Zerops needs to the
# base settings, and changes nothing in them.
from urllib.parse import urlsplit

from decouple import config

from config.settings.base import *  # noqa: F401,F403
from config.settings.base import (
    BASE_DIR, DEFAULT_FROM_EMAIL, MIDDLEWARE,
)


def _host_of(url):
    """Return an address's host, or None if it has none.

    A reference Zerops did not fill in stays as written,
    such as ${zeropsSubdomain}; that is no host either.
    """
    if not url or '$' in url:
        return None
    if '://' not in url:
        url = f'https://{url}'
    return urlsplit(url).hostname


# DEMO_URL, set in the GUI, is the preview's own address,
# such as https://app.otahque.tech; links in emails use it.
# The zerops.app address Zerops gives the service comes as
# PREVIEW_SUBDOMAIN when Zerops fills it in; any zerops.app
# host is allowed too, as only Zerops hands those names out.
_hosts = [h for h in (
    _host_of(config('DEMO_URL', default='')),
    _host_of(config('PREVIEW_SUBDOMAIN', default='')),
) if h]

ALLOWED_HOSTS = [*dict.fromkeys(_hosts), '.zerops.app']
CSRF_TRUSTED_ORIGINS = [
    *(f'https://{h}' for h in dict.fromkeys(_hosts)),
    'https://*.zerops.app',
]
if _hosts:
    SITE_URL = f'https://{_hosts[0]}'

# Zerops ends HTTPS at its balancer, which sends the
# protocol the visitor used in X-Forwarded-Proto and
# overwrites any value the visitor sent.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# check_refusals (Chapter 66) writes to this address, set in
# the GUI. Unset, it tells nobody and only fails in the log.
_admin = config('DJANGO_ADMIN_EMAIL', default='')
ADMINS = [_admin] if _admin else []
SERVER_EMAIL = DEFAULT_FROM_EMAIL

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
