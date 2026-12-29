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

# Production always sends for real. The names are the ones in
# .env.example (DJANGO_EMAIL_HOST and the rest), read by the
# same code as everywhere else (config/mailers.py).
MAILERS = mailers(  # noqa: F405
    lambda name, default: 'smtp' if name == 'DJANGO_MAILER'
    else config(name, default=default))

STATIC_ROOT = BASE_DIR / 'staticfiles'

# Chapter 64: errors reach the operators by email, from
# production only.
ADMINS = [config('DJANGO_ADMIN_EMAIL',
                 default='admin@otahque.example')]
SERVER_EMAIL = config('DJANGO_SERVER_EMAIL',
                      default='errors@otahque.example')
LOGGING = {
    **LOGGING,  # noqa: F405
    'filters': {
        **LOGGING['filters'],  # noqa: F405
        # Chapter 66: the monitor reports a failed /ready/.
        'not_readiness': {
            '()': 'config.logging_format.NotReadiness',
        },
    },
    'handlers': {
        **LOGGING['handlers'],  # noqa: F405
        'mail_admins': {
            'level': 'ERROR',
            'filters': ['not_readiness'],
            'class': 'django.utils.log.AdminEmailHandler',
        },
    },
    'loggers': {
        **LOGGING['loggers'],  # noqa: F405
        'django.request': {
            'handlers': ['console', 'mail_admins'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

# Chapter 64: WhiteNoise serves the collected files from the
# web server itself, so no proxy needs a copy. Hashed names
# let a browser keep each file for a long time: a change is a
# new name.
MIDDLEWARE = list(MIDDLEWARE)  # noqa: F405
MIDDLEWARE.insert(
    MIDDLEWARE.index(
        'django.middleware.security.SecurityMiddleware') + 1,
    'whitenoise.middleware.WhiteNoiseMiddleware')
STORAGES = {
    **STORAGES,  # noqa: F405
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.'
                   'CompressedManifestStaticFilesStorage',
    },
}


def _read_s3_keys(path):
    """Return (access key id, secret key) from a key file.

    The local object store writes its keys at each start, so
    the stack reads them from its shared volume.
    """
    keys = {}
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            name, sep, value = line.partition('=')
            if sep:
                keys[name.strip()] = value.strip()
    return (keys['aws_access_key_id'],
            keys['aws_secret_access_key'])


# Chapter 64: uploaded pictures go to one private bucket when
# DJANGO_S3_BUCKET is set; unset, they stay in media/. Nobody
# reads the bucket directly: config.views.media sends each
# reader to a link that expires.
if config('DJANGO_S3_BUCKET', default=''):
    MEDIA_OBJECT_STORAGE = True
    STORAGES['default'] = {
        'BACKEND': 'storages.backends.s3.S3Storage',
    }
    AWS_STORAGE_BUCKET_NAME = config('DJANGO_S3_BUCKET')
    AWS_S3_ENDPOINT_URL = config('DJANGO_S3_ENDPOINT',
                                 default=None)
    AWS_S3_REGION_NAME = config('DJANGO_S3_REGION',
                                default='us-east-1')
    AWS_S3_ADDRESSING_STYLE = 'path'
    AWS_S3_SIGNATURE_VERSION = 's3v4'
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True
    # More than the minute config.views.media keeps back.
    AWS_QUERYSTRING_EXPIRE = config(
        'DJANGO_S3_LINK_SECONDS', default=300, cast=int)
    AWS_S3_VERIFY = config('DJANGO_S3_CA_FILE', default=None)
    key_file = config('DJANGO_S3_CREDENTIALS_FILE', default='')
    if key_file:
        AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY = (
            _read_s3_keys(key_file))
    else:
        AWS_ACCESS_KEY_ID = config('DJANGO_S3_ACCESS_KEY_ID')
        AWS_SECRET_ACCESS_KEY = config(
            'DJANGO_S3_SECRET_ACCESS_KEY')
    # Pages reach the pictures in the store, so the policy
    # (Chapter 59) has to allow its address.
    CSP_POLICY['img-src'] = [  # noqa: F405
        *CSP_POLICY['img-src'],  # noqa: F405
        *([AWS_S3_ENDPOINT_URL] if AWS_S3_ENDPOINT_URL else [
            'https://s3.amazonaws.com',
            f'https://s3.{AWS_S3_REGION_NAME}.amazonaws.com',
        ])]

# Chapter 64: HSTS tells browsers to use HTTPS for this many
# seconds. The first release starts at one hour; a year
# (31536000) follows once HTTPS is verified on the server.
SECURE_HSTS_SECONDS = config('DJANGO_HSTS_SECONDS',
                             default=3600, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
# The container's health check calls /ready/ over plain HTTP.
SECURE_REDIRECT_EXEMPT = [r'^ready/$']
# The origin the browser sends with a POST: the site's address.
CSRF_TRUSTED_ORIGINS = config(
    'DJANGO_CSRF_TRUSTED_ORIGINS',
    default=SITE_URL, cast=Csv())  # noqa: F405
# One proxy (Caddy) sits in front of the web server, so the
# visitor's address is the entry Caddy added (Chapter 51).
PROXIES = config('DJANGO_PROXIES', default=1, cast=int)
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    'NUM_PROXIES': PROXIES,
}
# The sign-in limits count the same address. Without this,
# every visitor would share Caddy's, and one of them could
# lock all the others out.
ALLAUTH_TRUSTED_PROXY_COUNT = PROXIES
# Caddy sets X-Request-ID; no browser can reach the web server
# except through it (Chapter 39).
REQUEST_ID_FROM_PROXY = True

if DB_ENGINE != POSTGRESQL:  # noqa: F405
    raise ImproperlyConfigured('Production needs PostgreSQL.')
