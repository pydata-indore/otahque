// The home page's motion (docs/design/motion-system.md):
// one entrance for the hero, a slow drift on its photograph,
// and each step's small piece, played once as it arrives.
// Every part of the page is readable without any of it.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

// The head marks <html class="motion"> when motion is
// welcome, so the hero waits hidden for this script rather
// than flashing in first. Each tween below sets its own
// start, then the class goes; if this script never runs,
// the stylesheet shows the hero after a moment anyway.
function release() {
  document.documentElement.classList.remove('motion');
}

const mm = gsap.matchMedia();

mm.add('(prefers-reduced-motion: no-preference)', () => {
  const intro = gsap.timeline({
    defaults: { ease: 'expo.out', duration: 1 },
  });
  intro
    // y is named too: the stylesheet's waiting transform
    // would otherwise be read in as a pixel offset and kept.
    .fromTo('.hero-line > span', { y: 0, yPercent: 108 }, {
      y: 0, yPercent: 0, stagger: 0.09,
      clearProps: 'transform',
    })
    .fromTo('[data-hero-part]', { opacity: 0, y: 14 }, {
      opacity: 1, y: 0, duration: 0.8,
      clearProps: 'transform',
    }, 0.25);
  // The pass is handed over: up from the photo's edge.
  if (document.querySelector('[data-hero-pass]')) {
    intro.from('[data-hero-pass]', {
      y: 48, rotation: -2.5, transformOrigin: '0% 100%',
      duration: 1.1, clearProps: 'transform',
    }, 0.2);
  }
  release();

  // The photograph is a little taller than its frame, and
  // drifts inside it while the reader scrolls past.
  gsap.to('[data-hero-photo] img', {
    yPercent: -10,
    ease: 'none',
    scrollTrigger: {
      trigger: '[data-hero-photo]',
      start: 'top top+=68',
      end: 'bottom top',
      scrub: true,
    },
  });

  for (const piece of
       gsap.utils.toArray('[data-piece]')) {
    gsap.from(piece.querySelectorAll('[data-play]'), {
      opacity: 0,
      scale: 0.9,
      y: 8,
      duration: 0.5,
      ease: 'back.out(1.6)',
      stagger: 0.14,
      clearProps: 'all',
      scrollTrigger: {
        trigger: piece, start: 'top 78%', once: true,
      },
    });
  }

  return release;
});

mm.add('(prefers-reduced-motion: reduce)', release);

// Fonts change line lengths, and so where triggers sit.
document.fonts?.ready.then(() => ScrollTrigger.refresh());
