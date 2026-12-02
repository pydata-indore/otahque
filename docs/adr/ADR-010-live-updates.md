# ADR-010: Live updates on open pages

## Status

Proposed, December 2026 (Chapter 54). The choices follow
the user's decisions of 1 December 2026 (D54.1-D54.3,
N54.4-N54.6); this record is not yet reviewed or accepted.

## Context

Places left, announcements on the day, and the door's
count change while people are looking at them. A page
that shows "3 places left" when there are none sends
members to a refusal; two organizers at one door cannot
see each other's check-ins. Each update must reach only
the people allowed to see it, and stop when that changes.

## Options

- A: WebSockets with Django Channels, on the ASGI server
  of Chapter 53, with htmx polling as a fallback.
- B: server-sent events from an async streaming view;
  one-way, and simpler, but each needs its own way to
  hear about changes from other requests.
- C: polling only, every 30 seconds.

## Decision

A, in the live app: one consumer per open event page,
four kinds of group (public, holders, organizers, and
one per member), messages sent after commit from the
model methods, and the in-memory channel layer until
Chapter 62 runs Redis. Channels 4.3.2 does not yet
declare Django 6.1; the suite passes with it, and it is
checked again at its next release or at Chapter 62.

## Consequences

- Access is checked on connect and again whenever a
  member's place or role changes; signing out closes the
  socket.
- A WebSocket must come from one of `ALLOWED_HOSTS`;
  scripts use the API instead.
- One process only until Redis: two `runserver`s do not
  hear each other.
- Chapter 59's CSP allows `connect-src` for the site's
  own `ws:` and `wss:` addresses.
- Revisit if the 300-page target (docs/design/live.md)
  is not met at Chapter 66.
