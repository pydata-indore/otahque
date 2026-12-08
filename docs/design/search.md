# Searching events

Chapter 56. How the event list finds events by their words,
and the measurements behind the list's query and indexes.

## What search does

- The words come from `?q=` in the address and are never
  saved in the session; a bare `/events/` is unsearched.
- Only published events are searched, within the list's
  own filters (on now, upcoming, past, places left).
- Words are read as a search box reads them
  (`websearch`): `"a phrase"`, `or`, and `-word` to leave
  a word out. Anything else is just words; no text is an
  error.
- Titles weigh more than descriptions and locations (A and
  B). Within each of the list's groups (not yet ended,
  then ended), the best match comes first and start time
  breaks ties. The rank is cover density, which a `-word`
  does not flatten.
- Accents do not matter: `otahque_search` is `simple` with
  `unaccent`, so "cafe" finds "café". `simple` does not
  stem: "meetups" does not find "meetup".
- Whole words only. A Hindi title is found by each whole
  word ("पायथन"), not by part of one (CP-02, recorded
  6 December 2026 in `events/tests/test_search.py`).
- When nothing matches, up to five titles with a word like
  the search are offered as close matches (word
  similarity, `pg_trgm`), outside the filters.
- Matches are marked in titles with `<mark>`, after the
  title is escaped.

## Indexes, and why

Measured on one Windows 11 laptop with PostgreSQL 18 on the
same machine, with `seed_demo --size measure` (20,000
events, about 430,000 places); numbers in Chapter 56 and
`verification/CHAPTER56_QUERY_PLAN.json` in the book.

- The list counted every place before sorting.
  `with_places()` is now a subquery per event, so only the
  shown events are counted. An index on `starts_at` was
  tried first and not used: the list sorts on a computed
  `CASE`, which no index holds.
- The subquery counts rows (`Count('*')`), so PostgreSQL
  answers it from the existing partial unique index
  `registration_one_active` without reading the table. No
  new index for the list.
- `event_search`: GIN on the stored `search` column.
- `event_title_trgm`: GIN `gin_trgm_ops` on `title`, for
  close matches.

Both search indexes are built with
`CREATE INDEX CONCURRENTLY` (migration 0016, not atomic).
Adding the stored column (0015) rewrites the events table
under an exclusive lock; on a large table that is a
maintenance window or a different rollout (Chapter 64).

## Not here

Search across communities (Chapter 68), caching (57),
calendar export and discovery (61). An external search
engine is not needed while PostgreSQL answers in tens of
milliseconds at this size; Chapter 66 load-tests it.
