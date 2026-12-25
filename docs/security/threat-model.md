# Otahque threat model

Status: Drafted in Chapter 59, for review. Not approved.
Method: the four questions of OWASP's Threat Modeling
Cheat Sheet, with STRIDE prompts at each trust boundary.
Scope: the code at the end of Chapter 59, on one server,
before deployment (Chapters 63 and 64).

## 1. What are we working on?

### Assets

- Accounts (email, display name), in accounts_user: the
  member, and staff in the admin.
- Password hashes, in accounts_user: nobody; Argon2id.
- Authenticator secrets and recovery seeds, in
  mfa_authenticator: nobody; encrypted.
- Profiles (phone, company, college, website; 31), in
  accounts_profile: the member, and the organizers of an
  event they joined, through its download.
- Registrations and answers (31, 38): the member, the
  event's organizers, and administrators.
- Attendee downloads (41), made on request: the event's
  organizers.
- Photos (42), in media/: per photo, through
  config.views.media.
- API tokens (50): nobody; only a hash is kept.
- Webhook secrets (52): administrators; encrypted.
- The audit trail (30): administrators, read-only.
- DJANGO_SECRET_KEY and OTAHQUE_ENCRYPTION_KEYS, in .env:
  whoever runs the server.

Members' personal data are the email, name, phone, the
facts and answers given to an event, and photos. No
payment data exists (one community, free events).

### Actors

- Visitor: reads published events, signs up, signs in,
  and sends CSP reports.
- Member: registers, cancels, edits their profile, and
  sets up two-factor sign-in.
- Organizer: manages their assigned events, sees their
  attendees, and uses API tokens.
- Administrator: the admin site (staff), webhooks, and
  organizer assignments.
- Partner's server: receives signed webhooks and reads
  the public API.
- Attacker: anything a visitor can do, plus perhaps a
  stolen password or a copy of the database.

### Data flows and trust boundaries

Figure 59.1 in the book. Five boundaries:

- B1 Browser to Otahque: every page, form, htmx request,
  the live socket, and CSP reports.
- B2 Program to the API: bearer tokens and sessions.
- B3 Otahque to partners: webhooks out (Chapter 52).
- B4 Otahque to the mail server and sign-in providers.
- B5 Otahque to its data: PostgreSQL, media files, the
  .env file, and backups.

## 2. What can go wrong? (STRIDE per boundary)

S spoofing, T tampering, R repudiation, I information
disclosure, D denial of service, E elevation of
privilege. R1 to R20 are in the risk register; a
chapter number means that chapter's control.

- B1. S: a stolen password (R1); a session left open
  (R15). T: CSRF (R2). R: admin changes (R6). I: who is
  a member (R3); XSS (R4). D: a flood of CSP reports
  (R9). E: staff without a second factor (R5).
- B2. S: a stolen token (R7). T: overposting (R18). R:
  token use is audited (50). I: other members' data
  (R16). D: throttles (51). E: a token beyond its scopes
  (50).
- B3. S: a fake Otahque; partners check signatures (52).
  T: a changed body; signed (52). R: delivery rows
  (52). I: the secret in a copy of the table (R8). D: a
  slow partner (52). E: a webhook to the inside (R10).
- B4. S: a provider's account (27). I: email to the
  wrong owner (27). D: the mail server down (58).
- B5. T: a changed row, by whoever has the database.
  I: a copy of the database (R8, R11). D: a lost cache
  table (58). E: a lost key (R12).

## 3. What are we going to do about it?

docs/security/risk-register.md lists each risk with its
control, its test, and who owns what is left.
docs/security/asvs.md maps the controls to ASVS 5.0.0.

## 4. Did we do a good enough job?

Each control has a test or says "not verified". This
model is reviewed again when a boundary is added:
deployment (63, 64), tenants (69), AI providers (74, 75).
It does not prove Otahque secure; Chapter 60 attacks it.
