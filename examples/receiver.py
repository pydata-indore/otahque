"""A partner's receiver for Otahque's webhooks (Chapter 52).

Run it beside Otahque while developing, with the
endpoint's secret in OTAHQUE_WEBHOOK_SECRET:

    uv run python examples/receiver.py

It listens on http://127.0.0.1:8001/. Each message is
checked with the standardwebhooks library, the code the
specification publishes, so a message it accepts proves
Otahque signs as the specification says.
"""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from standardwebhooks.webhooks import (
    Webhook, WebhookVerificationError,
)


class Receiver:
    """What a partner keeps: ids seen, and newest versions."""

    def __init__(self, secret):
        """Remember the secret; nothing seen yet."""
        self.webhook = Webhook(secret)
        self.seen = set()
        self.versions = {}

    def handle(self, headers, body):
        """Return a status and what happened, for a message.

        A bad signature, or a time more than five minutes off,
        is refused with 400. A message seen before, or older
        than one already applied, is answered 200, so Otahque
        stops sending it, and otherwise ignored.
        """
        try:
            message = self.webhook.verify(body, headers)
        except WebhookVerificationError as error:
            return 400, f'refused: {error}'
        message_id = headers['webhook-id']
        if message_id in self.seen:
            return 200, 'seen before; ignored'
        self.seen.add(message_id)
        # Chapter 53: Send test's message is about no event.
        if message['type'] == 'webhook.test':
            return 200, 'webhook.test: received'
        data = message['data']
        newest = self.versions.get(data['id'], 0)
        if data['version'] <= newest:
            return 200, f'older than version {newest}; ignored'
        self.versions[data['id']] = data['version']
        return 200, (f"{message['type']}: {data['title']}, "
                     f"version {data['version']}")


class Handler(BaseHTTPRequestHandler):
    """Hand each POST to the server's Receiver."""

    def do_POST(self):
        """Read the body as sent; answer; say what happened."""
        size = int(self.headers.get('content-length', 0))
        body = self.rfile.read(size)
        headers = {k.lower(): v for k, v in self.headers.items()}
        status, said = self.server.receiver.handle(headers, body)
        print(said, flush=True)
        self.send_response(status)
        self.end_headers()

    def log_message(self, *args):
        """Print only what handle() says."""


def main():
    """Listen on port 8001 until stopped with Ctrl+C."""
    server = HTTPServer(('127.0.0.1', 8001), Handler)
    server.receiver = Receiver(
        os.environ['OTAHQUE_WEBHOOK_SECRET'])
    print('Listening on http://127.0.0.1:8001/', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
