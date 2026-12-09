# Terracotta & Ink: UI upgrade report

9 December 2026, branch `ui-improvements`. Uncommitted: no
commit, push, merge, or deploy was made. Plan and decisions:
`ui-upgrade-plan.md`. System: `design-system.md`,
`motion-system.md`, `frontend-architecture.md`.

## What changed

- **Foundation.** Semantic tokens replace colour-named ones
  across `source.css`; new light and warm dark themes
  (daisyUI `otahque`, `otahque-dark`); Space Grotesk,
  Manrope, and IBM Plex Mono, self-hosted with
  metric-matched fallbacks; motion tokens.
- **Shell.** Editorial nav with the two-ring mark, an
  animated current-page bar, compaction on scroll, Escape
  to close the mobile menu. A new ink footer with three
  link lists, the support line, the request reference, and
  a theme switch.
- **Home.** Hero ("Good things happen when people come
  together.") with The Gathering (Three.js, with an SVG
  drawing as fallback); the event finder; "Coming up" with
  the next real event as a poster card and the next ones
  as cards (or an honest empty state); the 01 Discover, 02
  Organize, 03 Welcome flow drawn on scroll; a belief band
  on ink with three true statements; a closing call to
  action, and the organizers' band with the original
  permission branches.
- **Event cards.** Vertical cards with a cover, or a
  typographic poster when there is none; the date stamp
  cuts into the cover; hover lift only on fine pointers.
- **Event page.** Display title, larger cover, surface
  panels, a sticky registration panel with depth.
- **Sign-in pages.** A two-column layout for visitors with
  the Gathering drawing beside the form; all copy kept.
- **Work pages.** Organizer and member pages take the new
  tokens, type, and depth; layouts and behaviour unchanged.
  The check-in desk keeps large targets and no motion.
- **Error pages.** Larger display heading; the stand-alone
  500 page gets a wordmark and `color-scheme`, still
  without context or JavaScript.

## Verification (commands actually run)

| Check | Result |
|---|---|
| `manage.py test --parallel 4` (PostgreSQL 18, local throwaway cluster) | 1078 tests, OK |
| `manage.py test events.tests.test_events events.tests.test_design_system` after the last edits | 227 tests, OK |
| `manage.py check` (part of the test run) | No issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| Rule 1 (65 characters) on every Python file, template, and script touched | No long lines after fixes |
| `npm run build` | CSS and JS built |
| Playwright screenshots: sideways overflow and console errors | None on the pages below |

Before the work: 1067 tests passed on the same database.

New and rewritten tests (`events/tests/test_design_system.py`,
`events/tests/test_events.py`): posters on coverless cards
(with escaped titles), the saved theme applied before the
stylesheet, the switch hidden without JS, both themes in
the stylesheet, dark tokens outside any cascade layer, the
footer's links for visitors and members, the scene and its
drawing on the home page, and no scene script on other
pages. The old "no 3D scene" assertions were replaced by
positive ones, not deleted.

## Screenshots

`docs/design/screenshots/2026-12-09/before/` (12) and
`after/` (25), from local fictional demo data
(`@demo.otahque.example`). Widths checked: 320, 390, 768,
1440, 1920; dark theme; reduced motion; JavaScript off.

## Measurements

| Asset | Raw | Gzip | Loaded on |
|---|---|---|---|
| `site.css` | 218 KB | 30 KB | every page (was 177 KB raw) |
| `build/home.js` (GSAP + loader) | 117 KB | 46 KB | home only |
| `build/gathering-*.js` (three, tree-shaken) | 551 KB | 138 KB | home, wide screens with WebGL, on idle |
| Fonts (4 WOFF2) | 76 KB | — | Manrope and Space Grotesk preloaded |

The removed vendored three files were 2.1 MB unminified.
Lighthouse was not run (no Lighthouse CLI in this
environment); measure it before release.

## Bugs found and fixed during the work

- Dark theme never applied: dark tokens sat in `@layer base`
  and lost to the unlayered light `:root`. Moved out; test
  added.
- Hero headline invisible: GSAP read CSS `translateY(108%)`
  as pixels; `fromTo` now names `y: 0`.
- Reveals hid content from screen readers (`autoAlpha`);
  now `opacity`.
- `site.js` declared `root`, clashing with `live.js` on the
  event page; renamed.
- Headings in dark panels were invisible (a base heading
  colour); removed.
- The registration panel's utility classes overrode the
  component; removed from `panel.html`.

## Skills used

ui-ux-pro-max (palette, contrast, UX checks), frontend-design
and design-system (token architecture, editorial direction),
Emil Kowalski's emil-design-eng, animate, and
improve-animations (easing, durations, reduced motion),
gsap-core, gsap-timeline, gsap-scrolltrigger, and
gsap-performance (hero and scroll work), threejs-fundamentals,
threejs-lighting, threejs-materials, and threejs-performance
(The Gathering), webapp-testing (Playwright screenshots),
and the project's otahque-ui skill (house rules).

## Limitations and open items

- Node.js here is 24.11.1; the project pins 26.13.0. The
  build ran on 24; rebuild on 26.13.0 before committing.
- GSAP and esbuild are new dependencies (rule 5 needs the
  author's decision; the brief asked for GSAP).
- The otahque-ui skill text still describes the 5 December
  green and yellow look; update it if this look is kept.
- `atkinson-next-latin.woff2` is no longer used; kept until
  the author decides.
- Admin pages were not restyled (Django admin keeps its
  own look); the developers and API token pages take the
  new tokens only.
- The 404/403 pages were checked through tests and
  templates; locally `DEBUG` is on, so the browser shows
  Django's debug page instead.
- Screenshots in `docs/design/screenshots/2026-12-09/` add
  8.3 MB; drop them before committing if the repository
  should stay small.
- Reading another checkout's `.env` for database
  credentials was refused by the permission system; a
  throwaway local PostgreSQL 18 cluster was used instead.
  `.env` was not touched.

## Follow-up, 9 December 2026: wider page, tighter top

Asked for: less side space, less space between the header
and the content, responsive on phone and desktop, and the
otahque-ui skill updated to this look.

- `--page-max` 86rem → 120rem (`<main>` uses
  `max-w-(--page-max)`); gutters 1rem / 1.25rem (40rem) /
  1.5rem (64rem), was 1rem / 1.5rem / 2rem; nav and footer
  share them.
- Space under the nav: `<main>` top padding 1.5rem →
  0.75rem (1rem from 40rem); nav 4.5rem → 4rem high; home
  hero top padding and `min-height` reduced; event page
  hero top padding reduced.
- `.event-grid` gains a fourth column from 100rem, so cards
  stay a sensible size on wide screens.
- `.claude/skills/otahque-ui/SKILL.md` now describes the
  Terracotta & Ink rules: tokens, themes, type, widths,
  motion, and the screenshot checks.
- Checked: full suite 1078 OK, `makemigrations --check`
  clean, rule 1 clean; screenshots at 320, 390, 1440, and
  1920 px of home, events, event page, sign-in, my
  registrations, my events, editor, and check-in desk; no
  sideways scrolling or console errors.
- Line endings in the files edited by scripts were
  converted back to LF.

## Follow-up, 9 December 2026: plain white

The cream page read as a template. Five backgrounds were
compared on the real home, events, and editor pages (plain
white, neutral paper, cool stone, olive mist, dark by
default); the author chose plain white, with the dark theme
kept on the footer switch.

- Light tokens: `--canvas` and `--surface` `#ffffff`,
  `--surface-sunk` `#f6f6f4`, `--stone` `#ececea`, `--line`
  `#e4e4e0`; daisyUI base 100/200 white, 300 `#ececea`;
  text on terracotta and other fills white; `theme-color`
  `#ffffff`. The card ring's hairline went from 8% to 12%
  ink so white cards still have an edge on a white page.
- Plain `.badge` ("Not yet" on the check-in desk and the
  attendee list) gets a sunk fill and a line, since it had
  no edge on white.
- Contrast on white: ink 15.48, muted 6.47, link 7.84, text
  on terracotta 5.85, field border 3.66: all AA.
- Dark theme unchanged. Posters and The Gathering keep the
  brand colours.
- Then, at the author's request: the 3D plinth is a cool
  stone (`#b3bcc0`; the warm studio light renders it as
  neutral grey, not cream), and the sign-in drawing's
  plinth matches. Notices (`.notice-card`, `.live-banner`)
  use a much paler fill (`--now-soft` `#fcf7ec`,
  `--warning-soft` `#fcf6e9`) with a thin brass edge;
  warning ink on that fill is 6.7:1.
