# Dependency audits and their exceptions

Status: Drafted in Chapter 59, for review. Not approved.

CI stops on any known vulnerability in a locked package:
pip-audit 2.10.1 reads the exported uv lock, and npm audit
reads package-lock.json. A test compares the htmx file
Otahque serves with the one npm installed, so the audited
package is the served one.

Run them on a laptop (uv run, from the project folder):

    uv export --frozen --format requirements-txt \
      --no-emit-project -o requirements-audit.txt
    uv run pip-audit --strict --disable-pip \
      -r requirements-audit.txt
    npm audit --audit-level=low

## When an audit finds something

1. Upgrade the package to a fixed release, in its own
   change, with the whole suite (the version baseline
   rules still apply to Django itself).
2. Within: 7 days for a critical or high finding, 30
   days for the rest (ASVS v5.0.0-15.1.1).
3. Only if no fix exists, or the vulnerable code is never
   used: add an exception below, then a --ignore-vuln
   line in .github/workflows/checks.yml naming the same
   ID, under a check of its last day.
4. An exception ends on its expiry date. Then CI fails
   again, and someone decides afresh.

## Exceptions

Each exception: ID, package, reason, expiry (at most
30 days ahead).

- **CVE-2026-137940** (GHSA-rr9w-vmjp-9cg9), pillow 13.0.0,
  moderate. Added 25 December 2026; last day 24 January 2027.
  Dividing by -1 in `ImageMath` can crash the process on a
  crafted TIFF. Pillow has no fixed release yet. Otahque never
  calls `ImageMath`, and keeps only JPEG, PNG, and WebP
  pictures (`events/images.py`). Upgrade and remove this
  exception as soon as a fixed release is out.
