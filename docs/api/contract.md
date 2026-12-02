# Otahque API contract, version 1

Chapter 47. What Otahque promises programs that read its
events, and, later, organizers' programs that change them.
The machine-readable copy is `docs/api/openapi.yaml`.

## Who it serves

- Partner sites and calendars: read published and
  cancelled events, signed out, from a server or from a
  page's script on another site.
- Organizers' programs, by a person or an AI agent acting
  for them: create, change, publish, cancel, and delete
  their own events, with a token, never more than the
  organizer may do on the site (Chapters 48 to 50).
- Not served: members registering through the API; member
  or attendee data of any kind.

## Addresses

Every address starts with `/api/v1/` and ends with `/`.

| Method | Address | Answer |
|---|---|---|
| GET | `/api/v1/events/` | Events not yet ended |
| GET | `/api/v1/events/{id}/` | One event |
| GET | `/api/v1/openapi.yaml` | This contract, in OpenAPI |

The list holds published and cancelled events whose end
is still to come, soonest start first, as `{"results":
[...]}`. Until paging arrives (Chapter 51), it holds them
all. A draft is never listed, and its id answers 404, the
same as an id that does not exist.

## An event

| Field | Type | Notes |
|---|---|---|
| id | integer | Never reused |
| title | string | |
| description | string | May be empty |
| starts_at, ends_at | string | ISO 8601, UTC, ends in Z |
| timezone | string | The venue's zone, as Asia/Kolkata |
| location | string | |
| status | string | published or cancelled |
| capacity | integer | |
| places_left | integer | When read; never below 0 |
| registration_opens_at | string or null | UTC |
| registration_closes_at | string or null | UTC |
| cancellation_deadline | string or null | UTC |
| organizers | list of strings | Current organizers' names |
| cover | string or null | Full address of the cover picture |
| url | string | Full address of the event's page |

Show times in `timezone` for people at the venue.

## Errors

Every error is a problem-details body (RFC 9457), with the
type `application/problem+json`:

```json
{"type": "about:blank", "title": "Not Found",
 "status": 404, "detail": "No published event has this id."}
```

| Status | When |
|---|---|
| 404 | No such event or address |
| 405 | A method the address does not answer; see `Allow` |
| 406 | `Accept` rules out `application/json` |

Read `status` and `type`; `detail` is for people and may
change.

## Caching

Each answer carries a strong `ETag`, a hash of its body,
and `Cache-Control: no-cache`: keep a copy, but ask before
using it. Send the tag back as `If-None-Match`; if nothing
in the answer changed, including places left, the status,
and the organizers, the answer is 304 with no body. There
is no `Last-Modified`: Otahque does not record when an
event last changed.

## Browsers on other sites

Any site's script may read the public addresses
(`Access-Control-Allow-Origin: *`), without cookies, and
may read the `ETag` and send it back in `If-None-Match`.
Organizer addresses send no such
headers, so no other site's page can use them.

## Changes

Within `/api/v1/`, fields and addresses are only added,
never renamed, retyped, or removed; programs must ignore
fields they do not know. A change that would break a
program goes into `/api/v2/`, and `/api/v1/` keeps working
for at least six months after it, with the date announced
on the developers page.

## Writes (planned, Chapters 48 and 49)

The organizer's own events live at `/api/v1/my/events/`.

| Method | Address | Does |
|---|---|---|
| GET | `my/events/` | My events, drafts included |
| POST | `my/events/` | Create a draft |
| GET | `my/events/{id}/` | One of my events |
| PATCH | `my/events/{id}/` | Change its details |
| POST | `my/events/{id}/publish/` | Publish a draft |
| POST | `my/events/{id}/cancel/` | Cancel a published event |
| DELETE | `my/events/{id}/` | Delete a draft |

- An organizer's event carries `ETag: "v{version}"`. A
  PATCH must send it back as `If-Match`: without it, 428
  Precondition Required; with an old one, 412 Precondition
  Failed, and nothing is saved.
- Times must carry an offset (`Z` or `+05:30`); a time
  without one is refused, never guessed.
- `?dry_run=true` on any write checks it and says what it
  would do, and saves nothing.
- Fields that may not be set (`status`, `version`,
  `organizers`) are refused by name, not ignored.
- Every write goes through the same rules and records as
  the site's pages.
