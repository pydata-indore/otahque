"""Which mailer sends email, read from the environment."""
# #141: console (the default) prints each message; mailpit
# catches them on this computer (Chapter 43); smtp sends
# through a real provider, every detail from the environment.
# Chapter 63 teaches choosing and setting up the provider.
import re

from django.core.exceptions import ImproperlyConfigured

CONSOLE = 'django.core.mail.backends.console.EmailBackend'
SMTP = 'django.core.mail.backends.smtp.EmailBackend'
# Seconds to wait for the mail server, as for Mailpit.
TIMEOUT = 5
YES, NO = ('true', '1', 'yes'), ('false', '0', 'no')


def mailers(read):
    """Return the MAILERS setting the environment asks for.

    read(name, default) returns one value as text. A mistake
    raises ImproperlyConfigured when Django starts, naming
    the variable and never the password.
    """
    kind = read('DJANGO_MAILER', 'console')
    if kind == 'console':
        return {'default': {'BACKEND': CONSOLE}}
    if kind == 'mailpit':
        return {'default': {'BACKEND': SMTP, 'OPTIONS': {
            'host': '127.0.0.1', 'port': 1025,
            'timeout': TIMEOUT}}}
    if kind != 'smtp':
        raise ImproperlyConfigured(
            'DJANGO_MAILER must be console, mailpit, or smtp.')
    return {'default': {'BACKEND': SMTP,
                        'OPTIONS': smtp_options(read)}}


def smtp_options(read):
    """Return the SMTP backend's options, or refuse."""
    host = read('DJANGO_EMAIL_HOST', '')
    if not host:
        raise ImproperlyConfigured(
            'DJANGO_MAILER=smtp needs DJANGO_EMAIL_HOST.')
    port = read('DJANGO_EMAIL_PORT', '587')
    # ASCII digits only: isdigit() also takes such as ².
    if (not re.fullmatch(r'[0-9]{1,5}', port)
            or not 1 <= int(port) <= 65535):
        raise ImproperlyConfigured(
            'DJANGO_EMAIL_PORT must be a port number, such as '
            '587.')
    use_tls = flag(read, 'DJANGO_EMAIL_USE_TLS', 'True')
    use_ssl = flag(read, 'DJANGO_EMAIL_USE_SSL', 'False')
    if use_tls and use_ssl:
        raise ImproperlyConfigured(
            'Set DJANGO_EMAIL_USE_TLS or DJANGO_EMAIL_USE_SSL '
            'to True, not both.')
    return {
        'host': host, 'port': int(port),
        'username': read('DJANGO_EMAIL_USER', ''),
        'password': read('DJANGO_EMAIL_PASSWORD', ''),
        'use_tls': use_tls, 'use_ssl': use_ssl,
        'timeout': TIMEOUT,
    }


def flag(read, name, default):
    """Return a True or False setting, or refuse."""
    value = read(name, default).strip().lower()
    if value in YES:
        return True
    if value in NO:
        return False
    raise ImproperlyConfigured(f'{name} must be True or False.')
