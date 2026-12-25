# Runbook: back up the database, and prove it restores

A backup counts only once it has been restored and compared
(Chapter 66). Never restore over the live database: restore into a
second one, compare, and only then decide.

A dump holds members' names, emails, and answers. Keep it out of Git
and off shared drives, and delete practice copies when you finish.

## With Docker Compose (Chapter 63)

In Git Bash, so that the binary file is not changed on the way:

1. Take the dump, in PostgreSQL's custom format:

       docker compose exec -T db pg_dump -U otahque -Fc \
         otahque > otahque.dump

   Check that the file is not empty, and note the time: it is the
   recovery point.
2. Start a clean target. Another project name (`-p`) gives it a
   volume of its own:

       docker compose -p restore up -d db

3. Copy the dump in and restore it:

       docker compose -p restore cp otahque.dump \
         db:/tmp/otahque.dump
       docker compose -p restore exec -T db pg_restore \
         -U otahque -d otahque --clean --if-exists \
         /tmp/otahque.dump

4. Write down how long the restore took.
5. Compare the number of events and registrations in the two
   databases. Rows made after the dump are the gap.
6. Run `manage.py verify_audit_chain` against the restored copy. It
   must say OK.

## On Zerops

The `db` service has its own backups, in the Zerops GUI. They are
not tested by anything here: download one and follow steps 2 to 6
before you rely on it.

## The keys and the pictures

- `OTAHQUE_ENCRYPTION_KEYS` is not in the dump. Without it, the
  restored authenticator and webhook secrets cannot be read. Keep the
  keys somewhere else (`encryption-keys.md`).
- Pictures are files, not rows. Copy the media folder, or the S3
  bucket if one is set, at the same time as the dump, and check that
  the file behind one event's cover exists in the copy.
