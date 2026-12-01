# Otahque's system checks

Status: Drafted in Chapter 40, for review. Not approved.
Code: config/checks.py, registered in
AccountsConfig.ready(). Tests: config/tests/test_checks.py.

| Id           | Level   | When      | Says                     |
|--------------|---------|-----------|--------------------------|
| otahque.E001 | Error   | Always    | USE_TZ on, TIME_ZONE UTC |
| otahque.W002 | Warning | --deploy  | Admin at /admin/         |
| otahque.W003 | Warning | --deploy  | From webmaster@localhost |

Django's own checks cover the rest: auth.E013 (the
order of LoginRequiredMiddleware, Chapter 39) and
mail.E001 (a development-only mail backend, --deploy).

A check that needs DEBUG off is a deploy check: tests
always run with DEBUG off, so an ordinary check would
stop every test run. Chapter 63 runs check --deploy
with production settings as part of every release.

## Profiles

A profile is made on first use, by Profile.of(), and
never by a signal (Chapter 27, confirmed in Chapter
40): a post_save receiver made loaddata fail with
IntegrityError and collided with every piece of code
that creates a profile itself.
