# Otahque API contract, version 1

Chapter 47. What Otahque promises programs that read its
events, and, later, organizers' programs that change them.
The machine-readable copy is `docs/api/openapi.yaml`,
made from the code since Chapter 49:
`uv run python manage.py spectacular --file
docs/api/openapi.yaml`.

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
is still to come, soonest start first. A draft is never
listed, and its id answers 404, the same as an id that
does not exist.

## Pages and filters (Chapter 51)

Both lists come twenty events a page, as `{"next": ...,
"previous": ..., "results": [...]}`. `next` and
`previous` are full addresses, or null at either end;
follow them as they are. Their `cursor` is opaque: it
marks where a page ended, so an event added or removed
meanwhile never repeats or skips one. A cursor that is
not one of ours is 404.

The public list takes four filters, all optional:

| Parameter | Value |
|---|---|
| `starts_after` | A time with its offset; at or after it |
| `starts_before` | A time with its offset; before it |
| `has_places` | `true` or `false` |
| `status` | `published` or `cancelled` |

In an address, write the `+` of an offset as `%2B`
(`09:00%2B05:30`), or give the time in UTC with `Z`: a
plain `+` arrives as a space, and is refused with a 422
that says so. Any bad value is a 422 pointing at its
parameter, such as `#/starts_after`.

## Limits (Chapter 51)

Each kind of caller may make a number of requests a
minute: visitors 60 (counted by address), members 120,
and each token 60 reads and 20 writes. These are first
assumptions, to be revisited with real use. Over a limit,
the answer is 429 with `Retry-After`, the seconds to
wait. Limits slow a runaway program; they do not stop an
attack.

## An event

| Field | Type | Notes |
|---|---|---|
| id | integer | Never reused |
| title | string | |
| description | string | May be empty |
| starts_at, ends_at | string | ISO 8601, UTC, ends in Z |
| timezone | string | The venue's zone, as Asia/Kolkata |
| location | string | |
| format | string | in_person, online, or hybrid |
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
| 400 | A token in the address; revoke it |
| 401 | No credentials, or a bad token |
| 403 | Signed in but not allowed, or a missing scope |
| 404 | No such event or address |
| 405 | A method the address does not answer; see `Allow` |
| 406 | `Accept` rules out `application/json` |
| 412 | `If-Match` names an old version |
| 422 | Invalid fields; see `errors` |
| 428 | A write without `If-Match` |
| 429 | Too many requests; wait `Retry-After` seconds |

Read `status` and `type`; `detail` is for people and may
change. A 422 has the type `/developers/#invalid` and an
`errors` list, one item per problem, each with a JSON
Pointer to the field it is about:

```json
{"type": "https://otahque.tech/developers/#invalid",
 "title": "Invalid fields", "status": 422,
 "detail": "Some fields are invalid; see errors.",
 "errors": [{"pointer": "#/capacity",
             "detail": "Capacity must be more than 0."}]}
```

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

## The organizer's own events

The organizer's own events live at `/api/v1/my/events/`,
for members signed in who organize them: with the site's
session since Chapter 48, with a token from Chapter 50.
Members who organize nothing get 403 from the list.

A program sends a personal access token, made on the API
tokens page, in a header (Chapter 50):

    Authorization: Bearer otq_...

Never in the address: `?token=` and `?access_token=` are
refused with 400. Missing or bad credentials get 401 with
`WWW-Authenticate: Bearer`. A token carries scopes, and
each action needs one: `read` to list and read, `write`
to create and change, `publish` to publish and cancel,
`delete` to delete a draft; without it, 403. A token
never does more than its owner may do now, and every
change it makes is recorded with its name.

| Method | Address | Does |
|---|---|---|
| GET | `my/events/` | My events, drafts included |
| POST | `my/events/` | Create a draft; 201 |
| GET | `my/events/{id}/` | One of my events |
| PATCH | `my/events/{id}/` | Change its details |
| POST | `my/events/{id}/publish/` | Publish a draft |
| POST | `my/events/{id}/cancel/` | Cancel a published event |
| DELETE | `my/events/{id}/` | Delete a draft |

- An organizer's event shows `id`, `status`, `url`, and
  the fields it may change: `title`, `description`,
  `starts_at`, `ends_at`, `timezone`, `location`,
  `format` (in_person when not sent), `capacity`,
  `registration_opens_at`, `registration_closes_at`,
  `cancellation_deadline`.
- It carries `ETag: "v{version}"`: every edit, publish,
  and cancel is a new version. A PATCH must send it back
  as `If-Match`: without it, 428 Precondition Required;
  with an old one, 412 Precondition Failed, and nothing
  is saved.
- A new `timezone` must come with `starts_at` and
  `ends_at` in the same PATCH.
- Times must carry an offset (`Z` or `+05:30`); a time
  without one is refused, never guessed.
- `?dry_run=true` on any write checks it and says what it
  would do, and saves nothing: `{"dry_run": true,
  "event": {...}, "effects": {"changed": [...],
  "promoted": 1, "emails": 3}}` (a new draft has no
  effects, and its `id` is null). Publish and cancel
  report `{"emails": n}`, the members a cancel tells;
  DELETE reports `{"deleted": id}`.
- Publish refuses a draft that is not ready, and DELETE
  anything but a draft, with 422 and the reasons.
- Fields that may not be set (`status`, `version`,
  `organizers`) are refused by name, not ignored.
- Every write goes through the same rules and records as
  the site's pages.

## Webhooks (Chapter 52)

A partner can be told when an event changes, instead of
asking every few minutes. An Otahque administrator adds
the partner's https:// address on the Webhooks page and
gives them its secret. Otahque then sends a POST for each
of these, after the change is saved:

| type | When |
|---|---|
| `event.published` | A draft is published |
| `event.changed` | A published or cancelled event is edited |
| `event.cancelled` | A published event is cancelled |
| `webhook.test` | An administrator presses Send test |

A `webhook.test` message (Chapter 53) is sent once, never
retried, and its `data` holds only `message`; answer it
2xx and change nothing.

The body follows Standard Webhooks: `{"type": ...,
"timestamp": ..., "data": {...}}`. `data` is the event as
`GET /api/v1/events/{id}/` shows it, plus `version`.
Messages may arrive late, out of order, or more than
once: keep the highest `version` seen for each event, and
ignore the rest. Drafts and members are never sent.

Each message has three headers: `webhook-id` (the same on
every retry), `webhook-timestamp` (seconds since 1970),
and `webhook-signature`: `v1,` and the base64
HMAC-SHA256 of `id.timestamp.body` with the secret.
Verify it on the body exactly as received, and refuse a
timestamp more than five minutes away. While a secret is
being replaced, two signatures come, separated by a
space; either may match.

Answer 2xx quickly. Anything else, a redirect included,
or no answer within 15 seconds, is retried after 5
seconds, 5 and 30 minutes, then 2, 5, and 10 hours: seven
tries in all. 410 Gone turns the address off; so do 20
messages in a row that fail every try.
