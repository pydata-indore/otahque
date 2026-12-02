"""How the OpenAPI file describes tokens (Chapter 50)."""
from drf_spectacular.extensions import (
    OpenApiAuthenticationExtension,
)


class BearerScheme(OpenApiAuthenticationExtension):
    """Describe BearerAuthentication as HTTP bearer auth."""

    target_class = 'api.authentication.BearerAuthentication'
    name = 'token'

    def get_security_definition(self, auto_schema):
        """Return the security scheme the file lists."""
        return {
            'type': 'http', 'scheme': 'bearer',
            'description': 'A personal access token, otq_..., '
                           'from Account, API tokens.',
        }
