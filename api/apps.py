"""Configuration Django reads to load the api app."""
from django.apps import AppConfig


class ApiConfig(AppConfig):
    """Otahque's API for other programs (Chapter 47)."""

    name = 'api'

    def ready(self):
        """Load how the OpenAPI file describes tokens."""
        from . import schema  # noqa: F401
