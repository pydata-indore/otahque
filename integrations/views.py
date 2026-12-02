"""The Webhooks page, for administrators (Chapter 52)."""
from functools import wraps

from allauth.account.decorators import (
    reauthentication_required,
)
from asgiref.sync import iscoroutinefunction, sync_to_async
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import (
    aget_object_or_404, get_object_or_404, redirect, render,
)
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods, require_POST,
)

from audit.models import AuditEvent, record
from events.views import deny

from . import trial
from .forms import EndpointForm
from .models import WebhookEndpoint

Action = AuditEvent.Action


def webhooks_access(view):
    """Allow holders of manage_webhooks; refuse the rest.

    A refusal is 403 and recorded, as on Chapter 30's pages.
    Chapter 53: an async view gets an async check, so it
    stays async; a sync wrapper would hand Django a
    coroutine where it expects a response.
    """
    if iscoroutinefunction(view):
        @wraps(view)
        async def async_wrapper(request, *args, **kwargs):
            # Keep the member auser() read, so sync code that
            # reads request.user later, such as Django's 403
            # page, needs no query of its own.
            request.user = user = await request.auser()
            if not await user.ahas_perm(
                    'integrations.manage_webhooks'):
                await sync_to_async(deny)(
                    request, Action.MANAGE_WEBHOOKS)
            return await view(request, *args, **kwargs)
        return async_wrapper

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.has_perm(
                'integrations.manage_webhooks'):
            deny(request, Action.MANAGE_WEBHOOKS)
        return view(request, *args, **kwargs)
    return wrapper


@require_http_methods(['GET', 'POST'])
@webhooks_access
@reauthentication_required
@never_cache
def endpoints(request):
    """List the endpoints; add one, showing its secret once."""
    form = EndpointForm(request.POST or None)
    new = None
    if form.is_valid():
        form.instance.created_by = request.user
        new = form.save()
        record(request.user, Action.MANAGE_WEBHOOKS, new,
               did='added', url=new.url)
        form = EndpointForm()
    return render(request, 'integrations/endpoints.html', {
        'form': form, 'new': new,
        'endpoints': WebhookEndpoint.objects.all(),
    })


@require_http_methods(['GET', 'HEAD'])
@webhooks_access
def endpoint(request, endpoint_id):
    """Show one endpoint and its last 50 deliveries."""
    found = get_object_or_404(WebhookEndpoint, pk=endpoint_id)
    return render(request, 'integrations/endpoint.html', {
        'endpoint': found,
        'deliveries': found.deliveries.all()[:50],
    })


@require_POST
@webhooks_access
@reauthentication_required
@never_cache
def rotate(request, endpoint_id):
    """Give an endpoint a new secret, shown once."""
    found = get_object_or_404(WebhookEndpoint, pk=endpoint_id)
    try:
        found.rotate()
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect('integrations:endpoint', found.pk)
    record(request.user, Action.MANAGE_WEBHOOKS, found,
           did='rotated')
    return render(request, 'integrations/endpoint.html', {
        'endpoint': found, 'rotated': True,
        'deliveries': found.deliveries.all()[:50],
    })


@require_POST
@webhooks_access
@reauthentication_required
def switch(request, endpoint_id):
    """Turn an endpoint off, or on again."""
    found = get_object_or_404(WebhookEndpoint, pk=endpoint_id)
    if found.active:
        found.stop(f'Turned off by {request.user.display_name}.')
        did = 'stopped'
    else:
        found.start()
        did = 'started'
    record(request.user, Action.MANAGE_WEBHOOKS, found, did=did)
    messages.success(request, f'{found} {did}.')
    return redirect('integrations:endpoint', found.pk)


@require_POST
@webhooks_access
async def send_test(request, endpoint_id):
    """Send the endpoint a test message now; show the answer.

    Async (Chapter 53): the wait for the partner holds no
    thread. No password is asked again: it changes nothing
    and shows no secret. htmx gets the result card alone.
    """
    found = await aget_object_or_404(WebhookEndpoint,
                                     pk=endpoint_id)
    delivery = await trial.send(found)
    user = await request.auser()
    await sync_to_async(record)(
        user, Action.MANAGE_WEBHOOKS, found, did='tested',
        status=delivery.status)
    page = 'integrations/endpoint.html'
    if request.htmx:
        page += '#test-result'
    # render() runs in a thread: the page's header reads
    # request.user, a query async code may not make.
    return await sync_to_async(render)(request, page, {
        'endpoint': found, 'tested': delivery,
        'deliveries': found.deliveries.all()[:50],
        'swapped': bool(request.htmx),
    })
