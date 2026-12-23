# Runbook: the worker and the scheduled command

Chapter 44. Two things run beside the web server.

## The worker

    uv run python manage.py db_worker

Runs queued tasks until stopped (Ctrl+C). With DEBUG on it
reloads when code changes; with DEBUG off, restart it
after every deployment, or it runs the old code.

    uv run python manage.py db_worker --batch

Runs everything due now, then stops: for checks.

## The scheduled command, every ten minutes

    uv run python manage.py send_due_reminders

Queues reminders that are due, and enqueues deliveries
stuck in the queue: emails and, since Chapter 58,
webhooks. Run it from the folder with manage.py.

Windows (Task Scheduler), once, in PowerShell:

    $run = "Set-Location '$PWD'; uv run python " +
           "manage.py send_due_reminders"
    schtasks /Create /TN "Otahque reminders" /SC MINUTE `
      /MO 10 /TR "powershell -NoProfile -Command $run"

Remove it with schtasks /Delete /TN "Otahque reminders".

cron (macOS, Linux), with crontab -e; one line, with the
folder that holds manage.py (uv run runs a .py file with
the project's Python):

```
*/10 * * * * cd ~/otahque && uv run manage.py send_due_reminders
```

systemd (Linux): two files in ~/.config/systemd/user/,
then systemctl --user enable --now otahque-reminders.timer

```
# otahque-reminders.service
[Service]
Type=oneshot
WorkingDirectory=%h/otahque
ExecStart=/usr/bin/env uv run manage.py send_due_reminders

# otahque-reminders.timer
[Timer]
OnCalendar=*:0/10
Persistent=true

[Install]
WantedBy=timers.target
```

## When something is wrong

- Emails stay queued: is db_worker running?
- Reminders never queue: is the scheduled task running?
  Run send_due_reminders by hand and read its counts.
- Failed deliveries: the log has each failure, with the
  member's id; the announcements page shows the counts.
- A worker was stopped or crashed (Chapter 58): its task
  stays RUNNING. Run

      uv run python manage.py fail_stuck_tasks

  to mark tasks running over 30 minutes as failed; the
  admin's task results then show them. Their emails and
  webhooks are still queued, and send_due_reminders sends
  them again. Chapter 62 schedules both commands.
