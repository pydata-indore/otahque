"""Configuration Django reads to load the accounts app."""
from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """The accounts app: members and how they sign in."""

    name = 'accounts'

    def ready(self):
        """Register Otahque's system checks (Chapter 40).

        Django calls ready() once every app is loaded, so
        importing here is safe; a check that is never
        imported is never registered.
        """
        from config import checks  # noqa: F401
        # Chapter 66: sign-in failures go to the security log.
        from accounts import security  # noqa: F401
