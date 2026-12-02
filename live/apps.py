"""The live app: updates sent to open pages (Chapter 54)."""
from django.apps import AppConfig


class LiveConfig(AppConfig):
    """Live updates over WebSockets, with Channels."""

    name = 'live'

    def ready(self):
        """Connect the sign-out signal to the member's group."""
        from django.contrib.auth.signals import user_logged_out

        from .groups import signed_out
        user_logged_out.connect(signed_out,
                                dispatch_uid='live.signed_out')
