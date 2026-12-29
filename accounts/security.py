"""Security events for sign-in failures (Chapter 66).

The log line names the path and the time only. It does not
name the username: the operators do not need it, and it is
personal. The database row keeps the member's id, when the
email is a member's, so check_refusals can count the failures
on one account.
"""
import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver

from audit.models import FailedSignIn

security = logging.getLogger('otahque.security')


@receiver(user_login_failed)
def log_failed_sign_in(sender, credentials, request=None,
                       **kwargs):
    """Write one warning and one row for a failed sign-in."""
    path = request.path if request else ''
    security.warning('sign-in failed', extra={'path': path})
    email = (credentials.get('email')
             or credentials.get('username'))
    member_id = None
    if email:
        member_id = get_user_model().objects.filter(
            email__iexact=email,
        ).values_list('pk', flat=True).first()
    FailedSignIn.objects.create(member_id=member_id,
                                path=path[:200])
