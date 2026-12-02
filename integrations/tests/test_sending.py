"""Sending a webhook: success, retries, and stopping (52)."""
from unittest import mock

import httpx
from django.db import OperationalError
from django.test import TestCase, override_settings

from events.tests.test_tasks import QUEUE_ONLY
from integrations import tasks
from integrations.models import MOST_FAILURES, WebhookDelivery
from integrations.tasks import RETRIES, send_webhook
from integrations.tests.helpers import endpoint, resolving_to

Status = WebhookDelivery.Status


@override_settings(TASKS=QUEUE_ONLY)
class SendingTests(TestCase):
    """One try at a time, against a partner the test plays."""

    def setUp(self):
        self.hook = endpoint()
        self.delivery = WebhookDelivery.objects.create(
            endpoint=self.hook, kind='event.published',
            body='{"type":"event.published"}')
        self.sent = []

    def answering(self, *answers):
        """Play the partner: give answers in turn, record."""
        queue = list(answers)

        def handle(request):
            """Record the request; give the next answer."""
            self.sent.append(request)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        transport = httpx.MockTransport(handle)
        patch = mock.patch.object(tasks, 'transport', transport)
        patch.start()
        self.addCleanup(patch.stop)

    def send(self, ip='93.184.215.14'):
        """Run one try; return the delivery as saved."""
        with resolving_to(ip):
            send_webhook.call(self.delivery.pk)
        self.delivery.refresh_from_db()
        return self.delivery

    def waited(self, delivery):
        """Return the seconds until the next try."""
        due = delivery.due_at - delivery.created_at
        return due.total_seconds()

    def test_2xx_is_sent_to_the_checked_address(self):
        self.answering(httpx.Response(204))
        self.assertEqual(self.send().status, Status.SENT)
        request = self.sent[0]
        self.assertEqual(request.url.host, '93.184.215.14')
        self.assertEqual(request.headers['host'],
                         'library.example')
        self.assertEqual(request.extensions['sni_hostname'],
                         'library.example')
        self.assertEqual(request.content,
                         self.delivery.body.encode())

    def test_a_failure_waits_as_scheduled(self):
        self.answering(httpx.Response(500))
        delivery = self.send()
        self.assertEqual((delivery.status, delivery.attempts,
                          delivery.last_code),
                         (Status.QUEUED, 1, 500))
        self.assertAlmostEqual(self.waited(delivery),
                               RETRIES[0], delta=2)

    def test_a_redirect_is_a_failure_not_followed(self):
        self.answering(httpx.Response(
            302, headers={'location': 'http://10.0.0.5/'}))
        self.assertEqual(self.send().status, Status.QUEUED)
        self.assertEqual(len(self.sent), 1)

    def test_retry_after_is_honoured(self):
        self.answering(httpx.Response(
            503, headers={'retry-after': '120'}))
        self.assertAlmostEqual(self.waited(self.send()), 120,
                               delta=2)

    def test_a_timeout_is_a_failure(self):
        self.answering(httpx.ConnectTimeout('slow'))
        self.assertIn('ConnectTimeout',
                      self.send().last_error)

    def test_gone_stops_the_endpoint(self):
        self.answering(httpx.Response(410))
        self.assertEqual(self.send().status, Status.FAILED)
        self.hook.refresh_from_db()
        self.assertFalse(self.hook.active)

    def test_failed_after_seven_tries(self):
        self.answering(*[httpx.Response(500)] * 7)
        for _ in range(7):
            delivery = self.send()
        self.assertEqual((delivery.status, delivery.attempts),
                         (Status.FAILED, 7))
        self.hook.refresh_from_db()
        self.assertEqual(self.hook.failures_in_a_row, 1)

    def test_twenty_failed_messages_stop_the_endpoint(self):
        self.hook.failures_in_a_row = MOST_FAILURES - 1
        self.hook.save()
        self.delivery.attempts = len(RETRIES)
        self.delivery.save()
        self.answering(httpx.Response(500))
        self.send()
        self.hook.refresh_from_db()
        self.assertFalse(self.hook.active)

    def test_failures_at_once_are_all_counted(self):
        # Two deliveries, each read with the endpoint at 0,
        # fail for good one after the other.
        stale = [WebhookDelivery.objects.select_related(
            'endpoint').get(pk=self.delivery.pk) for _ in (1, 2)]
        for delivery in stale:
            delivery.attempts = len(RETRIES) + 1
            tasks.retry(delivery)
        self.hook.refresh_from_db()
        self.assertEqual(self.hook.failures_in_a_row, 2)

    def test_a_held_row_is_left_to_its_worker(self):
        cause = Exception('lock timeout')
        cause.sqlstate = '55P03'  # As psycopg's error has.
        timeout = OperationalError('lock timeout')
        timeout.__cause__ = cause
        self.answering(httpx.Response(204))
        with mock.patch.object(tasks, 'locked_delivery',
                               side_effect=timeout):
            status = send_webhook.call(self.delivery.pk)
        self.assertEqual(status, Status.QUEUED)
        self.assertEqual(self.sent, [])

    def test_an_inner_address_now_is_never_called(self):
        self.answering(httpx.Response(204))
        delivery = self.send(ip='10.0.0.5')
        self.assertEqual(self.sent, [])
        self.assertIn('may not call', delivery.last_error)

    def test_a_stopped_endpoint_is_skipped(self):
        self.hook.stop('Test.')
        self.answering()
        self.assertEqual(self.send().status, Status.SKIPPED)
