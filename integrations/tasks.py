"""Queueing and sending webhooks (Chapter 52).

A change to an event queues one WebhookDelivery per
endpoint that wants it, in the change's own transaction;
a task sends each one after commit. As for Chapter 44's
emails, the row is the outbox: nothing is sent for a
change that rolled back, and nothing queued is lost.
"""
import json
from datetime import timedelta

import httpx
from django.core.exceptions import ValidationError
from django.db import transaction
from django.tasks import task
from django.utils import timezone

from . import addresses, signing
from .models import (
    MOST_FAILURES, WebhookDelivery, WebhookEndpoint,
)

# Seconds before each retry: Standard Webhooks' schedule,
# about 17 hours in all. After the seventh try, failed.
RETRIES = [5, 5 * 60, 30 * 60, 2 * 3600, 5 * 3600, 10 * 3600]
# How long one try may take, connecting included.
TIMEOUT = httpx.Timeout(15.0)
# Tests put an httpx.MockTransport here instead of the
# network.
transport = None


def announce(event, kind):
    """Queue a message about event for every endpoint.

    Call it inside the change's transaction: the rows commit
    with the change, and the sends start after. The body is
    the event as the public API shows it, with its version,
    so a receiver can keep the newest. Drafts are never
    announced.
    """
    from api.representation import listed
    from api.serializers import EventSerializer

    endpoints = [e for e in WebhookEndpoint.objects.all()
                 if e.wants(kind)]
    if not endpoints or event.status == event.Status.DRAFT:
        return
    data = EventSerializer(listed().get(pk=event.pk)).data
    body = json.dumps({
        'type': kind,
        'timestamp': timezone.now().isoformat(),
        'data': {**data, 'version': event.version},
    }, separators=(',', ':'))
    for endpoint in endpoints:
        delivery = WebhookDelivery.objects.create(
            endpoint=endpoint, kind=kind, body=body)
        transaction.on_commit(
            lambda pk=delivery.pk: enqueue(pk))


def enqueue(delivery_id, run_after=None):
    """Enqueue the task that sends a delivery, as 44 does."""
    send = send_webhook
    if run_after and send.get_backend().supports_defer:
        send = send.using(run_after=run_after)
    send.enqueue(delivery_id)


def post(endpoint, delivery):
    """Send one try; return the response.

    The address is checked again now: a name can resolve
    elsewhere since it was saved. Redirects are never
    followed, and the checked address is the one used.
    """
    target = addresses.check(endpoint.url)
    stamp = int(timezone.now().timestamp())
    sent = signing.headers(endpoint, delivery, stamp)
    with httpx.Client(timeout=TIMEOUT, transport=transport,
                      follow_redirects=False) as client:
        return client.post(
            target.url, content=delivery.body,
            headers={**sent, 'host': target.netloc},
            extensions={'sni_hostname': target.host})


@task
def send_webhook(delivery_id):
    """Try to send one delivery; retry, finish, or give up.

    2xx is success. 410 Gone means the partner removed the
    address: the endpoint is stopped. Anything else, 3xx
    included, and any network error, is a failure, retried
    on RETRIES, sooner if the answer's Retry-After says so.
    The row is locked while it is sent, so two workers never
    send the same try.
    """
    with transaction.atomic():
        delivery = WebhookDelivery.objects.select_for_update(
            of=('self',)).select_related('endpoint').get(
            pk=delivery_id)
        endpoint = delivery.endpoint
        if delivery.status != WebhookDelivery.Status.QUEUED:
            return delivery.status
        if not endpoint.active:
            delivery.status = WebhookDelivery.Status.SKIPPED
            delivery.save()
            return delivery.status
        delivery.attempts += 1
        wait = None
        try:
            answer = post(endpoint, delivery)
        except ValidationError as error:
            delivery.last_error = error.messages[0][:200]
        except httpx.HTTPError as error:
            delivery.last_error = (
                f'{type(error).__name__}: {error}')[:200]
        else:
            delivery.last_code = answer.status_code
            delivery.last_error = ''
            if answer.is_success:
                delivery.status = WebhookDelivery.Status.SENT
                delivery.sent_at = timezone.now()
                endpoint.failures_in_a_row = 0
                endpoint.save(update_fields=[
                    'failures_in_a_row'])
            elif answer.status_code == 410:
                delivery.status = WebhookDelivery.Status.FAILED
                endpoint.stop('The partner answered 410 Gone.')
            given = answer.headers.get('retry-after', '')
            wait = int(given) if given.isdigit() else None
        if delivery.status == WebhookDelivery.Status.QUEUED:
            retry(delivery, wait)
        delivery.save()
    return delivery.status


def retry(delivery, wait=None):
    """Schedule the next try, or mark the delivery failed.

    A delivery that fails every try counts against its
    endpoint; MOST_FAILURES in a row stop it.
    """
    if delivery.attempts > len(RETRIES):
        delivery.status = WebhookDelivery.Status.FAILED
        endpoint = delivery.endpoint
        endpoint.failures_in_a_row += 1
        endpoint.save(update_fields=['failures_in_a_row'])
        if endpoint.failures_in_a_row >= MOST_FAILURES:
            endpoint.stop(f'{MOST_FAILURES} messages in a row '
                          'failed.')
        return
    seconds = min(wait or RETRIES[delivery.attempts - 1],
                  RETRIES[-1])
    delivery.due_at = timezone.now() + timedelta(
        seconds=seconds)
    transaction.on_commit(
        lambda: enqueue(delivery.pk, delivery.due_at))
