# Terracotta & Ink: UI upgrade plan and progress

Started 9 December 2026 on branch `ui-improvements`, on top of
the uncommitted 5–8 December work (24 modified files, kept as
they were; a copy of that diff was saved before any change).
This file is the working log: read it first when resuming.

## Brief

"The Modern Community Editorial": a premium, distinctive look
for Otahque in the Terracotta & Ink palette, with Space
Grotesk, Manrope, and IBM Plex Mono; one Three.js artwork
("The Gathering") on the home page; GSAP for the home page's
editorial motion; calm, efficient work pages. Django templates,
htmx, Channels, and every URL, form, permission, and test
promise stay as they are.

## Decisions (and why)

| Decision | Why |
|---|---|
| Re-skin through tokens first | Nearly every rule in `source.css` reads `--green`, `--ink`, `--line` or daisyUI's theme. Renaming those to semantic tokens changes ~90 templates at once, safely. |
| Semantic names (`--action`, `--now`, `--surface`…) replace colour names (`--green`, `--yellow`) | A token called "green" holding terracotta would mislead the next reader. |
| Warm Graphite deepened to `#5E5F55` | `#66675D` on Soft Stone is 4.32:1, below AA. |
| Links use `--action-ink` `#8E3520`; buttons `#AC432B` | Terracotta text on Soft Stone is 4.41:1; the deeper ink is 7.65:1 on Porcelain. Porcelain on `#AC432B` is 5.71:1. |
| Brass is decoration only on light surfaces; `--brass-ink` `#7A5C24` for brass-coloured text | Brass on Canvas is 2.11:1. |
| Field borders `#8C8576` | 3.58:1 against Porcelain (non-text 3:1). |
| esbuild 0.28.2 (dev) bundles `frontend/` into `static/otahque/build/` | three 0.187 ships only unminified builds (2.1 MB). A tree-shaken, minified, split bundle keeps the home page fast; the scene is its own chunk, fetched only when it can run. |
| GSAP 3.15.1 (standard no-charge licence) | Asked for by the brief; used only on the home page (hero entrance, workflow line). Everything else uses CSS. |
| Fonts committed as WOFF2 (OFL-1.1), Latin subset | Same precedent as Atkinson; no request to another site. |
| Old test assertions "the home page has no 3D scene" inverted, not deleted | The 3D scene is the point of this change; the tests now prove the scene, its fallback, and that the script loads on the home page only. |
| Dark theme via `[data-theme]` + `prefers-color-scheme` | Semantic tokens make it one block of values; QR codes keep a white card in both themes. |

## Phases

- [x] 0 Audit: repo, git state, skills, baseline checks
- [x] 1 Foundation: tokens, fonts, base, nav, footer, theme
- [x] 2 Public: home + The Gathering, events list, detail, about
- [x] 3 Account and member pages (tokens and type; layouts kept)
- [x] 4 Organizer workspace (tokens and type; door has no motion)
- [x] 5 Error pages (admin keeps Django's look)
- [x] 6 Motion review
- [x] 7 QA, screenshots, report (`ui-upgrade-report.md`)

## Local environment used

A throwaway PostgreSQL 18 cluster (trust auth, port 5433) in the
session scratch folder; settings passed as environment variables,
`.env` untouched. Python 3.12 with Playwright for screenshots.

## Status, 9 December 2026

All phases done for review; nothing committed. Open items
are listed at the end of `ui-upgrade-report.md`.
