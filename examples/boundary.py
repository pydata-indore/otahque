"""Async code meets the ORM (Chapter 53).

Not part of Otahque: run it once to see the boundary.

    uv run python examples/boundary.py

It counts events three ways from inside a coroutine: the
plain sync query, which Django refuses, then the async
query, then the sync query handed to a thread.
"""
import asyncio
import os
import sys
import textwrap
from pathlib import Path

import django
from asgiref.sync import sync_to_async
from django.core.exceptions import SynchronousOnlyOperation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                      'config.settings.local')
django.setup()

from events.models import Event  # noqa: E402


async def main():
    """Try each way and print what happens."""
    try:
        Event.objects.count()
    except SynchronousOnlyOperation as error:
        print('count():', type(error).__name__)
        print(textwrap.fill(str(error), 60,
                            initial_indent='  ',
                            subsequent_indent='  '))
    print('acount():', await Event.objects.acount())
    count = sync_to_async(Event.objects.count)
    print('sync_to_async(count)():', await count())


asyncio.run(main())
