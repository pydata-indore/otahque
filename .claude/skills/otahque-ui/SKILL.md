---
name: otahque-ui
description: >-
  Build or restyle an Otahque page, template, or style in the
  site's agreed design: the Ledger layout in the Terracotta &
  Ink look of 9 December 2026 ("The Modern Community
  Editorial"). Use when changing any template under
  templates/ or an app's templates/, static/otahque/source.css,
  or a form's layout; when adding a field that pages show; and
  when asked to improve, polish, or check how a page looks.
---

# Otahque UI

The design is written down in `docs/design/ui.md`, with the
tokens and themes in `docs/design/design-system.md`, motion in
`docs/design/motion-system.md`, and the build in
`docs/design/frontend-architecture.md`: read them first. This skill is how to change a page without breaking
what the page already does.

## Rules that are easy to miss

- Keep the Terracotta & Ink look (`design-system.md`):
  plain white page and cards (no cream or tinted
  paper), cards set apart by `--ring`, ink text; terracotta
  (`--action`) for actions, `--action-ink` for links and
  terracotta text; brass (`--now`) only for "now" and
  notices, and never as text on light paper (use
  `--brass-ink`); olive as the quiet second accent. No
  gradients, glass, neon, or coloured left edges.
- Use semantic tokens (`--canvas`, `--surface`, `--ink`,
  `--muted`, `--line`, `--action*`, `--olive*`, `--now*`,
  `--success*`, `--danger*`), never a hex value or a
  colour name, so the dark theme follows for free. Dark
  values live in the unlayered `[data-theme="otahque-dark"]`
  and `prefers-color-scheme` blocks beside `:root`; never
  move them into a `@layer`. The `--brand-*` tokens are
  for artwork that must look the same in both themes.
- Type: Space Grotesk headings (`--font-display`,
  weight 600, `--display-*` sizes), Manrope body
  (`--font-sans`, 1rem), IBM Plex Mono for codes and
  numbers (`--font-mono`). Self-hosted; add no font from
  another site.
- Shape and depth: `--radius-field` for fields and
  buttons, `--radius-box` for cards, `--radius-lg` for
  the event page panels, pills for tags; `--ring` for
  paper on the page, `--ring-hover` for a card that is
  a link, `--shadow-lift` only for the sticky panel.
- Page width: `<main>` runs to `--page-max` (120rem) with
  gutters of 1rem, 1.25rem from 40rem, and 1.5rem from
  64rem; the nav and footer use the same gutters, so
  every left edge lines up. Keep the side space small:
  never wrap a page in a narrower centred container to
  "frame" it. Cap running text with `--measure`, and
  add grid columns (for example `.event-grid` goes to 4
  from 100rem) instead of letting cards grow huge.
- Keep the space under the nav small: `<main>` starts
  0.75rem (1rem from 40rem) below it. Do not add top
  padding or `min-height` centring that pushes the first
  heading down.
- Motion: CSS with `--ease-out` and the `--dur-*` tokens,
  `transform` and `opacity` only. GSAP and Three.js are
  for the home page only (`frontend/`, built by esbuild).
  Work pages (editor, attendees, check-in desk) get no
  entrance or scroll motion. Anything hidden for a
  reveal is hidden only under `html.motion`, and stays
  in the accessibility tree (`opacity`, not
  `autoAlpha`).
- QR codes stay black on a white card in both themes.
- Draw icons with `{% icon "name" %}`; add a new one by
  copying its Heroicons outline SVG into
  `static/otahque/icons/`.
- daisyUI sits in the `utilities` layer. A change to a
  `.btn` (or any daisyUI class) box goes in
  `@layer utilities`; in `components` it does nothing.
- Never edit `static/otahque/site.css`; edit `source.css`
  and run `npm run build`.
- Grid columns that may hold wide content are
  `minmax(0, 1fr)`.
- Lines in Python and templates are at most 65 characters
  (`AGENTS.md`). Long template text: break between words
  that no test reads as one phrase.
- Write files with LF line endings.

## Steps

1. Find what the page promises. Search the tests for the
   template's text, ids, and links (`assertContains`,
   `count=`) and list them. Keep every one, or change a
   test only when the change is the point, and say so.
2. Write the failing tests first, including the case that
   must not show (another person, another state).
3. Change templates and `source.css`. Reuse partials
   (`facts.html`, `places.html`, `format.html`,
   `status_pill.html`) rather than copying markup; when a
   partial is shared, restyle it through the page's own
   container class.
4. Build: `npm run build` (CSS and the home page
   bundles).
5. Run the checks: `uv run python manage.py check`,
   `uv run python manage.py makemigrations --check
   --dry-run`, and `uv run python manage.py test
   --parallel 4`.
6. Look at the page. With the site running (a
   `runserver` started with `--noreload` must be
   restarted after a Python change), run:

       python .claude/skills/otahque-ui/scripts/ui_check.py \
           OUT_DIR name=/path/ [name=/path/ ...]

   It needs a Python with Playwright and Chromium; if
   there is none, ask before installing. Set
   `OTAHQUE_UI_EMAIL` and `OTAHQUE_UI_PASSWORD` to sign
   in first, and `OTAHQUE_UI_BASE` if the site is not at
   http://127.0.0.1:8000. It shoots each page at 1440 and
   390 px, and exits 1 when a page scrolls sideways or
   logs a browser error. Make sure the server on that
   port is the one you started: another checkout's
   server may already hold port 8000.
7. Open every screenshot and look: each state the page
   can be in (see "States every screen covers" in
   `docs/design/ui.md`), at both widths, in the light
   and dark themes, and at 320 and 1920 px for layout
   changes. Text extraction and passing tests do not
   show layout.
8. Update `docs/design/ui.md` when a token, component, or
   layout changes.

## Report

Say what changed on the page, which tests were added or
changed and why, the checks run with their counts, the
screenshots looked at, and any problem seen but left
alone. Do not commit or push unless asked.
