# Otahque design system: Terracotta & Ink

The tokens, type, shapes, and themes behind every page.
Source of truth: `static/otahque/source.css` (Tailwind 4 and
daisyUI 5); `site.css` is generated from it with
`npm run build`. Layouts and components: `ui.md`. Motion:
`motion-system.md`.

## Concept

"The Modern Community Editorial". The site reads like a
well-made community magazine: plain white paper, ink, one terracotta
for action, olive and brass as quiet accents. Sections are set
like editorial spreads (a large headline, a measured lede,
generous space), and work pages (editor, attendees, check-in
desk) stay calm and dense. There are no gradients, no glass,
and no neon.

## Palette (brand)

| Name | Hex | Token |
|---|---|---|
| Warm Canvas | `#F5F1E8` | `--brand-canvas` |
| Obsidian Ink | `#232520` | `--brand-ink` |
| Burnt Terracotta | `#AC432B` | `--brand-terracotta` |
| Botanical Olive | `#46543B` | `--brand-olive` |
| Muted Brass | `#C6A36A` | `--brand-brass` |
| Soft Stone | `#E5DFD3` | `--brand-stone` |
| Porcelain | `#FFFCF6` | `--brand-porcelain` |

On 9 December 2026 the light theme's page and cards moved
from Warm Canvas and Porcelain to plain white (`#FFFFFF`,
with `--surface-sunk` `#F6F6F4`, `--stone` `#ECECEA`,
`--line` `#E4E4E0`): the cream read as a template. Five
backgrounds were compared on the real pages; white won.
The brand colours stay for posters and the artwork. The
dark theme is unchanged and stays one click away in the
footer.
| Warm Graphite | `#66675D` | (deepened to `#5E5F55` as `--muted`) |

The `--brand-*` tokens do not change with the theme. Only
artwork that is meant to look the same in both themes uses
them (event posters, the static Gathering drawing).

## Semantic tokens

Pages use these names, never a colour name, so the dark
theme is one block of values.

| Token | Light | Dark | Role |
|---|---|---|---|
| `--canvas` | `#FFFFFF` | `#1B1A17` | Page |
| `--surface` | `#FFFFFF` | `#24231F` | Cards, sheets, fields (set apart by `--ring`) |
| `--surface-sunk` | stone tint | `#201F1B` | Wells, code |
| `--stone` | `#ECECEA` | `#2D2B26` | Quiet fills |
| `--ink-surface` | `#232520` | `#12110F` | Ink bands, footer |
| `--ink` | `#232520` | `#EFE8DA` | Text |
| `--muted` | `#5E5F55` | `#B3AB9B` | Second lines |
| `--on-ink`, `--on-ink-muted` | porcelain, stone | same | Text on ink bands |
| `--line`, `--line-strong` | stone, `#8C8576` | `#38352F`, `#857F72` | Rules, field borders |
| `--action` | `#AC432B` | `#E0805F` | Primary buttons, current tab |
| `--action-strong` | `#8E3520` | `#EC9677` | Hover |
| `--action-ink` | `#8E3520` | `#E8906F` | Links, terracotta text |
| `--action-soft(-strong)` | tints | `#3A2620`, `#4A2F26` | Tiles, chips |
| `--on-action` | `#FFFFFF` | `#1B1A17` | Text on `--action` |
| `--olive`, `--olive-soft` | `#46543B`, tint | `#A3B48C`, `#2A2E23` | Second accent |
| `--brass`, `--brass-ink` | `#C6A36A`, `#7A5C24` | `#D2B27A` | Decoration; brass text |
| `--now`, `--now-soft` | brass, tint | `#D2B27A`, `#3A3122` | Happening now, notices |
| `--success*`, `--warning*`, `--danger*`, `--info*` | see source | see source | States |

Renamed from the 5 December look: `--green` → `--action`,
`--green-dark` → `--action-strong`, `--green-soft` →
`--action-soft`, `--yellow` → `--now`, `--yellow-soft` →
`--now-soft`, `--red-soft` → `--danger-soft`.

### Contrast (WCAG 2.2 AA)

Computed with the WCAG relative-luminance formula.

| Pair | Light | Dark |
|---|---|---|
| Ink on canvas | 15.48 | 14.27 |
| Muted on canvas | 6.47 | 7.64 |
| Muted on `--surface-sunk` | 5.98 | 6.90 |
| Link (`--action-ink`) on surface | 7.84 | 6.48 |
| Text on primary button | 5.85 | 6.15 |
| Brass text (`--brass-ink` / `--brass`) on canvas | 6.21 | 8.61 |
| Field border on surface (non-text, needs 3:1) | 3.66 | 3.95 |
| Success on surface | 6.37 | 8.28 |
| Danger on surface / on danger-soft | 8.06 | 8.25 |
| Warning ink on warning-soft | 5.97 | 7.77 |
| Canvas on ink band | 13.73 | — |

Rules that follow: brass never carries text on light paper
(2.11:1); raw terracotta is a fill, not text (4.41:1 on
stone); Warm Graphite as given fails on stone (4.32:1), so
`--muted` is one step deeper.

## Type

| Role | Family | Token |
|---|---|---|
| Display, headings | Space Grotesk (variable 300–700) | `--font-display` |
| Body, UI | Manrope (variable 200–800) | `--font-sans` |
| Codes, numbers, months | IBM Plex Mono 400/500 | `--font-mono` |

Self-hosted WOFF2, Latin subset, OFL 1.1
(`static/otahque/fonts/README.md`). Manrope and Space
Grotesk are preloaded in `base.html`. Each family has a
local fallback `@font-face` with `size-adjust` and ascent
overrides, so the swap does not move the layout.

Scale: `--text-meta` (0.8125rem) up to `--display-m`
(page titles) and `--display-l` (event title) and
`--display-xl` (home headline, `clamp` up to about 6rem).
Body is 1rem at line-height 1.6; headings are weight 600
with negative tracking that grows with size.

## Space, shape, depth

- Space: `--space-1` (0.25rem) to `--space-10` (8rem).
- Width: `--page-max` (120rem) for the page, so it runs
  nearly edge to edge, with small gutters (1rem, 1.25rem
  from 40rem, 1.5rem from 64rem) shared by the nav,
  `<main>`, and the footer. `--measure` (about 66
  characters) caps running text; card grids add a column
  (4 from 100rem) rather than growing cards.
- Under the nav: `<main>` starts 0.75rem below it (1rem
  from 40rem).
- Radius: `--radius-xs`, daisyUI's `--radius-field` and
  `--radius-box`, `--radius-lg` (event page panels),
  `--radius-pill`.
- Depth: `--ring` (a hairline and a short shadow: paper on
  the page), `--ring-hover` (a link card lifts),
  `--shadow-lift` (the sticky registration panel).
- Layers: `--z-sticky`, `--z-nav`, `--z-overlay`,
  `--z-skip`.

## Themes

- `otahque` (light, default) and `otahque-dark`
  (`prefersdark`) in daisyUI; the semantic tokens hold the
  same split.
- With no choice saved, the page follows the system
  (`@media (prefers-color-scheme: dark)` on
  `:root:not([data-theme])`).
- The footer's switch saves `otahque-theme` in
  `localStorage` (only that name: no personal data). An
  inline script in `<head>` applies it before the
  stylesheet, so there is no flash.
- The dark blocks are unlayered, like `:root`. Inside
  `@layer base` they lost to the unlayered light values
  and never applied; `test_dark_values_are_not_in_a_layer`
  guards this.
- QR codes stay black on a white card in both themes.

## Signature elements

- The two-ring mark: the wordmark's "O" is drawn as two
  interlocking rings (terracotta and olive) in CSS.
- The date stamp: month in Plex Mono over the day in Space
  Grotesk, cutting into the cover on event cards.
- Event posters: an event with no cover gets one of ten
  typographic posters (by the last digit of its id) in the
  brand colours, with the title's first letter; never a
  stock photo.
- The Gathering: three interlocking rings on a plinth with
  a brass hoop (Three.js on the home page, with a static
  SVG drawing as its fallback and on the sign-in pages).
