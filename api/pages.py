"""The API tokens page, for organizers (Chapter 50)."""
from functools import wraps

from allauth.account.decorators import (
    reauthentication_required,
)
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods, require_POST,
)

from audit.models import AuditEvent
from events.views import deny

from .forms import TokenForm
from .models import ORGANIZER, PersonalAccessToken


def organizers_only(view):
    """Allow only organizers; others get 403, recorded."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.has_perms(ORGANIZER):
            deny(request, AuditEvent.Action.MANAGE_TOKENS)
        return view(request, *args, **kwargs)
    return wrapper


@require_http_methods(['GET', 'POST'])
@organizers_only
@reauthentication_required
@never_cache
def tokens(request):
    """List the member's tokens; make one, shown only once.

    The new token's text is in this response only: it is
    not stored, and never_cache keeps it out of caches.
    """
    form = TokenForm(request.POST or None)
    new = None
    if form.is_valid():
        try:
            token, new = PersonalAccessToken.issue(
                request.user, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            form = TokenForm()
    return render(request, 'api/tokens.html', {
        'form': form, 'new': new,
        'tokens': request.user.tokens.all(),
    })


@require_POST
@organizers_only
@reauthentication_required
def revoke_token(request, token_id):
    """Revoke one of the member's own tokens.

    The password is asked again, as for making one: a
    laptop left signed in must not be enough to cut off
    another program. allauth keeps the POST and sends it
    on once the password is given.
    """
    token = get_object_or_404(request.user.tokens,
                              pk=token_id)
    try:
        token.revoke(request.user)
    except ValidationError as error:
        # Busy: the token's row stayed locked (rule 8).
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f'Token {token.name} revoked.')
    return redirect('tokens')
