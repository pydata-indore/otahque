# Otahque risk register

Status: Drafted in Chapter 59, for review. Not approved.
Each risk comes from docs/security/threat-model.md. Left:
what the control does not cover, and the chapter that
owns it. Chapter 60 attacked R2, R4, R10, and R16 to
R20 on a practice copy; each line names the test kept.

- R1: A stolen password opens an account.
  Control: 15-character rule, allauth limits, optional
  two-factor.
  Test: PasswordRuleTests, TwoFactorSignInTests.
  Left: Members may choose one factor; passkeys (64); no
  breached-password or Otahque-word check (ASVS 6.2.11,
  6.2.12), not yet planned.
- R2: A page on another site changes data (CSRF).
  Control: CsrfViewMiddleware, POST only, SameSite=Lax.
  Test: test_profile_csrf_is_checked; for the API,
  test_a_session_write_needs_the_csrf_token.
  Left: none known; a refused form gets 403_csrf.html (60).
- R3: Sign-up tells anyone who is a member.
  Control: mandatory verification; the same answer for both
  (59).
  Test: test_an_address_in_use_is_not_revealed.
  Left: Sign-in timing not measured.
- R4: Script in a member's text runs (XSS).
  Control: auto-escaping; CSP with no inline script (59).
  Test: test_the_body_is_escaped; HeaderTests; browser
  tests fail on a violation.
  Left: emails and feeds have no CSP: escaping is the
  only layer there.
- R5: Staff reach the admin with a password only.
  Control: the staff gate and its page (59).
  Test: StaffGateTests walk every admin page.
  Left: A staff member's own phone; recovery codes.
- R6: An admin changes who may do what, unseen.
  Control: re-authentication first; LogEntry; AuditEvent (23,
  30, 59).
  Test: AdminReauthenticationTests.
  Left: Log retention and alerts (66).
- R7: A stolen API token acts as its owner.
  Control: hashed, scoped, expiring, revocable (50).
  Test: test_tokens.
  Left: Alerts on unusual use (66).
- R8: A copy of the database gives secrets.
  Control: Argon2 hashes; authenticator and webhook secrets
  encrypted (59).
  Test: EncryptionTests, StoredSecretTests.
  Left: dumpdata writes webhook secrets in plain text; backups
  (65).
- R9: Anyone floods the CSP report endpoint.
  Control: type, size, 30 a minute per address, counted rows.
  Test: ReportTests.
  Left: Spoofed addresses behind a proxy (64).
- R10: A webhook URL reaches the inside (SSRF).
  Control: address checks at save and send (52).
  Test: test_addresses; SendingTests, which checks the
  number called (DNS rebinding, 60).
  Left: An outbound proxy (64).
- R11: Logs or reports keep personal data.
  Control: no passwords or keys in logs (29); CSP reports keep
  no IP or query.
  Test: SecretLogTests, ReportTests.
  Left: Retention rules (66).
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
  Left: 63 (W002-W004), 64 (HTTPS).
- R15: A session outlives what its member meant.
  Control: two weeks, or the browser's life; sign-out
  deletes the row; a password change ends the others.
  Test: SessionEndTests, PasswordChangeTests.
  Left: no idle timeout, no list of one's sessions, no
  Clear-Site-Data (ASVS 7.3.1, 7.5.2, 14.3.1); parallel
  and provider sessions undocumented (7.1.2, 7.1.3).
- R16: A member reaches another's row by its number
  (IDOR).
  Control: get_object() and querysets check the owner;
  404 for another's row (24-26, 31).
  Test: PermissionMatrixTests;
  test_someone_elses_place_is_missing.
  Left: each new view needs its row in the matrix.
- R17: Search words change the SQL (injection).
  Control: the ORM and websearch with parameters (56).
  Test: test_quotes_in_words_are_only_words (60).
  Left: any future raw() must pass params.
- R18: A client sets fields it was not offered
  (overposting).
  Control: forms and serializers name their fields (48).
  Test: test_unknown_and_read_only_fields_are_named.
  Left: none known.
- R19: An upload carries a script (SVG, HTML).
  Control: Pillow re-encodes JPEG, PNG, WebP only (42).
  Test: RefusedTests.test_an_svg_drawing.
  Left: malware scanning; a size limit at the web
  server (64).
- R20: Sign-in sends a member to another site (open
  redirect).
  Control: allauth checks next with
  url_has_allowed_host_and_scheme.
  Test: test_next_to_another_site_is_ignored (60).
  Left: none known.
