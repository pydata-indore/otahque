"""Chapter 67: 300 open event pages hear of one new place.

Opens the live-update WebSockets, takes one place, and times
how long each connection takes to hear of it. Run prepare.py
first, so that load.json names a fresh event.
"""
import asyncio
import json
import ssl
import sys
import time
from pathlib import Path

import requests
import urllib3
import websockets

urllib3.disable_warnings()

HOST = 'localhost:8443'
DATA = json.loads(
    (Path(__file__).parent / 'load.json').read_text())
EVENT = DATA['event']


def take_a_place():
    """Register the first member; say if it worked."""
    http = requests.Session()
    http.cookies.set('sessionid', DATA['sessions'][0])
    url = f'https://{HOST}/events/{EVENT}/'
    http.get(url, verify=False)
    headers = {
        'X-CSRFToken': http.cookies['csrftoken'],
        'Origin': f'https://{HOST}', 'HX-Request': 'true',
    }
    reply = http.post(url + 'register/', headers=headers,
                      verify=False)
    return 'You have a place.' in reply.text


async def main(pages):
    """Open the pages, take a place, and time the news."""
    context = ssl._create_unverified_context()
    address = f'wss://{HOST}/ws/events/{EVENT}/'
    opened = await asyncio.gather(*[
        websockets.connect(
            address, ssl=context, origin=f'https://{HOST}',
            open_timeout=60)
        for _ in range(pages)], return_exceptions=True)
    live = [c for c in opened if not isinstance(c, Exception)]
    print('connected', len(live), 'of', pages)
    await asyncio.sleep(2)

    async def hear(connection):
        """Return the seconds until one page heard."""
        try:
            await asyncio.wait_for(connection.recv(), 30)
        except Exception:
            return None
        return time.monotonic() - started

    started = time.monotonic()
    waits = [asyncio.create_task(hear(c)) for c in live]
    placed = await asyncio.to_thread(take_a_place)
    heard = sorted(t for t in await asyncio.gather(*waits) if t)
    print('place taken', placed, '| heard', len(heard))
    if heard:
        print(f'first {heard[0]:.2f}s  last {heard[-1]:.2f}s')
    for connection in live:
        await connection.close()


if __name__ == '__main__':
    asyncio.run(main(int(sys.argv[1]) if sys.argv[1:] else 300))
