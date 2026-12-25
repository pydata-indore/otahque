"""Production settings, from the environment (Chapter 63).

Used by the web, worker, and scheduler containers. Nothing here
has a laptop default: a missing value stops the process at start,
so a release never runs with a development setting by accident.
"""
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

ALLOWED_HOSTS = config('DJANGO_ALLOWED_HOSTS', cast=Csv())

# Behind Caddy (Chapter 63) the site is served over TLS in a
# real release (Chapter 64); the local containers say HTTP.
HTTPS = config('DJANGO_HTTPS', default='True') == 'True'
SESSION_COOKIE_SECURE = HTTPS
CSRF_COOKIE_SECURE = HTTPS
SECURE_SSL_REDIRECT = HTTPS
if HTTPS:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# One Redis server, three databases, one prefix each. The
# throttle and two-factor keys can no longer evict each other
# (Chapter 57, Chapter 58): each alias has its own database.
REDIS_URL = config('REDIS_URL', default='redis://redis:6379')
REDIS_BASE = REDIS_URL.rstrip('/')

CACHES = {
    'default': {
        'BACKEND': 'config.caches.RedisStrictCache',
        'LOCATION': f'{REDIS_BASE}/0',
        'KEY_PREFIX': 'default',
    },
    'throttles': {
        'BACKEND': 'config.caches.RedisStrictCache',
        'LOCATION': f'{REDIS_BASE}/1',
        'KEY_PREFIX': 'throttles',
    },
    'pages': {
        'BACKEND': 'config.caches.RedisForgivingCache',
        'LOCATION': f'{REDIS_BASE}/2',
        'KEY_PREFIX': 'pages',
    },
}

# Live updates (Chapter 54) cross processes: the web container
# and the worker must see each other's messages.
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {'hosts': [f'{REDIS_BASE}/3']},
    },
}

# Django 6.1 rejects the old EMAIL_* settings beside MAILERS,
# so SMTP is configured through MAILERS from the environment.
MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {
            'host': config('EMAIL_HOST'),
            'port': config('EMAIL_PORT', default=587, cast=int),
            'username': config('EMAIL_HOST_USER', default=''),
            'password': config('EMAIL_HOST_PASSWORD',
                               default=''),
            'use_tls': config('EMAIL_USE_TLS',
                              default='True') == 'True',
        },
    },
}

STATIC_ROOT = BASE_DIR / 'staticfiles'

if DB_ENGINE != POSTGRESQL:  # noqa: F405
    raise ImproperlyConfigured('Production needs PostgreSQL.')
