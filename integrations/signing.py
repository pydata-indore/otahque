"""Signing webhooks, as Standard Webhooks v1 describes."""
# The receiver recomputes the signature with the shared
# secret; a match proves the message came from Otahque and
# was not changed. The id and time are signed with the body,
# so an old message cannot be sent again as new.
import base64
import hashlib
import hmac


def sign(secret, message_id, timestamp, body):
    """Return one signature: v1, then HMAC-SHA256 in base64.

    What is signed is "id.timestamp.body", the body exactly
    as sent, byte for byte.
    """
    key = base64.b64decode(secret.removeprefix('whsec_'))
    signed = f'{message_id}.{timestamp}.{body}'.encode()
    digest = hmac.new(key, signed, hashlib.sha256).digest()
    return 'v1,' + base64.b64encode(digest).decode()


def headers(endpoint, delivery, timestamp):
    """Return the headers for one attempt at a delivery.

    During a rotation both secrets sign, separated by a
    space, so receivers with either secret accept it.
    """
    signatures = [sign(secret, delivery.message_id,
                       timestamp, delivery.body)
                  for secret in endpoint.secrets_now()]
    return {
        'webhook-id': delivery.message_id,
        'webhook-timestamp': str(timestamp),
        'webhook-signature': ' '.join(signatures),
        'content-type': 'application/json',
        'user-agent': 'Otahque-Webhooks/1.0',
    }
