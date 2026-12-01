# ADR-004: Access rules in model methods and groups

## Status

Proposed, November 2026 (Chapter 30). The choice follows
the user's decisions of 18 November 2026 (Chapter 30
P2-P4); this record is not yet reviewed or accepted.

## Context

Otahque must answer "may this person do this to this
event?" on every page, in the admin, and later in the API.
The answer depends on a role (may organize) and on a
relationship (organizes this event). Django's model
permissions are per model, not per event, and its
ModelBackend returns no permissions for an object.

## Options

- A: model methods on Event (has_organizer,
  is_visible_to, can_be_edited_by), with Django groups
  for roles; every view calls one method.
- B: policy functions in a separate module.
- C: django-rules: predicates behind
  user.has_perm(perm, event).
- D: django-guardian: a permission row per member and
  event.

## Decision

Option A. Groups Organizers and Administrators are
created by a migration; events.manage_organizers guards
the Organizer access page.

## Consequences

- One place to read and test each rule; the matrix in
  docs/design/permissions.md has a test per row.
- has_perm(perm, obj) is not used: Django answers True
  for any active superuser before a backend is asked, so
  C would let every superuser manage every event.
- D would repeat OrganizerAssignment as permission rows.
- Changing a group's permissions needs a migration; since
  Chapter 41, ensure_groups puts back the list in
  accounts/roles.py and reports any difference.

## Revisit when

- The API (Chapter 50) needs the rules in a shared
  module (option B).
- Communities (Chapters 67-68) make organizing rights
  per community.

## Update, Chapter 37

The editing pages became classes. ManageEventMixin fetches
the event through event_to_manage(), so the rule is still
the Event methods and deny() (404 or 403, recorded). It is
written left of the generic view; a test checks that its
get_object() is the one each view uses. The option of
UserPassesTestMixin was compared in the chapter and not
used: it answers 403 for a hidden draft and records
nothing.
