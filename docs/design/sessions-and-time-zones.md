# Sessions, cookies, and time zones: low-level design

Status: Drafted in Chapter 28, for review. Not approved.

## What each place holds

- sessionid cookie: the session key only. Two weeks;
  until the browser closes for a member who signs in
  without ticking Remember me. HttpOnly, SameSite=Lax.
- django_session row: who is signed in, places_only,
  and event_parts (Chapter 36). Two weeks from the last
  change.
- messages cookie: signed messages, until shown.
- otahque_tz cookie: the browser's zone, one year.
- Database: events, registrations, and profiles.

Registrations and places left are always read from the
database. The session holds only what may be lost.

## The places filter

- /events/?places=1 saves places_only = True in the
  session; ?places=0 saves False; the same choice again
  saves nothing. A plain visit saves nothing, so no
  session is made for a visitor. With the filter on, past
  events, which cannot be joined, are left out.
- Signing out flushes the session, and the filter with
  it. An expired session is the same as none.
- Chapter 36: the list's form also sends show (On now,
  Upcoming, Past), saved as event_parts. The filters are
  in the address, so a filtered page can be shared; a
  plain /events/ uses the saved choice. A value that is
  not a choice is ignored and nothing is saved.

## Time zones

- site.js writes otahque_tz on every page (path /,
  max-age one year, SameSite=Lax; not HttpOnly, not
  signed: the browser writes it).
- accounts.timezones.resolve_timezone(request): the
  profile's zone, then the cookie, each only if it names
  a real zone, then UTC. to_user_time() converts one value.
- accounts.middleware.TimezoneMiddleware, after
  AuthenticationMiddleware, activates that zone; admin
  pages are skipped and stay in UTC (Chapter 23).
- events/when.html shows the venue's time, and "Your
  time" beside each time the viewer's zone shows at
  another UTC offset (Event.start_differs() and
  end_differs(); a clock change can fall between them).
- EventForm and CopyForm clean under UTC (UtcCleaning);
  in_zone() reads typed times in the event's zone.

## Signing

Signed values (the messages cookie, signing.dumps())
can be read but not changed; TimestampSigner adds an
expiry; SECRET_KEY_FALLBACKS keeps old values valid
during a key change. Nothing is encrypted.

## Open

- Secure cookie settings: Chapter 63.
- Session timeouts and SameSite review: Chapter 59.
- Tokens for outside clients: Chapter 50.
- The zone cookie in a consent notice: a later chapter.
