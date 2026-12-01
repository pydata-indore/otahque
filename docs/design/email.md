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

## Rules

- Sent after commit (transaction.on_commit), so a
  rolled-back change sends nothing.
- A failed send is logged with the member's id, not their
  address, and undoes nothing. Chapter 44 adds retries.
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

## Not yet

- Retries, delivery records, reminders: Chapter 44.
- A real provider, SPF, DKIM, and DMARC: Chapter 63.
