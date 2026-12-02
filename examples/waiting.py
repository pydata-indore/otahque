"""Waiting for a slow partner, sync and async (Chapter 53).

Not part of Otahque: a whole Django project in one file,
with two views that each call a partner who takes two
seconds to answer. Run each command in its own terminal:

    uv run python examples/waiting.py partner
    uv run python examples/waiting.py serve
    uv run python examples/waiting.py measure sync 60

partner plays the slow partner on port 8009. serve runs
Daphne's runserver on port 8002. measure sends N requests
at once to the sync or the async view, and prints how long
they took in all, and the most threads the server used.
"""
import asyncio
import sys
import threading
import time

import httpx
from django.conf import settings
from django.core.asgi import get_asgi_application
from django.http import HttpResponse
from django.urls import path

PARTNER = 'http://127.0.0.1:8009/'
SERVER = 'http://127.0.0.1:8002/'

settings.configure(
    DEBUG=False,
    ALLOWED_HOSTS=['127.0.0.1'],
    ROOT_URLCONF=__name__,
    SECRET_KEY='only-for-this-example',
    INSTALLED_APPS=['daphne'],
    ASGI_APPLICATION=f'{__name__}.application',
)


def answered(status):
    """Return the partner's status and the threads alive."""
    threads = threading.active_count()
    return HttpResponse(f'{status} {threads}\n')


def wait_sync(request):
    """Call the partner with httpx.Client: a thread waits."""
    with httpx.Client(timeout=15) as client:
        answer = client.get(PARTNER)
    return answered(answer.status_code)


async def wait_async(request):
    """Call the partner with httpx.AsyncClient, as Send test."""
    async with httpx.AsyncClient(timeout=15) as client:
        answer = await client.get(PARTNER)
    return answered(answer.status_code)


urlpatterns = [path('sync/', wait_sync),
               path('async/', wait_async)]
application = get_asgi_application()


async def partner():
    """Answer every request on port 8009 after 2 seconds."""
    async def answer(reader, writer):
        await reader.readuntil(b'\r\n\r\n')
        await asyncio.sleep(2)
        writer.write(b'HTTP/1.1 200 OK\r\n'
                     b'content-length: 3\r\n'
                     b'connection: close\r\n\r\nok\n')
        await writer.drain()
        writer.close()
    server = await asyncio.start_server(
        answer, '127.0.0.1', 8009, backlog=1000)
    async with server:
        await server.serve_forever()


async def measure(kind, count):
    """Send count requests at once to one view; report."""
    limits = httpx.Limits(max_connections=None)
    async with httpx.AsyncClient(timeout=60,
                                 limits=limits) as client:
        started = time.perf_counter()
        answers = await asyncio.gather(*[
            client.get(f'{SERVER}{kind}/')
            for _ in range(count)])
        took = time.perf_counter() - started
    threads = max(int(a.text.split()[1]) for a in answers)
    print(f'{count} {kind} calls: {took:.1f} s, '
          f'at most {threads} threads')


if __name__ == '__main__':
    command = sys.argv[1]
    if command == 'partner':
        asyncio.run(partner())
    elif command == 'serve':
        from django.core.management import (
            execute_from_command_line,
        )
        execute_from_command_line(
            [sys.argv[0], 'runserver', '8002', '--noreload'])
    else:
        asyncio.run(measure(sys.argv[2], int(sys.argv[3])))
