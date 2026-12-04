---
name: otahque-ui
description: >-
  Build or restyle an Otahque page, template, or style in the
  site's agreed design: the Ledger layout in the green-and-yellow
  look of 5 December 2026. Use when changing any template under
  templates/ or an app's templates/, static/otahque/source.css,
  or a form's layout; when adding a field that pages show; and
  when asked to improve, polish, or check how a page looks.
---

# Otahque UI

The design is written down in `docs/design/ui.md`: read it
first. This skill is how to change a page without breaking
what the page already does.

## Rules that are easy to miss

- Keep the 5 December look (`docs/design/ui.md`):
  `--radius-box` (0.75rem) for cards, `--radius-field`
  (0.5rem) for fields and buttons, pills for tags; one
  green for actions, yellow only for "now" and "you are
  here". No gradients, kickers, or coloured left edges.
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
4. Build: `npm run build`.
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
   logs a browser error.
7. Open every screenshot and look: each state the page
   can be in (see "States every screen covers" in
   `docs/design/ui.md`), at both widths. Text extraction
   and passing tests do not show layout.
8. Update `docs/design/ui.md` when a token, component, or
   layout changes.

## Report

Say what changed on the page, which tests were added or
changed and why, the checks run with their counts, the
screenshots looked at, and any problem seen but left
alone. Do not commit or push unless asked.
