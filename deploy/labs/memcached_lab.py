# Chapter 63 Memcached lab: what a cache loses when it restarts.
# Run from the lab container (see the chapter); it talks to the
# memcached service on the Compose network.
from pymemcache.client.base import Client

client = Client(("memcached", 11211))
client.set("otahque:announcement", "Doors open at 18:00",
           expire=0)
print("before restart:", client.get("otahque:announcement"))
