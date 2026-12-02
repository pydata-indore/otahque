# Monitoring the Otahque preview (#133)

A scheduled [Checkly](https://www.checklyhq.com/) browser check on the
**nonproduction** Zerops preview. It isn't production monitoring, which
Chapter 65 teaches. Every 10 minutes it opens the event list, opens the
seeded event "Django evening 2", and checks its heading, its start date and
time, and its venue. It's read only: no sign-in, no registration, and nothing
to clean up. A failure emails `ALERT_EMAIL`.

Every 10 minutes is about 144 runs a day. Checkly's free Hobby plan caps
browser checks at 1,000 runs a month, so after about a week the check stops by
itself, with no charge. Turn it off sooner with `npx checkly destroy`, or lower
the frequency in `checkly.config.ts`.

## Settings

Put these four in `monitoring/.env`. Git ignores that file. Never commit
them:

```
CHECKLY_API_KEY=...       # Checkly: User settings, API keys
CHECKLY_ACCOUNT_ID=...    # Checkly: Account settings, General
ALERT_EMAIL=...           # where failure emails go
PREVIEW_URL=https://...   # the preview, without a trailing slash
```

## Commands

From `monitoring/`, with Node 22.13 or later:

In Git Bash:

```
npm ci
set -a; . ./.env; set +a
npx checkly test             # run once, now, from Checkly
npx checkly deploy --force   # schedule it
```

In PowerShell, set the four values first, then the same commands:

```
Get-Content .env | ForEach-Object {
  $name, $value = $_ -split '=', 2
  Set-Item "env:$name" $value
}
```

## The controlled failure

Deploy once with `TEMPORARY_FAILURE=1`. That adds a second check that looks
for an event that doesn't exist, with the same email route. When its failure
email has arrived, deploy again without the variable: Checkly removes the
temporary check, and the real one keeps running.

In Git Bash:

```
TEMPORARY_FAILURE=1 npx checkly deploy --force
npx checkly deploy --force
```

In PowerShell:

```
$env:TEMPORARY_FAILURE = '1'
npx checkly deploy --force
Remove-Item env:TEMPORARY_FAILURE
npx checkly deploy --force
```

## If the alert fires for real

Check these first, in this order:
1. **The check's run in Checkly:** the screenshot and trace show which step
   failed. A 5xx or timeout means the app; a missing event means the data.
2. **The Zerops app service's runtime log:** a 500 there carries the request
   id the error page shows.
3. **The last deployment in Zerops:** did a new version start, and did its
   `migrate` succeed?
4. **The `db` service:** is it running and reachable?
