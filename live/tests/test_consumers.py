"""The event page's WebSocket, end to end (Chapter 54).

Each test opens a real WebSocket to Otahque's ASGI
application with Channels' WebsocketCommunicator: the
origin check, the session's member, and the groups. A
TransactionTestCase, so changes really commit and their
messages are really sent; serialized_rollback puts the
groups of the migrations back afterwards.
"""
from functools import wraps
from unittest import mock

from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.contrib.auth import logout
from django.test import (
    Client, RequestFactory, TransactionTestCase,
)
from django.utils import timezone

from config.asgi import application
from config.helpers import in_group
from events.models import Event
from live import consumers, groups
from registrations.tests.test_registrations import (
    soon, verified,
)

ORIGIN = (b'origin', b'http://testserver')


def closing(test):
    """Close every socket a test opened, even if it fails."""
    @wraps(test)
    async def run(self):
        self.sockets = []
        try:
            await test(self)
        finally:
            for socket in self.sockets:
                await socket.disconnect()
    return run


def cookie_for(user):
    """Return a Cookie header that signs in as user."""
    client = Client()
    client.force_login(user)
    return (b'cookie', f'sessionid='
            f'{client.cookies["sessionid"].value}'.encode())


class ConsumerTests(TransactionTestCase):
    """Who may listen to an event, and what each hears."""

    serialized_rollback = True

    def setUp(self):
        self.sam = in_group('sam@example.org', 'Organizers')
        self.event = soon(capacity=2)
        self.event.add_organizer(self.sam)
        self.sai = verified('sai@example.org')

    async def open(self, user=None, event=None, origin=ORIGIN):
        """Connect to an event's socket; return (ok, socket)."""
        headers = [origin] if origin else []
        if user is not None:
            headers.append(await sync_to_async(cookie_for)(user))
        path = f'/ws/events/{(event or self.event).pk}/'
        socket = WebsocketCommunicator(application, path,
                                       headers=headers)
        connected, _ = await socket.connect()
        self.sockets.append(socket)
        return connected, socket

    async def register(self, member):
        """Give member a place, committed; return it."""
        return await sync_to_async(self.event.register)(
            member, timezone.now())

    @closing
    async def test_access_news_is_heard_while_checking(self):
        # The member's own group is joined before access is
        # checked, so a change made meanwhile still arrives.
        layer = get_channel_layer()
        seen = []
        check = consumers.allowed_groups

        async def checking(event_id, user):
            """Note who is in the member's group, then check."""
            members = layer.groups.get(
                groups.member(self.sai.pk), {})
            seen.append(len(members))
            return await check(event_id, user)

        with mock.patch.object(consumers, 'allowed_groups',
                               checking):
            connected, _ = await self.open(self.sai)
        self.assertTrue(connected)
        self.assertEqual(seen, [1])

    @closing
    async def test_a_visitor_hears_places_left(self):
        connected, socket = await self.open()
        self.assertTrue(connected)
        await self.register(self.sai)
        self.assertEqual(await socket.receive_json_from(), {
            'type': 'places', 'left': 1, 'capacity': 2,
            'status': 'published'})

    @closing
    async def test_another_site_or_no_origin_is_refused(self):
        for origin in ((b'origin', b'https://evil.example'),
                       None):
            with self.subTest(origin):
                connected, _ = await self.open(origin=origin)
                self.assertFalse(connected)

    @closing
    async def test_a_hidden_draft_is_refused(self):
        draft = await sync_to_async(soon)(
            status=Event.Status.DRAFT)
        connected, _ = await self.open(self.sai, draft)
        self.assertFalse(connected)

    @closing
    async def test_only_holders_hear_announcements(self):
        _, holder = await self.open(self.sai)
        await holder.receive_nothing()
        await self.register(self.sai)
        raj = await sync_to_async(verified)('raj@example.org')
        _, other = await self.open(raj)
        await holder.receive_json_from()    # places
        self.assertEqual(await holder.receive_json_from(),
                         {'type': 'access'})
        await sync_to_async(self.event.announce)(
            self.sam, 'We moved to Room 2.', public=False)
        news = await holder.receive_json_from()
        self.assertEqual(news['body'], 'We moved to Room 2.')
        self.assertTrue(await other.receive_nothing())

    @closing
    async def test_a_cancelled_place_stops_the_news(self):
        place = await self.register(self.sai)
        _, socket = await self.open(self.sai)
        await sync_to_async(place.cancel)(timezone.now())
        await socket.receive_json_from()    # places
        self.assertEqual(await socket.receive_json_from(),
                         {'type': 'access'})
        await sync_to_async(self.event.announce)(
            self.sam, 'Bring a laptop.', public=False)
        self.assertTrue(await socket.receive_nothing())

    @closing
    async def test_only_organizers_hear_the_door(self):
        _, organizer = await self.open(self.sam)
        _, member = await self.open(self.sai)
        await self.register(self.sai)
        await organizer.receive_json_from()   # places
        door = await organizer.receive_json_from()
        self.assertEqual(door, {'type': 'door', 'held': 1,
                                'came': 0})
        await member.receive_json_from()      # places
        await member.receive_json_from()      # access
        self.assertTrue(await member.receive_nothing())

    @closing
    async def test_signing_out_closes_the_socket(self):
        _, socket = await self.open(self.sai)

        def sign_out():
            request = RequestFactory().get('/')
            request.user = self.sai
            request.session = Client().session
            logout(request)
        await sync_to_async(sign_out)()
        self.assertEqual(await socket.receive_output(),
                         {'type': 'websocket.close'})
