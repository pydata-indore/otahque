# How code reaches the book

This repository is the source of truth for the Otahque code. The book
is written from it: chapter listings must match the files here.

## Direction

- **Code** flows from this repository to the book. After a pull request
  merges, its files are copied into the book's checkpoint folder and
  the book's listing check runs.
- **Checkpoint notes and verification records** stay in the book
  workspace. They are not kept in this repository.
- Files that exist only for this repository (this folder's hackathon
  logs and review notes, `LICENSE`, `AGENTS.md`, the top README) are not
  copied into the book.

## When a merge changes code a chapter already shows

If a review leads to a change in code that an existing chapter prints,
the book's listing check fails on purpose. The change is then logged as
a proposed revision of that chapter for the author's decision. Delivered
prose is never edited silently.

## When code comes before its chapter

For a chapter not yet written (Chapter 12 onward at the start of the
hackathon), the reviewed code is the endpoint the chapter is written
towards. Drafting the chapter may still find something to change; that
goes back through a pull request here first.

## Proposed revisions waiting for the author

- #141, an `smtp` choice for `DJANGO_MAILER`:
  `config/mailers.py`, the `MAILERS` lines of
  `config/settings/base.py`, and the `DJANGO_EMAIL_` names in
  `.env.example`. These are against Chapter 43, where `MAILERS`
  is set, and Chapter 63, which teaches the provider. They were
  added for the Zerops preview before Chapter 63.
- #151, `seed_demo`: it runs only with `DEBUG` on, or with
  `--preview` (which the Zerops preview passes). Demo members
  sign in with `OTAHQUE_DEMO_PASSWORD`, and it adds a draft
  event, a cancelled event, and two cancelled places. This is
  against Chapter 41, which prints the command.
- #155, `/robots.txt`: `templates/robots.txt` and its
  `TemplateView` in `config/urls.py`, behind
  `login_not_required`, plus `robots_txt` in the public pages
  of `config/tests/test_public.py`. Chapter 61 teaches robots
  with the sitemap, so it may add a `Sitemap:` line there. It
  was added for the Zerops preview first.

## Where this code differs from the book, Chapters 58 to 70

The book's code for these chapters came in on 25 December 2026. Where
the two disagreed, this repository's version stayed. Each line is
something the book's review may take from here, or decide against.

- Every page keeps this repository's look. New pages use the Ledger
  frame, passes, and pills in `docs/design/ui.md`.
- Chapter 58: `createcachetable` runs before `migrate`, because
  `otahque.E006` stops `migrate` while the cache tables are missing.
- Chapter 61: compiled `.mo` files are committed; nothing compiles
  them on CI or on Zerops.
- Chapter 62: `Event.format` keeps its migration `0017_event_format`,
  so the meeting link has its own, `0018_meeting_url`.
- Chapter 62: `adopt_sites` upgrades a database made before the Sites
  app was installed. The book asks the reader for a new database.
- Chapter 62: `robots.txt` stays a template, lists the Hindi
  addresses too, and never names the admin's address. The book's view
  prints it.
- Chapter 62: a page served in no language, such as `/developers/`,
  has no `hreflang` links; the Hindi address would answer 404.
- Chapter 62: the dashboard keeps a place until its event ends, not
  until it starts, and links organizers to My events. The book links
  Organizer access, which only administrators may open.
- Chapter 63: the Zerops demo keeps its own settings module, which
  now builds on `config/settings/base.py`. It never reads the
  `Dockerfile` or `compose.yaml`.
- Chapter 63: a Redis failure in the forgiving cache answers with the
  caller's default. In the book `get_or_set` then returned `None`, so
  the attendance report lost its totals
  (`config/tests/test_redis_caches.py`).
- Chapter 63: `/ready/` catches database and cache errors only, and
  logs them; the book catches every exception.
- Chapter 63: `factory/agent_runner.py`, which the book does not have,
  guards `base.py` and keeps `config/` as the project package.
- Chapter 64: `ALLAUTH_TRUSTED_PROXY_COUNT` follows `DJANGO_PROXIES`.
  In the book only the API's throttles do, so the sign-in limits
  count every visitor behind Caddy as one address, and one person's
  failed sign-ins lock everybody out.
- Chapter 64: production reads the `DJANGO_EMAIL_` names from
  `.env.example`. The book's `EMAIL_HOST` and the rest are a second
  set of names for the same values.
- Chapter 64: the tests have no `serial` group. They pass in parallel
  here, and the book's Chapter 65 code drops the group again.
- Chapter 64: pictures stay on the server's disk. The bucket turns on
  only with `DJANGO_S3_BUCKET`, which nothing here sets.
- Chapter 64: the Zerops demo takes WhiteNoise from `uv.lock`, so its
  own `requirements.txt` is gone.
- Chapter 65: the migrations are numbered 0019 to 0021, after this
  repository's own 0017 and 0018, and the squash covers 0001 to 0018.
  It holds two copied functions, since `0017_event_format` here also
  marks online events; the book's holds one.
- Chapter 65: `Event.save()` writes `venue` with `location`. The book
  names this step but its code leaves it out, so `venue` is wrong
  after the first edit. Both new fields are `editable=False`: no form,
  page, or API answer shows them, and an edit's audit row does not
  list them.
- Chapter 65: the rename stops there. Reading `venue` everywhere and
  dropping `location` are later releases.
- Chapter 65: the book deploys to AWS; this repository deploys to
  Zerops (decision of 25 December 2026). `deploy.yml` is here for a
  server of our own, and is skipped until `DEPLOY_HOST` is set. It
  checks the tag's shape before a shell reads it.
- Chapter 65: `check.py` already checks for missing migrations, so CI
  has no separate step for it.
- Chapter 66: a row joins the audit chain under a lock, and the lock
  is taken after every other (`audit/chain.py`). In the book two
  requests at once follow the same row, so an untouched chain looks
  broken. The fingerprint also covers who acted, with which token,
  and on what kind of record; the book leaves those out, so blaming
  another member would go unnoticed.
- Chapter 66: closing an account also clears the company, college,
  website, waitlist answers, linked sign-ins, and authenticators,
  and ends API tokens and organizer roles. The page came from the book
  on 29 December 2026. Here it also limits password guesses, asks a
  member without a password to set one first, and locks every event it
  touches in one order.
- Chapter 66: the request log names a member only when the page
  already loaded them, and email links, check-in codes, and
  exceptions are redacted too.
- Chapter 66: on Zerops, cron runs `check_refusals` and
  `prune_csp_reports`. `prune_records` stays a command to run by hand.
- Chapter 66: `prune_records` deletes failed sign-ins after 30 days.
  The book keeps them for ever.
- Chapter 67: `DB_POOL_SIZE` sets both ends of the pool. In the book the
  smallest size stays 4, so a value below 4 stops the server.
- Chapter 67: Zerops runs one web process and does not read
  `compose.yaml`, so its four web containers do not apply there. The
  numbers in `docs/operations/capacity-report.md` were measured on the
  book's copy, not on this code.
- Chapter 68: the optional router lab is left out, as the chapter says.

## Status words

Merged code is reviewed and tested, not approved book content. Chapter
approval is a separate decision by the author.
