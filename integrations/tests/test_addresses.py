"""Which addresses webhooks may go to (Chapter 52)."""
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings

from integrations import addresses
from integrations.tests.helpers import resolving_to

HOOK = 'https://partner.example/hooks/'


class PortTests(SimpleTestCase):
    """A port the URL cannot hold is refused, not raised."""

    def test_an_impossible_port_is_refused(self):
        with self.assertRaises(ValidationError):
            addresses.check('https://library.example:99999/')


class AddressTests(SimpleTestCase):
    """Public addresses only, checked after resolving."""

    def test_a_public_address_is_used_by_number(self):
        with resolving_to('93.184.215.14'):
            target = addresses.check(HOOK)
        self.assertEqual(target.url,
                         'https://93.184.215.14:443/hooks/')
        self.assertEqual((target.host, target.netloc),
                         ('partner.example', 'partner.example'))

    def test_inner_addresses_are_refused(self):
        for ip in ('127.0.0.1', '10.0.0.5', '192.168.1.2',
                   '169.254.169.254', '100.64.0.1', '::1',
                   'fc00::1', '::ffff:10.0.0.1', '224.0.0.1',
                   '0.0.0.0'):
            with self.subTest(ip), resolving_to(ip):
                with self.assertRaises(ValidationError):
                    addresses.check(HOOK)

    def test_one_inner_address_among_public_ones(self):
        with resolving_to('93.184.215.14', '10.0.0.5'):
            with self.assertRaises(ValidationError):
                addresses.check(HOOK)

    def test_http_and_passwords_are_refused(self):
        for url in ('http://partner.example/hooks/',
                    'https://me:pw@partner.example/hooks/',
                    'ftp://partner.example/'):
            with self.subTest(url):
                with resolving_to('93.184.215.14'):
                    with self.assertRaises(ValidationError):
                        addresses.check(url)

    @override_settings(DEBUG=True)
    def test_developing_allows_this_computer_only(self):
        with resolving_to('127.0.0.1'):
            target = addresses.check('http://localhost:8001/')
        self.assertEqual(target.url, 'http://127.0.0.1:8001/')
        with resolving_to('10.0.0.5'):
            with self.assertRaises(ValidationError):
                addresses.check('http://intranet:8001/')
