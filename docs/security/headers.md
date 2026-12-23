# Security headers Otahque sends

Status: Drafted in Chapter 59, for review. Not approved.
Checked by audit/tests/test_csp.py (HeaderTests) on a
page, and by check --deploy for the ones that wait for
HTTPS.

- Content-Security-Policy: settings.CSP_POLICY.
  Set by: config.middleware.CSPMiddleware (59).
  Why: Only Otahque's own scripts, styles, and connections.
- Reporting-Endpoints: csp="/csp-report/".
  Set by: CSPMiddleware (59).
  Why: Where browsers send CSP reports.
- X-Content-Type-Options: nosniff.
  Set by: SecurityMiddleware.
  Why: A file is read as its declared type.
- X-Frame-Options: DENY.
  Set by: XFrameOptionsMiddleware.
  Why: No framing, for older browsers.
- Referrer-Policy: same-origin.
  Set by: SecurityMiddleware.
  Why: Addresses with event ids stay on Otahque.
- Cross-Origin-Opener-Policy: same-origin.
  Set by: SecurityMiddleware.
  Why: Another site's window cannot reach ours.
- Strict-Transport-Security: not yet.
  Set by: Chapter 64.
  Why: Needs HTTPS first.
- Set-Cookie ... Secure: not yet.
  Set by: Chapter 64.
  Why: Needs HTTPS first.
