"""Security events for sign-in failures (Chapter 66).

The line names the path and the time only. It does not name
the username: the operators do not need it, and it is personal.
"""
import logging

from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver

security = logging.getLogger('otahque.security')


@receiver(user_login_failed)
def log_failed_sign_in(sender, credentials, request=None,
                       **kwargs):
    """Write one warning for each failed sign-in attempt."""
    security.warning('sign-in failed', extra={
        'path': request.path if request else '',
    })
