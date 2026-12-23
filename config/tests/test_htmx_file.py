"""The htmx file Otahque serves (Chapter 45).

The file is copied from npm's package into static/otahque/
and pinned by its SHA-256, recorded in docs/design/htmx.md.
Chapter 59: and it must be the very file npm audit checks.
"""
import hashlib
from unittest import skipUnless

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

HTMX_FILE = 'otahque/htmx-2.0.11.min.js'
HTMX_SHA256 = ('d6fdc75f204e6bdefa99b69bf1e6d4ac'
               '69b8a364f77929f45c13476b4000f717')
# The package npm installs and npm audit checks; CI runs
# npm ci first, so this test always runs there.
NPM_FILE = (settings.BASE_DIR / 'node_modules' / 'htmx.org'
            / 'dist' / 'htmx.min.js')


class HtmxFileTests(TestCase):
    """The pinned file, loaded on every page."""

    def test_the_served_file_is_the_pinned_one(self):
        path = settings.BASE_DIR / 'static' / HTMX_FILE
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(digest, HTMX_SHA256)

    @skipUnless(NPM_FILE.exists(), 'run npm ci first')
    def test_it_is_the_audited_package_file(self):
        served = settings.BASE_DIR / 'static' / HTMX_FILE
        self.assertEqual(served.read_bytes(),
                         NPM_FILE.read_bytes())

    def test_every_page_loads_it_with_eval_off(self):
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, HTMX_FILE)
        self.assertContains(page, '"allowEval": false')
        self.assertContains(page, '"historyCacheSize": 0')
