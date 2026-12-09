# Email (Chapter 43)

Status: proposed for review. Decisions D43.1-D43.5, N43.6
(DECISIONS.md).

## Messages

- Place confirmed: to the member, after registering.
- Place cancelled: to the member, after a cancel that
  changed the place.
- Event changed: to every active place, when the start,
  end, time zone, or location of a published event
  changes. A new title or description tells nobody.
- Event cancelled: to every active place.
- Announcement: from the event's organizers, to every
  active place except members who turned announcements
  off on their profile.

Each message goes to one member: no address is ever shown
to another member. Each has a text and an HTML part from
the same lines (templates/emails/message.txt and .html).
The HTML part uses the site's colours and fonts
(static/otahque/source.css): a table layout with inline
styles, a hidden first line as the inbox preview, and the
link written out under the button.

Account emails from allauth (address confirmation, sign-in
code, password reset, and the change notices, including
two-factor ones) share that layout, templates/emails/
base.html: allauth adds an HTML part wherever a
_message.html sits beside the .txt. Their text part stays
unescaped; their HTML part is escaped.

## Rules

- Sent after commit (transaction.on_commit), so a
  rolled-back change sends nothing.
- A failed send is logged with the member's id, not their
  address, and undoes nothing. Since Chapter 44 it is
  retried after 1, 5, and 25 minutes, then marked failed.
- Links start with SITE_URL (DJANGO_SITE_URL); check
  --deploy warns while it is this computer's (W004).
- Announcements: published events only; at most 3 in 24
  hours, counted under the event's lock; recorded as
  announce. "Show on the event page" makes one public;
  otherwise it is emailed and listed for organizers only.
- No opt-out from messages about a member's own place;
  announcements can be turned off (D43.5).

## On a laptop

Mailpit catches every message (DJANGO_MAILER=mailpit,
SMTP 127.0.0.1:1025, inbox http://127.0.0.1:8025). With
DJANGO_MAILER=console, messages are printed instead. The
tests use Django's locmem backend: mail.outbox.

## Deliveries and reminders (Chapter 44)

- Each email is a Delivery: one member, a unique key, its
  words fixed when queued, and a status (queued, sent,
  failed, or skipped when no longer wanted). See
  docs/adr/ADR-007-background-work.md.
- Reminders, chosen per event: 7 days, 24 hours, 2 hours
  before; new events have 24 hours. Only members who held
  their place before a reminder's time get it, once.

## Not yet

- A real provider, SPF, DKIM, and DMARC: Chapter 63.
