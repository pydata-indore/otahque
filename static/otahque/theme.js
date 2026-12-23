// Apply a chosen theme, the motion class, and the folded
// phone menu before the first paint. Loaded in <head> by
// templates/base.html.
document.documentElement.classList.add('js');
addEventListener('load', () => {
  const root = document.documentElement;
  // site.js never ran: unfold the menu again.
  if (!root.dataset.ready) {
    root.classList.remove('js');
  }
});
try {
  const theme = localStorage.getItem('otahque-theme');
  if (theme === 'otahque' || theme === 'otahque-dark') {
    document.documentElement.dataset.theme = theme;
  }
} catch (error) {}
if (matchMedia('(prefers-reduced-motion: no-preference)')
    .matches) {
  document.documentElement.classList.add('motion');
}
