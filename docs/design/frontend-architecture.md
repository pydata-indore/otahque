# Otahque front end: how it is built

Django renders every page; htmx swaps parts of some pages;
Channels pushes live counts. Rendering stays on the server.
JavaScript only enhances, and every page works without it.

## Files

| Path | What | Built by |
|---|---|---|
| `static/otahque/source.css` | All styles: themes, tokens, base, components | hand |
| `static/otahque/site.css` | Generated CSS (commit it; never edit) | `npm run css` |
| `static/otahque/site.js` | Every page: menu, Escape, nav line, theme switch, page-change picture | hand, no build |
| `static/live/live.js` | WebSocket live counts (event page, door) | hand |
| `frontend/home.js` | Home page motion (GSAP) | esbuild |
| `static/otahque/img/` | The home and sign-in photograph, AVIF and WebP | made from `events/demo_covers/` |
| `static/otahque/mark.svg` | The pass mark, used as a CSS mask | hand |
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
| `esbuild` | 0.28.2 | dev | Tree-shakes and minifies GSAP |

`three` was removed on 24 December 2026 with the 3D artwork
it drew (a 551 KB script). Lenis and Vanta were considered
and not added: `ui-redesign-report.md` says why.

## Loading the home page

1. HTML and `site.css` (30 KB gzip) render the whole page.
2. The photograph comes as AVIF or WebP at 720 or 1440 px.
3. `build/home.js` (46 KB gzip, deferred) plays the hero
   once and drives the scroll motion. No other page loads
   it (`test_other_pages_do_not_load_its_script`).

## Moving between pages

Pages are ordinary documents. `@view-transition` in the
stylesheet asks the browser to cross-fade them, and
`site.js` names the clicked event's picture so it grows
into the event page's cover. Browsers without support, and
people who prefer reduced motion, get a normal page load.

Playwright's Chromium 149 stops painting after such a page
change, on any site; Chrome and Edge 159 do not, nor does
149 started normally. Screenshot scripts that click links
need `--disable-features=ViewTransitionOnNavigation`, as
`ui_check.py` does.

## Themes

An inline script in `<head>`, before the stylesheet, reads
`localStorage['otahque-theme']` and sets `data-theme`, and
adds `html.motion` when motion is allowed. It also adds
`html.js`, so the phone menu is folded before the first
paint; if `site.js` never runs, the class goes again on
`load` and the links unfold. It touches no other storage
and no secrets. `site.js` wires the footer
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
