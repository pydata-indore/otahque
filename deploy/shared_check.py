"""Two-container checks for Chapter 63, Step 9.

Run inside a web container. Each mode is one check:
  cache-set VALUE   store VALUE in the shared cache
  cache-get         print the value in the shared cache
  receive           wait for one channel message, print it
  send TEXT         send TEXT to the channel that receive set up
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                      'config.settings.production')

import django  # noqa: E402

django.setup()

from asgiref.sync import async_to_sync  # noqa: E402
from channels.layers import get_channel_layer  # noqa: E402
from django.core.cache import caches  # noqa: E402

KEY = 'step9-channel'


def main(mode, arg=None):
    cache = caches['default']
    layer = get_channel_layer()
    if mode == 'cache-set':
        cache.set('step9', arg, 120)
        print('stored')
    elif mode == 'cache-get':
        print(cache.get('step9'))
    elif mode == 'receive':
        async def wait():
            name = await layer.new_channel()
            cache.set(KEY, name, 120)
            print('waiting on', name.split('!')[0], flush=True)
            msg = await asyncio.wait_for(layer.receive(name), 60)
            print('received', msg['text'])
        async_to_sync(wait)()
    elif mode == 'send':
        name = cache.get(KEY)
        message = {'type': 'ping', 'text': arg}
        async_to_sync(layer.send)(name, message)
        print('sent')


if __name__ == '__main__':
    main(*sys.argv[1:])
