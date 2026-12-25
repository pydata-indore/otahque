// Otahque's script for every page (Chapter 28).

// Chapter 45: controls marked needs-js show only when
// this script runs. The page's head adds "js" early, and
// takes it away again unless "ready" is set here.
document.documentElement.classList.add('js');
document.documentElement.dataset.ready = 'true';

// Tell the server this browser's time zone. The cookie is
// a display preference: the server checks it is a real
// zone name, and a member's profile zone comes first.
const browserZone = Intl.DateTimeFormat()
  .resolvedOptions().timeZone;
if (browserZone) {
  document.cookie = 'otahque_tz=' + browserZone
    + '; path=/; max-age=31536000; samesite=lax';
}

// On narrow screens, Menu shows and hides the site's links;
// the stylesheet hides them only once this script runs.
// Escape closes it and gives the keyboard back to Menu.
const navToggle = document.querySelector('.nav-toggle');
if (navToggle) {
  navToggle.addEventListener('click', () => {
    const open = navToggle.getAttribute('aria-expanded')
      !== 'true';
    navToggle.setAttribute('aria-expanded', String(open));
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape'
        && navToggle.getAttribute('aria-expanded') === 'true') {
      navToggle.setAttribute('aria-expanded', 'false');
      navToggle.focus();
    }
  });
}

// The bar tightens once the page has moved under it. One
// passive listener, at most one class change a frame.
const htmlRoot = document.documentElement;
let scrollQueued = false;
function markScrolled() {
  scrollQueued = false;
  htmlRoot.classList.toggle('is-scrolled', window.scrollY > 8);
}
window.addEventListener('scroll', () => {
  if (!scrollQueued) {
    scrollQueued = true;
    requestAnimationFrame(markScrolled);
  }
}, { passive: true });
markScrolled();

// Light, dark, or as the system says. The footer's switch
// saves a choice in this browser; System forgets it, and the
// page follows the system again. The head applies a saved
// choice before the first paint.
const themeButtons = document.querySelectorAll(
  '[data-theme-choice]');

function showTheme() {
  const chosen = htmlRoot.dataset.theme || '';
  for (const button of themeButtons) {
    button.setAttribute('aria-pressed',
      String(button.dataset.themeChoice === chosen));
  }
}

for (const button of themeButtons) {
  button.addEventListener('click', () => {
    const theme = button.dataset.themeChoice;
    try {
      if (theme) {
        htmlRoot.dataset.theme = theme;
        localStorage.setItem('otahque-theme', theme);
      } else {
        delete htmlRoot.dataset.theme;
        localStorage.removeItem('otahque-theme');
      }
    } catch (error) {
      // Private windows may refuse storage; the choice then
      // lasts for this page only.
    }
    showTheme();
  });
}
showTheme();

// Opening an event from a list: name its picture, so the
// browser grows it into the event page's own (the name is in
// the stylesheet). Without page transitions, nothing happens.
window.addEventListener('pageswap', (event) => {
  const next = event.activation?.entry?.url;
  if (!event.viewTransition || !next) {
    return;
  }
  const path = new URL(next).pathname;
  for (const card of document.querySelectorAll('.event-card')) {
    const link = card.querySelector('.event-card-title');
    const media = card.querySelector('.event-card-media');
    if (link?.pathname === path && media) {
      media.style.viewTransitionName = 'event-cover';
      event.viewTransition.finished.finally(() => {
        media.style.viewTransitionName = '';
      });
      return;
    }
  }
});

// Close a message. The server has already used it up;
// this only hides it on the page in front of you.
for (const button of
     document.querySelectorAll('[data-close]')) {
  button.addEventListener('click', () => {
    button.closest('.alert').remove();
  });
}

// Chapter 45: after htmx swaps in part of a page, move
// the keyboard to the heading it marks with data-focus.
document.addEventListener('htmx:afterSettle', () => {
  const heading = document.querySelector('[data-focus]');
  if (heading) {
    heading.removeAttribute('data-focus');
    heading.focus();
  }
});

// Where the browser has invoker commands (commandfor),
// show the button that opens a dialog; elsewhere, keep
// the link to the page that asks the same question.
const invokers = 'commandForElement'
  in HTMLButtonElement.prototype;

function enhance(htmlRoot) {
  if (!invokers) {
    return;
  }
  for (const button of
       htmlRoot.querySelectorAll('[data-invoker]')) {
    button.hidden = false;
  }
  for (const link of
       htmlRoot.querySelectorAll('[data-fallback]')) {
    link.hidden = true;
  }
}

enhance(document);
// htmx:load fires for every part htmx puts on the page.
document.addEventListener('htmx:load', (event) => {
  enhance(event.detail.elt);
});

// Chapter 49: copy an address, and say so in the live
// region, which screen readers announce. One listener on
// the page also serves buttons htmx swaps in later.
// Chapter 50: any button may say what it copied, with
// data-copied, such as a new API token.
document.addEventListener('click', async (event) => {
  const button = event.target.closest('[data-copy]');
  if (!button) {
    return;
  }
  const source = document.getElementById(
    button.dataset.copy);
  await navigator.clipboard.writeText(
    source.textContent.trim());
  button.textContent = 'Copied';
  document.getElementById('live').textContent =
    button.dataset.copied || 'Copied.';
});

// Chapter 53: while htmx waits, mark the part it will
// replace as busy, so screen readers wait for the answer
// rather than read the old content.
// beforeSend, not beforeRequest: a request cancelled in
// beforeRequest, as live.js cancels a poll while its socket
// is open, never fires afterRequest to clear it again.
document.addEventListener('htmx:beforeSend', (event) => {
  event.detail.target.setAttribute('aria-busy', 'true');
});
document.addEventListener('htmx:afterRequest', (event) => {
  event.detail.target.removeAttribute('aria-busy');
});

// Phones: the "Go to registration" bar steps aside while
// the registration panel itself is on the screen, so the
// bar never covers the button it leads to.
const jump = document.querySelector('.register-jump');
const panel = document.getElementById('register');
if (jump && panel && 'IntersectionObserver' in window) {
  new IntersectionObserver(([entry]) => {
    jump.classList.toggle('is-away', entry.isIntersecting);
  }).observe(panel);
}
