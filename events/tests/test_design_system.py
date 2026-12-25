"""The Reading Room look: posters, theme, and footer."""
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.helpers import save_event


class PosterTests(TestCase):
    """An event with no cover gets a poster, never a photo."""

    def test_a_coverless_card_shows_a_poster(self):
        event = save_event(
            title='<b>Quiet</b> evening',
            starts_at=timezone.now() + timedelta(days=2))
        page = self.client.get(reverse('events:list'))
        digit = str(event.pk)[-1]
        self.assertContains(
            page, f'class="poster poster-{digit}"')
        # The letter comes from the title, escaped.
        self.assertContains(page, '&lt;')
        self.assertNotContains(page, '<b>Quiet</b>')

    def test_the_poster_is_hidden_from_readers(self):
        save_event(starts_at=timezone.now() + timedelta(days=2))
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, 'aria-hidden="true">\n'
                            '    <span class="poster-letter">')

    def test_the_title_is_still_said_once_on_the_home_page(self):
        save_event(title='Only gathering',
                   starts_at=timezone.now() + timedelta(days=2))
        page = self.client.get(reverse('events:home'))
        self.assertContains(page, 'Only gathering', count=1)


class ThemeTests(TestCase):
    """Light by default; a switch for dark, without a flash."""

    def test_the_head_applies_a_saved_theme_first(self):
        page = self.client.get(reverse('events:list'))
        html = page.content.decode()
        # Before the stylesheet, so the first paint is right.
        self.assertLess(html.index('otahque/theme.js'),
                        html.index('otahque/site.css'))
        # Chapter 59: a file, as the policy runs no inline code.
        script = Path(finders.find('otahque/theme.js'))
        self.assertIn("localStorage.getItem('otahque-theme')",
                      script.read_text(encoding='utf-8'))

    def test_the_switch_needs_the_script(self):
        page = self.client.get(reverse('events:list'))
        self.assertContains(
            page, 'class="theme-toggle needs-js"')
        self.assertContains(page, 'aria-pressed="false"')

    def test_the_switch_offers_light_dark_and_system(self):
        page = self.client.get(reverse('events:list'))
        for choice in ('otahque', 'otahque-dark', ''):
            with self.subTest(choice=choice):
                self.assertContains(
                    page, f'data-theme-choice="{choice}"',
                    count=1)

    def test_the_stylesheet_has_both_themes(self):
        css = Path(finders.find('otahque/site.css')).read_text(
            encoding='utf-8')
        self.assertIn('[data-theme="otahque-dark"]', css)
        self.assertIn('prefers-color-scheme: dark', css)

    def test_dark_values_are_not_in_a_layer(self):
        # Unlayered light tokens beat any layered rule, so
        # dark tokens inside @layer would never apply.
        css = settings.BASE_DIR / 'assets/source.css'
        text = css.read_text(encoding='utf-8')
        depth, dark_depth = 0, None
        for line in text.splitlines():
            if line.startswith('[data-theme="otahque-dark"]'):
                dark_depth = depth
                break
            depth += line.count('{') - line.count('}')
        self.assertEqual(dark_depth, 0)


class MotionTests(TestCase):
    """Moving between pages respects reduced motion."""

    def test_page_transitions_need_motion_to_be_welcome(self):
        css = settings.BASE_DIR / 'assets/source.css'
        text = css.read_text(encoding='utf-8')
        before = text.split('@view-transition')[0]
        self.assertIn(
            '(prefers-reduced-motion: no-preference)',
            before.rsplit('@media', 1)[1])


class FooterTests(TestCase):
    """The footer's links go to pages that exist."""

    def test_visitors_see_sign_in_links(self):
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, 'aria-label="Footer"')
        self.assertContains(
            page, f'href="{reverse("account_signup")}"')

    def test_the_footer_marks_no_current_page(self):
        page = self.client.get(reverse('events:list'))
        footer = page.content.decode().split(
            '<footer class="site-footer">')[1]
        # The language buttons mark the current language.
        self.assertNotIn('aria-current="page"', footer)
