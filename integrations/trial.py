"""Send test: one message to an endpoint, now (Chapter 53)."""
# The Webhooks page's Send test button calls send() from an
# async view. The slow part is waiting for the partner, up
# to 15 seconds; an async view waits without holding a
# thread. The message is signed like any other, but it is
# sent once, never retried, and never counts toward the
# endpoint's failures in a row.
import json
import time

import httpx
from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError
from django.utils import timezone

from . import addresses, signing
from .models import Kind, WebhookDelivery
from .tasks import TIMEOUT

# Tests put an httpx.MockTransport here instead of the
# network.
transport = None
Status = WebhookDelivery.Status


def message():
    """Return a test message's body, about no event."""
    return json.dumps({
        'type': Kind.TEST,
        'timestamp': timezone.now().isoformat(),
        'data': {'message': 'A test from Otahque.'},
    }, separators=(',', ':'))


async def send(endpoint):
    """Send endpoint one signed test message; save its row.

    Return the delivery, Sent or Failed, with two extras
    for the page: seconds, how long it took, and reply, the
    start of the partner's answer. The row is saved only
    once the answer is in, so a request cancelled on the
    way leaves no row behind.
    """
    delivery = WebhookDelivery(endpoint=endpoint,
                               kind=Kind.TEST,
                               body=message(), attempts=1,
                               status=Status.FAILED)
    delivery.reply = ''
    started = time.monotonic()
    try:
        answer = await post(endpoint, delivery)
    except ValidationError as error:
        delivery.last_error = error.messages[0][:200]
    except httpx.HTTPError as error:
        delivery.last_error = (
            f'{type(error).__name__}: {error}')[:200]
    else:
        delivery.last_code = answer.status_code
        delivery.reply = answer.text[:200]
        if answer.is_success:
            delivery.status = Status.SENT
            delivery.sent_at = timezone.now()
    delivery.seconds = time.monotonic() - started
    await delivery.asave()
    return delivery


async def post(endpoint, delivery):
    """Send the message with the rules of Chapter 52.

    The address is checked in a thread: resolving a name
    blocks, and it reads no database, so it need not wait
    for Django's one sync thread (thread_sensitive=False).
    """
    check = sync_to_async(addresses.check,
                          thread_sensitive=False)
    target = await check(endpoint.url)
    stamp = int(timezone.now().timestamp())
    sent = signing.headers(endpoint, delivery, stamp)
    async with httpx.AsyncClient(
            timeout=TIMEOUT, transport=transport,
            follow_redirects=False) as client:
        return await client.post(
            target.url, content=delivery.body,
            headers={**sent, 'host': target.netloc},
            extensions={'sni_hostname': target.host})
