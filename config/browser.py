"""Base classes for tests in a real browser (Chapter 58)."""
import asyncio
import os
import sys
from pathlib import Path

from channels.testing import ChannelsLiveServerTestCase
from django.contrib.staticfiles.testing import (
    StaticLiveServerTestCase)
from django.test import tag
from playwright.sync_api import sync_playwright

# Each browser test's last trace, opened with
# playwright show-trace (Chapter 58, Step 11).
TRACES = Path(__file__).resolve().parent.parent / 'traces'


def start_playwright():
    """Start Playwright, on Windows under the Proactor loop.

    Daphne, imported with Channels, sets Windows' selector
    loop, which cannot start the browser process. Python
    3.14 deprecates these two policy calls; replace them
    before Python 3.16 removes them.
    """
    if sys.platform != 'win32':
        return sync_playwright().start()
    old = asyncio.get_event_loop_policy()
    asyncio.set_event_loop_policy(
        asyncio.WindowsProactorEventLoopPolicy())
    try:
        return sync_playwright().start()
    finally:
        asyncio.set_event_loop_policy(old)


class BrowserMixin:
    """Open one headless Chromium for a class of tests.

    Playwright's sync API runs an event loop in this
    thread, and Django then refuses database calls from it.
    The tests' own queries are not run from async code, so
    DJANGO_ALLOW_ASYNC_UNSAFE allows them, for browser tests
    only, and only while they run.
    """

    @classmethod
    def setUpClass(cls):
        """Start the server, then Playwright and Chromium."""
        os.environ['DJANGO_ALLOW_ASYNC_UNSAFE'] = 'true'
        super().setUpClass()
        cls.playwright = start_playwright()
        # Playwright's Chromium 149 stops painting after an
        # animated page change; browsers people use do not.
        cls.browser = cls.playwright.chromium.launch(args=[
            '--disable-features=ViewTransitionOnNavigation'])

    @classmethod
    def tearDownClass(cls):
        """Close Chromium and Playwright, then the server."""
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()
        os.environ.pop('DJANGO_ALLOW_ASYNC_UNSAFE', None)

    def setUp(self):
        """Start with no pages open and no CSP messages."""
        super().setUp()
        self.contexts = []
        self.csp_messages = []

    def new_page(self, width=1280, bypass_csp=False):
        """Return a page in a new context, traced.

        Chapter 59: every message the browser prints about
        the Content Security Policy is kept, and tearDown
        fails the test if there is one. Chapter 61: width
        sets the window's width; bypass_csp lets a test add
        its own script (axe) to Otahque's pages. Only tests
        may do that: the site's policy is unchanged.
        Motion is reduced, so axe reads a page at rest and
        not text that is still fading in.
        """
        context = self.browser.new_context(
            viewport={'width': width, 'height': 720},
            reduced_motion='reduce',
            bypass_csp=bypass_csp)
        context.tracing.start(screenshots=True, snapshots=True)
        self.contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(10_000)
        page.on('console', self.keep_csp_message)
        return page

    def keep_csp_message(self, message):
        """Keep a console message if it is about the CSP.

        A blocked data: address can be thousands of
        characters long, so only its start and the
        directive it broke are kept.
        """
        text = message.text
        if 'Content Security Policy' in text:
            if len(text) > 200:
                start = text[:50]
                text = start + ' ... ' + text[
                    text.index('violates'):]
            self.csp_messages.append(text)

    def sign_in(self, page, email, password):
        """Sign in on page through the sign-in form."""
        page.goto(self.live_server_url + '/accounts/login/')
        page.get_by_label('Email').fill(email)
        page.get_by_label('Password').fill(password)
        page.get_by_role('button', name='Sign in').click()
        page.wait_for_url(lambda url: 'login' not in url)

    def tearDown(self):
        """Save each page's trace, then close the pages."""
        # unittest cannot tell tearDown whether the test
        # failed, so every test keeps the trace of its last
        # run, one file per page, replaced on the next run.
        TRACES.mkdir(exist_ok=True)
        for number, context in enumerate(self.contexts):
            name = f'{self.id()}-{number}.zip'
            context.tracing.stop(path=TRACES / name)
            context.close()
        super().tearDown()
        self.assertEqual(self.csp_messages, [],
                         'The browser reported CSP violations.')


@tag('browser')
class BrowserTestCase(BrowserMixin, StaticLiveServerTestCase):
    """A live WSGI server and a browser."""


@tag('browser')
class LiveBrowserTestCase(BrowserMixin,
                          ChannelsLiveServerTestCase):
    """A live Daphne server, with WebSockets, and a browser."""
