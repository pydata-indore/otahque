# Runbook: find out what happened to a member's request

Use this when a member says that a page did not work (Chapter 66).

1. Ask for the reference shown on the error page or at the foot of
   the page, or else the time they tried.
2. Search the log for it. On Zerops, use the service's log view. With
   Docker Compose:

       docker compose logs web | grep REFERENCE

3. Read the line `request finished` with that `request_id`. `status`
   is the answer they got and `duration_ms` how long it took.
   `user_id` is the member's id; `null` means that nobody was signed
   in, or that the page never looked.
4. In the admin's audit events, look for the member's rows at that
   time. A refused row names the action.
5. Answer in your own words. Do not paste the log line: its id can
   be traced to the member.

The log should hold no password, reset link, check-in code, or email
address; `config/tests/test_logging.py` checks this. If you find one,
stop, and tell the maintainers before you share the file.
