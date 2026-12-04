# Otahque UI design

How Otahque's pages look and behave, and why. Decided
on 3 December 2026 after three directions were compared
(`design-preview/hackathon/`, with its `BRIEF.md`): the
"Ledger" layout, with the "When you publish" box from
the "Launch" direction, in the site's own rounded look.

Ledger is a layout, not a new look. Pages keep the
rounded cards, soft shadows, and gradient hero the site
already had; boxes are never made sharp.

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

The daisyUI theme `otahque` in `static/otahque/source.css`
holds the named colours:

| Token | Value | Use |
|---|---|---|
| `--color-primary` | `#0759ce` | Main actions, links |
| `--color-neutral` | `#142b46` | Navigation, dark panels |
| `--color-base-200` | `#f4f6f9` | Page background |
| `--color-base-300` | `#d5dde8` | Strong borders |
| `--color-success` | `#1d6b38` | Done, published |
| `--color-error` | `#b42318` | Errors, danger |
| `--color-warning` | `#fdf0d2` | Drafts, to do |
| `--color-info` | `#dceafe` | Information |

Beside them, a small fixed palette:

| Value | Use |
|---|---|
| `#dbe4f0` | Card and field borders |
| `#1b344e` | Card headings |
| `#53677c` | Muted text (meets 4.5:1 on white) |
| `#176c76` | Small uppercase labels (kickers) |
| `#142b46` to `#1b827f` | Hero gradient |
| `#0759ce` to `#087f91` | Registration button gradient |

Format pills: in person blue (`#f2f7fc` on `#24405e`),
online teal (`#eaf7f5` on `#12585a`), hybrid violet
(`#f4effd` on `#4b3480`).

### Shape and depth

- `--radius-box` (1.25rem) for cards, panels, and the
  editor's form sheet; 1.5rem for the event hero.
- `--radius-field` (0.75rem) for inputs, choice tiles,
  and rail links.
- 9999px for pills: status, format, organizer links,
  the registration button.
- Shadows are soft and blue-grey: `0 8px 24px #182e460d`
  for editor cards, `0 10px 28px #182e4610` for public
  cards. Borders do the separating; shadows only lift.

### Type

- Page title: 1.375rem in the editor; up to 3.5rem
  (`clamp`) in the event hero, weight 800.
- Card headings: 1rem to 1.3rem, weight 700 to 800.
- Field labels and group legends: 0.75rem, weight 600.
- Kickers: 0.75rem to 0.78rem, uppercase, tracked.
- Body: 0.9375rem in panels, 1.05rem for descriptions.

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
| Lists | `.ledger-rows`; `.media-rows` with pictures |
| One event's pages | `{% event_rail event %}` |
| Account pages | `includes/account_rail.html` |
| Administrator | `includes/admin_rail.html` |
| Lists with filters | `.filter-rail` in the rail's place |
| What will happen | navy `.publish-effects` panel |
| Cannot be undone | `.danger-zone` |

The event rail offers only pages the viewer may open;
its rules are in `events/templatetags/otahque_event.py`,
and change with the views' own rules.

Pages that differ: the home page has a short gradient
lead and a strip of three steps above the frame; the
event page keeps its hero and facts strip (below);
sign-in pages have no head, and show the navy panel to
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
- Hero: kicker, title, live status, organizers; the
  cover beside them from 56rem, above them on phones.
- Facts strip: Starts, Ends, Where (with the format
  pill), Places, as one row from 48rem.
- Content and registration panel side by side from
  56rem; with nothing to read, the panel takes the
  whole row, its action kept to a comfortable width.
- On phones, "Go to registration" sticks to the foot
  of the screen until the panel is reached.
- Organizer tools: one card of pill links, then
  Publish or Cancel event.

## Components

- Sheet, band, rows, rails: see the Ledger frame.
- Status pill (`status_pill.html`): Draft, Published,
  Cancelled.
- Format pill (`format.html`): wherever the place is
  shown.
- Checklist (`publish_panel.html`): met items green;
  each to-do item links to its field.
- Consequence box (`publish_panel.html`): navy; what
  publishing does.
- Danger zone (edit page, publish panel): red edge,
  last on the page.
- Error summary (`includes/error_summary.html`):
  `role="alert"`, each item linked to its field.
- Notice card (edit page): who is told about a change.
- Choice tiles (radio groups in the editor): a row
  from 40rem, a column below.
- Registration button (`registrations/panel.html`):
  a full-width gradient pill, on `.btn-primary` only.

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
- On phones the site navigation wraps onto three or
  four rows, and a rail's current chip can start out of
  view.
