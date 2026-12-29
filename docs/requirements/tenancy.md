# Several communities on one Otahque

Status: Draft, pending review (Chapter 68).
Community names here are invented examples.

## The request

A second group, PyData Pune, asks to run its events on the
Otahque that PyData Delhi already uses.

## Who is involved

- Visitor: reads public pages without an account.
- Member: one account, in none, one, or several communities.
- Organizer: runs the events assigned to them.
- Administrator: runs one community.
- Owner: an administrator who is accountable for it.
- Site operator: runs the installation.

## Requirements

- TN-1: A community never sees another's drafts, attendee
  lists, answers, announcements, reports, or activity log.
- TN-2: One account serves every community a person joins.
- TN-3: Signing in gives no rights. Each private page checks
  the person's membership in that community.
- TN-4: A role (member, organizer, administrator, owner)
  applies to one community only.
- TN-5: A community can have several administrators and
  organizers, and exactly one current owner.
- TN-6: The owner offers ownership to an administrator, who
  has 7 days to accept. The change is one locked step.
- TN-7: An owner's account cannot become inactive before
  ownership has moved.
- TN-8: The site operator creates a community, with its
  owner, from a command. There is no request form.
- TN-9: Each community has its own address by name, such as
  pydata-pune.app.localhost, in development too.
- TN-10: Members sign in at one address; the community
  addresses share the session.
- TN-11: Each community has its own pages, event list,
  search, and sitemap. A directory lists only communities
  that chose to be listed. Unlisted is not private.
- TN-12: Old event addresses redirect to the first
  community.
- TN-13: Only the site operator uses the Django admin.
  Administrators get a members page and an activity log.
- TN-14: A community sets a logo and one accent colour from
  a contrast-checked list.
- TN-15: A community can be archived, exported, and purged
  30 days later. The activity log stays its two years.
- TN-16: Custom domains are optional, public pages only.

## Leaving and joining

A person joins a community when they first register for one
of its events, or when an administrator adds them. Leaving
ends the membership; the account and past registrations
stay. The owner cannot leave while they are owner.

## Recorded for later

Saved question sets belong to one community, and using one
copies its questions into the event. Not built in
Chapters 69 and 70.

## Who may do what

| Action | Member | Organizer | Admin | Owner |
|---|---|---|---|---|
| Register for an event | yes | yes | yes | yes |
| Run assigned events | | yes | yes | yes |
| Manage members, roles | | | yes | yes |
| Name administrators | | | | yes |
| Transfer ownership | | | | yes |
| Archive, export, purge | | | | yes |
