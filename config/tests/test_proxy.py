"""Behind the proxy: addresses and request ids (Chapter 64)."""

from django.http import HttpResponse
from django.test import (
    RequestFactory,
    SimpleTestCase,
    override_settings,
)

from config.client import client_address
from config.middleware import RequestIDMiddleware

PROXIED = {'NUM_PROXIES': 1}


class ClientAddressTests(SimpleTestCase):
    """The visitor is the entry our proxy added."""

    def setUp(self):
        self.factory = RequestFactory()

    def test_without_a_proxy_the_socket_address_counts(self):
        request = self.factory.get('/', REMOTE_ADDR='10.0.0.9')
        self.assertEqual(client_address(request), '10.0.0.9')

    @override_settings(REST_FRAMEWORK={'NUM_PROXIES': 1})
    def test_the_proxy_entry_is_the_visitor(self):
        request = self.factory.get(
            '/',
            REMOTE_ADDR='172.18.0.5',
            HTTP_X_FORWARDED_FOR='203.0.113.7',
        )
        self.assertEqual(client_address(request), '203.0.113.7')

    @override_settings(REST_FRAMEWORK={'NUM_PROXIES': 1})
    def test_a_claimed_address_is_not_trusted(self):
        request = self.factory.get(
            '/',
            REMOTE_ADDR='172.18.0.5',
            HTTP_X_FORWARDED_FOR='198.51.100.1, 203.0.113.7',
        )
        self.assertEqual(client_address(request), '203.0.113.7')

    @override_settings(REST_FRAMEWORK={'NUM_PROXIES': 1})
    def test_without_the_header_the_socket_address_counts(self):
        request = self.factory.get('/', REMOTE_ADDR='172.18.0.5')
        self.assertEqual(client_address(request), '172.18.0.5')


class RequestIDTests(SimpleTestCase):
    """The proxy's id is kept; a browser's id is not."""

    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = RequestIDMiddleware(
            lambda request: HttpResponse()
        )

    def run_with(self, header):
        request = self.factory.get('/', HTTP_X_REQUEST_ID=header)
        response = self.middleware(request)
        return request.id, response['X-Request-ID']

    @override_settings(REQUEST_ID_FROM_PROXY=True)
    def test_the_proxy_id_is_kept(self):
        sent = '0f8fad5b-d9cb-469f-a165-8c2a0a1b2c3d'
        self.assertEqual(self.run_with(sent), (sent, sent))

    @override_settings(REQUEST_ID_FROM_PROXY=False)
    def test_outside_production_a_sent_id_is_ignored(self):
        sent = '0f8fad5bd9cb469fa1658c2a0a1b2c3d'
        request_id, _ = self.run_with(sent)
        self.assertNotEqual(request_id, sent)

    @override_settings(REQUEST_ID_FROM_PROXY=True)
    def test_a_strange_id_is_replaced(self):
        request_id, _ = self.run_with('<script>x</script>')
        self.assertRegex(request_id, r'^[0-9a-f]{32}$')
