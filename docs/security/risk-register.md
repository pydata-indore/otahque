# Otahque risk register

Status: Drafted in Chapter 59, for review. Not approved.
Each risk comes from docs/security/threat-model.md. Left:
what the control does not cover, and the chapter that
owns it. Chapter 60 adds a line per attack it tries.

- R1: A stolen password opens an account.
  Control: 15-character rule, allauth limits, optional
  two-factor.
  Test: PasswordRuleTests, TwoFactorSignInTests.
  Left: Members may choose one factor; passkeys (63); no
  breached-password or Otahque-word check (ASVS 6.2.11,
  6.2.12), not yet planned.
- R2: A page on another site changes data (CSRF).
  Control: CsrfViewMiddleware, POST only, SameSite=Lax.
  Test: the CSRF tests (24-26, 31).
  Left: Chapter 60 shows the attack.
- R3: Sign-up tells anyone who is a member.
  Control: mandatory verification; the same answer for both
  (59).
  Test: test_an_address_in_use_is_not_revealed.
  Left: Sign-in timing not measured.
- R4: Script in a member's text runs (XSS).
  Control: auto-escaping; CSP with no inline script (59).
  Test: HeaderTests; browser tests fail on a violation.
  Left: Chapter 60 shows the attack.
- R5: Staff reach the admin with a password only.
  Control: the staff gate and its page (59).
  Test: StaffGateTests walk every admin page.
  Left: A staff member's own phone; recovery codes.
- R6: An admin changes who may do what, unseen.
  Control: re-authentication first; LogEntry; AuditEvent (23,
  30, 59).
  Test: AdminReauthenticationTests.
  Left: Log retention and alerts (65).
- R7: A stolen API token acts as its owner.
  Control: hashed, scoped, expiring, revocable (50).
  Test: test_tokens.
  Left: Alerts on unusual use (65).
- R8: A copy of the database gives secrets.
  Control: Argon2 hashes; authenticator and webhook secrets
  encrypted (59).
  Test: EncryptionTests, StoredSecretTests.
  Left: dumpdata writes webhook secrets in plain text; backups
  (64).
- R9: Anyone floods the CSP report endpoint.
  Control: type, size, 30 a minute per address, counted rows.
  Test: ReportTests.
  Left: Spoofed addresses behind a proxy (63).
- R10: A webhook URL reaches the inside (SSRF).
  Control: address checks at save and send (52).
  Test: test_addresses.
  Left: An outbound proxy (63).
- R11: Logs or reports keep personal data.
  Control: no passwords or keys in logs (29); CSP reports keep
  no IP or query.
  Test: SecretLogTests, ReportTests.
  Left: Retention rules (65).
- R12: The encryption keys are lost.
  Control: a copy outside the server; MultiFernet rotation.
  Test: rotation test.
  Left: Members set up two-factor again; webhook secrets
  rotated (runbook).
- R13: A dependency has a known hole.
  Control: pip-audit and npm audit in CI; htmx file compared.
  Test: CI; HtmxFileTests.
  Left: Holes not yet published.
- R14: Production runs with laptop settings.
  Control: check --deploy: seven findings placed.
  Test: check --deploy.
  Left: 62 (W002-W004), 63 (HTTPS).
- R15: A session outlives what its member meant.
  Control: two weeks, or the browser's life; sign-out
  deletes the row; a password change ends the others.
  Test: SessionEndTests, PasswordChangeTests.
  Left: no idle timeout, no list of one's sessions, no
  Clear-Site-Data (ASVS 7.3.1, 7.5.2, 14.3.1); parallel
  and provider sessions undocumented (7.1.2, 7.1.3).
