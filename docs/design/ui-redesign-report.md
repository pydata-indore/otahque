# The Reading Room: redesign report

Dates: 24 and 25 December 2026. Status: merged into the
local `main` on 25 December; not pushed or deployed.

## What was wrong

The previous look (white page, terracotta, Space Grotesk)
was tidy but plain. From 22 screenshots of the real pages:

- The home page opened on a 3D shape that said nothing
  about events, and cost a 551 KB script.
- Most controls were outlined boxes, so nothing stood out.
- Event lists were bordered cards of equal weight, and
  repeated their facts in small grey text.
- Phones showed desktop cards, stacked.
- My registrations, the page a member opens at the door,
  looked like an admin table.

## Three directions

Compared on paper against the same content; only the
chosen one was built.

| | Quiet Library | Dusk Studio | Alpine Focus |
|---|---|---|---|
| Feel | Ivory paper, forest, serif | Blue-black, lavender | Cool white, slate, sans |
| For | Warm, calm, good with photographs | Easy on the eyes in the evening | Crisp for tables and forms |
| Against | Weak in a dark room | Heavy as a daytime default | Close to any product dashboard |

**Decision:** Quiet Library for the light theme and Dusk
Studio for the dark one, with the same type and shapes.
They answer the same question at different hours. Alpine
Focus was dropped: it suited the organizer pages, but made
the public ones look like software rather than a community.

**Revisit if** Otahque gets its own brand, or most use
turns out to be organizer work on large screens.

## What changed

- **Home:** headline with search, a photograph carrying the
  next event's pass, upcoming events, three steps,
  questions, and a part for organizers. No invented
  quotes, logos, or numbers.
- **Events:** pictures lead on desktop; on phones the list
  becomes rows led by date, title, and places.
- **Event page:** larger title and cover, a facts strip,
  and one registration panel.
- **My registrations:** each place is a pass.
- **Organizer pages:** editor, attendees, check-in, and
  reports keep their structure, with quieter controls. The
  two report pages joined the Ledger frame.
- **Sign-in, error pages, and emails** follow the same look.
- **Theme:** Light, Dark, or System, in the footer.
- **Movement:** a cross-fade between pages; an event's
  picture grows into its page. Home has one entrance.

No route, form field, permission, model, or migration
changed. CSRF, sessions, and access rules are untouched.

## Components

| Component | Where |
|---|---|
| Pass | `.pass`, `events/hero_pass.html`, My registrations |
| Event card and phone row | `events/event_card.html` |
| Buttons, chips, tabs, switch | `source.css`, `@layer utilities` |
| Ledger frame, rail, sheet, bands | `templates/ledger.html` |
| Facts strip, registration panel | `events/detail.html` |
| Table card, meter, status pill | `source.css`, `status_pill.html` |
| Row menu, empty state, notices | `row_menu.html`, `source.css` |
| Theme switch | `includes/site_footer.html` |

## Dependencies

| | Decision | Why |
|---|---|---|
| GSAP 3.15.1 | Kept, home page only | Already there; draws the entrance and steps |
| Three.js | Removed | Only drew the old shape |
| Newsreader 5.3.1 | Added as a 40 KB font file | Replaces Space Grotesk; OFL |
| Lenis | Not added | Changes how scrolling feels, for little gain |
| Vanta | Not added | Needs Three.js; decoration only |

The skills used were the ones already installed. The
interface-design skill was read on GitHub but not installed:
it overlaps them. UI/UX Pro Max suggested bright amber and
blue blocks, which the brief ruled out.

## Checks

- **Tests:** 1,084 pass with the project's own settings.
  `check` and `makemigrations --check` are clean. The tests
  about the old 3D artwork were replaced by tests for the
  pass, the three-way theme switch, and reduced motion.
- **Layout:** 32 pages in both themes at 320, 375, 768,
  1024, 1440, and 1920 px (384 checks): nothing scrolls
  sideways and no browser errors.
- **Accessibility:** axe found nothing on those 32 pages in
  either theme, after two fixes (Copy buttons on dark code,
  table headings). All token pairs pass AA. Tabbing through
  four pages, every stop shows its focus. The phone menu
  opens by keyboard and Escape returns focus.
- **Without JavaScript:** links, search, and content work;
  the theme switch hides.
- **Reduced motion:** no page animation, no entrance.
- **A member's path:** sign in, register, and live search
  work in Edge 159.

### Speed

Measured on this laptop against the development server, so
they compare pages; they do not predict real visitors.
Phone is 390 px with a 4x slower processor and 10 Mbps.

| Page | Phone: main content | Desktop: main content | Phone: weight |
|---|---|---|---|
| Home | 1.36 s | 0.18 s | 743 KB |
| Events | 1.03 s | 0.27 s | 346 KB |
| One event | 1.19 s | 0.31 s | 632 KB |

Layout shift on phones was 0.09 to 0.11, because the menu
folded late; it is now 0 on all three pages. The slowest of
a few taps on the slowed phone took 136 ms (one run).

## Known limits

- **Covers are too heavy.** Every cover is one 1440 px JPEG
  (about 210 to 280 KB), so Events weighs 3.3 MB on a
  desktop. Smaller stored copies would fix it; that is a
  storage change, so it is left for its own ticket.
- Tested in Edge and Chromium only, not Safari or Firefox,
  and not with a screen reader or on a real phone.
- The page-change animation needs a recent browser; others
  load pages normally.
- Built with Node.js 24.11.1; the project pins 26.13.0, so
  rebuild with that version before pushing.
- `monitoring/__checks__/browse-events.spec.ts` looks for
  `a.event-title`, a class the list no longer had even
  before this work. It needs `a.event-card-title`.
- The branch starts from the email work (pull request 163),
  not from the later chapter branches.

## Screenshots

`screenshots/2026-12-25/`: nine pages before, and after in
both themes, at 1440 and 390 px.

## The brief's document names

| Asked for | Here |
|---|---|
| DESIGN_SYSTEM.md | `design-system.md` |
| UI_UX_GUIDELINES.md | `ui.md`, `motion-system.md` |
| FRONTEND_ARCHITECTURE.md | `frontend-architecture.md` |
| UI_REDESIGN_REPORT.md | this file |
