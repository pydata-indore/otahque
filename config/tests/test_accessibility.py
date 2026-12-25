"""The member journey's pages, checked by axe (Chapter 61).

axe-core finds what a program can see: missing names,
labels, and roles, and text without enough contrast. It
cannot judge focus order or whether a page makes sense
read aloud; Chapter 61's manual notes cover those.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from allauth.account.models import EmailAddress
from config.browser import BrowserTestCase
from config.helpers import SAI_PASSWORD, save_event
from registrations.models import Registration

AXE = settings.BASE_DIR / 'node_modules/axe-core/axe.min.js'
# The WCAG 2.0, 2.1, and 2.2 rules at levels A and AA.
RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa',
         'wcag22aa']
RUN = ('rules => axe.run(document, '
       '{runOnly: {type: "tag", values: rules}})')
WIDTHS = (1280, 390)
# Chapter 61: each page in English, and in Hindi under /hi.
PREFIXES = ('', '/hi')


class AccessibilityTests(BrowserTestCase):
    """Six pages, at a laptop's and a phone's width."""

    def setUp(self):
        super().setUp()
        now = timezone.now()
        self.event = save_event(
            title='Python clinic',
            starts_at=now + timedelta(days=7))
        # An ended event, shown under "Past events".
        save_event(title='Data meetup',
                   starts_at=now - timedelta(days=3))
        sai = get_user_model().objects.create_user(
            'sai@example.org', SAI_PASSWORD,
            display_name='Sai')
        EmailAddress.objects.create(
            user=sai, email=sai.email, verified=True,
            primary=True)
        Registration.objects.create(event=self.event,
                                    member=sai)

    def problems(self, page):
        """Return axe's serious and critical findings."""
        page.add_script_tag(path=AXE)
        result = page.evaluate(RUN, RULES)
        return [f"{v['id']}: {len(v['nodes'])}"
                for v in result['violations']
                if v['impact'] in ('serious', 'critical')]

    def check(self, path, signed_in=False):
        """Check one page at both widths, in both languages."""
        for prefix in PREFIXES:
            for width in WIDTHS:
                with self.subTest(path=prefix + path,
                                  width=width):
                    page = self.new_page(width,
                                         bypass_csp=True)
                    if signed_in:
                        self.sign_in(page, 'sai@example.org',
                                     SAI_PASSWORD)
                    page.goto(self.live_server_url + prefix
                              + path)
                    self.assertEqual(self.problems(page), [])

    def test_public_pages(self):
        for path in ('/', '/events/',
                     self.event.get_absolute_url(),
                     '/accounts/login/', '/accounts/signup/'):
            self.check(path)

    def test_dashboard(self):
        # Chapter 62: the page members land on after sign-in.
        self.check('/dashboard/', signed_in=True)

    def test_my_registrations(self):
        self.check('/registrations/', signed_in=True)
