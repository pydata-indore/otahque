"""The database queue and its worker (Chapter 44).

django-tasks-db 0.13.0 declares Django 5.2 and 6.0 only;
Otahque pins it on 6.1 (N44.6), and this test is the
evidence that it works: a queued email, the real worker,
one message out. It is a TransactionTestCase because the
worker takes its own transactions, as it does in use.
"""
import io

from django.core import mail
from django.core.management import call_command
from django.test import TransactionTestCase
from django.utils import timezone

from events.emails import place_confirmed
from events.models import Delivery
from registrations.tests.test_registrations import (
    soon, verified,
)


class WorkerTests(TransactionTestCase):
    """db_worker --batch runs what is queued, then stops."""

    # Put back the rows migrations made, such as the groups,
    # for the tests that run after this one (Chapter 41).
    serialized_rollback = True

    def test_the_worker_sends_a_queued_email(self):
        sai = verified('sai@example.org')
        event = soon()
        place = event.register(sai, timezone.now())
        place_confirmed(place)
        self.assertEqual(mail.outbox, [])
        call_command('db_worker', '--batch',
                     '--no-startup-delay',
                     stdout=io.StringIO(), stderr=io.StringIO())
        [email] = mail.outbox
        self.assertEqual(email.to, ['sai@example.org'])
        self.assertEqual(Delivery.objects.get().status, 'sent')
