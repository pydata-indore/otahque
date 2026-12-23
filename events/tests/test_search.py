"""Searching the event list (Chapter 56)."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from config.helpers import save_event
from events.models import Event


def soon(days):
    """Return a time days from now, so the event is upcoming."""
    return timezone.now() + timedelta(days=days)


class SearchTests(TestCase):
    """What search finds, and in what order."""

    @classmethod
    def setUpTestData(cls):
        cls.clinic = save_event(
            title='Python clinic', starts_at=soon(3),
            description='Bring your questions.')
        cls.evening = save_event(
            title='Django evening', starts_at=soon(1),
            description='We write Python, then talk.')
        cls.review = save_event(
            title='Code review circle', starts_at=soon(2),
            description='Python code, read together.')
        cls.cafe = save_event(
            title='Testing at the café', starts_at=soon(4),
            location='Online')
        save_event(title='Python draft', starts_at=soon(5),
                   status=Event.Status.DRAFT)
        save_event(title='Python cancelled', starts_at=soon(6),
                   status=Event.Status.CANCELLED)

    def found(self, words):
        """Return the titles the list shows for words."""
        response = self.client.get('/events/', {'q': words})
        self.assertEqual(response.status_code, 200)
        return [e.title for e in response.context['page_obj']]

    def test_title_first_then_by_start(self):
        self.assertEqual(self.found('python'), [
            'Python clinic', 'Django evening',
            'Code review circle',
        ])

    def test_phrase_or_and_minus(self):
        self.assertEqual(self.found('"python code"'),
                         ['Code review circle'])
        self.assertEqual(self.found('clinic or circle'),
                         ['Code review circle', 'Python clinic'])
        self.assertEqual(self.found('python -django'),
                         ['Python clinic', 'Code review circle'])

    def test_accents_do_not_matter(self):
        self.assertEqual(self.found('cafe'),
                         ['Testing at the café'])
        self.assertEqual(self.found('CAFÉ'),
                         ['Testing at the café'])

    def test_hindi_whole_words_are_found(self):
        save_event(title='पायथन कार्यशाला', starts_at=soon(8))
        self.assertEqual(self.found('पायथन'),
                         ['पायथन कार्यशाला'])
        self.assertEqual(self.found('कार्य'), [])

    def test_location_is_searched(self):
        self.assertEqual(self.found('online'),
                         ['Testing at the café'])

    def test_blank_words_show_the_whole_list(self):
        for words in ['', '   ']:
            with self.subTest(words=words):
                self.assertEqual(len(self.found(words)), 4)

    def test_odd_text_finds_nothing_without_error(self):
        for words in ["'; DROP TABLE events_event; --",
                      'python & (', '!!!', '"']:
            with self.subTest(words=words):
                self.found(words)

    def test_drafts_and_cancelled_events_are_not_found(self):
        self.assertNotIn('Python draft', self.found('draft'))
        self.assertEqual(self.found('cancelled'), [])

    def test_quotes_in_words_are_only_words(self):
        # Chapter 60: the injection that reached drafts in
        # the practice copy is searched for as words here.
        self.assertEqual(self.found("x' OR status = 'draft"),
                         [])

    def test_close_matches_for_a_misspelling(self):
        response = self.client.get('/events/', {'q': 'pythn'})
        self.assertContains(response, 'No events match')
        self.assertContains(response, 'Close matches')
        self.assertEqual(
            [e.title for e in response.context['close']],
            ['Python clinic'])

    def test_no_close_matches_when_something_is_found(self):
        response = self.client.get('/events/', {'q': 'python'})
        self.assertEqual(response.context['close'], [])
        self.assertNotContains(response, 'Close matches')

    def test_matches_are_marked_and_titles_escaped(self):
        save_event(title='<b>Python</b> & friends',
                   starts_at=soon(7))
        response = self.client.get('/events/', {'q': 'friends'})
        self.assertContains(
            response,
            '&lt;b&gt;Python&lt;/b&gt; &amp; '
            '<mark>friends</mark>', html=False)

class AddressTests(TestCase):
    """The words live in the address, never in the session."""

    @classmethod
    def setUpTestData(cls):
        save_event(title='Python clinic', starts_at=soon(1))
        save_event(title='Django evening', starts_at=soon(2))

    def test_words_are_not_saved(self):
        self.client.get('/events/', {'q': 'python',
                                     'show': 'upcoming'})
        saved = str(dict(self.client.session))
        self.assertNotIn('python', saved)
        response = self.client.get('/events/')
        self.assertEqual(response.context['words'], '')
        self.assertEqual(len(response.context['page_obj']), 2)

    def test_page_links_keep_the_words(self):
        for day in range(3, 16):
            save_event(title=f'Python night {day}',
                       starts_at=soon(day))
        response = self.client.get('/events/', {'q': 'python'})
        self.assertContains(response, '?q=python&amp;page=2')

    def test_htmx_answer_announces_the_count(self):
        response = self.client.get(
            '/events/', {'q': 'python'},
            headers={'HX-Request': 'true',
                     'HX-Target': 'results'})
        self.assertContains(response, 'id="live"')
        self.assertContains(response, 'matches &ldquo;python')
        self.assertNotContains(response, '<h1>')

    def test_a_search_is_two_queries(self):
        with self.assertNumQueries(2):
            self.client.get('/events/', {'q': 'python'})
