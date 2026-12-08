# Attendance reports

Chapter 55. What each number on the report pages means, who
may see which page, and how small groups are shown. The
queries (`EventQuerySet.with_attendance()` and
`RegistrationQuerySet.came()`, `came_back()`, and
`with_visits()`) and the slow Python reference
(`events/reference.py`) are written from these words, and
the tests check that the two agree.

## Definitions

- Places: active registrations. Cancelled ones are counted
  apart.
- Came: active places with a check-in that was not undone.
- Rate: came divided by places; empty when there are no
  places.
- Cancelled: registrations a member cancelled.
- Imported: places an operator imported (Chapter 41),
  counted in places too.
- Waiting: waitlist entries still waiting.
- Returning: members who came, having come to an event that
  started strictly earlier, among the events the reader may
  see.
- First time: came minus returning.
- Visit: a member's 1st, 2nd, 3rd time coming, in start
  order; events that start together go in id order.

"Returning" and "visit" differ on purpose for events that
start at the same moment: a member who came to both is
returning at neither, but has a 1st and a 2nd visit.

## Who sees what

- Attendance at your events (`/events/reports/`): members
  with `events.change_event`. Their own events, not drafts;
  returning counts only their own events.
- Who came, visit by visit (`/events/reports/visits/`): the
  same members. Names and visit numbers, as on the attendee
  list, for their own events only.
- Attendance across all events (`/events/reports/all/`):
  administrators (`registrations.view_registration`). Every
  event, not drafts; counts and totals, never names.

## Small groups

On the administrators' page, the returning and first-time
counts are shown only when each group has none or at least
5 members. Otherwise both show "fewer than 5", because the
other number and the total would give the small one away.

## Cost

One query for the rows, one for the paginator's count, and
one for the totals, whatever the number of events. Each
count is its own subquery: inside a grouped query, Django
would group by the subqueries too, and PostgreSQL would run
them once per joined row. Chapter 56 measures the query at
20,000 events; Chapter 57 caches the administrators' page.
