"""The attendee download: who, what, and how (Chapter 41)."""
import warnings
from unittest import mock

from asgiref.sync import sync_to_async
from django.test import TestCase
from django.utils import timezone

from accounts.models import Profile
from audit.models import AuditEvent
from config.helpers import answers, in_group
from events.models import Event
from events.tests.test_methods import SIGNED_OUT_FIRST
from registrations import table
from registrations.models import RegistrationQuestion as Question

from .test_registrations import soon, url, verified

Action = AuditEvent.Action


async def text_of(response):
    """Return a streamed download as one string.

    Chapter 53: read the way an ASGI server reads it, with
    async for. A warning, such as the one Django gives when
    it must read a sync iterator whole first, fails the test.
    """
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        parts = [part async for part in response]
    return b''.join(parts).decode()


def with_company(email):
    """Create a member whose profile names a company."""
    member = verified(email)
    profile = Profile.of(member)
    profile.company = 'Library'
    profile.save()
    return member


class DownloadTests(TestCase):
    """The organizer's CSV, its cells, and its record."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon(asks_company=True)
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.level = level = Question.objects.create(
            event=cls.event, label='Python level',
            kind=Question.Kind.SHORT)
        sai = verified('sai@example.org')
        sai.display_name = '=HYPERLINK("http://x.example")'
        sai.save()
        profile = Profile.of(sai)
        profile.phone = '+447700900123'
        profile.company = 'Søren & Co'
        profile.save()
        cls.event.register(sai, timezone.now(),
                           answers={level.key: '-1 beginner'})

    def setUp(self):
        self.async_client.force_login(self.sam)

    def download(self):
        """Download the event's CSV as Sam, as ASGI would."""
        return self.async_client.get(
            url('download', self.event.pk))

    async def test_a_named_csv_file(self):
        response = await self.download()
        self.assertEqual(response['Content-Type'],
                         'text/csv; charset=utf-8')
        name = f'attendees-{self.event.pk}.csv'
        self.assertEqual(response['Content-Disposition'],
                         f'attachment; filename="{name}"')

    async def test_the_columns_and_the_bom(self):
        text = await text_of(await self.download())
        header = text.splitlines()[0]
        self.assertTrue(header.startswith('\ufeffName,Email,'))
        self.assertTrue(header.endswith(',Company,Python level'))

    async def test_typed_text_cannot_run_as_a_formula(self):
        text = await text_of(await self.download())
        row = text.splitlines()[1]
        quoted = '"\'=HYPERLINK(""http://x.example"")"'
        self.assertTrue(row.startswith(quoted))
        self.assertIn(",'-1 beginner", row)
        self.assertIn('Søren & Co', row)

    async def test_the_phone_is_spaced_and_not_guarded(self):
        text = await text_of(await self.download())
        row = text.splitlines()[1]
        self.assertIn(',+44 7700 900123,', row)

    async def test_each_download_is_recorded(self):
        await text_of(await self.download())
        record = await AuditEvent.objects.select_related(
            'actor').aget(action=Action.DOWNLOAD_ATTENDEES)
        self.assertEqual(record.actor, self.sam)
        self.assertEqual(record.detail, {'rows': 1})

    async def test_head_records_nothing(self):
        await self.async_client.head(
            url('download', self.event.pk))
        self.assertFalse(await AuditEvent.objects.filter(
            action=Action.DOWNLOAD_ATTENDEES).aexists())

    async def test_the_administrator_may_download(self):
        soni = await sync_to_async(in_group)(
            'soni@example.org', 'Administrators')
        await self.async_client.aforce_login(soni)
        response = await self.download()
        self.assertEqual(response.status_code, 200)

    def test_under_wsgi_the_file_streams_too(self):
        self.client.force_login(self.sam)
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            response = self.client.get(
                url('download', self.event.pk))
            self.assertFalse(response.is_async)
            text = b''.join(response.streaming_content).decode()
        self.assertTrue(text.startswith('\ufeffName,'))
        self.assertIn('Søren & Co', text)

    async def test_a_client_that_leaves_stops_the_rows(self):
        await Event.objects.filter(pk=self.event.pk).aupdate(
            capacity=10)
        for n in range(4):
            member = await sync_to_async(with_company)(
                f'guest{n}@example.org')
            await sync_to_async(self.event.register)(
                member, timezone.now(),
                answers={self.level.key: 'new'})
        response = await self.download()
        with mock.patch('registrations.table.row',
                        wraps=table.row) as made:
            parts = aiter(response)
            for _ in range(3):
                await anext(parts)
            await parts.aclose()
        self.assertEqual(made.call_count, 1)


# The download answers as the attendee list does: sign-in
# first; GET and HEAD for the event's organizers and the
# administrator; 403, recorded, for any other member.
ALLOW = 'GET, HEAD, OPTIONS'
DOWNLOAD_OTHER = [
    (method, 'sign in',
     '403 recorded' if method in ('GET', 'HEAD')
     else f'ok {ALLOW}' if method == 'OPTIONS'
     else f'405 {ALLOW}')
    for method, _, _ in SIGNED_OUT_FIRST
]


class DownloadMethodTests(TestCase):
    """The download's answer to each method, pinned."""

    @classmethod
    def setUpTestData(cls):
        cls.event = soon()
        cls.sam = in_group('sam@example.org', 'Organizers')
        cls.event.add_organizer(cls.sam)
        cls.sai = verified('sai@example.org')
        cls.draft = soon(status=Event.Status.DRAFT)

    def check(self, member, table, event=None):
        """Compare the download's answers with each row."""
        path = url('download', (event or self.event).pk)
        for method, signed_out, signed_in in table:
            with self.subTest(method):
                self.assertEqual(
                    answers(path, member, method),
                    (signed_out, signed_in),
                )

    def test_for_an_organizer(self):
        self.check(self.sam, SIGNED_OUT_FIRST)

    def test_for_anyone_else(self):
        self.check(self.sai, DOWNLOAD_OTHER)

    def test_a_hidden_draft(self):
        self.check(self.sai,
                   [('GET', 'sign in', '404 recorded')],
                   self.draft)
