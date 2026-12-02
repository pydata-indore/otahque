# Live updates

Status: Drafted in Chapter 54, for review. Not approved.
Decision: ADR-010.

## What goes live, and to whom

- `event.<id>.public`: anyone who may see the event
  hears the places left, as counts.
- `event.<id>.holders`: members holding a place hear new
  announcements.
- `event.<id>.organizers`: those who may check people in
  hear the door's count.
- `member.<id>`: the signed-in member hears that their
  access changed, or that they signed out.

Messages are sent after the change commits, from the
model methods: `register()` (a waitlist promotion
included), a place's `cancel()`, `Event.edit()` (admin
edits included), `cancel_by()`, `announce()`, check-in
and its undo, and organizer assignments. No message names
a member.

## Fallback

If the WebSocket fails, the page says "Updating every
30 s" and htmx polls the places and the door's count
every 30 seconds. Announcements still arrive by email.

## Capacity target (an assumption, not a measurement)

One event page open in up to 300 browsers at once, on
one server process. A community report of about 200
connections on a small server is an anecdote, not
evidence. Chapter 66 measures it.

## Topology, now and at Chapter 62

Now: one process, Daphne's `runserver`, and the
in-memory channel layer, which reaches only consumers in
the same process; a second process does not hear the
first's messages.

Chapter 62: more than one server process, all using a
Redis channel layer (`channels_redis`), behind a proxy
that passes WebSocket upgrades through.
