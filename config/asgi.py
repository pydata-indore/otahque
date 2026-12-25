"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named
``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE', 'config.settings.local'
)

# Chapter 54: load Django first, so the apps are ready
# before the consumers import their models.
django_application = get_asgi_application()

from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.routing import (  # noqa: E402
    ProtocolTypeRouter, URLRouter,
)
from channels.security.websocket import (  # noqa: E402
    AllowedHostsOriginValidator,
)

from live.routing import websocket_urlpatterns  # noqa: E402

# Pages over HTTP go to Django as before. A WebSocket must
# come from one of ALLOWED_HOSTS (its Origin header), and
# carries the signed-in member from the session cookie.
application = ProtocolTypeRouter({
    'http': django_application,
    'websocket': AllowedHostsOriginValidator(
        AuthMiddlewareStack(URLRouter(websocket_urlpatterns))
    ),
})
