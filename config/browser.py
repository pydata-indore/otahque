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
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        """Close Chromium and Playwright, then the server."""
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()
        os.environ.pop('DJANGO_ALLOW_ASYNC_UNSAFE', None)

    def setUp(self):
        """Start with no pages open."""
        super().setUp()
        self.contexts = []

    def new_page(self):
        """Return a page in a new context, traced."""
        context = self.browser.new_context()
        context.tracing.start(screenshots=True, snapshots=True)
        self.contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(10_000)
        return page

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


@tag('browser')
class BrowserTestCase(BrowserMixin, StaticLiveServerTestCase):
    """A live WSGI server and a browser."""


@tag('browser')
class LiveBrowserTestCase(BrowserMixin,
                          ChannelsLiveServerTestCase):
    """A live Daphne server, with WebSockets, and a browser."""
