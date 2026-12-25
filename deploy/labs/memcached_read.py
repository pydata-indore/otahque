# Chapter 63 Memcached lab, after the restart: the same key.
from pymemcache.client.base import Client

client = Client(("memcached", 11211))
print("after restart:", client.get("otahque:announcement"))
