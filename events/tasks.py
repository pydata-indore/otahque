"""Otahque's background work (Chapter 44)."""

# Every email is a Delivery row, written in the transaction
# of the change it is about, and a task, enqueued after
# commit, that sends it. If the process dies between the
# commit and the enqueue, send_due_reminders finds the row
# still queued and enqueues it again: the row is the outbox.

from datetime import timedelta

from django.db import OperationalError, connection, transaction
from django.tasks import task
from django.utils import timezone, translation
from django.utils.text import Truncator

from . import emails
from .models import LOCK_NOT_AVAILABLE, LOCK_TIMEOUT, Delivery

SUBJECT_MAX = Delivery._meta.get_field('subject').max_length

# Minutes to wait before each retry: after the first,
# second, and third failure. A fourth failure is final.
RETRIES = [1, 5, 25]
# How long a queued delivery may wait past its time before
# it is enqueued again.
STALE = timedelta(minutes=10)


def queue(member, event, kind, about, subject, lines,
          needs='', announcement=None):
    """Queue one email to member, once; return (row, new).

    The key is the kind, what it is about, and the member,
    so the same email is never queued twice. Call it inside
    the transaction of the change: the row commits with the
    change, and the task is enqueued after.
    """
    delivery, new = Delivery.objects.get_or_create(
        key=f'{kind}:{about}:{member.pk}',
        defaults={
            'member': member, 'event': event,
            'announcement': announcement,
            'subject': one_line(subject), 'lines': lines,
            'path': event.get_absolute_url(), 'needs': needs,
        },
    )
    if new:
        emails.after_commit(enqueue, delivery.pk)
    return delivery, new


def one_line(subject):
    """Return subject on one line, cut to fit its column.

    A title may hold a line break, which a mail header
    refuses, and be long enough to overflow the column.
    """
    return Truncator(' '.join(subject.split())).chars(
        SUBJECT_MAX)


def enqueue(delivery_id, run_after=None):
    """Enqueue the task that sends a delivery.

    A backend that cannot wait, such as the immediate one
    tests use, runs a retry at once.
    """
    send = send_delivery
    if run_after and send.get_backend().supports_defer:
        send = send.using(run_after=run_after)
    send.enqueue(delivery_id)


@task
def send_delivery(delivery_id):
    """Send one queued email, at most once.

    The row stays locked while the email is sent, so two
    workers given the same delivery cannot both send it. A
    delivery no longer queued is left alone; one no longer
    wanted, such as a reminder for a cancelled place, is
    skipped. A failure is retried after RETRIES minutes. A
    row another worker holds past the lock's limit is left
    to that worker.
    """
    try:
        with transaction.atomic():
            delivery = locked_delivery(delivery_id)
            if delivery.status != Delivery.Status.QUEUED:
                return delivery.status
            if not delivery.still_wanted():
                delivery.status = Delivery.Status.SKIPPED
                delivery.save()
                return delivery.status
            if delivery.needs == 'reminder':
                rewrite_reminder(delivery)
            if emails.send(delivery.member, delivery.subject,
                           delivery.lines, delivery.path):
                delivery.status = Delivery.Status.SENT
                delivery.sent_at = timezone.now()
            else:
                retry(delivery)
            delivery.save()
    except OperationalError as error:
        code = getattr(error.__cause__, 'sqlstate', None)
        if code != LOCK_NOT_AVAILABLE:
            raise
        return Delivery.Status.QUEUED
    return delivery.status


def rewrite_reminder(delivery):
    """Write a reminder again from its event as it is now.

    Its start is checked by still_wanted(); its place or
    time zone may have changed since it was queued.
    """
    hours, _ = delivery.reminder_of()
    language = emails.language_of(delivery.member)
    with translation.override(language):
        subject, delivery.lines = emails.reminder_text(
            delivery.event, hours)
    delivery.subject = one_line(subject)


def locked_delivery(delivery_id):
    """Return the delivery, its row locked until commit.

    The wait is limited as for an event's row (Chapter 33,
    AGENTS.md rule 8).
    """
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SET LOCAL lock_timeout = %s',
                           [LOCK_TIMEOUT])
    return Delivery.objects.select_for_update(
        of=('self',),
    ).select_related('member', 'event').get(pk=delivery_id)


def retry(delivery):
    """Count a failure; enqueue a retry, or give up."""
    delivery.attempts += 1
    delivery.last_error = ('The mail server refused the email '
                           'or did not answer.')
    if delivery.attempts > len(RETRIES):
        delivery.status = Delivery.Status.FAILED
        return
    wait = timedelta(minutes=RETRIES[delivery.attempts - 1])
    delivery.due_at = timezone.now() + wait
    emails.after_commit(enqueue, delivery.pk, delivery.due_at)


def requeue_stale(now):
    """Enqueue deliveries still queued long after their time.

    Return how many. Each one's time moves to now, so it is
    not enqueued again for another STALE.
    """
    stale = Delivery.objects.filter(
        status=Delivery.Status.QUEUED, due_at__lt=now - STALE,
    )
    count = 0
    for delivery_id in stale.values_list('pk', flat=True):
        with transaction.atomic():
            # Still stale? A worker may have set a retry time
            # since the list was read.
            moved = stale.filter(pk=delivery_id).update(
                due_at=now)
            if moved:
                emails.after_commit(enqueue, delivery_id)
        count += moved
    return count
