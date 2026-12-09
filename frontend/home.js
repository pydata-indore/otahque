// The home page's motion (docs/design/motion-system.md):
// one entrance for the hero, a line that draws itself
// through the three steps, quiet reveals as sections arrive,
// and The Gathering, fetched only when it can run. Every
// part of the page is readable without any of it.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);

const html = document.documentElement;
const hero = document.querySelector('.home-hero');
const stage = document.querySelector('[data-gathering]');

// The head marks <html class="motion"> when motion is
// welcome, so the hero waits hidden for this script rather
// than flashing in first. Each tween below sets its own
// start, then the class goes; if this script never runs,
// the stylesheet shows the hero after a moment anyway.
function release() {
  html.classList.remove('motion');
}

const mm = gsap.matchMedia();

mm.add('(prefers-reduced-motion: no-preference)', () => {
  const lines = gsap.utils.toArray('.hero-line > span');
  const parts = gsap.utils.toArray('[data-hero-part]');
  const intro = gsap.timeline({
    defaults: { ease: 'expo.out' },
  });
  intro
    // y is named too: the stylesheet's waiting transform
    // would otherwise be read in as a pixel offset and kept.
    .fromTo(lines, { y: 0, yPercent: 108 }, {
      y: 0, yPercent: 0, duration: 1.1, stagger: 0.085,
      clearProps: 'transform',
    })
    .fromTo(parts, { opacity: 0, y: 16 }, {
      opacity: 1, y: 0, duration: 0.8, stagger: 0.07,
      clearProps: 'transform',
    }, 0.32);
  if (stage) {
    intro.fromTo(stage, { opacity: 0, scale: 0.97 }, {
      opacity: 1, scale: 1, duration: 1.3,
      clearProps: 'transform',
    }, 0.15);
  }
  release();

  // The workflow line draws as the reader moves through the
  // three steps: tied to scroll, never holding it.
  const flow = document.querySelector('[data-flow]');
  if (flow) {
    const line = flow.querySelector('.flow-line-path');
    if (line) {
      gsap.fromTo(line, { strokeDashoffset: 1 }, {
        strokeDashoffset: 0,
        ease: 'none',
        scrollTrigger: {
          trigger: flow,
          start: 'top 75%',
          end: 'bottom 70%',
          scrub: 0.5,
        },
      });
    }
    for (const step of flow.querySelectorAll('.flow-step')) {
      const strokes = step.querySelectorAll('.draw');
      const timeline = gsap.timeline({
        scrollTrigger: { trigger: step, start: 'top 82%',
                         once: true },
      });
      timeline.fromTo(step, { opacity: 0, y: 28 }, {
        opacity: 1, y: 0, duration: 0.75, ease: 'expo.out',
        clearProps: 'transform',
      });
      if (strokes.length) {
        timeline.fromTo(strokes, { strokeDashoffset: 1 }, {
          strokeDashoffset: 0, duration: 0.9,
          ease: 'power2.inOut', stagger: 0.08,
        }, 0.15);
      }
    }
  }

  // Sections and cards arrive once, in small groups.
  const reveals = gsap.utils.toArray('[data-reveal]');
  gsap.set(reveals, { opacity: 0, y: 24 });
  ScrollTrigger.batch(reveals, {
    start: 'top 88%',
    once: true,
    onEnter: (batch) => gsap.to(batch, {
      opacity: 1, y: 0, duration: 0.7, ease: 'expo.out',
      stagger: 0.06, clearProps: 'transform',
    }),
  });

  return release;
});

mm.add('(prefers-reduced-motion: reduce)', release);

// Fonts change line lengths, and so where triggers sit.
document.fonts?.ready.then(() => ScrollTrigger.refresh());

// The Gathering: wide screens with WebGL only; phones and
// data savers keep the drawing, which costs nothing.
function webglWorks() {
  try {
    const probe = document.createElement('canvas');
    const gl = probe.getContext('webgl2')
      || probe.getContext('webgl');
    gl?.getExtension('WEBGL_lose_context')?.loseContext();
    return Boolean(gl);
  } catch {
    return false;
  }
}

const wide = window.matchMedia('(min-width: 48rem)').matches;
const saveData = navigator.connection?.saveData === true;

if (stage && wide && !saveData && webglWorks()) {
  const later = window.requestIdleCallback
    || ((callback) => setTimeout(callback, 300));
  later(async () => {
    const canvas = stage.querySelector('canvas');
    let scene = null;
    try {
      const { startGathering } = await import('./gathering.js');
      scene = startGathering(canvas, {
        still: window.matchMedia(
          '(prefers-reduced-motion: reduce)').matches,
        pointer: window.matchMedia(
          '(hover: hover) and (pointer: fine)').matches,
      });
    } catch {
      scene = null;
    }
    if (!scene) {
      return;
    }
    stage.classList.add('is-live');
    const away = ScrollTrigger.create({
      trigger: hero,
      start: 'top top',
      end: 'bottom top',
      onUpdate: (self) => scene.setScroll(self.progress),
    });
    function stop() {
      stage.classList.remove('is-live');
      away.kill();
      scene.dispose();
    }
    canvas.addEventListener('gathering:lost', stop,
      { once: true });
    window.addEventListener('pagehide', (event) => {
      // A page kept for Back keeps its scene.
      if (!event.persisted) {
        stop();
      }
    });
  }, { timeout: 2000 });
}
