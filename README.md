# Otahque

Otahque is a Django application that helps volunteer-led communities run
recurring events: event pages, registration, event-day coordination,
attendance history, and sponsor reporting.

This repository is the codebase of the Otahque book I am writing: a
beginner-first Django book that builds this one project from requirements
to production, one chapter at a time. The draft book is published at
<https://otahque.tech>. During the
[Qodo Hackathon 2026](https://hackathon.qodo.ai/) (2 November to
2 December 2026) I built Chapters 12 to 54 here, with every change
going through a pull request and a Qodo review before it reaches the book.

## Where the code is now

| Stage | Chapters | State |
|---|---|---|
| Project, apps, settings, Git | 6 to 8 | Written before the hackathon; in review |
| URLs, views, templates | 9 to 11 | Written before the hackathon; in review |
| Template inheritance, includes, partials | 12 | Day 1 of the hackathon; chapter drafted |
| Static files, Tailwind, daisyUI | 13 to 14 | Written during the hackathon; chapters drafted |
| Relational data model (ERD) | 15 | Written during the hackathon; chapter drafted |
| Models, users, migrations, ORM, admin | 16 | Written during the hackathon; chapter drafted |
| Models, users, migrations, ORM, admin | 17 | Written during the hackathon; chapter drafted |
| Models, users, migrations, ORM, admin | 18 | Written during the hackathon; chapter drafted |
| Models, users, migrations, ORM, admin | 19 | Written during the hackathon; chapter drafted |
| Relationships between models | 20 | Written during the hackathon; chapter drafted |
| Validation, constraints, data integrity | 21 | Written during the hackathon; chapter drafted |
| QuerySets, managers, query composition | 22 | Written during the hackathon; chapter drafted |
| Django admin fundamentals | 23 | Written during the hackathon; chapter drafted |
| Django forms | 24 | Written during the hackathon; chapter drafted |
| Editing an event, and the validation lifecycle | 25 | Written during the hackathon; chapter drafted |
| Publishing, cancelling, and deleting an event | 26 | Written during the hackathon; chapter drafted |
| Authentication and account workflows | 27 | Written during the hackathon; chapter drafted |
| Sessions, cookies, and time zones | 28 | Written during the hackathon; chapter drafted |
| Account security: passwords, sign-in codes, and two factors | 29 | Written during the hackathon; chapter drafted |
| Permissions, ownership, and roles | 30 | Written during the hackathon; chapter drafted |
| Event registration and cancellation | 31 | Written during the hackathon; chapter drafted |
| Moving to PostgreSQL | 32 | Written during the hackathon; chapter drafted |
| Transactions, concurrency, and the last available seat | 33 | Written during the hackathon; chapter drafted |
| Testing fundamentals and first-release acceptance | 34 | Written during the hackathon; chapter drafted |
| Class-based views and dispatch | 35 | Written during the hackathon; chapter drafted |
| Generic display views, filters, and pagination | 36 | Written during the hackathon; chapter drafted |
| Generic editing views and access mixins | 37 | Written during the hackathon; chapter drafted |
| Advanced admin and formsets | 38 | Written during the hackathon; chapter drafted |
| Middleware and context processors | 39 | Written during the hackathon; chapter drafted |
| Signals, application lifecycle, and system checks | 40 | Written during the hackathon; chapter drafted |
| Management commands and data import/export | 41 | Written during the hackathon; chapter drafted |
| File uploads and storage | 42 | Written during the hackathon; chapter drafted |
| Email delivery and templates | 43 | Written during the hackathon; chapter drafted |
| Background tasks, scheduling, and retries | 44 | Written during the hackathon; chapter drafted |
| HTMX and progressive enhancement | 45 | Written during the hackathon; chapter drafted |
| Waitlists, check-in, and registration state transitions | 46 | Written during the hackathon; chapter drafted |
| API design and HTTP contracts | 47 | Written during the hackathon; chapter drafted |
| DRF serializers and validation | 48 | Written during the hackathon; chapter drafted |
| API views, generic views, viewsets, and routers | 49 | Written during the hackathon; chapter drafted |
| API authentication and permissions | 50 | Written during the hackathon; chapter drafted |
| Filtering, pagination, throttling, and API documentation | 51 | Written during the hackathon; chapter drafted |
| Webhooks and reliable external integrations | 52 | Written during the hackathon; chapter drafted |
| Async Django, ASGI, and sync/async boundaries | 53 | Written during the hackathon; chapter drafted |
| Channels and real-time updates | 54 | Written during the hackathon; chapter drafted |
| Advanced ORM and database expressions | 55 | Synced from the book; chapter drafted |
| Search, indexes, and query plans | 56 | Synced from the book; chapter drafted |
| Caching and application performance | 57 | Synced from the book; chapter drafted |
| Advanced testing and failure scenarios | 58 | Synced from the book; chapter drafted |
| Security review, threat modelling, and hardening | 59 | Synced from the book; chapter drafted |
| Preventing web and API attacks | 60 | Synced from the book; chapter drafted |
| Accessibility and localization | 61 | Synced from the book; chapter drafted |
| The member dashboard, time zones, and discoverability | 62 | Synced from the book; chapter drafted |
| Production architecture and Docker | 63 | Synced from the book; chapter drafted |
| Deployment, static and media delivery, and HTTPS | 64 | Synced from the book; chapter drafted |
| Continuous delivery, safe migrations, and rollback | 65 | Synced from the book; chapter drafted |
| Logging, monitoring, backups, and recovery | 66 | Synced from the book; chapter drafted |
| Load testing, capacity planning, and scaling decisions | 67 | Synced from the book; chapter drafted |
| Multi-community requirements and tenancy alternatives | 68 | Synced from the book; chapter drafted |

The full 77-chapter contents are on the book site. The `Event` model,
the custom user (`accounts.User`), registrations, and organizer
assignments have their migrations, and from Chapter 21 the database
refuses rows that break their rules. There is no stored data in the
repository. The event pages show the published events saved in your
own database, so a fresh database lists none until you save one or
run `seed_demo` (step 5). A nonproduction preview runs on Zerops (see
the end of "Run it").

All code reaches `main` through reviewed pull requests, one branch
each.

### Work that existed before the hackathon

The code for Chapters 6 to 11 was written before the event. It came in
unchanged, exactly as it stood on 1 November 2026, through its own pull
request from the branch `chapters-06-11-baseline`, so that it was
reviewed too. Everything after it was built during the hackathon and is
listed in [docs/hackathon/](docs/hackathon/).

## Run it

You need [uv](https://docs.astral.sh/uv/) 0.13.5, and Git. uv installs
Python 3.14.9 and every package at the exact version in `uv.lock`
(Django 6.1.4, django-allauth, Django REST framework, Daphne, Channels,
and the rest; each chapter that adds one names it). Node.js is needed
only to change the styles.

### 1. Install

```
git clone https://github.com/pydata-indore/otahque.git
cd otahque
uv sync --locked
```

### 2. Settings

Copy [.env.example](.env.example) to `.env` beside `manage.py`, then put
a new secret key after `DJANGO_SECRET_KEY=`. This prints one:

```
uv run python -c "import secrets as s;print(s.token_urlsafe(50))"
```

Never commit `.env` or reuse another computer's key. The other names in
`.env.example` have working defaults for a laptop; each is explained
there.

### 3. Database

Otahque needs PostgreSQL 18: the book moves to it in Chapter 32, and
from Chapter 56 its event search works only there, so settings stop
with a message if `DB_ENGINE` names anything else. Create the
role (the three indented lines are typed at psql's prompt; `\password`
asks for the new password without showing it) and the two databases
with the builtin `C.UTF-8` locale. In PowerShell, end each continued
line with a backtick instead of a backslash:

```
psql -h localhost -U postgres
  CREATE ROLE otahque LOGIN CREATEDB;
  \password otahque
  \q
createdb -h localhost -U postgres -O otahque -T template0 \
  --locale-provider=builtin --builtin-locale=C.UTF-8 otahque
createdb -h localhost -U otahque -T template0 \
  --locale-provider=builtin --builtin-locale=C.UTF-8 \
  otahque_template
```

Then set `DB_PASSWORD` and, if they differ, the other `DB_` names in
`.env`; `.env.example` already sets
`DB_ENGINE=django.db.backends.postgresql`. The tests copy
`otahque_template`, so they sort text as Otahque's own database does;
leave it empty.

### 4. Check and test

```
uv run python check.py
```

It runs `manage.py check`, `makemigrations --check`, and the tests in
parallel, as CI does. `uv run python manage.py test` runs the same
tests one at a time: over 900 tests in about five and a half
minutes. On Windows the symlink tests skip without the rights to
make symlinks, and that is expected.

### 5. Run it, with sample data

```
uv run python manage.py createcachetable
uv run python manage.py adopt_sites
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver
```

`createcachetable` makes the two cache tables in PostgreSQL (Chapter
57); run it again after a fresh database. `adopt_sites` readies a
database made before Chapter 62, and leaves a new one alone. `seed_demo` makes the same
small community for every reader: 20 members, events in every state,
and places. It runs only with `DJANGO_DEBUG=True`, as `.env.example`
sets it. To sign in as one of its
members, such as `bea.1@demo.otahque.example`, set
`OTAHQUE_DEMO_PASSWORD` in `.env` before seeding. `runserver` serves
Otahque through Daphne on http://127.0.0.1:8000/, loopback only.

Emails go to the console unless `DJANGO_MAILER` says otherwise; they
are sent by a background worker. Start it in a second terminal:

```
uv run python manage.py db_worker
```

The database, your PostgreSQL one, stays on your
machine and out of Git.

### 6. Styles

The compiled stylesheet, `static/otahque/site.css`, is committed, so
Django runs without Node.js. To change styles, edit
`assets/source.css` or a template, never `site.css`, then
rebuild with Node.js 26.13.0 and npm 11.20.0:

```
npm ci
npm run build
```

`npm run build` writes two things into the repository:
`static/otahque/site.css` and the homepage's motion script in
`static/otahque/build/`. Both are committed,
so an unchanged build leaves `git status` clean. Another Node.js
version prints an `EBADENGINE` warning; use 26.13.0 for a stylesheet
you commit, so it matches CI and the book.

### On Zerops, and monitored

A nonproduction preview runs on Zerops: see
[deploy/zerops/README.md](deploy/zerops/README.md). A Checkly browser
check watches it: see [monitoring/README.md](monitoring/README.md).

## How changes are made

- One small capability per pull request, tests written first.
- Every pull request is reviewed by Qodo. Each comment is accepted,
  rejected, or deferred, with the reason, in
  [docs/reviews/qodo/](docs/reviews/qodo/).
- Code rules are in [docs/STANDARDS.md](docs/STANDARDS.md). The main one:
  no line longer than 65 characters, so every file prints in the book
  as it is.
- Merged code becomes the book's code for that chapter. See
  [docs/BOOK_SYNC.md](docs/BOOK_SYNC.md).

## Licence

The code is under the [MIT licence](LICENSE). The book's text and
figures are not part of this repository and are not covered by it.
