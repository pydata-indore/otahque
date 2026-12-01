# ADR-007: Background work with Django's task interface

## Status

Proposed, November 2026 (Chapter 44). The choices follow
the user's decisions of 25 November 2026 (D44.1-D44.5,
N44.6-N44.9); this record is not yet reviewed or accepted.

## Context

Since Chapter 43 Otahque sends five kinds of email in the
request, after commit. A slow mail server slows the page;
a failure is logged and lost; an announcement to many
members holds one request for all of them. Members also
want reminders, which no request triggers. Django 6.1 has
a task interface (@task, enqueue) but ships only the
immediate and dummy backends, with no worker, no retries,
and no enqueue after commit.

## Options

- A: Django's task interface with django-tasks-db, which
  keeps the queue in PostgreSQL, and its db_worker.
- B: Celery with Redis: mature, but a broker to install
  and run on every reader's computer, and its own API.
- C: cron only: no queue; every email still sent in the
  request.

## Decision

A, pinned at django-tasks-db==0.13.0. It declares Django
5.2 and 6.0 only; a test runs its worker on Otahque's
Django 6.1 (events/tests/test_worker.py). Revisit at the
Django 6.2 upgrade, or at the package's next release.

- Each email is a Delivery row with a unique key, written
  in the change's transaction; a task sends it after
  commit. A command run every ten minutes enqueues any
  delivery still queued ten minutes past its time (an
  outbox: no email lost, whatever the backend).
- The task locks the row while sending: at most one send.
- Three retries, after 1, 5, and 25 minutes; then failed.
- Reminders: organizers choose 7 days, 24 hours, and 2
  hours before; send_due_reminders queues them.
- Scheduling: Windows Task Scheduler, cron, or a systemd
  timer runs send_due_reminders. Celery and Beat are
  compared; a runnable Celery lab follows Chapter 62.

## Consequences

- Two processes besides the web server: db_worker, and
  the scheduler's command. Chapter 62 runs both in
  containers; Chapter 65 watches queue depth and failures.
- "Sent" means a mail server accepted the email.
- Task rows accumulate; prune_db_task_results removes old
  ones (Chapter 65 sets how long they are kept).
