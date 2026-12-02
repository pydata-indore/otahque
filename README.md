# Otahque

Otahque is a Django application that helps volunteer-led communities run
recurring events: event pages, registration, event-day coordination,
attendance history, and sponsor reporting.

This repository is the codebase of the Otahque book I am writing: a
beginner-first Django book that builds this one project from requirements
to production, one chapter at a time. The draft book is published at
<https://otahque.tech>. The opening chapters are written; during the
[Qodo Hackathon 2026](https://hackathon.qodo.ai/) (2 November to
2 December 2026) I plan to keep building it here, with every change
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

The full 75-chapter contents are on the book site. The `Event` model,
the custom user (`accounts.User`), registrations, and organizer
assignments have their migrations, and from Chapter 21 the database
refuses rows that break their rules. There is no stored data in the
repository and no deployed server yet. The event pages show the
published events saved in your own database, so a fresh
database lists none until you save one.

`main` holds only this README and the working docs. All code arrives
through reviewed pull requests, one branch each.

### Work that existed before the hackathon

The code for Chapters 6 to 11 was written before the event. It comes in
unchanged, exactly as it stood on 1 November 2026, through its own pull
request from the branch `chapters-06-11-baseline`, so that it is
reviewed too. Everything after it was built during the hackathon and is
listed in [docs/hackathon/](docs/hackathon/).

## Run it

Once the code is merged, you need [uv](https://docs.astral.sh/uv/) 0.13.5. uv installs Python
3.14.9 and the locked Django 6.1.3 (6.1.2 before Chapter 53), python-decouple 3.8, and, from
Chapter 27, django-allauth 65.22.1 and disposable-email-domains
0.0.295. Chapter 29 adds allauth's `mfa` extra (fido2 2.2.1 and
qrcode 8.2), Chapter 31 django-phonenumber-field 9.0.0 with
phonenumbers 9.0.44, Chapter 32 psycopg 3.3.9,
Chapter 42 Pillow 13.0.0,
Chapter 44 django-tasks-db 0.13.0,
and Chapter 45 django-htmx 1.29.0 (htmx 2.0.11 itself is served
from `static/otahque/`).

```
uv sync --locked
```

Create a `.env` file beside `manage.py`. [.env.example](.env.example)
lists the names. Generate your own secret key with Django's
`get_random_secret_key()`; Chapter 8, Step 3 of the book gives a command
that writes `.env` and refuses to overwrite an existing one. Never commit
`.env` or reuse another computer's key.

With `DB_ENGINE` empty, Django uses SQLite. From Chapter 32 the
book runs Otahque on PostgreSQL 18: create the `otahque` role and
the `otahque` and `otahque_template` databases as Chapter 32 shows,
with the builtin `C.UTF-8` locale, then set `DB_ENGINE` to
`django.db.backends.postgresql` and the other `DB_` names in
`.env`. The tests copy `otahque_template`, so they sort text as
Otahque's own database does.

Then check and test:

```
uv run python manage.py check
uv run python manage.py test
```

The compiled stylesheet, `static/otahque/site.css`, is committed, so
Django runs without Node.js. To change styles, edit
`static/otahque/source.css` or a template, never `site.css`. Then
rebuild with Node.js 26.13.0 and npm 11.20.0:

```
npm ci
npm run build
```

`uv run python manage.py runserver` serves the site on loopback only.
Before the first `runserver`, create the local tables with
`uv run python manage.py migrate`. The database, `db.sqlite3` or
your PostgreSQL one, stays on your machine and out of Git.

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
