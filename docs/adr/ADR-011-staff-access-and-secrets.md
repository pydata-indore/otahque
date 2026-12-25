# ADR-011: Staff access and stored secrets

## Status

Proposed, December 2026 (Chapter 59). The choices follow
the user's decisions of 10 December 2026 (D59.5, N59.6,
N59.8, N59.9, D59.6, N59.10); this record is not yet
reviewed or accepted. It supersedes the stored-secret
consequence of ADR-009.

## Context

The admin can change every member's access. Before
Chapter 59 a staff member signed in with a password only
could open 22 of its 27 pages: two-factor sign-in was
optional (Chapter 29). The secrets Otahque must read back,
authenticator secrets and webhook secrets, were stored as
plain text, so any copy of the database gave them away.

## Options

- Staff: A an admin site that also asks for a second
  factor in this session, with a page that says how;
  B the same, telling staff to sign out and in again;
  C a middleware on every staff request.
- Secrets: A MultiFernet with keys from the environment,
  an encrypted model field for webhooks, and a rotation
  command; B one key, no rotation; C leave them plain.

## Decision

A and A.

- OtahqueAdminSite.has_permission also asks for an
  authenticator and an 'mfa' entry in allauth's records
  for this session. Its login() sends staff who fail to
  accounts:two_factor_required: set one up, or confirm
  with a code (allauth's mfa_reauthenticate).
- Users, groups, and organizer assignments ask for the
  password again before their forms open.
- Staff need a verified email to set up two-factor:
  otahque.W007 names those without; verify_staff_email
  gives one.
- OTAHQUE_ENCRYPTION_KEYS: the first key encrypts, all
  decrypt. accounts.adapter.MFAAdapter encrypts allauth's
  secrets; config.fields.EncryptedCharField stores webhook
  secrets; rotate_encryption_key moves rows to the first
  key.

## Consequences

- One more query on each admin page, kept to one per
  request.
- A lost key cannot be recovered: members set up
  two-factor again and webhook secrets are rotated
  (docs/runbooks/encryption-keys.md).
- The key must be set before migrate on every host, and
  migrations run before the new code serves (Chapter 65
  orders the rollout).
- dumpdata writes webhook secrets in plain text; a dump is
  a secret. Encrypted fields cannot be filtered on.
- Members' two-factor stays optional; passkeys (64) must
  count as the gate's second factor when added.
- Not covered: the server's own disk, the .env file, and
  backups (63-65); alerts on gate refusals (66).
