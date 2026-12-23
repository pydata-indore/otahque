# Caching (Chapter 57)

What Otahque keeps in Django's cache, where, and why it can
never show a member something that is out of date or not
theirs.

## The caches

Three database caches in PostgreSQL (settings.CACHES),
shared by every process, each with MAX_ENTRIES 100,000.
Since Chapter 58 each chooses how it fails
(config/caches.py):

- default (table otahque_cache): allauth's used two-factor
  codes and sign-in limits. Strict: if it fails, the busy
  page (503), never a sign-in without its records.
- throttles (table otahque_throttles): API throttle counts
  only. Many callers make many keys; in their own table
  they can never push a security record out. Strict.
- pages (table otahque_pages, Chapter 58): the event facts
  fragment and the administrators' report totals.
  Forgiving: a failure is a miss, logged as a warning,
  and the page is made without it.

Over MAX_ENTRIES, a database cache deletes its expired
entries, then a third of the rest in key order, not the
oldest first. Entries are written in the request's
transaction: a rollback removes them too. Inside a
transaction, pages uses a savepoint, so its failure
cannot spoil the request's own work. otahque.E006, a
database check, names a cache whose table is missing.
Chapter 62 moves all three caches to Redis, still kept
apart.

## What is cached

- Event facts (times and place), in facts.html, in pages:
  keyed on the event's id, its version, and the viewer's
  time zone; kept a day. Every change of an event is a new
  version, and "Your time" differs by zone, so it is never
  stale.
- All-events report totals, in events/reports.py, in
  pages: key report:all-events:totals; kept five
  minutes. Numbers only, the same for every administrator;
  the page says when they were counted.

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
- 58: the facts and the totals in pages, which forgives a
  failure; default and throttles strict, with a 503.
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
