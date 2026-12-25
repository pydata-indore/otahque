"""A member's and an organizer's journeys (Chapter 58)."""
import io
from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from config.browser import BrowserTestCase
from config.helpers import (
    SAI_PASSWORD, confirm_email, in_group, save_event,
)
from events.models import OrganizerAssignment
from registrations.models import Registration

from .test_registrations import verified


def with_password(email):
    """Return a verified member who signs in with a password."""
    member = verified(email)
    member.set_password(SAI_PASSWORD)
    member.save()
    return member


class MemberJourneyTests(BrowserTestCase):
    """Sai registers, then cancels, in a real browser."""

    def test_register_then_cancel(self):
        event = save_event(
            starts_at=timezone.now() + timedelta(days=7))
        sai = with_password('sai@example.org')
        page = self.new_page()
        self.sign_in(page, sai.email, SAI_PASSWORD)
        page.goto(self.live_server_url
                  + event.get_absolute_url())
        page.get_by_role('button', name='Register').click()
        page.get_by_text('Registered').first.wait_for()
        place = Registration.objects.get(event=event,
                                         member=sai)
        self.assertEqual(place.status, place.Status.ACTIVE)

        page.get_by_role('button',
                         name='Cancel my place').first.click()
        dialog = page.get_by_role('dialog')
        dialog.get_by_role('button',
                           name='Cancel my place').click()
        page.get_by_role('button', name='Register').wait_for()
        place.refresh_from_db()
        self.assertEqual(place.status,
                         place.Status.CANCELLED)


class DoorJourneyTests(BrowserTestCase):
    """Sam finds Sai by name at the door and checks her in."""

    def setUp(self):
        super().setUp()
        # A live-server test empties the database after each
        # test, groups included; Chapter 41's command makes
        # them again.
        call_command('ensure_groups', stdout=io.StringIO())

    def test_check_in_by_name(self):
        event = save_event(
            starts_at=timezone.now() - timedelta(minutes=10))
        # Chapter 59: a confirmed address, to sign in.
        sam = confirm_email(
            in_group('sam@example.org', 'Organizers'))
        OrganizerAssignment.objects.create(event=event,
                                           member=sam)
        sai = verified('sai@example.org')
        place = Registration.objects.create(event=event,
                                            member=sai)
        page = self.new_page()
        self.sign_in(page, sam.email, SAI_PASSWORD)
        page.goto(f'{self.live_server_url}/events/'
                  f'{event.pk}/check-in/')
        page.get_by_label('Find by name').fill('Sai')
        page.get_by_role('button', name='Search').click()
        # The first page has a Check in button too; wait for
        # the searched one, or the click is lost with it.
        page.wait_for_url('**q=Sai**')
        row = page.locator(f'#place-{place.pk}')
        row.get_by_role('button', name='Check in').click()
        row.get_by_text('Checked in').wait_for()
        place = Registration.objects.get(pk=place.pk)
        self.assertIsNotNone(place.checkin_or_none())
