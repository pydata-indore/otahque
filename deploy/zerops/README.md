# Otahque on Zerops: a nonproduction demo

This deploys Otahque with sample data (`seed_demo`) for the hackathon's
Day 20 monitoring challenge. It is **not** the book's deployment:
Chapters 63 to 65 teach that, with `Dockerfile` and `compose.yaml`,
which Zerops never reads. Nothing here changes `config/settings/base.py`
or `uv.lock`; the demo adds its own settings module.
It needs the code from Chapter 54 on: Daphne serves it.

## What is in it

| File | Purpose |
|---|---|
| `zerops.yml` (repository root) | Build and run steps for the `app` service |
| `zerops-import.yml` (repository root) | Creates the `app` and `db` (PostgreSQL 18) services |
| `deploy/zerops/settings.py` | Otahque's settings plus the proxy, host, HTTPS and static-file settings a demo needs |

## Steps

1. In Zerops, **Import a project** and paste `zerops-import.yml`.
2. On the `app` service, add two **secret variables**:
   - `DJANGO_SECRET_KEY`: a new key (`uv run python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`).
   - `DJANGO_ADMIN_URL`: a path that is hard to guess, ending in `/`.
   - `OTAHQUE_ENCRYPTION_KEYS` (needed from Chapter 59): a Fernet key
     (`uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
     Set it before deploying, and keep a copy outside Zerops. Without
     it Django does not start; see `docs/runbooks/encryption-keys.md`.
   - `OTAHQUE_DEMO_PASSWORD` (optional): the password the sample members
     sign in with. Leave it out and they cannot sign in.
3. Connect the `app` service to this repository and branch, then deploy.
4. Open the `zerops.app` subdomain. The event list shows the sample events.
5. From Chapter 59 the admin needs a confirmed email address and an
   authenticator app. For a staff account made with `createsuperuser`,
   run `manage.py verify_staff_email` first.
6. For a domain of your own, such as `app.otahque.tech`: add it to the
   service in Zerops, then set the variable `DEMO_URL` to
   `https://app.otahque.tech` in the GUI. The `zerops.app` address keeps
   working too, and links in emails use `DEMO_URL`.

On each new version, `migrate` and `ensure_groups` run once. `seed_demo` runs
only on the first deployment. `collectstatic` runs in each container. The web
server and the email worker (`db_worker`) run side by side, and cron runs
`send_due_reminders` and `check_refusals` every ten minutes and
`prune_csp_reports` each night. Set `DJANGO_ADMIN_EMAIL` in the GUI to get
the refusal alerts by email. `prune_records` and `verify_audit_chain` are
run by hand. Logs are one JSON object per line. Daphne serves pages and WebSockets.

## Limits

- **Email:** with nothing set, the console mailer prints each email to the
  log, and nothing is delivered. To send for real (#141), set these on the
  `app` service in the GUI: `DJANGO_MAILER=smtp`, `DJANGO_EMAIL_HOST`,
  `DJANGO_EMAIL_USER`, and `DJANGO_EMAIL_PASSWORD` as a secret, plus
  `DJANGO_FROM_EMAIL` and `DJANGO_SUPPORT_EMAIL`. `.env.example` explains
  each one.
- **Uploaded pictures:** these are kept in the container, so a new deployment
  loses them. The S3 bucket from Chapter 64 is not set up here.
- **Sample dates:** the sample events are dated relative to the first
  deployment, so they move into the past over the following weeks.
- **One container, one process:** Chapter 54's in-memory channel layer
  reaches only its own process, so live updates need exactly one Daphne
  process. A shared channel layer would allow more.
