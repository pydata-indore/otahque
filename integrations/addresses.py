"""Which addresses Otahque may send webhooks to (Chapter 52)."""
# A webhook makes Otahque's server call an address someone
# typed in. Unchecked, that someone could point it at the
# server's own network: a database, a cloud's metadata
# service, an admin page on localhost. This is server-side
# request forgery (SSRF). Every address is checked when it
# is saved and again before each send, after the name is
# resolved, and the send connects to the address checked.
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError


@dataclass
class Target:
    """Where to connect, and the name to say we called.

    url has the checked address in place of the name; the
    name goes in the Host header (netloc) and in TLS, so the
    certificate is still checked against it.
    """

    url: str
    host: str
    netloc: str


def resolve(host, port):
    """Return every address host has, as ip_address objects."""
    found = socket.getaddrinfo(host, port,
                               type=socket.SOCK_STREAM)
    return [ipaddress.ip_address(info[4][0]) for info in found]


def allowed(ip):
    """Return whether Otahque may connect to ip.

    Only public unicast addresses: no private, loopback,
    link-local, shared, reserved, or multicast ones. An
    IPv6 address that carries an IPv4 one is judged by it.
    While developing, loopback is allowed, for a receiver
    on this computer.
    """
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if settings.DEBUG and ip.is_loopback:
        return True
    return ip.is_global and not ip.is_multicast


def check(url):
    """Return the Target for url, or raise ValidationError."""
    parts = urlsplit(url)
    schemes = ['https'] + (['http'] if settings.DEBUG else [])
    if parts.scheme not in schemes:
        raise ValidationError('Use an https:// address.')
    if parts.username or parts.password:
        raise ValidationError(
            'Put no name or password in the address.')
    host = parts.hostname
    if not host:
        raise ValidationError('The address has no host.')
    try:
        port = parts.port or (443 if parts.scheme == 'https'
                              else 80)
    except ValueError:
        raise ValidationError(
            'The address has a port that cannot be.') from None
    try:
        ips = resolve(host, port)
    except (OSError, UnicodeError):
        raise ValidationError(
            f'{host} could not be found.') from None
    refused = [str(ip) for ip in ips if not allowed(ip)]
    if refused or not ips:
        raise ValidationError(
            f'{host} leads to an address Otahque may not '
            f'call: {", ".join(refused)}.')
    ip = ips[0]
    shown = f'[{ip}]' if ip.version == 6 else str(ip)
    to_ip = parts._replace(netloc=f'{shown}:{port}')
    return Target(to_ip.geturl(), host, parts.netloc)
