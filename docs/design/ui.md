# Otahque UI design

How Otahque's pages look and behave, and why. The layout
was decided on 3 December 2026 after three directions
were compared (`design-preview/hackathon/`, with its
`BRIEF.md`): the "Ledger" frame, with the "When you
publish" box from the "Launch" direction.

The look was redrawn on 5 December 2026 (audit:
`docs/design/audit-2026-12-05.md`). The earlier blue
theme, gradients, uppercase kickers, and 1.25rem
corners read as a generic template. The new look takes
its colours from what people hold at a community
event: a lanyard green for action, a badge yellow for
"now" and "you are here". The rest stays quiet.

The look was redrawn again on 9 December 2026: "The
Modern Community Editorial", in the Terracotta & Ink
palette, with Space Grotesk, Manrope, and IBM Plex Mono.
Tokens, type, and dark theme: `design-system.md`. Motion:
`motion-system.md`. Build and scripts:
`frontend-architecture.md`. Plan and evidence:
`ui-upgrade-plan.md`, `ui-upgrade-report.md`. The
layouts below (Ledger, editor, event page) are unchanged;
only the colour, type, and depth sections changed.

## Principles

1. Say what will happen before it happens: what blocks
   publishing, what publishing does, who is told.
2. One main action a screen. Cancelling and deleting
   look quieter and sit last.
3. Words, not colour alone: a section needing work says
   "To do"; an error says "Has errors".
4. Nothing typed is lost: "Save and publish" saves
   first; there is no bare Publish on the edit page.
5. Every page works at 390 px wide without sideways
   scrolling, and without JavaScript.
6. Change the layout, keep the behaviour: existing
   text, ids, and links that tests or readers rely on
   stay as they are.

## Foundations

### Colour

The daisyUI themes `otahque` and `otahque-dark` in
`static/otahque/source.css` hold daisyUI's colours;
`:root` holds the design's own semantic tokens. Full
table, with contrast ratios: `design-system.md`.

| Token | Light | Use |
|---|---|---|
| `--action` (`--color-primary`) | `#ac432b` terracotta | Main actions, the current tab |
| `--action-ink` | `#8e3520` | Links and terracotta text (7.84:1 on white) |
| `--action-soft` | terracotta tint | Date tiles, chips, avatars |
| `--now` / `--now-soft` | brass | Happening now; notices |
| `--olive` / `--olive-soft` | botanical olive | Second accent: confirmed, the organizers band |
| `--ink` | `#232520` | Text |
| `--ink-surface` | `#232520` | Dark bands: belief band, footer, help panel |
| `--canvas` | `#ffffff` | Page background |
| `--surface` | `#ffffff` | Cards, sheets, fields; a hairline ring sets them apart |
| `--line` / `--line-strong` | stone / `#8c8576` | Rules; field borders (3:1) |
| `--muted` | `#5e5f55` | Second lines (4.5:1 on canvas) |
| `--danger` (`--color-error`) | red | Errors, delete |

No gradients outside the 3D artwork's lighting and no
glass. Terracotta does every action; brass is rare, so
it is noticed, and never carries text on light paper
(use `--brass-ink`).

### Shape and depth

- `--radius-box` (0.75rem) for cards, sheets, tables.
- `--radius-field` (0.5rem) for fields, buttons, tiles.
- 9999px for pills: status, format, chips.
- `--ring`: a one-pixel ring with a short shadow, so a
  card reads as paper on the page, not as floating.
  `--ring-hover` lifts a card that is a link.
- No coloured left edges. One eyebrow, on the home
  hero only, with a short brass rule.

### Type

- Space Grotesk (headings, display), Manrope (body,
  16px, line-height 1.6), IBM Plex Mono (codes, date
  tile months, step numbers). All self-hosted WOFF2,
  OFL (`static/otahque/fonts/README.md`), with
  metric-matched fallbacks so the swap does not shift.
- Nothing smaller than 13px.
- Page titles `--display-m`; the home headline
  `--display-xl` (`clamp`), tight tracking.
- Labels are sentence case at normal tracking.

### Icons

Heroicons 2.2.0, outline, MIT (`static/otahque/icons/`),
drawn by `{% icon "name" %}` from
`events/templatetags/otahque_icons.py`. Always
`aria-hidden`; the words beside them carry the meaning.

### The date tile

A stamp: the month in Plex Mono over the day in
Space Grotesk, on terracotta tint; on event cards it
cuts into the cover's lower edge. Brass while the
event is happening. It is `aria-hidden`; the
time in words follows it.
### Size

- Touch targets at least 2.75rem (44 px) high.
- Breakpoints: 40rem (two-column facts), 48rem (facts
  strip), 56rem (event page columns, sticky panel),
  64rem (editor rail and side panel).

## Cascade layers

Tailwind builds `site.css` from `source.css`
(`npm run build`; never edit `site.css` by hand).
daisyUI's rules land in the `utilities` layer, which
beats `components`. So:

- New component styles go in `@layer components`.
- A rule that changes a daisyUI class's own box
  (`.btn` width, background, radius) must go in
  `@layer utilities`, or it silently does nothing.
- A grid column that holds content that may be wide
  is `minmax(0, 1fr)`, never a bare `1fr` or the
  implicit `auto`, so a scrolling row scrolls inside
  the page instead of widening it.

## Layouts

### The Ledger frame (every other page)

Template: `templates/ledger.html`. A page head (crumbs,
`h1`, status pill, one intro line, actions), then up to
three columns from 64rem: a rail, the main column, and a
side panel. A page fills only what it has. Below 64rem
the rail is a row of chips and the side panel follows
the main column.

| Part | Component |
|---|---|
| Main column | `.sheet`: one white card, a `.band` a part |
| Lists | `.ledger-rows`; `.event-grid` of `event_card.html` |
| Tables | `.table-card` with `.data-table stack-table` (rows become cards below 48rem) |
| One event's pages | `{% event_rail event %}` |
| Account pages | `includes/account_rail.html` |
| Administrator | `includes/admin_rail.html` |
| Lists with filters | `.toolbar` above the list: search, tabs, chips |
| What will happen | ink `.publish-effects` panel |
| Cannot be undone | `.danger-zone` |

The event rail offers only pages the viewer may open;
its rules are in `events/templatetags/otahque_event.py`,
and change with the views' own rules.

Pages that differ: the home page has a lead with a
search, a card for the next real event beside the lead
on desktop, up to two later events below it, and a
band for organizers. When no event is coming up, the
existing empty state takes the card's place. Directory
cards use small cover thumbnails so the date, time,
place, and availability lead the scan. Below 40rem,
the directory thumbnails are hidden to leave room for
those facts; the featured home cover stays visible.
The event page keeps its hero and facts strip (below);
sign-in pages have no head, and show the ink panel to
visitors or the account rail to members.

### The event editor (new and edit pages)

Templates: `events/form.html`, `events/edit.html`, with
`editor_rail.html`, `publish_panel.html`,
`editor_buttons.html`, `event_fields.html`.

- Head: crumbs, title with status pill, and the
  actions (Preview page, Save changes, Save and
  publish with a count of what is left). Sticky from
  64rem.
- Rail (left): one link a section, marked "To do" or
  "Has errors"; then links to the event's other pages.
- Sheet (middle): one white card, a band a section:
  About the event, When, Registration, Check-in,
  Questions. Field order inside a section comes from
  `SECTIONS` in `events/forms.py`.
- Panel (right): "Before you can publish" (the checks
  of `Event.readiness()`, read from the saved row) and
  "When you publish"; for a published event, places
  taken and Cancel event.
- Below 64rem: the rail becomes a scrolling row of
  chips, then the panel, then the form. The panel
  moves below the form when there are errors to
  correct, or when it holds Cancel event.

### The event page

Template: `events/detail.html`.

- Draft banner for its editors: how many things are
  left, or "Ready to publish.", and Back to the editor.
- Crumb back to All events. Hero: title, live status,
  organizers; the
  cover beside them from 56rem, above them on phones.
- Facts strip: Starts, Ends, Where (with the format
  pill), Places, as one row from 48rem.
- Content and registration panel side by side from
  56rem; with nothing to read, the panel takes the
  whole row, its action kept to a comfortable width.
- On phones, "Go to registration" sticks to the foot
  of the screen, and steps aside while the panel is
  on the screen.
- Organizer tools: one card of pill links, then
  Publish or Cancel event.

## Components

- Sheet, band, rows, rails: see the Ledger frame.
- Status pill (`status_pill.html`): Draft, Published,
  Cancelled.
- Format pill (`format.html`): wherever the place is
  shown.
- Checklist (`publish_panel.html`): met items in the success colour;
  each to-do item links to its field.
- Consequence box (`publish_panel.html`): ink; what
  publishing does.
- Danger zone (edit page, publish panel): red edge,
  last on the page.
- Error summary (`includes/error_summary.html`):
  `role="alert"`, each item linked to its field.
- Notice card (edit page): who is told about a change.
- Choice tiles (radio groups in the editor): a row
  from 40rem, a column below.
- Registration button (`registrations/panel.html`):
  full width, solid terracotta, on `.btn-primary` only.
- Row menu (`row_menu.html`): rarer actions behind
  a `<details>` button, so it opens without JavaScript.

## States every screen covers

Empty (new event), invalid (errors shown), draft,
published, cancelled, ended, and full. A screen change
is checked in each state it can be in.

## Accessibility

- Text at least 4.5:1 against its background.
- Every state in words as well as colour; marks that
  are only decoration are `aria-hidden`.
- Visible focus: a 2px primary outline, offset 2px.
- Headings in order; each section labelled by its
  heading (`aria-labelledby`).
- Errors: a summary at the top, each item linked to
  its field, and the field marked `aria-invalid`.
- Movement respects `prefers-reduced-motion`.

## Copy

Plain words and full sentences in sentence case:
"Save and publish", "Back to the editor", "1 thing
left before it can be published." Say the consequence
("Cancelling it later cannot be undone.") rather than
"Are you sure?".

## Known gaps

- A cancelled event's page still shows the "Live"
  label and the registration panel.
- Hackathon sections (tracks, schedule, prizes, rules,
  partners), community name, and application review
  are planned, not built.
- A rail's current chip can start out of view on phones.
- Attendee list and Organizer access are not yet
  searched or paged (audit, "Deferred").
