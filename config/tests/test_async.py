"""Otahque's middleware under ASGI (Chapter 53)."""
from asgiref.sync import iscoroutinefunction
from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.utils import timezone
from django.utils.module_loading import import_string

from accounts.middleware import TimezoneMiddleware
from accounts.models import Profile
from audit.middleware import CredentialMiddleware
from audit.models import acting_token
from config.helpers import in_group
from config.middleware import RequestIDMiddleware, current_id


async def zone_and_id(request):
    """Answer with the zone and the request id in use."""
    return HttpResponse(
        f'{timezone.get_current_timezone_name()} '
        f'{current_id.get()} {acting_token.get()}')


class MiddlewareTests(SimpleTestCase):
    """Every class in MIDDLEWARE can run without a thread."""

    def test_every_class_is_async_capable(self):
        sync_only = [
            path for path in settings.MIDDLEWARE
            if not getattr(import_string(path),
                           'async_capable', False)
        ]
        self.assertEqual(sync_only, [])

    def test_an_async_chain_stays_async(self):
        for kind in (RequestIDMiddleware, TimezoneMiddleware,
                     CredentialMiddleware):
            with self.subTest(kind.__name__):
                self.assertTrue(iscoroutinefunction(
                    kind(zone_and_id)))


class AsyncPathTests(TestCase):
    """Each class's async path does what its sync one does."""

    @classmethod
    def setUpTestData(cls):
        cls.sai = in_group('sai@example.org', 'Organizers')
        profile = Profile.of(cls.sai)
        profile.timezone = 'Asia/Kolkata'
        profile.save()

    def request(self, user):
        """Return a GET request whose auser() answers user."""
        request = RequestFactory().get('/events/')

        async def auser():
            return user
        request.auser = auser
        return request

    async def test_the_id_reaches_the_view_and_header(self):
        chain = RequestIDMiddleware(zone_and_id)
        response = await chain(self.request(self.sai))
        seen = response.content.decode().split()[1]
        self.assertEqual(seen, response['X-Request-ID'])
        self.assertEqual(current_id.get(), '-')

    async def test_the_profile_zone_is_read_with_await(self):
        chain = TimezoneMiddleware(zone_and_id)
        response = await chain(self.request(self.sai))
        zone = response.content.decode().split()[0]
        self.assertEqual(zone, 'Asia/Kolkata')

    async def test_no_token_is_carried_in(self):
        # Reset here, in this coroutine: asgiref copies a
        # test's context back, so a value left set would
        # reach later tests.
        reset = acting_token.set('left over')
        try:
            chain = CredentialMiddleware(zone_and_id)
            response = await chain(self.request(self.sai))
            self.assertTrue(
                response.content.endswith(b' None'))
            self.assertEqual(acting_token.get(), 'left over')
        finally:
            acting_token.reset(reset)
