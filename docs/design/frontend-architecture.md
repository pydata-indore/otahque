# Otahque front end: how it is built

Django renders every page; htmx swaps parts of some pages;
Channels pushes live counts. Rendering stays on the server.
JavaScript only enhances, and every page works without it.

## Files

| Path | What | Built by |
|---|---|---|
| `static/otahque/source.css` | All styles: themes, tokens, base, components | hand |
| `static/otahque/site.css` | Generated CSS (commit it; never edit) | `npm run css` |
| `static/otahque/site.js` | Every page: menu, Escape, nav compaction, theme switch | hand, no build |
| `static/live/live.js` | WebSocket live counts (event page, door) | hand |
| `frontend/home.js` | Home page motion (GSAP) and the scene loader | esbuild |
| `frontend/gathering.js` | The Three.js artwork | esbuild (own chunk) |
| `static/otahque/build/` | Generated bundles and `*.LEGAL.txt` | `npm run js` |
| `static/otahque/fonts/` | Self-hosted WOFF2 + OFL licences | copied from fontsource |
| `static/otahque/icons/` | Heroicons outline SVGs | copied |
| `scripts/build_js.mjs` | The esbuild call | hand |

`npm run build` runs both steps. Node.js 26.13.0 is the
pinned version (`package.json` engines).

## Dependencies added

| Package | Version | Kind | Why |
|---|---|---|---|
| `gsap` | 3.15.1 | runtime (bundled) | Home hero timeline and scroll-linked flow, as the brief asks |
| `esbuild` | 0.28.2 | dev | Tree-shakes and minifies three and GSAP; splits the scene into a lazy chunk |

`three` 0.187.0 was already pinned; the hand-vendored
unminified copies in `static/otahque/vendor/` (2.1 MB) and
`scripts/vendor_three.mjs` were removed in favour of the
bundle.

## Loading the home page

1. HTML and `site.css` (30 KB gzip) render the whole page,
   including the SVG drawing of The Gathering.
2. `build/home.js` (46 KB gzip, `type="module"`, so
   deferred) runs the hero timeline and scroll motion.
3. Only if the viewport is at least 48rem wide, Save-Data
   is off, and WebGL starts, `requestIdleCallback` imports
   the scene chunk (138 KB gzip). The canvas crossfades over
   the drawing (`.is-live`) once its first frame is drawn.
4. No other page loads either script
   (`test_other_pages_do_not_load_the_scene`).

## Themes

An inline script in `<head>`, before the stylesheet, reads
`localStorage['otahque-theme']` and sets `data-theme`, and
adds `html.motion` when motion is allowed. It touches no
other storage and no secrets. `site.js` wires the footer
switch (`aria-pressed`) and follows system changes while
no choice is saved.

## Contracts kept

- Every URL, form field name, id that htmx targets
  (`#door-count`, `#door-list`, `#results`, …),
  `hx-*` attribute, CSRF token, permission check, and
  WebSocket address is unchanged.
- Template text that tests read is unchanged, except the
  home page, whose tests were rewritten to the new content.
- `500.html` renders without a RequestContext, loads only
  `site.css`, and works without JavaScript.

## Verifying a change

```
npm run build
uv run python manage.py check
uv run python manage.py test
uv run python manage.py makemigrations --check --dry-run
```

Then look at the page at 320, 390, 768, 1440, and 1920 px,
in both themes, with reduced motion, and with JavaScript
off.
