"""Screenshot Otahque pages and flag layout faults.

Run from the repository root, with the site running:

    python .claude/skills/otahque-ui/scripts/ui_check.py \\
        OUT_DIR name=/path/ [name=/path/ ...]

OTAHQUE_UI_BASE names the site (http://127.0.0.1:8000
when unset). With OTAHQUE_UI_EMAIL and
OTAHQUE_UI_PASSWORD set, it signs in first. Each page is
shot full length at 1440 and 390 pixels wide, as
OUT_DIR/name_WIDTH.png. Exit code 1 when a page scrolls
sideways or the browser logs an error; 2 on bad use.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

WIDTHS = (1440, 390)
# The outermost elements past the right edge: the ones a
# fix starts from. A row that scrolls on purpose has
# overflow set, so what is inside it is not counted.
WIDE = """() => {
  const w = document.documentElement.clientWidth;
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.right <= w + 1) continue;
    let up = el.parentElement, clipped = false;
    while (up && up !== document.body) {
      const o = getComputedStyle(up).overflowX;
      if (o !== 'visible') { clipped = true; break; }
      up = up.parentElement;
    }
    if (clipped) continue;
    const parent = el.parentElement.getBoundingClientRect();
    if (parent.right > w + 1) continue;
    out.push(`${el.tagName.toLowerCase()}`
      + `${el.id ? '#' + el.id : ''}`
      + `.${[...el.classList].join('.')}`
      + ` right=${Math.round(box.right)}`);
  }
  return out.slice(0, 8);
}"""


def sign_in(page, base):
    """Sign in with the account named in the environment."""
    email = os.environ.get('OTAHQUE_UI_EMAIL')
    password = os.environ.get('OTAHQUE_UI_PASSWORD')
    if not (email and password):
        return
    page.goto(base + '/accounts/login/')
    page.fill('input[name=login]', email)
    page.fill('input[name=password]', password)
    page.click('form button[type=submit]')
    page.wait_for_load_state('networkidle')


def main(args):
    """Shoot each page at each width; return the exit code."""
    if len(args) < 2 or any('=' not in a for a in args[1:]):
        print(__doc__)
        return 2
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    pages = [a.split('=', 1) for a in args[1:]]
    base = os.environ.get('OTAHQUE_UI_BASE',
                          'http://127.0.0.1:8000')
    faults = 0
    with sync_playwright() as p:
        # Playwright's Chromium 149 stops painting after an
        # animated page change; browsers people use do not.
        browser = p.chromium.launch(args=[
            '--disable-features=ViewTransitionOnNavigation'])
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: m.type == 'error'
                and errors.append(m.text))
        sign_in(page, base)
        for name, path in pages:
            for width in WIDTHS:
                page.set_viewport_size(
                    {'width': width, 'height': 900})
                page.goto(base + path,
                          wait_until='networkidle')
                wide = page.evaluate(WIDE)
                shot = out / f'{name}_{width}.png'
                page.screenshot(path=str(shot),
                                full_page=True)
                print(f'{name} {width} {shot}')
                for item in wide:
                    print(f'  past the edge: {item}')
                faults += bool(wide)
        for error in errors:
            print(f'browser error: {error}')
        browser.close()
    return 1 if faults or errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
