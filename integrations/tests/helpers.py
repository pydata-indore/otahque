"""What the integrations tests share (Chapter 52).

Not a test module: its name does not start with "test".
"""
import ipaddress
from unittest import mock

from config.helpers import in_group
from integrations.models import EVENT_KINDS, WebhookEndpoint

# A public address, as a partner's name might resolve to.
PUBLIC = ipaddress.ip_address('93.184.215.14')


def resolving_to(*ips):
    """Patch name lookups to answer ips, in a with block."""
    return mock.patch(
        'integrations.addresses.resolve',
        return_value=[ipaddress.ip_address(ip) for ip in ips])


def endpoint(**changes):
    """Save the library's endpoint, wanting every kind."""
    admin = in_group(f'admin{WebhookEndpoint.objects.count()}'
                     '@example.org', 'Administrators')
    fields = {'url': 'https://library.example/hooks/',
              'description': 'Library', 'kinds': EVENT_KINDS,
              'created_by': admin}
    return WebhookEndpoint.objects.create(**(fields | changes))
