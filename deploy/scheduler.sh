#!/bin/sh
# The OS scheduler's job, as a container (Chapter 63,
# Chapter 44): reminders every minute; the stale sweep
# and the CSP prune every fifteen minutes.
set -eu
tick=0
while true; do
  python manage.py send_due_reminders || echo "reminders failed"
  if [ $((tick % 15)) -eq 0 ]; then
    python manage.py fail_stuck_tasks || echo "sweep failed"
    python manage.py prune_csp_reports || echo "prune failed"
  fi
  tick=$((tick + 1))
  sleep 60
done
