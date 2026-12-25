# Otahque design system: The Reading Room

The tokens, type, shapes, and themes behind every page.
Source of truth: `static/otahque/source.css` (Tailwind 4 and
daisyUI 5); `site.css` is generated from it with
`npm run build`. Layouts and components: `ui.md`. Motion:
`motion-system.md`. Why it looks this way, and the checks:
`ui-redesign-report.md`.

## Concept

A quiet library by day, a studio at dusk by night. Paper
and forest green in the light theme; blue-black and
lavender in the dark one. Large, calm type and real
photographs do the work; borders, boxes, and colour are
used only where they tell the reader something.

The signature is **the pass**: an admission pass with a
perforated stub. It is the mark in the header, the next
event on the home page, and each place on My registrations.
It means "a place at an event" and is used for nothing
else.

## Semantic tokens

Pages use these names, never a colour name or a hex value,
so each theme is one block of values.

| Token | Light | Dark | Role |
|---|---|---|---|
| `--canvas` | `#f5f4ee` | `#10131e` | Page |
| `--surface` | `#fffefa` | `#1a1f2e` | Cards, sheets, fields |
| `--surface-sunk` | `#eceae1` | `#151927` | Wells, code |
| `--surface-raised` | `#fffefa` | `#39405c` | The current tab, on a fill |
| `--stone` | `#e2dfd3` | `#262c3f` | Quiet fills |
| `--ink-surface` | `#1f3a2f` | `#1c2333` | Dark bands and panels |
| `--ink` | `#1f2b25` | `#eae8f0` | Text |
| `--muted` | `#58625a` | `#b4b4c5` | Second lines |
| `--line` | `#dedbcf` | `#2a3045` | Rules |
| `--line-strong` | `#83887c` | `#777e9b` | Field borders |
| `--action` | `#294a3d` | `#b8a6d9` | Main buttons, meters |
| `--action-strong` | `#1a3329` | `#cdc0e7` | Hover |
| `--action-ink` | `#294a3d` | `#c6b8e3` | Links |
| `--action-soft` | `#e1e8dc` | `#2b2a44` | Tiles, chips, current page |
| `--on-action` | `#fffefa` | `#17132a` | Text on `--action` |
| `--brass` | `#b19a71` | `#d0b98c` | Decoration only |
| `--brass-ink` | `#6d5729` | `#d0b98c` | Brass text |
| `--now` | `#d9c08d` | `#d0b98c` | Happening now |
| `--now-soft` | `#f4ecd8` | `#322d2a` | Notices |

`--fill` and `--fill-strong` are see-through tints of the
text colour, for quiet buttons and hovered rows; they work
on any surface. `--success*`, `--warning*`, `--danger*`, and
`--info*` hold the states. The `--brand-*` tokens do not
change with the theme: only event posters use them.

### Contrast (WCAG 2.2 AA)

Computed from the values above with the WCAG formula. Text
needs 4.5:1, borders and marks 3:1.

| Pair | Light | Dark |
|---|---|---|
| Text on the page | 13.32 | 15.26 |
| Second lines on the page | 5.76 | 9.06 |
| Second lines on wells | 5.26 | 8.56 |
| Links on cards | 9.72 | 8.88 |
| Text on a main button | 9.72 | 8.16 |
| Brass text on the page | 6.26 | 9.70 |
| Field border on a field (needs 3:1) | 3.60 | 4.10 |
| Success on cards | 6.39 | 8.88 |
| Danger on cards | 7.35 | 7.95 |
| Warning text on its tint | 6.63 | 8.60 |
| Info text on its tint | 6.51 | 7.77 |

`--brass` is never text on light paper; use `--brass-ink`.

## Type

| Role | Family | Token |
|---|---|---|
| Headings, display, dates | Newsreader (variable 400-600) | `--font-display` |
| Body, controls | Manrope (variable 200-800) | `--font-sans` |
| Codes | IBM Plex Mono 400/500 | `--font-mono` |

Self-hosted WOFF2, Latin subset, OFL 1.1
(`static/otahque/fonts/README.md`). Newsreader and Manrope
are preloaded. Each has a local fallback `@font-face` with
matched metrics, so the swap does not move the page.

Scale: `--text-meta` (0.8125rem, the smallest), up through
`--display-m` (page titles), `--display-l` (an event's
title), and `--display-xl` (the home headline). Body text
is 1rem at line-height 1.6.

## Space, shape, depth

- Space: `--space-1` (0.25rem) to `--space-10` (8rem).
- Width: pages run to `--page-max` (120rem) with small
  gutters shared by the nav, `<main>`, and the footer.
  `--measure` caps running text.
- Buttons, chips, tabs, search, and selects are pills.
  Fields are 48px high. Cards use `--radius-box`; pictures
  and panels `--radius-lg`.
- A button has a fill or nothing: no outlines. One main
  (`--action`) button a view.
- Depth: `--ring` for a card, `--ring-hover` for a card
  that is a link, `--shadow-lift` for the registration
  panel and the pass on the home page.

## Themes

- `otahque` (light) and `otahque-dark`; the footer offers
  Light, Dark, and System.
- System is the default and saves nothing. The other two
  save the theme's name as `otahque-theme` in
  `localStorage`; nothing else is stored there.
- A script in `<head>` applies the choice before the first
  paint, so there is no flash.
- The dark blocks are unlayered, like `:root`; inside a
  layer they would lose to the light values
  (`test_dark_values_are_not_in_a_layer`).
- QR codes stay black on white in both themes.
