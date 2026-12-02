# Who may do what: permissions and roles

Status: Drafted in Chapter 30, for review. Not approved.
Rules: PR-4 (organizers manage only assigned events),
PR-5 (publication), PR-6 (only the administrator grants
or removes organizer access). Decision: ADR-004.

## Two questions, two places

1. May this person organize at all? Membership of the
   Organizers group (add_event, change_event), set by
   the administrator in the admin.
2. Do they organize this event? A current
   OrganizerAssignment, added or removed by the
   administrator, on the admin or the Organizer access
   page.

Editing, publishing, cancelling, deleting, and copying
need both (Event.can_be_edited_by). An inactive account
answers no to both (Event.has_organizer).

## Roles

- Visitor: published and cancelled events only.
- Member: the same; their own account pages.
- Organizer: Organizers group; manages assigned events.
- Administrator: Administrators group, a staff account
  per person. The admin pages for accounts, assignments,
  events, registrations (view), and both logs; the
  Organizer access page (events.manage_organizers).
  Manages no event on Otahque's own pages; changes no
  group except Organizers.
- Superuser: every permission; a local setup tool only.
- Staff only: may open the admin; sees nothing there.

## Matrix: Sam's draft

| Person          | View | Edit    | Publish | Create  |
|-----------------|------|---------|---------|---------|
| Visitor         | 404  | sign in | sign in | sign in |
| Member          | 404  | 404     | 404     | 403     |
| Staff only      | 404  | 404     | 404     | 403     |
| Other organizer | 404  | 404     | 404     | ok      |
| Administrator   | ok   | 403     | 403     | 403     |
| Superuser       | ok   | 403     | 403     | ok      |
| Organizer       | ok   | ok      | ok      | ok      |

A published event shows to everyone, so a refused change
there is 403, not 404. Proved by PermissionMatrixTests.

## Refusals

- Hidden event: 404, so its number reveals nothing.
- Visible but not theirs: 403.
- Signed out: sent to sign in.
- A signed-in refusal is recorded as a refused
  AuditEvent; an unknown number is not.
- Since Chapter 35 the event page refuses any method but
  GET and HEAD with 405 before it loads the event, so a
  POST to a hidden draft is not recorded (ADR-006).

## Webhooks (Chapter 52)

Only holders of integrations.manage_webhooks, the
Administrators group, open the Webhooks page; anyone else
gets 403, recorded as manage_webhooks refused. Adding an
endpoint, rotating its secret, and turning it off or on
ask for the password again, and each is recorded.
Organizers do not manage endpoints (D52.2).

## Organizer access

- Added only for active members of Organizers.
- The last current organizer of a draft or published
  event is not removed; a cancelled event may lose all.
- Add and Remove on the Organizer access page ask for
  the password again (allauth re-authentication, five
  minutes). The admin does not yet: Chapter 59.

## Audit

AuditEvent (app audit): actor, action, outcome (allowed
or refused), target, detail (field names, member ids),
time. Written in the action's own transaction. Rows are
ordinary database rows, not tamper-proof. Retention,
redaction, and alerts: Chapter 65.

## Registrations (Chapter 31)

- A member registers, sees, and cancels only their own
  places. Another member's place: 404, and the attempt
  is recorded.
- The attendee list shows contact details, so only the
  event's current organizers and the administrator
  (registrations.view_registration) may open it:

| Person          | Published event | Draft   |
|-----------------|-----------------|---------|
| Visitor         | sign in         | sign in |
| Member          | 403             | 404     |
| Staff only      | 403             | 404     |
| Other organizer | 403             | 404     |
| Administrator   | ok              | ok      |
| Superuser       | ok              | ok      |
| Organizer       | ok              | ok      |

Proved by AttendeeMatrixTests. See registration.md.

Chapter 38: the attendee list also shows the profile
facts an event asks for and each member's answers, so
the same rows apply to them. A member changes only their
own answers (another member's place: 404, recorded).

Administrators read each event's questions in the admin
(registrations.view_registrationquestion, granted by
the migration registrations 0005_administrators).

## The API (Chapter 50)

The organizer's own events at /api/v1/my/events/ follow
the rules above, by session or by a personal access
token. A token acts for its owner, never with more than
the owner may do now, and only within its scopes: read
(list, read), write (create, change), publish (publish,
cancel), delete (delete a draft). A session has all four.

| Person                | List | Read | Change |
|-----------------------|------|------|--------|
| Visitor               | 401  | 401  | 401    |
| Member                | 403  | 404  | 404    |
| Other organizer       | ok   | 404  | 404    |
| Administrator         | ok   | 403  | 403    |
| Superuser             | ok   | 403  | 403    |
| Organizer             | ok   | ok   | ok     |
| Organizer, read token | ok   | ok   | 403    |

Read is the organizer's view of Sam's draft, so it
answers as the edit page does. A list for someone who
organizes nothing is empty. Proved by MatrixTests in
api/tests/test_tokens.py.

- Missing or bad credentials: 401 with
  WWW-Authenticate: Bearer. A token in the address: 400,
  never checked.
- Only organizers make tokens, on the API tokens page,
  after giving the password again; at most five active,
  each expiring in 7, 30, or 90 days. Revoking one asks
  for the password again too.
- Making, revoking, and every change made with a token
  are recorded; the record names the token.

## Planned rows

- Chapter 70: volunteers, a role separate from
  organizers.

## Sign-in by default (Chapter 39)

LoginRequiredMiddleware sends a visitor to sign in for
every page whose view is not marked login_not_required.
Public: the home page, the event list, and the event
page, listed in config/tests/test_public.py (PUBLIC),
and allauth's own pages. The per-view sign-in checks
(LoginRequiredMixin, login_required) were removed;
permission checks stay in the views. A visitor now gets
the sign-in page for every method on every other page.

## The attendee download (Chapter 41)

The download answers exactly as the attendee list does
(DownloadMethodTests): its organizers and the
administrator, GET and HEAD; anyone else 403, recorded,
or 404 for a hidden draft. Each GET is recorded as an
allowed download_attendees event.

## Pictures (Chapter 42)

The pictures page and photo removal answer as the edit
page does: the event's organizers who may change events;
others 403, recorded, or 404 for a hidden draft. The
media view is public under login by default and decides
each file by its row's rule (docs/design/uploads.md).

## Check-in (Chapter 46)

The door page, its buttons, and the scan answer the
same people. A check-in code never replaces these checks.

| Person          | Door page | Scan a code |
|-----------------|-----------|-------------|
| Visitor         | sign in   | sign in     |
| The member      | 403       | 403         |
| Other organizer | 403       | 403         |
| Administrator   | 403       | 403         |
| Organizer       | ok        | ok          |

- Every refusal by a signed-in person is a refused
  check_in AuditEvent, with its reason when the place or
  the window refused it. A draft's door page: 404.
- A member sees only their own code and waitlist entry:
  another member's is 404, recorded (view_code,
  leave_waitlist).
- Volunteers, a separate role: Chapter 70.
