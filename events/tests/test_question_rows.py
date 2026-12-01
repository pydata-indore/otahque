"""Add question on the edit page (Chapter 45)."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditEvent
from config.helpers import in_group, save_event


class QuestionRowTests(TestCase):
    """Add question: one more blank form, numbered."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = save_event(
            starts_at=timezone.now() + timedelta(days=7))
        cls.event.add_organizer(cls.sam)
        cls.row = reverse('events:question_row',
                          args=[cls.event.pk])

    def setUp(self):
        self.client.force_login(self.sam)

    def ask(self, count):
        """Press Add question with count forms on the page."""
        return self.client.get(
            self.row, {'questions-TOTAL_FORMS': count},
            headers={'HX-Request': 'true'})

    def test_the_new_form_takes_the_next_number(self):
        response = self.ask(1)
        self.assertContains(response, 'name="questions-1-label"')
        self.assertNotContains(response, '__prefix__')

    def test_the_count_goes_up_out_of_band(self):
        response = self.ask(1)
        self.assertContains(
            response, 'id="id_questions-TOTAL_FORMS" value="2"')
        self.assertContains(response, 'hx-swap-oob="true"')

    def test_the_tenth_form_is_the_last(self):
        tenth = self.ask(9)
        self.assertContains(tenth, 'name="questions-9-label"')
        self.assertContains(tenth, 'Ten questions is the most')
        more = self.ask(10)
        self.assertNotContains(more, 'questions-10-label')

    def test_no_count_is_a_bad_request(self):
        response = self.client.get(self.row)
        self.assertEqual(response.status_code, 400)

    def test_the_edit_page_offers_the_button(self):
        page = self.client.get(reverse('events:edit',
                                       args=[self.event.pk]))
        self.assertContains(page, 'hx-get="' + self.row)
        self.assertContains(page, 'class="needs-js"')

    def test_someone_else_is_refused_and_recorded(self):
        raj = in_group('raj@example.org', 'Organizers')
        self.client.force_login(raj)
        response = self.ask(1)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(AuditEvent.objects.filter(
            actor=raj, action='edit_event',
            outcome='refused').exists())
