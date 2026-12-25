# Deploying Otahque to one server

Owner: the operators in the Administrators group. Written in Chapter 64; the
steps run from the folder that holds `compose.yaml`, on the server, in the
order below. Placeholders: `otahque.example` is the domain, `203.0.113.10`
the server, `r1` the release running now, `r2` the release to deploy.

Do not run `compose.local.yaml` on the server. It is the laptop's stand-in
for object storage and ports 8080, 8443 and 9443.

## Before you start

1. Confirm the release is tested: the commit tagged `r2` passed the suite
   with `--parallel`, and the browser modules run on their own.
2. Record the release that runs now, which is the rollback target:

   ```sh
   $ docker compose --env-file .env.compose images web
   ```

   Write down the tag (for example `r1`). Do not prune images until the
   new release passes the checks below.
3. Take a database backup. Backups are a Chapter 66 topic; until then:

   ```sh
   $ docker compose --env-file .env.compose exec -T db \
       pg_dump -U otahque otahque > backup-$(date +%Y%m%d).sql
   ```

4. Check that `.env.compose` holds this host's values: `DJANGO_ALLOWED_HOSTS`,
   `DJANGO_SITE_URL`, `DJANGO_ADMIN_URL`, the three email addresses and the
   mail host. Never copy the laptop's file.

## Deploy

1. Fetch and check out the release:

   ```sh
   $ git fetch --tags && git checkout r2
   ```

2. Build the image for the release:

   ```sh
   $ RELEASE_TAG=r2 docker compose --env-file .env.compose \
       build migrate
   ```

3. Read the settings the release will use. Only the two deliberate
   warnings may remain (`security.W005` and `security.W021`):

   ```sh
   $ RELEASE_TAG=r2 docker compose --env-file .env.compose \
       run --rm --no-deps web python manage.py check --deploy
   ```

4. Run the migrations as their own step. The command must exit with 0
   before the web service starts:

   ```sh
   $ RELEASE_TAG=r2 docker compose --env-file .env.compose \
       run --rm migrate
   ```

5. Start the release:

   ```sh
   $ RELEASE_TAG=r2 docker compose --env-file .env.compose up -d
   ```

6. Check it answers:

   ```sh
   $ curl -fsS https://otahque.example/ready/
   $ curl -sI https://otahque.example/ | grep -i strict-transport
   ```

   Expected: `ready` answers 200, and the HSTS header is present. Check
   `docker compose --env-file .env.compose ps`: every service is healthy.

## Roll back

Roll back the image, not the database. Migrations are kept compatible with
the release before them (Chapter 64, Step 2).

```sh
$ RELEASE_TAG=r1 docker compose --env-file .env.compose \
    up -d --no-deps web worker scheduler
$ curl -fsS https://otahque.example/ready/
```

Expected: `ready` answers 200 and the containers run release `r1`. The
migration count does not change, because the database is not rolled back.

If the release changed the database in a way `r1` cannot read, stop. Restore
the backup from step 3 of "Before you start", using the Chapter 66 procedure.
Do not improvise a database rollback.

## After either path

- Send one test email and read it at the administrator's mailbox.
- Raise one error on a test page and check the administrators' mailbox.
- Record the release, the time, and the outcome in `docs/PROJECT_STATE.md`
  or your operations log.

## Deploying from a tag (Chapter 65)

`.github/workflows/deploy.yml` does the deploy steps above when a tag
such as `r2` is pushed. The Zerops demo does not use it. For a server
of our own, set in the repository's settings:

- the environment `production`, with required reviewers;
- the variables `DEPLOY_HOST` (the server's name; the workflow is
  skipped while it is empty) and `DEPLOY_READY_URL`, such as
  `https://otahque.example/ready/`;
- the environment secrets `DEPLOY_SSH_KEY`, for a user named `deploy`,
  and `DEPLOY_KNOWN_HOSTS`, from `ssh-keyscan`, checked by hand.

Take the backup first: the workflow does not. To go back, check out
the previous tag on the server and start it; never reverse a migration.

## Not in this runbook

Server creation and DNS (Steps 3 and 4 of Chapter 64), monitoring and restore (Chapter 66), load testing (Chapter 67).
