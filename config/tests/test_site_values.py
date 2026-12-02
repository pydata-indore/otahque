"""Values every template may use, and the footer (Chapter 39)."""
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import User
from config.context_processors import site


class SiteValuesTests(TestCase):
    """site() reads settings and the request: no queries."""

    def test_no_queries(self):
        request = RequestFactory().get('/')
        request.id = 'abc123'
        with self.assertNumQueries(0):
            values = site(request)
        self.assertEqual(values['request_id'], 'abc123')
        self.assertEqual(values['site_name'], 'Otahque')

    def test_every_page_has_the_footer(self):
        page = self.client.get(reverse('events:list'))
        self.assertContains(page, 'Need help?')
        self.assertContains(page, page['X-Request-ID'])

    def test_skip_link_moves_keyboard_focus_to_main(self):
        page = self.client.get(reverse('events:home'))
        self.assertContains(page, 'href="#main"')
        self.assertContains(page, 'class="skip-link"')
        self.assertContains(
            page, '<main id="main" tabindex="-1"',
        )
        self.assertContains(page, 'aria-label="Site"')


class NavTests(TestCase):
    """The nav marks the page you are on (#132)."""

    def test_the_current_page_is_marked(self):
        page = self.client.get(reverse('events:list'))
        html = page.content.decode()
        self.assertRegex(
            html, r'href="/events/"\s+aria-current="page"')
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_the_brand_mark_is_hidden_from_readers(self):
        page = self.client.get(reverse('events:home'))
        self.assertContains(
            page, '<span class="brand-mark" aria-hidden="true">'
            'O</span>', html=True)

    def test_a_member_sees_their_initials(self):
        member = User.objects.create_user(
            'sai@example.org', display_name='Sai Kumar')
        self.client.force_login(member)
        page = self.client.get(reverse('events:list'))
        self.assertContains(
            page, '<span class="avatar avatar-initials" '
            'aria-hidden="true">SK</span>', html=True)

    def test_sign_up_and_profile_mark_themselves(self):
        page = self.client.get(reverse('account_signup'))
        self.assertRegex(page.content.decode(),
                         r'href="/accounts/signup/"\s[^>]*'
                         r'aria-current="page"')
        member = User.objects.create_user(
            'sai@example.org', display_name='Sai Kumar')
        self.client.force_login(member)
        page = self.client.get(reverse('accounts:profile'))
        self.assertRegex(page.content.decode(),
                         r'href="/accounts/profile/"\s[^>]*'
                         r'aria-current="page"')

    def test_sign_in_explains_two_factor_sign_in(self):
        page = self.client.get(reverse('account_login'))
        self.assertContains(page, 'Two-factor sign-in asks for')
