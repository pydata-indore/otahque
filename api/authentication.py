"""How the API knows who is asking (Chapter 50)."""
from rest_framework import authentication, exceptions, status

from audit.models import acting_token

from .models import PersonalAccessToken

# Names a token is often sent under in a URL, by mistake.
IN_URL = ('token', 'access_token')


class TokenInURL(exceptions.APIException):
    """A token sent in the address, where logs keep it."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = ('Send the token in the Authorization '
                      'header, never in the address. Revoke '
                      'this one: it may now be in logs.')


class BearerAuthentication(authentication.BaseAuthentication):
    """Read a personal access token from Authorization.

    Authorization: Bearer otq_... (RFC 6750). No header, or
    another scheme, passes to the next class, the session.
    A Bearer header that names no active token is refused
    with 401, never passed on.
    """

    keyword = 'Bearer'

    def authenticate(self, request):
        """Return (owner, token), None, or refuse with 401."""
        if any(name in request.query_params for name in IN_URL):
            raise TokenInURL
        header = authentication.get_authorization_header(
            request).decode('latin-1')
        scheme, _, text = header.partition(' ')
        if scheme.lower() != self.keyword.lower():
            return None
        token = PersonalAccessToken.find(text.strip())
        if token is None:
            raise exceptions.AuthenticationFailed(
                'The token is not valid.')
        if not token.is_active():
            raise exceptions.AuthenticationFailed(
                'The token has expired or was revoked.')
        if not token.owner.is_active:
            raise exceptions.AuthenticationFailed(
                'The account is not active.')
        token.touch()
        acting_token.set(token)
        return token.owner, token

    def authenticate_header(self, request):
        """Name the scheme in WWW-Authenticate, making 401s.

        DRF answers 401 only if the first class names one;
        otherwise a visitor gets 403.
        """
        return f'{self.keyword} realm="api"'
