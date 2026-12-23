# Passwords, sign-in codes, and two factors: design

Status: Drafted in Chapter 29, for review. Not approved.
Chapter 59 changed: Argon2 hashes, mandatory email
verification, encrypted secrets, two factors for staff.

## Passwords

- At least 15 characters (NIST SP 800-63B-4, 3.1.1.2,
  for a password used alone), not like the email or
  name, not a common password, not all digits. No
  other composition rules; no forced periodic change.
- Existing shorter passwords keep working; the rule
  applies whenever a password is chosen, changed,
  reset, or set.
- Change: the browser that changes it stays signed in;
  every other browser is signed out.
- A member with no password (a GitHub sign-up) may set
  one from the account security page, or through a reset.
- Stored with Argon2id since Chapter 59 (Django's
  defaults: 100 MiB, two passes, parallelism 8). Older
  PBKDF2 hashes still work, and Django rewrites each as
  Argon2 at its member's next sign-in.

## Email verification

- Mandatory since Chapter 59, as Chapter 27 decided for
  once emails were really sent (Chapter 43, which missed
  the switch). Members who signed up before kept their
  access: their sign-up address was marked confirmed.
- Sign-up answers the same for a new address and one in
  use; the owner of one in use gets an email instead.

## Reset

- Every address gets the same page. Only a member's
  address gets an email (ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS
  is False); inactive accounts get none.
- The link works once and for one hour
  (PASSWORD_RESET_TIMEOUT). A new password, a new
  address, or a sign-in ends it.
- A reset does not sign the member in (OWASP Forgot
  Password Cheat Sheet); the new password does.

## Notices

- Password changed, set, or reset; email changed;
  two-factor turned on or off: one email each, with
  the IP address, browser, and time.

## Sign-in by code

- An emailed code, eight characters, for ten minutes,
  three tries, only in the browser that asked.
- It proves control of the mailbox, as a reset email
  does: a convenience, not a second factor (NIST
  SP 800-63B-4, 3.1.3.1). Two-factor still applies
  after it.

## Two-factor sign-in

- Optional for members; required for staff since
  Chapter 59 (the staff gate, ADR-011). An authenticator
  app (TOTP, 30-second
  codes) and ten single-use recovery codes. Passkeys
  later, after HTTPS (Chapter 63), as an optional
  extra.
- Turning it on asks for the password again and needs
  a confirmed email address.
- A code is accepted once. allauth remembers used
  codes in the cache; OneUseActivateTOTPForm also
  marks the activation code. It calls the private
  TOTP._mark_code_used(): a test fails if an upgrade
  changes it.

## Known risks

- Since Chapter 59 the authenticator secret, and the
  seed the recovery codes are made from, are encrypted
  with OTAHQUE_ENCRYPTION_KEYS. A copy of the database
  alone no longer gives every member's codes; a copy
  with the key does (docs/runbooks/encryption-keys.md).
- Used codes and rate limits live in the local-memory
  cache, one per process. Before more than one
  process, a shared cache (Chapter 57, Redis in 62).
- A known address may still answer more slowly than an
  unknown one at sign-in; not measured (risk R3).

## Admin

- The admin's sign-in page sends staff to allauth's,
  so limits and two-factor apply. Since Chapter 59 the
  admin opens only after a second factor in the same
  session; docs/design/admin.md.
