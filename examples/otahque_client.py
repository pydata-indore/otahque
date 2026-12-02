"""A small client for Otahque's API, with httpx (Chapter 51).

It reads every page of a list, waits when told to, and
retries a read that timed out or met a busy server, a few
times at most. It never retries a write: Otahque has no
Idempotency-Key, so a repeated POST could make two drafts.

    from examples.otahque_client import Otahque
    with Otahque('http://127.0.0.1:8000', token) as api:
        for event in api.events(has_places='true'):
            print(event['title'])
"""
import os
import time

import httpx

# Statuses worth asking again: too many requests, and a
# server or proxy that is busy or briefly down.
RETRY = {429, 502, 503, 504}
# At most 5 seconds to connect, 10 for anything else.
TIMEOUT = httpx.Timeout(10.0, connect=5.0)


def wait_after(answer, attempt):
    """Return the seconds to wait before the next try.

    Retry-After, when the server sends it as seconds; else
    1, 2, 4, ... seconds, never more than 30.
    """
    given = answer.headers.get('Retry-After', '')
    if given.isdigit():
        return int(given)
    return min(2 ** (attempt - 1), 30)


class Otahque:
    """Otahque's API, read and written as a program should."""

    def __init__(self, base_url, token=None, *, tries=4,
                 transport=None, sleep=time.sleep):
        """Open a client; a token is needed for my/events.

        transport and sleep are for tests: httpx's
        MockTransport answers without a server, and a fake
        sleep keeps waiting out of the test run.
        """
        headers = {'Accept': 'application/json'}
        if token:
            headers['Authorization'] = f'Bearer {token}'
        self.http = httpx.Client(
            base_url=base_url, headers=headers,
            timeout=TIMEOUT, transport=transport)
        self.tries = tries
        self.sleep = sleep

    def __enter__(self):
        """Use the client in a with block."""
        return self

    def __exit__(self, *exc):
        """Close its connections at the end of the block."""
        self.http.close()

    def get(self, path, params=None):
        """GET path; retry a timeout, 429, or 502 to 504.

        Gives up after self.tries attempts, raising the last
        error; any other 4xx or 5xx raises at once.
        """
        for attempt in range(1, self.tries + 1):
            last = attempt == self.tries
            try:
                answer = self.http.get(path, params=params)
            except httpx.TimeoutException:
                if last:
                    raise
                self.sleep(min(2 ** (attempt - 1), 30))
                continue
            if answer.status_code in RETRY and not last:
                self.sleep(wait_after(answer, attempt))
                continue
            answer.raise_for_status()
            return answer.json()

    def events(self, **filters):
        """Yield every listed event, following next to the end.

        Filters go in the query string; httpx encodes them,
        so the + of +05:30 is sent as %2B.
        """
        page = self.get('/api/v1/events/', params=filters)
        while True:
            yield from page['results']
            if page['next'] is None:
                return
            page = self.get(page['next'])

    def change(self, event_id, version, **fields):
        """PATCH one of my events, once; never retried."""
        answer = self.http.patch(
            f'/api/v1/my/events/{event_id}/', json=fields,
            headers={'If-Match': f'"v{version}"'})
        answer.raise_for_status()
        return answer.json()


def main():
    """Print upcoming events with places, from OTAHQUE_URL."""
    with Otahque(os.environ['OTAHQUE_URL']) as api:
        for event in api.events(has_places='true'):
            print(event['starts_at'][:10], event['title'])


if __name__ == '__main__':
    main()
