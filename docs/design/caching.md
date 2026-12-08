# Caching (Chapter 57)

What Otahque keeps in Django's cache, where, and why it can
never show a member something that is out of date or not
theirs.

## The caches

Two database caches in PostgreSQL (settings.CACHES), shared
by every process, each with MAX_ENTRIES 100,000:

- default (table otahque_cache): allauth's used two-factor
  codes and sign-in limits, the event facts fragment, and
  the administrators' report totals.
- throttles (table otahque_throttles): API throttle counts
  only. Many callers make many keys; in their own table
  they can never push a security record out.

Over MAX_ENTRIES, a database cache deletes its expired
entries, then a third of the rest in key order, not the
oldest first. Entries are written in the request's
transaction: a rollback removes them too. Chapter 62
moves both caches to Redis, still kept apart.

## What is cached

- Event facts (times and place), in facts.html: keyed on
  the event's id, its version, and the viewer's time zone;
  kept a day. Every change of an event is a new version,
  and "Your time" differs by zone, so it is never stale.
- All-events report totals, in events/reports.py: key
  report:all-events:totals; kept five minutes. Numbers
  only, the same for every administrator; the page says
  when they were counted.

## What is not cached, on purpose

- Places left: they change with every registration, with
  no new version. They stay live, with Chapter 54's
  updates.
- Event cards on the list: they show places left and
  whether an event is happening now.
- Anything that names or depends on the member, such as
  the registration panel or an organizer's own report.
- API reads: they send no-cache with an ETag (Chapter 47),
  so a client may keep a copy but must ask first, and a
  matching ETag answers 304. cache_page stores nothing
  marked private, no-cache, or no-store.
- Whole pages or the whole site.

## Where the book uses a cache

- 27: allauth sign-in and sign-up limits; local memory.
- 28: sessions compared only; database sessions kept.
- 29: used two-factor codes, reset and code limits; local
  memory.
- 51: API throttle counts; the default cache.
- 57: all of the above, the facts fragment, and the report
  totals; the database, shared, with throttles apart.
- 62: everything above, in Redis.
- 67-68: keys per community, with a prefix.

Not Django's cache, though named alike: the browser cache,
a QuerySet's results, HTTP cache headers, and the Channels
layer (Chapter 54).

## Measured (one Windows 11 laptop, otahque_measure)

The all-events report took about ten seconds before
Chapter 57, nearly all in the "returning" total over
20,000 events; with the totals cached it takes about a
second until they expire. The first request after expiry
still waits: a revisit for Chapter 66's load test.
