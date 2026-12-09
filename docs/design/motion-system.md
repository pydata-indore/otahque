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
| Nav | Current-page bar grows (`scaleX`); nav compacts after scrolling | CSS + one rAF scroll listener |
| Mobile menu | Drops in, Escape closes | CSS keyframe |
| htmx swaps | The existing fade-in on `.htmx-added` results, panels, and question cards | CSS |
| Home hero | Headline lines rise out of masks, then lede and buttons, then the artwork | GSAP timeline, once |
| Home flow | The line draws as you scroll; each step's drawing strokes in once | GSAP ScrollTrigger |
| Home sections | `[data-reveal]` fade and rise once | `ScrollTrigger.batch`, `once: true` |
| The Gathering | 2.4s entrance, slow idle drift, pointer tilt, scroll offset | Three.js |

Work pages (editor, attendees, check-in desk,
announcements) have no entrance or scroll motion: a door
volunteer needs the list now.

## Safety rules

- **Reduced motion.** `base.html` adds `html.motion` only
  when `prefers-reduced-motion: no-preference`. CSS hides
  reveal targets only under `html.motion`, and GSAP runs
  inside `gsap.matchMedia()`; the reduce branch shows
  everything at once. The 3D scene renders one still frame
  and does not follow the pointer or scroll.
- **Failsafe.** If the script never runs (blocked, slow,
  error), a CSS animation (`show-anyway`, 2.5s delay) shows
  hidden content anyway.
- **No JavaScript.** Without JS, `html.motion` is never set,
  so nothing is hidden; the SVG drawing stands in for the
  scene.
- **Accessibility tree.** Reveals tween `opacity`, not
  `autoAlpha`: `visibility: hidden` would remove content
  from screen readers until scrolled to.
- **Explicit start values.** `fromTo` names `y: 0` beside
  `yPercent`, because GSAP otherwise reads the CSS
  `translateY(108%)` as pixels.
- **Lifecycle.** The scene pauses when off screen
  (IntersectionObserver) or the tab is hidden, resizes with
  a ResizeObserver, stops on `pagehide` and on WebGL
  context loss, and disposes geometry, materials, and the
  renderer.
- **htmx.** Home motion runs on the home page only, which
  htmx never swaps. Page scripts that bind to swapped
  content bind once on `document` (event delegation).
