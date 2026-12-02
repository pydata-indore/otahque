# ADR-008: Personal access tokens for programs

## Status

Proposed, December 2026 (Chapter 50). The choices follow
the user's decisions of 30 November 2026 (D50.1, D50.2,
N50.5-N50.8); this record is not yet reviewed or accepted.

## Context

Since Chapter 48 an organizer's events can be changed
through /api/v1/my/events/, with the site's session only.
A script or an AI agent cannot hold a session or a CSRF
token, and must never hold a password. Its credential
must be easy to revoke, limited to what the program
needs, kept out of logs and addresses, and traceable in
the audit trail.

## Options

- A: Otahque's own tokens: otq_, an id, and a secret;
  the secret stored as SHA-256; scopes, expiry,
  revocation, and last use.
- B: DRF's TokenAuthentication: one plain-text key per
  member in the database, no expiry, no scopes.
- C: django-rest-knox 6.0.0: hashed, expiring tokens
  that support Django 6.1, released ten days earlier,
  without scopes.
- D: an OAuth 2 server: a protocol for third-party
  applications, more than one community needs.

## Decision

A, in the api app.

- Only organizers make or revoke tokens, on the API
  tokens page, after giving the password again; at most
  five active; each expires in 7, 30, or 90 days (90 by
  default).
- Scopes: read (list, read), write (create, change),
  publish (publish, cancel), delete (delete a draft). A
  session has all four. A token never does more than its
  owner may do now: each request still asks the event.
- BearerAuthentication runs first, so missing or bad
  credentials get 401 with WWW-Authenticate: Bearer; a
  signed-in member who may not act gets 403.
- A token in the address (token or access_token) is
  refused with 400 and never checked: error reports and
  server logs keep addresses, not the header.
- Each audit record names the token used, through a
  context variable that record() reads; no model method
  changes.

## Consequences

- A leaked token is found by its otq_ prefix, revoked on
  the page, and traced through the audit trail.
- The secret is shown once; a lost token is replaced,
  never recovered.
- Programs other than the organizer's own (partners
  acting for many members) are not served. Revisit if
  that need appears: OAuth 2 then, option D.
- Throttling per token: Chapter 51.
