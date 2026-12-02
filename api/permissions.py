"""What a program may do with its token (Chapter 50)."""
from rest_framework.permissions import BasePermission

from audit.models import AuditEvent, record

from .models import PersonalAccessToken

Scope = PersonalAccessToken.Scope
Action = AuditEvent.Action

# The scope each of the viewset's actions needs, and what a
# refusal is recorded as. A list or a read records nothing.
NEEDS = {
    'list': (Scope.READ, None),
    'retrieve': (Scope.READ, None),
    'create': (Scope.WRITE, Action.CREATE_EVENT),
    'partial_update': (Scope.WRITE, Action.EDIT_EVENT),
    'publish': (Scope.PUBLISH, Action.PUBLISH_EVENT),
    'cancel': (Scope.PUBLISH, Action.CANCEL_EVENT),
    'destroy': (Scope.DELETE, Action.DELETE_EVENT),
}


class TokenScope(BasePermission):
    """A token must carry the scope its action needs.

    A session, the site's own pages calling the API, has
    every scope. Either way the view still asks the event
    whether this member may change it, so a token never
    does more than its owner may do now.
    """

    def has_permission(self, request, view):
        """Return whether the request's token allows this."""
        token = request.auth
        if not isinstance(token, PersonalAccessToken):
            return True
        # A method the viewset does not answer, such as PUT,
        # has no action; it needs read, then gets 405.
        needed, action = NEEDS.get(view.action,
                                   (Scope.READ, None))
        if token.allows(needed):
            return True
        self.message = (f'This token does not have the '
                        f'{needed} scope.')
        if action is not None:
            record(request.user, action,
                   outcome=AuditEvent.Outcome.REFUSED,
                   scope=needed.value)
        return False
