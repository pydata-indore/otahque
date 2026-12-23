# ADR-009: Webhooks to partners

## Status

Proposed, December 2026 (Chapter 52). The choices follow
the user's decisions of 30 November 2026 (D52.1-D52.5,
N52.6-N52.9); this record is not yet reviewed or accepted.

## Context

Partners such as a library's site copy Otahque's events
and poll for changes, so a cancellation can show on their
site for hours. They want to be told. A message must be
provably from Otahque, delivered again when their server
is down, recognisable when it comes twice, and must never
let an address someone typed make Otahque call into its
own network.

## Options

- A: outbound webhooks in the Standard Webhooks format,
  signed with HMAC-SHA256, queued after commit, retried
  over about 17 hours, to checked public addresses.
- B: a custom header and format of our own.
- C: no push: partners poll the paged list (Chapter 51).

## Decision

A, in the integrations app.

- Administrators manage endpoints on the Webhooks page;
  organizers do not.
- The body is the public event, plus its version, in the
  type/timestamp/data shape; published and cancelled
  events only; no member data.
- Otahque signs with its own few lines of hmac; tests
  verify with the specification's standardwebhooks
  library, so the two are proved to agree.
- One WebhookDelivery per message and endpoint, written in
  the change's transaction by edit(), publish_by(), and
  cancel_by(), and sent by a task after commit; dry runs
  send nothing. Admin edits go through edit() too.
- 2xx is success; 3xx and other codes fail; 410 turns the
  endpoint off, as do 20 failed messages in a row;
  Retry-After is honoured; 15-second timeout.
- https:// only outside development. The name is resolved
  at save and at each send; any private, loopback,
  link-local, shared, reserved, multicast, or IPv4-mapped
  inner address refuses it. The send connects to the
  checked address, with the name kept for the Host header
  and TLS, and follows no redirects.

## Consequences

- The secret is stored as written: signing needs it.
  Anyone who reads the table can sign as Otahque until the
  secret is rotated. Chapter 59 encrypts two-factor
  secrets; it encrypts these too (user decision).
- Delivery is at least once: receivers must ignore a
  webhook-id they have seen.
- The address checks cannot see a proxy's or a cloud's own
  rules; Chapter 64 adds an outbound proxy that allows
  only public addresses, as the specification and OWASP
  advise.
- A slow partner holds a worker for up to 15 seconds per
  try.

## Update, Chapter 59

The first consequence above is superseded by ADR-011:
webhook secrets are stored encrypted with
OTAHQUE_ENCRYPTION_KEYS, in a column widened to 200, and
rotate_encryption_key moves them to a new key. Reading the
table no longer gives the secrets; the table with the key
still does.
