# Otahque against ASVS 5.0.0

Status: Drafted in Chapter 59, for review. Not approved.
Standard: OWASP Application Security Verification
Standard 5.0.0 (30 May 2025). IDs are v5.0.0-x.y.z,
written x.y.z below.
Scope: every Level 1 row (70); the Level 2 rows of V6
(authentication), V7 (sessions), and V8 (authorization);
and the other Level 2 rows this chapter changes. This is
a self-assessment, not a certification. Level 1 is
reached only when every L1 row is Met or Not applicable.

Each row: ID, level, state. Then the control, with the
chapter that added it, and the test that proves it.

States:
- Met: a control and a test.
- Partly: a control with a stated gap.
- Not verified: a control, no test of ours yet.
- Not met: no control yet; see risk-register.md.
- Planned: the chapter named adds the control.
- Not applicable: the reason is given.

## V1 Encoding and sanitization

- 1.2.1 L1 Met. Template auto-escaping; the one filter
  that adds HTML, marked, escapes first (56).
  Test: test_list_escapes_title, test_search.
- 1.2.2 L1 Not verified. url tag and reverse() encode
  each part; query strings come from urlencode.
- 1.2.3 L1 Not verified. JSON only from DRF and
  JsonResponse; no data written into scripts.
- 1.2.4 L1 Met. The ORM; the one raw statement,
  SET LOCAL lock_timeout, takes a parameter (60).
  Test: test_quotes_in_words_are_only_words.
- 1.2.5 L1 Met. No shell commands run anywhere.
  Test: none needed.
- 1.3.2 L1 Met. No eval() or exec().
  Test: none needed.

## V2 Validation and business logic

- 2.1.1 L1 Partly. Rules per form in docs/design
  (event-draft-form, registration, uploads); no one
  list of every field.
- 2.2.1 L1 Met. Forms and serializers check each field.
  Test: SignUpTests, CreateTests.
- 2.2.2 L1 Met. Checks run on the server; the browser's
  required and maxlength only help.
  Test: AccessTests.
- 2.3.1 L1 Partly. Event states move only through
  model methods (event-states.md); registration steps
  are not tested for skipping.

## V3 Web frontend security

- 3.2.1 L1 Met. nosniff on every response; the API
  answers JSON; pictures are re-encoded (42).
  Test: HeaderTests.
- 3.2.2 L1 Not verified. htmx swaps HTML the server
  escaped; site.js writes no HTML.
- 3.3.1 L1 Planned: 64. Secure cookies need HTTPS.
- 3.4.1 L1 Planned: 64. HSTS needs HTTPS.
- 3.4.2 L1 Met. Fixed origins; public reads only,
  no cookies (47).
  Test: CorsTests.
- 3.4.3 L2 Met. SECURE_CSP (59).
  Test: HeaderTests, browser tests.
- 3.4.4 L2 Met. nosniff from SecurityMiddleware.
  Test: HeaderTests.
- 3.4.6 L2 Met. frame-ancestors 'none'; also
  X-Frame-Options DENY.
  Test: HeaderTests.
- 3.5.1 L1 Met. CSRF tokens on every form and on
  session writes to the API (48).
  Test: AccessTests.
- 3.5.3 L1 Met. Changes only by POST (ADR-006).
  Test: PermissionMatrixTests.

## V4 API and web service

- 4.1.1 L1 Partly. HTML says charset=utf-8; the API's
  application/json has no charset, as RFC 8259 allows.
- 4.4.1 L1 Planned: 64. Live updates use WebSockets;
  wss:// comes with HTTPS.

## V5 File handling

- 5.2.1 L1 Met. At most 5 MB; decompression bombs
  refused (42).
  Test: test_more_than_5_mb, test_a_decompression_bomb.
- 5.2.2 L1 Met. Pillow reads the content; no SVG (42).
  Test: RefusedTests.
- 5.3.1 L1 Met. Files are re-encoded pictures, served
  only through a view that checks the row (42).
  Test: CoverTests.
- 5.3.2 L1 Met. Stored names are random, never the
  member's file name (42).
  Test: CoverTests.

## V6 Authentication

- 6.1.1 L1 Met. Rate limits documented in sign-in.md
  and passwords-and-two-factor.md (29, 57).
  Test: none needed.
- 6.1.2 L2 Not met. No list of words such as Otahque.
- 6.1.3 L2 Met. sign-in.md lists every way in: password,
  emailed code, Google, GitHub.
  Test: none needed.
- 6.2.1 L1 Met. MinimumLengthValidator, 15 (29).
  Test: PasswordRuleTests.
- 6.2.2 L1 Met. allauth's change page (29).
  Test: PasswordChangeTests.
- 6.2.3 L1 Met. Change asks for the current one (29).
  Test: PasswordChangeTests.
- 6.2.4 L1 Not verified. CommonPasswordValidator, about
  20,000 passwords.
- 6.2.5 L1 Partly. No character rules, but an all-digit
  password is refused (NumericPasswordValidator).
- 6.2.6 L1 Not verified. allauth's fields use
  type=password.
- 6.2.7 L1 Met. Nothing blocks paste or managers.
  Test: none needed.
- 6.2.8 L1 Not verified. Django checks the password as
  typed; no trimming or case change.
- 6.2.9 L2 Not verified. No maximum length is set.
- 6.2.10 L2 Met. Passwords never expire.
  Test: none needed.
- 6.2.11 L2 Not met. As 6.1.2.
- 6.2.12 L2 Not met. No breached-password check.
- 6.3.1 L1 Partly. allauth rate limits in the shared
  cache (29, 57); only code tries are tested.
  Test: CodeSignInTests.
- 6.3.2 L1 Met. No shared accounts; staff per person
  (30); W007 lists staff without a verified address.
  Test: StaffEmailTests.
- 6.3.3 L2 Partly. Staff must use two factors (59);
  members may choose to.
  Test: StaffGateTests.
- 6.3.4 L2 Met. Password and emailed code both ask for
  the second factor.
  Test: TwoFactorSignInTests.
- 6.4.1 L1 Not verified. No initial passwords; allauth's
  confirmation links are random and expire.
- 6.4.2 L1 Met. No hints or secret questions.
  Test: none needed.
- 6.4.3 L2 Met. A reset does not sign in, so two-factor
  still applies (29).
  Test: ResetTests.
- 6.4.4 L2 Partly. Recovery codes; no written check of
  identity for a member who loses both.
- 6.5.1 L2 Met. Codes work once (29).
  Test: TwoFactorTests, TwoFactorSignInTests.
- 6.5.2 L2 Partly. Recovery codes come from an encrypted
  seed (59): encrypted, not hashed.
- 6.5.3 L2 Not verified. allauth uses Python's secrets.
- 6.5.4 L2 Not verified. Six-digit TOTP; eight-character
  email codes.
- 6.5.5 L2 Met. TOTP 30 s; email code 10 minutes.
  Test: CodeSignInTests.
- 6.6.2 L2 Not verified. allauth keeps the code in the
  sign-in's own session.
- 6.6.3 L2 Met. Three wrong codes discard it.
  Test: CodeSignInTests.
- 6.8.1 L2 Met. A provider account joins a member only
  when they connect it while signed in.
  Test: SocialSignInTests.
- 6.8.2 L2 Not verified. allauth checks Google's signed
  ID token.
- 6.3.8 L3 Met, kept because this chapter changed it.
  Sign-up and reset say the same for every address.
  Test: SignUpTests, ResetTests.

## V7 Session management

- 7.1.1 L2 Partly. sessions-and-time-zones.md: two
  weeks, or until the browser closes; no reason given
  for having no idle timeout.
- 7.1.2 L2 Not met. Parallel sessions not documented.
- 7.1.3 L2 Not met. sign-in.md does not say that a
  provider's sign-out leaves Otahque's session.
- 7.2.1 L1 Met. Sessions are rows on the server.
  Test: SessionCookieTests.
- 7.2.2 L1 Met. A new random key per session.
  Test: SessionCookieTests.
- 7.2.3 L1 Not verified. Django's 32-character keys,
  about 165 bits, from secrets.
- 7.2.4 L1 Met. The key changes at sign-in.
  Test: SignInTests.
- 7.3.1 L2 Not met. No idle timeout.
- 7.3.2 L2 Partly. Two weeks, renewed when the session
  changes, so not a strict maximum.
- 7.4.1 L1 Met. Sign-out deletes the row.
  Test: SessionEndTests.
- 7.4.2 L1 Not verified. Django ignores the session of
  a deactivated member at the next request.
- 7.4.3 L2 Partly. A password change signs others out
  (29); a two-factor change does not.
  Test: PasswordChangeTests.
- 7.4.4 L2 Not verified. Sign out is in every page's
  navigation.
- 7.4.5 L2 Partly. Staff can deactivate one member;
  no control ends every session.
- 7.5.1 L2 Met. Re-authentication for address and
  two-factor changes, tokens, webhooks (29, 50, 52),
  and the admin's users, groups, assignments (59).
  Test: AdminReauthenticationTests.
- 7.5.2 L2 Not met. Members cannot list their sessions.
- 7.6.2 L2 Not verified. Provider sign-in starts only
  from a button; no silent sign-in.

## V8 Authorization

- 8.1.1 L1 Met. docs/design/permissions.md (24).
  Test: none needed.
- 8.1.2 L2 Partly. permissions.md says who may edit an
  event, not each field.
- 8.2.1 L1 Met. Permissions; LoginRequiredMiddleware
  (39).
  Test: PermissionMatrixTests.
- 8.2.2 L1 Met. Querysets by owner (24-26, 31).
  Test: PermissionMatrixTests, AccessTests.
- 8.2.3 L2 Met. Forms and serializers name their
  fields (48); attacked in Chapter 60.
  Test: test_unknown_and_read_only_fields_are_named.
- 8.3.1 L1 Met. Rules in views and models, never in
  templates or scripts.
  Test: PermissionMatrixTests.

## V9 Self-contained tokens

Otahque's self-contained tokens are Django's signed
values: reset links and signing.dumps().

- 9.1.1 L1 Met. The HMAC is checked before use.
  Test: SigningTests.
- 9.1.2 L1 Met. One algorithm, HMAC-SHA256, chosen by
  the server, not the token.
  Test: SigningTests.
- 9.1.3 L1 Met. SECRET_KEY from .env, never the token.
  Test: SigningTests.
- 9.2.1 L1 Met. A reset link lasts one hour.
  Test: ResetTests, SigningTests.

## V11 Cryptography

- 11.1.1 L2 Met. Keys documented in
  docs/runbooks/encryption-keys.md (59).
  Test: EncryptionTests (rotation).
- 11.3.1 L1 Met. No ECB, no PKCS#1 v1.5.
  Test: EncryptionTests.
- 11.3.2 L1 Partly. Fernet's AES-CBC is a legacy mode
  in ASVS Appendix C; Fernet wraps it in an HMAC
  (encrypt-then-MAC, approved). Revisit for AES-GCM.
  Test: EncryptionTests.
- 11.3.3 L2 Met. Fernet is authenticated encryption.
  Test: EncryptionTests.
- 11.4.1 L1 Met. SHA-256 for HMAC (signing, webhooks,
  Fernet); no MD5 or SHA-1 for security.
  Test: SigningTests.
- 11.4.2 L2 Met. Argon2id first (59): t=2, m=100 MiB,
  p=8. Appendix C's table uses p=1 at 19 MiB or more.
  Test: UserModelTests, HashUpgradeTests.

## V12 Secure communication

- 12.1.1 L1 Planned: 64. TLS 1.2 and 1.3 only.
- 12.2.1 L1 Planned: 64. HTTPS for every request.
- 12.2.2 L1 Planned: 64. A publicly trusted
  certificate.

## V13 Configuration

- 13.4.1 L1 Planned: 63. The image holds no .git.
- 13.4.2 L2 Planned: 63. DJANGO_DEBUG off; W005 warns.

## V14 Data protection

- 14.2.1 L1 Partly. API tokens go in a header (50); the
  emailed links carry one-use keys in the address.
  Test: BearerTests.
- 14.3.1 L1 Not met. No Clear-Site-Data at sign-out.

## V15 Secure coding and architecture

- 15.1.1 L1 Met. Remediation times in
  docs/security/audit-exceptions.md (59).
  Test: none needed.
- 15.2.1 L1 Met. pip-audit and npm audit in CI (59).
  Test: the CI audit jobs.
- 15.3.1 L1 Met. The API returns named fields only.
  Test: DetailTests.
- 15.3.3 L2 Met. Explicit form and serializer fields
  (48); attacked in Chapter 60.
  Test: test_unknown_and_read_only_fields_are_named.

## Not applicable

- 1.3.1: no rich text editor; all text is plain.
- 1.5.1: Otahque parses no XML.
- 3.5.2: writes rely on CSRF tokens, not preflight.
- 6.6.1: no SMS or phone codes.
- 6.8.3: no SAML.
- 6.8.4: Otahque asks its own second factor; it does
  not trust a provider's.
- 7.6.1: Otahque's session does not follow a
  provider's.
- 8.4.1: one community, no tenants. Revisit at 68-69.
- 10.4.1 to 10.4.5: Otahque is not an authorization
  server.
- V16 and V17 have no Level 1 rows; WebRTC is not used.
