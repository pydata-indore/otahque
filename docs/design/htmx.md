# htmx in Otahque

Chapter 45. Every page works without JavaScript; htmx
swaps parts of a page where it runs.

## The file

- htmx 2.0.11, installed with npm (`htmx.org`, exact
  version, a development package) and copied to
  `static/otahque/htmx-2.0.11.min.js`. Otahque serves it;
  no page loads a script from another site.
- SHA-256 of the served file:
  `d6fdc75f204e6bdefa99b69bf1e6d4ac`
  `69b8a364f77929f45c13476b4000f717`
  (one value, split over two lines);
  `config/tests/test_htmx_file.py` checks it.
- Settings, in the `htmx-config` meta tag of `base.html`:
  no history cache (no copies of pages in the browser),
  a full reload when going back, no `eval`, no script
  tags in swapped parts, no inline indicator styles.
- htmx 4 is out (August 2026) but npm's default is still
  2.x, which the htmx project supports. Revisit when npm's
  default or django-htmx's moves to 4, at the latest at
  the Django 6.2 upgrade. Checked in Chapter 54: npm's
  default was still 2.0.11 (4.0.2 under `next`).

## Rules for a swapped view

- Without `HX-Request`, answer exactly as before.
- With it, return only the part the target names, and
  never a redirect: htmx follows it and swaps a whole
  page in. Use `HX-Redirect` for a whole-page move.
- A view whose answer depends on the header sends
  `Vary: HX-Request`.
- Messages go into the swapped part and the live region
  (`#live`), so none is left for the next page.
- A signed-out htmx request gets `HX-Redirect` to sign in
  (`accounts.middleware.LoginRequiredMiddleware`).

## What swaps

- The event list: `list.html#results`, by Filter and the
  page links.
- The event page: `registrations/panel.html` and
  `#places-left`, by Register and Cancel.
- The edit page: one question card and `TOTAL_FORMS`, by
  Add question.
