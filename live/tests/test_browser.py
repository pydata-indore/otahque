"""The live banner in two real browsers (Chapter 58)."""
from datetime import timedelta

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.utils import timezone

from config.browser import LiveBrowserTestCase
from config.helpers import SAI_PASSWORD, save_event

User = get_user_model()


class LiveBannerTests(LiveBrowserTestCase):
    """A place taken in one browser shows in another."""

    def test_places_left_change_without_reload(self):
        event = save_event(
            capacity=5,
            starts_at=timezone.now() + timedelta(days=7))
        sai = User.objects.create_user(
            'sai@example.com', SAI_PASSWORD,
            display_name='Sai')
        EmailAddress.objects.create(
            user=sai, email=sai.email, verified=True,
            primary=True)
        address = self.live_server_url + event.get_absolute_url()

        watcher = self.new_page()
        watcher.goto(address)
        places = watcher.locator('#places-left')
        places.get_by_text('5 of 5 places left').wait_for()

        sai_page = self.new_page()
        self.sign_in(sai_page, sai.email, SAI_PASSWORD)
        sai_page.goto(address)
        sai_page.get_by_role('button', name='Register').click()
        sai_page.get_by_text('Registered').first.wait_for()

        # Well under htmx's 30-second poll: only the socket
        # can have changed it.
        places.get_by_text('4 of 5 places left').wait_for(
            timeout=5_000)
