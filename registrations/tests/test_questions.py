"""Per-event registration questions (Chapter 38)."""
from datetime import timedelta
from unittest import mock

from django.db import OperationalError, connection
from django.test import TestCase, skipUnlessDBFeature
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import Profile, User
from audit.models import AuditEvent
from config.helpers import (
    admin_url, as_sent, in_group, staff_sign_in,
)
from events.models import REASONS, Event
from registrations.forms import DetailsForm
from registrations.models import Registration
from registrations.models import RegistrationQuestion as Question

from .test_registrations import soon, url, verified

Kind = Question.Kind


def builder(event, *rows, initial=()):
    """Return what the edit page sends, with questions.

    rows are dictionaries of a question's fields; initial
    lists the questions already saved, sent first.
    """
    sent = list(initial) + list(rows)
    data = as_sent(event) | {
        'questions-TOTAL_FORMS': len(sent),
        'questions-INITIAL_FORMS': len(initial),
    }
    for n, row in enumerate(sent):
        if isinstance(row, Question):
            row = {'id': row.pk, 'label': row.label,
                   'kind': row.kind, 'choices': row.choices,
                   'required': row.required}
        for name, value in row.items():
            if value is True:
                value = 'on'
            if value is not False:
                data[f'questions-{n}-{name}'] = value
    return data


def ask(event, label, kind=Kind.SHORT, **fields):
    """Save one question on event."""
    return Question.objects.create(event=event, label=label,
                                   kind=kind, **fields)


class BuilderTests(TestCase):
    """Sam adds, changes, and removes his questions."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = soon()
        cls.event.add_organizer(cls.sam)

    def setUp(self):
        self.client.force_login(self.sam)
        self.edit = f'/events/{self.event.pk}/edit/'

    def test_a_question_is_saved_with_the_event(self):
        version = self.event.version
        response = self.client.post(self.edit, builder(
            self.event, {'label': 'Python level',
                         'kind': Kind.SINGLE,
                         'choices': 'New\nSome\nLots',
                         'required': True}))
        self.assertRedirects(response,
                             self.event.get_absolute_url())
        question = self.event.questions.get()
        self.assertEqual(question.choice_list(),
                         ['New', 'Some', 'Lots'])
        self.event.refresh_from_db()
        self.assertEqual(self.event.version, version + 1)

    def test_bad_rows_save_nothing(self):
        for row, error in [
                ({'kind': Kind.LONG}, 'This field is required'),
                ({'label': 'Size', 'kind': Kind.SINGLE,
                  'choices': 'M'}, 'at least two choices')]:
            with self.subTest(error):
                response = self.client.post(
                    self.edit, builder(self.event, row))
                self.assertContains(response, error)
                self.assertFalse(Question.objects.exists())

    def test_an_eleventh_question_is_refused(self):
        rows = [{'label': f'Q{n}', 'kind': Kind.SHORT}
                for n in range(11)]
        response = self.client.post(
            self.edit, builder(self.event, *rows))
        self.assertContains(response, 'at most 10')
        self.assertFalse(Question.objects.exists())

    def test_a_missing_management_form_saves_nothing(self):
        data = builder(self.event)
        del data['questions-TOTAL_FORMS']
        response = self.client.post(self.edit, data)
        self.assertContains(response, 'ManagementForm data')
        before = self.event.version
        self.event.refresh_from_db()
        self.assertEqual(self.event.version, before)

    def test_another_events_question_is_left_alone(self):
        other = soon(title='Raj meetup')
        theirs = ask(other, 'Team name')
        row = {'id': theirs.pk, 'label': 'Changed',
               'kind': Kind.SHORT}
        data = builder(self.event) | {
            'questions-TOTAL_FORMS': 1,
            'questions-INITIAL_FORMS': 1,
        } | {f'questions-0-{k}': v for k, v in row.items()}
        self.client.post(self.edit, data)
        theirs.refresh_from_db()
        self.assertEqual(theirs.label, 'Team name')
        self.assertEqual(theirs.event, other)

    def test_a_stale_page_saves_no_question(self):
        data = builder(self.event, {'label': 'Laptop?',
                                    'kind': Kind.YES_NO})
        self.event.version = 3
        self.event.save(update_fields=['version'])
        self.client.post(self.edit, data)
        self.assertFalse(Question.objects.exists())

    def test_removing_archives_and_keeps_answers(self):
        question = ask(self.event, 'Laptop?', Kind.YES_NO)
        sai = verified('sai@example.org')
        place = self.event.register(
            sai, timezone.now(), {question.key: 'yes'}
        )
        row = {'id': question.pk, 'label': 'Laptop?',
               'kind': Kind.YES_NO, 'DELETE': True}
        data = builder(self.event) | {
            'questions-TOTAL_FORMS': 1,
            'questions-INITIAL_FORMS': 1,
        } | {f'questions-0-{k}': 'on' if v is True else v
             for k, v in row.items()}
        self.client.post(self.edit, data)
        question.refresh_from_db()
        self.assertTrue(question.archived)
        place.refresh_from_db()
        self.assertEqual(place.answers,
                         {question.key: 'yes'})

    def test_an_answered_choice_stays(self):
        question = ask(self.event, 'Size', Kind.SINGLE,
                       choices='S\nM\nL')
        self.event.register(verified('sai@example.org'),
                            timezone.now(),
                            {question.key: 'M'})
        question.choices = 'S\nL'
        response = self.client.post(self.edit, builder(
            self.event, initial=[question]))
        self.assertContains(response, 'has answers, so it')
        question.refresh_from_db()
        self.assertEqual(question.choice_list(), ['S', 'M', 'L'])

    def test_an_answered_question_keeps_its_kind(self):
        question = ask(self.event, 'Team name')
        self.event.register(verified('sai@example.org'),
                            timezone.now(),
                            {question.key: 'Owls'})
        question.kind = Kind.AGREEMENT
        response = self.client.post(self.edit, builder(
            self.event, initial=[question]))
        self.assertContains(response, 'has answers, so its kind')
        question.refresh_from_db()
        self.assertEqual(question.kind, Kind.SHORT)

    def test_ten_saved_questions_refuse_one_more(self):
        for n in range(10):
            ask(self.event, f'Q{n}')
        # A page sent as if no question were saved yet.
        response = self.client.post(self.edit, builder(
            self.event, {'label': 'Q10', 'kind': Kind.SHORT}))
        self.assertContains(response, 'at most 10')
        self.assertEqual(self.event.questions.count(), 10)


class RegisterTests(TestCase):
    """Sai answers the questions when she registers."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon(asks_company=True)
        cls.level = ask(cls.event, 'Python level', Kind.SINGLE,
                        choices='New\nSome', required=True)
        cls.terms = ask(cls.event, 'I agree to the code of '
                        'conduct', Kind.AGREEMENT,
                        required=True)
        cls.site = ask(cls.event, 'Your site', Kind.LINK)
        ask(cls.event, 'Old question', archived=True)
        cls.sai = verified('sai@example.org')

    def setUp(self):
        self.client.force_login(self.sai)
        self.details = url('details', self.event.pk)

    def sent(self, **changes):
        """Return the answers a member sends, with changes."""
        data = {'company': 'Leeds Library',
                f'q_{self.level.pk}': 'Some',
                f'q_{self.terms.pk}': 'on'}
        return data | changes

    def test_register_sends_her_to_the_questions(self):
        response = self.client.post(url('register',
                                        self.event.pk))
        self.assertRedirects(response, self.details)
        page = self.client.get(self.details)
        self.assertContains(page, 'Python level')
        self.assertNotContains(page, 'Old question')

    def test_place_answers_and_company_saved_together(self):
        response = self.client.post(self.details, self.sent())
        self.assertRedirects(response,
                             self.event.get_absolute_url(),
                             fetch_redirect_response=False)
        place = Registration.objects.get()
        self.assertEqual(place.answers[self.level.key],
                         'Some')
        agreed = place.answers[self.terms.key]
        self.assertTrue(agreed['agreed'])
        self.assertIn('at', agreed)
        self.assertEqual(Profile.of(self.sai).company,
                         'Leeds Library')

    def test_refused_answers_make_no_place(self):
        level, terms = f'q_{self.level.pk}', f'q_{self.terms.pk}'
        for changes, error in [
                ({level: ''}, 'This field is required'),
                ({level: 'Expert'}, 'Select a valid choice'),
                ({terms: ''}, 'This field is required'),
                ({f'q_{self.site.pk}': 'ftp://x.org'},
                 'Enter a valid URL')]:
            with self.subTest(error):
                data = {k: v for k, v
                        in self.sent(**changes).items() if v}
                response = self.client.post(self.details, data)
                self.assertContains(response, error)
                self.assertFalse(Registration.objects.exists())

    def test_a_zero_answer_takes_a_place(self):
        count = ask(self.event, 'Laptops to bring',
                    Kind.NUMBER, required=True)
        self.client.post(self.details,
                         self.sent(**{f'q_{count.pk}': '0'}))
        place = Registration.objects.get()
        self.assertEqual(place.answers[count.key], 0)

    def test_a_question_added_meanwhile_is_asked(self):
        ask(self.event, 'T-shirt size', required=True)
        response = self.client.post(self.details, self.sent())
        self.assertContains(response, 'T-shirt size')
        self.assertContains(response, 'This field is required')
        self.assertFalse(Registration.objects.exists())


class AttendeeTableTests(TestCase):
    """Answers beside each name, for organizers only."""

    @classmethod
    def setUpTestData(cls):
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event = soon(asks_company=True, capacity=20)
        cls.event.add_organizer(cls.sam)
        cls.level = ask(cls.event, 'Python level')
        for n in range(3):
            member = verified(f'm{n}@example.org')
            Profile.objects.create(user=member,
                                   company=f'Firm {n}')
            cls.event.register(member, timezone.now(),
                               {cls.level.key: f'L{n}'})

    def test_the_answers_are_shown(self):
        self.client.force_login(self.sam)
        page = self.client.get(url('attendees', self.event.pk))
        for text in ('Python level', 'L2', 'Firm 1'):
            self.assertContains(page, text)

    def test_a_member_with_no_profile_shows_empty(self):
        # Made without sign-up, as an import or the admin can.
        member = verified('nobody@example.org')
        Registration.objects.create(
            event=self.event, member=member,
            registered_at=timezone.now(),
        )
        self.client.force_login(self.sam)
        page = self.client.get(url('attendees', self.event.pk))
        self.assertContains(page, 'Nobody')

    def test_a_fixed_number_of_queries(self):
        self.client.force_login(self.sam)
        path = url('attendees', self.event.pk)
        # Chapter 46: one more, for whether this member may
        # check people in; who came is read with the places.
        # One more again for the rail of the event's pages.
        # Pagination counts the matching places and reads
        # only the current page.
        with self.assertNumQueries(14):
            self.client.get(path)
        ask(self.event, 'Laptop?', Kind.YES_NO)
        member = verified('m9@example.org')
        Profile.objects.create(user=member, company='Firm 9')
        self.event.register(member, timezone.now(), {})
        with self.assertNumQueries(14):
            self.client.get(path)

    def test_another_organizer_is_refused(self):
        raj = in_group('raj@example.org', 'Organizers')
        self.client.force_login(raj)
        page = self.client.get(url('attendees', self.event.pk))
        self.assertEqual(page.status_code, 403)
        self.assertTrue(AuditEvent.objects.filter(
            actor=raj, outcome=AuditEvent.Outcome.REFUSED
        ).exists())


class ChangeAnswersTests(TestCase):
    """Sai changes her own answers until the start."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.level = ask(cls.event, 'Python level')
        cls.terms = ask(cls.event, 'I agree', Kind.AGREEMENT,
                        required=True)
        cls.sai = verified('sai@example.org')
        cls.place = cls.event.register(
            cls.sai, timezone.now(),
            {cls.level.key: 'New',
             cls.terms.key: {'agreed': True, 'at': 'x'}},
        )

    def setUp(self):
        self.client.force_login(self.sai)
        self.page = url('answers', self.place.pk)

    def test_she_changes_one_and_keeps_her_agreement(self):
        later = ask(self.event, 'Laptop?', required=True)
        page = self.client.get(self.page)
        self.assertNotContains(page, 'I agree')
        self.client.post(self.page,
                         {f'q_{self.level.pk}': 'Some'})
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers, {
            self.level.key: 'Some',
            self.terms.key: {'agreed': True, 'at': 'x'},
        })
        self.assertNotIn(later.key, self.place.answers)

    def test_another_tabs_answer_is_kept(self):
        later = ask(self.event, 'Laptop?')
        level, laptop = f'q_{self.level.pk}', f'q_{later.pk}'
        # Both tabs opened before either saved.
        shown = {f'initial-{level}': 'New',
                 f'initial-{laptop}': ''}
        self.client.post(self.page, shown | {
            level: 'New', laptop: 'Yes'})
        self.client.post(self.page, shown | {
            level: 'Some', laptop: ''})
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[self.level.key],
                         'Some')
        self.assertEqual(self.place.answers[later.key], 'Yes')

    def test_a_cleared_answer_is_removed(self):
        level = f'q_{self.level.pk}'
        self.client.post(self.page, {f'initial-{level}': 'New',
                                     level: ''})
        self.place.refresh_from_db()
        self.assertNotIn(self.level.key, self.place.answers)

    def test_a_zero_answer_is_kept(self):
        count = ask(self.event, 'Laptops to bring',
                    Kind.NUMBER, required=True)
        self.client.post(self.page,
                         {f'q_{self.level.pk}': 'Some',
                          f'q_{count.pk}': '0'})
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[count.key], 0)

    def test_an_archived_answer_stays(self):
        Question.objects.filter(pk=self.level.pk).update(
            archived=True)
        later = ask(self.event, 'Laptop?')
        self.client.post(self.page,
                         {f'q_{later.pk}': 'Yes'})
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[self.level.key],
                         'New')

    def test_the_start_is_checked_again_on_save(self):
        start = self.event.starts_at
        late = []
        is_valid = DetailsForm.is_valid

        def slow_is_valid(form):
            """Check the form while the start passes."""
            late.append(True)
            return is_valid(form)

        def now():
            """Return a time before the start, then after it."""
            return start if late else start - timedelta(
                seconds=1)

        with (mock.patch('registrations.views.timezone.now',
                         now),
              mock.patch.object(DetailsForm, 'is_valid',
                                slow_is_valid)):
            response = self.client.post(
                self.page, {f'q_{self.level.pk}': 'Some'})
        self.assertRedirects(response, url('mine'))
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[self.level.key],
                         'New')

    def test_a_start_moved_meanwhile_is_seen(self):
        is_valid = DetailsForm.is_valid
        past = timezone.now() - timedelta(minutes=5)

        def moved_meanwhile(form):
            """Move the start into the past, then check."""
            Event.objects.filter(pk=self.event.pk).update(
                starts_at=past, registration_closes_at=past,
                cancellation_deadline=past)
            return is_valid(form)

        with mock.patch.object(DetailsForm, 'is_valid',
                               moved_meanwhile):
            response = self.client.post(
                self.page, {f'q_{self.level.pk}': 'Some'})
        self.assertRedirects(response, url('mine'))
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[self.level.key],
                         'New')

    # SQLite takes no row locks, so it sends no FOR UPDATE.
    @skipUnlessDBFeature('has_select_for_update')
    def test_the_events_row_is_locked_first(self):
        # An edit that moves the start locks the event's row,
        # so the save waits for it instead of missing it.
        with CaptureQueriesContext(connection) as queries:
            self.client.post(self.page,
                             {f'q_{self.level.pk}': 'Some'})
        locks = [q['sql'] for q in queries
                 if 'FOR UPDATE' in q['sql']]
        self.assertEqual(len(locks), 2)
        self.assertIn('FROM "events_event"', locks[0])
        self.assertIn('FROM "registrations_registration"',
                      locks[1])

    def test_a_held_row_says_busy(self):
        cause = Exception('lock timeout')
        cause.sqlstate = '55P03'  # As psycopg's error has.
        timeout = OperationalError('lock timeout')
        timeout.__cause__ = cause
        with mock.patch('registrations.views.locked_place',
                        side_effect=timeout):
            response = self.client.post(
                self.page, {f'q_{self.level.pk}': 'Some'},
                follow=True)
        self.assertRedirects(response, self.page)
        self.assertContains(response, REASONS['busy'])

    def test_not_after_the_start(self):
        past = timezone.now() - timedelta(minutes=5)
        type(self.event).objects.filter(
            pk=self.event.pk
        ).update(starts_at=past,
                 registration_closes_at=past,
                 cancellation_deadline=past)
        response = self.client.get(self.page)
        self.assertRedirects(response, url('mine'))

    def test_not_for_a_cancelled_place(self):
        Registration.objects.filter(pk=self.place.pk).update(
            status=Registration.Status.CANCELLED,
            cancelled_at=timezone.now())
        for method in (self.client.get, self.client.post):
            with self.subTest(method.__name__):
                response = method(
                    self.page, {f'q_{self.level.pk}': 'Some'})
                self.assertRedirects(response, url('mine'))
        self.place.refresh_from_db()
        self.assertEqual(self.place.answers[self.level.key],
                         'New')

    def test_someone_elses_place_is_missing(self):
        raj = verified('raj@example.org')
        self.client.force_login(raj)
        response = self.client.get(self.page)
        self.assertEqual(response.status_code, 404)
        self.assertTrue(AuditEvent.objects.filter(
            actor=raj,
            action=AuditEvent.Action.CHANGE_ANSWERS,
        ).exists())


class CopyTests(TestCase):
    """A copy asks the same questions, and its own."""

    def test_questions_are_copied_not_shared(self):
        sam = in_group('sam@example.org', 'Organizers')
        event = soon(asks_college=True)
        ask(event, 'Python level', position=0)
        ask(event, 'Old one', archived=True)
        copy = event.copy_as_draft(
            sam, event.starts_at + timedelta(days=7))
        self.assertTrue(copy.asks_college)
        self.assertEqual(
            [q.label for q in copy.questions.all()],
            ['Python level'],
        )
        self.assertEqual(event.questions.count(), 2)


class AdminTests(TestCase):
    """The administrator reads questions and filters events."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(
            'admin@example.org', display_name='Admin'
        )
        cls.event = soon(title='Coming clinic')
        ask(cls.event, 'Python level')
        past = timezone.now() - timedelta(days=30)
        soon(title='Old clinic', starts_at=past,
             ends_at=past + timedelta(hours=2),
             registration_closes_at=past,
             cancellation_deadline=past)

    def setUp(self):
        staff_sign_in(self.client, self.admin)

    def test_questions_are_shown_read_only(self):
        page = self.client.get(
            admin_url(Event, 'change', self.event.pk)
        )
        self.assertContains(page, 'Python level')
        self.assertNotContains(page, 'questions-0-label')

    def test_administrators_see_them_too(self):
        soni = in_group('soni@example.org', 'Administrators',
                        is_staff=True)
        staff_sign_in(self.client, soni)
        page = self.client.get(
            admin_url(Event, 'change', self.event.pk)
        )
        self.assertContains(page, 'Python level')

    def test_the_when_filter(self):
        page = self.client.get(
            admin_url(Event, 'changelist') + '?when=past'
        )
        self.assertContains(page, 'Old clinic')
        self.assertNotContains(page, 'Coming clinic')
