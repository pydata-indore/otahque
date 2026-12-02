"""Register and Cancel without leaving the page (Chapter 45).

With the HX-Request header the two views answer with the
panel, not a redirect; without it they answer as before.
"""
from django.test import TestCase

from accounts.models import Profile
from events.models import Event

from .test_registrations import soon, url, verified

HTMX = {'HX-Request': 'true'}


class PanelSwapTests(TestCase):
    """What htmx gets back from Register and Cancel."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.sai = verified('sai@example.org')

    def setUp(self):
        self.client.force_login(self.sai)

    def register(self, **headers):
        """Press Register on the event page."""
        return self.client.post(url('register', self.event.pk),
                                headers=headers)

    def test_register_answers_with_the_panel(self):
        response = self.register(**HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response,
                                'registrations/swapped.html')
        self.assertContains(response, 'id="registration-panel"')
        self.assertContains(response, 'You have a place.')
        self.assertNotContains(response, '<html')

    def test_the_count_is_swapped_out_of_band(self):
        response = self.register(**HTMX)
        self.assertContains(response,
                            'id="places-left" data-poll')
        self.assertContains(response, 'hx-swap-oob="true"')
        self.assertContains(response, '1 of 2 places left')

    def test_the_message_is_not_left_for_the_next_page(self):
        self.register(**HTMX)
        page = self.client.get(self.event.get_absolute_url())
        self.assertNotContains(page, 'alert-success')

    def test_without_htmx_it_redirects_as_before(self):
        response = self.register()
        self.assertRedirects(response,
                             self.event.get_absolute_url())

    def test_a_refusal_is_shown_in_the_panel(self):
        Event.objects.filter(pk=self.event.pk).update(
            capacity=1)
        self.event.registrations.create(
            member=verified('raj@example.org'))
        response = self.register(**HTMX)
        self.assertContains(response, 'This event is full.')
        self.assertContains(response, 'alert-error')

    def test_details_open_as_a_whole_page(self):
        Event.objects.filter(pk=self.event.pk).update(
            phone_required=True)
        Profile.of(self.sai)
        response = self.register(**HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['HX-Redirect'],
                         url('details', self.event.pk))

    def test_cancel_from_the_dialog_answers_with_the_panel(self):
        self.register()
        place = self.event.registrations.get()
        response = self.client.post(url('cancel', place.pk),
                                    headers=HTMX)
        self.assertContains(response, 'Place cancelled.')
        self.assertContains(response, '2 of 2 places left')
        self.assertContains(response, 'hx-post="'
                            + url('register', self.event.pk))

    def test_cancel_from_its_page_still_redirects(self):
        self.register()
        place = self.event.registrations.get()
        response = self.client.post(url('cancel', place.pk))
        self.assertRedirects(response, url('mine'))

    def test_the_panel_offers_the_dialog_and_the_link(self):
        self.register()
        page = self.client.get(self.event.get_absolute_url())
        place = self.event.registrations.get()
        self.assertContains(page, 'command="show-modal"')
        cancel = url('cancel', place.pk)
        self.assertContains(page,
                            f'href="{cancel}" data-fallback')
