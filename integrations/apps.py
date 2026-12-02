"""Configuration Django reads to load the integrations app."""
from django.apps import AppConfig


class IntegrationsConfig(AppConfig):
    """Webhooks to partners' servers (Chapter 52)."""

    name = 'integrations'
