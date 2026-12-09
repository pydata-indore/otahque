# UI testing guide

**Captured:** 6 December 2026 on branch `ui-improvements` at
`7d70019`, before and after local UI fixes. This is a manual test
guide and a visual reference, not an approval of the UI. The
related issue record is the
[dated audit follow-up](design/audit-2026-12-05.md#follow-up-6-december-2026-ui-improvements).
All names, events, and accounts in these screenshots are fictional.

## Prepare a disposable review database

Use a throwaway local database and media directory; never seed a
shared or production database. Follow [local setup](../README.md)
for `.env`, dependencies, migrations, and `runserver`. Set a private
`OTAHQUE_DEMO_PASSWORD` before running
`python manage.py seed_demo --size large`. The command makes 1,000
fictional members, 120 published events, one draft, and one cancelled
event. The demo addresses use `@demo.otahque.example`. Create a
separate local superuser for the administrator pass.

For a close reproduction of this capture, prepare these extra
volumes in that *disposable* database before opening the browser:

| Fixture | Captured volume | Purpose |
|---|---:|---|
| Published Events | 120 | Ten 12-card public pages |
| Organizer's My events | 34 | Three pages, draft and cancelled tabs |
| Member's registrations | 33 | Three 12-place pages |
| Same member's waitlist | 15 | Test separate five-entry pages |
| One open event's attendees | 148 of 170 | Long attendee table and door list |
| Organizer access | 122 total events | Long administrator list |

The seed command supplies the public volume; add the role-specific
places, waiting entries, and organizer assignments using disposable
fixture data or the local admin. Open check-in for the chosen event
by placing its start before the current time and its end after it.
The captured users were a demo member (Lena 11), a demo organizer
(Bea 1), and a separate local administrator. Event IDs in the
reference images belong to this fixture; use the corresponding
events in a new fixture.

Use a clean browser context for each role. Capture at **390 px**
phone, **768 px** tablet, and **1440 px** desktop. Test keyboard
navigation at each role's main page. Before a screenshot, wait for
the page and any htmx/live update to settle, scroll through lazy
images, and confirm each visible image has `complete === true` and
`naturalWidth > 0`. A blank image still loading is not a UI defect.
For long pages, capture the top and the pagination or footer end.
Record URL, viewport, role, data volume, actual result, and any
console or network error with each new screenshot. The first Events
page in this capture had **12 of 12 card images loaded**.

## Visitor pass

| Screen and setup | Action | Expected result | Screenshot |
|---|---|---|---|
| Home, signed out | Open `/` at phone, tablet, desktop widths; use the primary call to action | Page and navigation fit; call to action reaches Events | [phone](assets/ui-testing-2026-12-06/visitor-home-390.png) |
| Events, 120 published | Open `/events/` at all three widths; scroll through all 12 cards | Range says 1–12 of 120; card images load; no page-wide horizontal overflow | [phone](assets/ui-testing-2026-12-06/visitor-events-390.png), [tablet](assets/ui-testing-2026-12-06/visitor-events-768.png), [desktop](assets/ui-testing-2026-12-06/visitor-events-1440.png) |
| Events, page 5 and last page | Use numbered links, Previous and Next; then open `?page=5` and `?page=10` | Ranges say 49–60 and 109–120 of 120; current page and available direction controls are clear | [middle](assets/ui-testing-2026-12-06/visitor-events-page-5-1440.png), [last](assets/ui-testing-2026-12-06/visitor-events-page-10-1440.png) |
| Events, filtered | Search `Python`, choose a format or places filter, and move to page 2 | Search and selected filters remain in the address and controls; matching range describes the filtered set | [search page 2](assets/ui-testing-2026-12-06/visitor-filtered-page-2-1440.png) |
| Events, no results | Search `not-a-match`, then clear filters | Distinct no-results message and recovery action; all events return after clearing | [no results](assets/ui-testing-2026-12-06/visitor-no-results-390.png) |
| Events, invalid page | Open `?page=999` | Current behavior is 404; log whether this recovery is acceptable for the product | [404](assets/ui-testing-2026-12-06/visitor-page-out-of-range-390.png) |
| Online card | Find an online event | One Online format indicator appears without a repeated location | [before](assets/ui-testing-2026-12-06/visitor-online-card-390.png), [after](assets/ui-fixes-2026-12-06/online-card-390.png) |
| Cancelled detail | Open a cancelled event's direct link | No live connection label; the panel says Event cancelled and registration cannot proceed | [before](assets/ui-testing-2026-12-06/visitor-cancelled-390.png), [after](assets/ui-fixes-2026-12-06/cancelled-detail-390.png) |
| Sign in | Open `/accounts/login/`; try bad credentials, then a demo account | Error is associated with the form; success reaches the account | [initial form](assets/ui-testing-2026-12-06/visitor-sign-in-390.png) |

Also open an upcoming, on-now, past, and full event. Check the
registration panel or waitlist invitation against each state. Test
the phone menu open/close and keyboard focus on its links. The
captured phone menu opened; the visitor pass found no JavaScript
page error or page-wide overflow on successful pages.

## Member pass

Sign in as a member with more than 24 active places and at least 15
waiting entries. Make one event eligible for a new registration and
another full with a waitlist.

| Screen and setup | Action | Expected result | Screenshot |
|---|---|---|---|
| My registrations, first page | Open `/registrations/` at 390, 768, and 1440 px | Places use 12-item pages; waiting entries use separate five-item pages; each section has its own result range | [before phone](assets/ui-testing-2026-12-06/member-registrations-p1-390.png), [after phone](assets/ui-fixes-2026-12-06/my-registrations-390.png), [tablet](assets/ui-testing-2026-12-06/member-registrations-p1-768.png), [desktop](assets/ui-testing-2026-12-06/member-registrations-p1-1440.png) |
| My registrations, middle/last | Use Next on each section; keep the other section's page selected | Waiting entries and places move independently; both counts and Previous/Next remain correct | [waiting page 2](assets/ui-fixes-2026-12-06/my-registrations-waitlist-page-2-390.png), [prior page 3 end](assets/ui-testing-2026-12-06/member-registrations-p3-bottom-390.png) |
| Filter failure state | Select only a status with no matching places, submit, then clear | No-match message and recovery link appear; waiting entries still have a clear meaning | [empty filtered list](assets/ui-testing-2026-12-06/member-filter-empty-390.png) |
| Registered event | Open a held place; open its check-in code, then the cancellation confirmation without committing it | Event shows the correct held-place action and code; cancellation requires its intended confirmation | [held event](assets/ui-testing-2026-12-06/member-event-place-390.png) |

Register for an eligible event and confirm the new active place in
My registrations. Join and leave a full event's waitlist in the
disposable fixture; check position, confirmation, and recovery.
Capture failures such as a closed registration window, a full event
without waitlist, or a form question left invalid. The registration
POST in this review created an active place; the waitlist action
still needs a separate browser pass.

## Organizer pass

Sign in as an organizer assigned to at least 25 events, including
one draft and one cancelled event. Choose an open event with more
than 100 attendees for the list and door checks.

| Screen and setup | Action | Expected result | Screenshot |
|---|---|---|---|
| My events, 34 assigned | Open `/events/manage/` at each width; use status tabs and title search | Status totals describe all assigned events; first page shows 1–12 of 34; tabs/search lead to matching data | [phone](assets/ui-testing-2026-12-06/organizer-manage-p1-390.png), [tablet](assets/ui-testing-2026-12-06/organizer-manage-p1-768.png), [desktop](assets/ui-testing-2026-12-06/organizer-manage-p1-1440.png) |
| My events, last page | Go to pages 2 and 3; use Previous and Next | Page 3 shows 25–34 of 34; selected tab or search survives page changes | [desktop last](assets/ui-testing-2026-12-06/organizer-manage-p3-1440.png) |
| Attendees, 148 active | Open Attendees; search name/email, filter attendance, and go to page 6 | 25 rows on page 1, 23 on page 6; whole-event totals and CSV remain complete; phone table has a scroll hint | [phone](assets/ui-fixes-2026-12-06/attendees-390.png), [desktop](assets/ui-fixes-2026-12-06/attendees-1440.png), [search](assets/ui-fixes-2026-12-06/attendees-search-390.png) |
| Door, 148 active | Open check-in, go to page 2, search a name, check in a matching person, then undo the same action | 25 rows per page; search narrows rows; whole-event count and row state follow the action | [first page](assets/ui-fixes-2026-12-06/check-in-390.png), [second page](assets/ui-fixes-2026-12-06/check-in-page-2-390.png), [checked-in state](assets/ui-testing-2026-12-06/organizer-door-checked-in-390.png) |
| Draft editor | Open the draft; inspect section tabs, publish readiness, save action, and phone layout | Missing requirements are named; Save and publish cannot silently publish an incomplete draft | [phone](assets/ui-testing-2026-12-06/organizer-editor-390.png), [desktop](assets/ui-testing-2026-12-06/organizer-editor-1440.png) |
| Publish failure | With the description missing, press Save and publish with JavaScript off | Draft stays draft and “Add a description” is shown | [failure](assets/ui-testing-2026-12-06/organizer-editor-errors-no-js-390.png) |

Repeat the door search and check-in with JavaScript disabled. The
review confirmed search and a check-in POST in both modes. Verify
counts with two organizer sessions to cover live updates and poll
fallback; that cross-session case has **not yet been verified**.
Check the event form's required fields and invalid dates before
capturing any claim about full form validation. Use a fresh draft
for publish/cancel/delete tests; those actions change fixture data.

## Administrator pass

Sign in as a local superuser with access to Organizer access. Use
the large fixture and inspect a second event's team as well.

| Screen and setup | Action | Expected result | Screenshot |
|---|---|---|---|
| Organizer access, 122 events | Open `/events/organizers/` at 390, 768, and 1440 px; search by title and go to page 5 | 25 rows on page 1, 22 on page 5; search and page links retain the query; the result range describes matches | [first page](assets/ui-fixes-2026-12-06/organizer-access-390.png), [last page](assets/ui-fixes-2026-12-06/organizer-access-page-5-390.png), [search](assets/ui-fixes-2026-12-06/organizer-access-search-390.png) |

Open a team, add a valid organizer, and try an invalid or unknown
email. Verify permission feedback and that a user without this
permission cannot open the route. These mutation and denial cases
are manual follow-ups, not claims established by the screenshots.

## Cross-cutting checks and capture rules

- With JavaScript off, navigate, search Events, submit member
  filters, and search/check in at the door. The captured Events
  fallback is [here](assets/ui-testing-2026-12-06/no-js-events-390.png).
- Use Tab and Shift+Tab through the phone menu, search, filters,
  pagination, table scroll region, and forms. Record the visible
  focus location and any trap or hidden control. Focus styling was
  present in CSS, but this is not a complete keyboard audit.
- Compare 390, 768, and 1440 px. Check clipped labels, controls,
  horizontal scrolling inside tables, page-wide overflow, and
  whether fixed or sticky actions cover content.
- For no-results, empty database, invalid page, and invalid form
  states, capture the message *and* the route back to a useful page.
- For live or lazy content, wait until the update is complete and
  confirm image `naturalWidth` before deciding a blank area is a
  defect. Keep the initial and settled screenshots if timing itself
  is the issue.
- Record a finding only after reproducing it. Put design ideas,
  including user-selected sorting, in a separate proposed section.

The [audit follow-up](design/audit-2026-12-05.md#follow-up-6-december-2026-ui-improvements)
contains confirmed findings, priorities, exact routes, and the
remaining verification gaps from this pass.

## Visual reference samples

The role tables link to baseline and updated captures. The four
images below preserve the baseline states that led to the fixes;
compare them with the after links in each row.

**Events, last page:** 12 cards and the 109–120 of 120 result range.

![Desktop Events last page with pagination and result range](assets/ui-testing-2026-12-06/visitor-events-page-10-1440.png)

**Cancelled detail:** conflicting Cancelled and Live labels, plus
the Registration panel farther down the page.

![Phone cancelled event detail with Live label and Registration panel](assets/ui-testing-2026-12-06/visitor-cancelled-390.png)

**My registrations:** a 15-entry waitlist precedes every paged
registration slice.

![Phone My registrations top showing the repeated waitlist](assets/ui-testing-2026-12-06/member-registrations-p1-390.png)

**Attendees:** 148 rows have no search or page controls.

![Phone attendee table with whole-list counts and horizontally scrollable columns](assets/ui-testing-2026-12-06/organizer-attendees-390.png)
