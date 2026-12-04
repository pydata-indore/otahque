"""The editor's sections, checklist, and Save and publish."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from config.helpers import as_sent, in_group, save_event
from events.models import Event


def soon_draft(**changes):
    """Save a draft that starts in a week; nothing else set."""
    start = timezone.now() + timedelta(days=7)
    fields = {'status': Event.Status.DRAFT, 'description': '',
              'starts_at': start}
    return save_event(**fields | changes)


def ready_draft():
    """Save a draft with all that publishing needs but one.

    The organizer is added by each test that needs one.
    """
    draft = soon_draft(description='Bring a laptop.')
    draft.registration_closes_at = draft.starts_at
    draft.cancellation_deadline = draft.starts_at
    draft.save()
    return draft


class ReadinessTests(TestCase):
    """Each publishing check, met or not, from one list."""

    def test_problems_are_the_checks_not_met(self):
        draft = soon_draft()
        checks = draft.readiness()
        self.assertEqual(len(checks), 5)
        self.assertEqual(
            draft.readiness_problems(),
            [check.todo for check in checks if not check.met])

    def test_messages_are_unchanged(self):
        draft = soon_draft()
        self.assertEqual(draft.readiness_problems(), [
            'Add a description.',
            'Assign at least one current organizer.',
            'Set when registration closes.',
            'Set a cancellation deadline.',
        ])

    def test_an_unsaved_event_is_checked_without_error(self):
        checks = Event().readiness()
        self.assertFalse(any(check.met for check in checks))


class EditorPageTests(TestCase):
    """The edit page's rail, checklist, and publish box."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.draft = soon_draft()
        cls.draft.add_organizer(cls.sam)
        cls.url = reverse('events:edit', args=[cls.draft.pk])

    def setUp(self):
        self.client.force_login(self.sam)

    def test_rail_links_each_section(self):
        page = self.client.get(self.url)
        for key in ('about', 'when', 'registration',
                    'checkin', 'questions'):
            self.assertContains(page, f'href="#section-{key}"')
            self.assertContains(page, f'id="section-{key}"')

    def test_rail_marks_sections_publishing_needs(self):
        page = self.client.get(self.url)
        # About (description) and Registration (two dates).
        self.assertContains(page, 'rail-state rail-needed',
                            count=2)

    def test_checklist_shows_met_and_unmet_checks(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'Before you can publish')
        self.assertContains(page, '2 of 5')
        self.assertContains(page, 'Starts in the future')
        self.assertContains(page, 'href="#id_description"')
        self.assertContains(page, 'Set a cancellation deadline.')

    def test_publish_box_says_what_publishing_does(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'When you publish')
        self.assertContains(page, 'Registration opens at once.')

    def test_save_and_publish_is_offered_for_a_draft(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'name="then" value="publish"',
                            count=2)

    def test_a_published_event_has_no_checklist(self):
        event = save_event(
            starts_at=timezone.now() + timedelta(days=7))
        event.add_organizer(self.sam)
        page = self.client.get(
            reverse('events:edit', args=[event.pk]))
        self.assertNotContains(page, 'Before you can publish')
        self.assertNotContains(page, 'name="then"')
        self.assertContains(page, 'Cancel event')

    def test_errors_mark_their_section(self):
        page = self.client.post(
            self.url, as_sent(self.draft, capacity=0))
        self.assertContains(page, 'rail-state rail-error',
                            count=1)

    def test_title_is_escaped(self):
        self.draft.title = '<b>Hack</b>'
        self.draft.save()
        page = self.client.get(self.url)
        self.assertContains(page, '&lt;b&gt;Hack&lt;/b&gt;')
        self.assertNotContains(page, '<b>Hack</b>')


class SaveAndPublishTests(TestCase):
    """Save and publish saves, then publishes or says why."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')

    def setUp(self):
        self.client.force_login(self.sam)

    def test_a_ready_draft_is_saved_and_published(self):
        draft = ready_draft()
        draft.add_organizer(self.sam)
        page = self.client.post(
            reverse('events:edit', args=[draft.pk]),
            as_sent(draft, title='Open Data Hack',
                    then='publish'))
        self.assertRedirects(page, draft.get_absolute_url(),
                             fetch_redirect_response=False)
        draft.refresh_from_db()
        self.assertEqual(draft.title, 'Open Data Hack')
        self.assertEqual(draft.status, Event.Status.PUBLISHED)

    def test_the_save_completes_what_publishing_needs(self):
        draft = ready_draft()
        draft.add_organizer(self.sam)
        draft.description = ''
        draft.save()
        self.client.post(
            reverse('events:edit', args=[draft.pk]),
            as_sent(draft, description='Bring a laptop.',
                    then='publish'))
        draft.refresh_from_db()
        self.assertEqual(draft.status, Event.Status.PUBLISHED)

    def test_a_draft_not_ready_is_saved_not_published(self):
        draft = soon_draft()
        draft.add_organizer(self.sam)
        url = reverse('events:edit', args=[draft.pk])
        page = self.client.post(
            url, as_sent(draft, title='Open Data Hack',
                         then='publish'), follow=True)
        self.assertRedirects(page, url)
        self.assertContains(page, 'Changes saved.')
        self.assertContains(page, 'Set a cancellation deadline.')
        draft.refresh_from_db()
        self.assertEqual(draft.title, 'Open Data Hack')
        self.assertEqual(draft.status, Event.Status.DRAFT)

    def test_an_invalid_form_publishes_nothing(self):
        draft = ready_draft()
        draft.add_organizer(self.sam)
        page = self.client.post(
            reverse('events:edit', args=[draft.pk]),
            as_sent(draft, capacity=0, then='publish'))
        self.assertEqual(page.status_code, 200)
        draft.refresh_from_db()
        self.assertEqual(draft.status, Event.Status.DRAFT)

    def test_plain_save_does_not_publish(self):
        draft = ready_draft()
        draft.add_organizer(self.sam)
        self.client.post(
            reverse('events:edit', args=[draft.pk]),
            as_sent(draft))
        draft.refresh_from_db()
        self.assertEqual(draft.status, Event.Status.DRAFT)


class NewEventPageTests(TestCase):
    """The new-event page: summary, rail, and checklist."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.url = reverse('events:create')

    def setUp(self):
        self.client.force_login(self.sam)

    def test_errors_are_listed_at_the_top(self):
        page = self.client.post(self.url, {'title': ''})
        self.assertContains(page, 'Correct these to save')
        self.assertContains(page, 'href="#id_title"')

    def test_checklist_is_shown_before_the_first_save(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'Before you can publish')
        self.assertContains(page, 'after the first save')
        self.assertNotContains(page, 'name="then"')


class DraftLiveTests(TestCase):
    """A draft's page does not load live updates."""

    def test_a_draft_has_no_live_label_or_script(self):
        sam = in_group('sam@example.org', 'Organizers')
        draft = soon_draft()
        draft.add_organizer(sam)
        self.client.force_login(sam)
        page = self.client.get(draft.get_absolute_url())
        self.assertNotContains(page, 'data-live=')
        self.assertNotContains(page, '/static/live/live.js')
