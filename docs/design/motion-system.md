# Otahque motion system

Motion explains a change or gives the home page its editorial
pace. It is never needed to read or use a page. Principles
from Emil Kowalski's design-engineering notes: fast, eased
out, interruptible, only `transform` and `opacity`, and
nothing that moves on its own for long.

## Tokens

| Token | Value | Use |
|---|---|---|
| `--ease-out` | `cubic-bezier(0.23, 1, 0.32, 1)` | Everything entering or responding |
| `--ease-in-out` | `cubic-bezier(0.77, 0, 0.175, 1)` | Things moving across the screen |
| `--ease-drawer` | `cubic-bezier(0.32, 0.72, 0, 1)` | The mobile menu |
| `--dur-press` | 120ms | Button press |
| `--dur-quick` | 180ms | Hover, colour, focus |
| `--dur-ui` | 240ms | Menus, swaps |
| `--dur-editorial` | 640ms | Home page reveals |

No `ease-in` on anything a person waits for; no animation on
keyboard focus beyond the outline.

## Where motion is used

| Place | What | How |
|---|---|---|
| Buttons | Press scales to 0.97 | CSS, `--dur-press` |
| Event cards | Lift and cover zoom on hover | CSS, only for `(hover: hover) and (pointer: fine)` |
| Nav | A line appears under it once the page scrolls | CSS + one rAF scroll listener |
| Mobile menu | Drops in, Escape closes | CSS keyframe |
| Row menus | Fade and grow from the button | CSS `@starting-style` |
| Between pages | A 200ms cross-fade; an event's picture grows into its page's cover | CSS view transitions, `site.js` names the picture |
| htmx swaps | New results fade in | CSS |
| Home hero | Headline lines rise, then the lede and search, then the pass arrives | GSAP timeline, once |
| Home photograph | Drifts slowly inside its frame | GSAP ScrollTrigger |
| Home steps | Each step's small piece plays once | GSAP ScrollTrigger, `once: true` |

Work pages (editor, attendees, check-in desk,
announcements) have no entrance or scroll motion: a door
volunteer needs the list now.

## Safety rules

- **Reduced motion.** `base.html` adds `html.motion` only
  when `prefers-reduced-motion: no-preference`. CSS hides
  reveal targets only under `html.motion`, and GSAP runs
  inside `gsap.matchMedia()`; the reduce branch shows
  everything at once. View transitions are asked for only
  inside the same media query.
- **Failsafe.** If the script never runs (blocked, slow,
  error), a CSS animation (`show-anyway`, 2.5s delay) shows
  hidden content anyway.
- **No JavaScript.** Without JS, `html.motion` is never set,
  so nothing is hidden.
- **Accessibility tree.** Reveals tween `opacity`, not
  `autoAlpha`: `visibility: hidden` would remove content
  from screen readers until scrolled to.
- **Explicit start values.** `fromTo` names `y: 0` beside
  `yPercent`, because GSAP otherwise reads the CSS
  `translateY(108%)` as pixels.
- **htmx.** Home motion runs on the home page only, which
  htmx never swaps. Page scripts that bind to swapped
  content bind once on `document` (event delegation).
