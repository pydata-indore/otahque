"""The WebSocket an event's pages keep open (Chapter 54)."""
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from events.models import Event

from . import groups


@database_sync_to_async
def allowed_groups(event_id, user):
    """Return the groups user may join for an event, or None.

    None if the event does not exist or user may not see
    it. Everyone who may see it joins the public group; a
    member holding a place, the holders group; one who may
    check people in, the organizers group; and a signed-in
    member, their own group, which tells them when this
    changes.
    """
    event = Event.objects.filter(pk=event_id).first()
    if event is None or not event.is_visible_to(user):
        return None
    allowed = {groups.public(event_id)}
    if user.is_authenticated:
        allowed.add(groups.member(user.pk))
        if event.place_of(user) is not None:
            allowed.add(groups.holders(event_id))
        if event.can_check_in(user):
            allowed.add(groups.organizers(event_id))
    return allowed


class EventConsumer(AsyncJsonWebsocketConsumer):
    """Pass an event's live updates to one open page.

    Access is checked when the page connects, and again
    whenever the member's access may have changed: a place
    taken or cancelled, an organizer added or removed. A
    member who signs out is disconnected.
    """

    async def connect(self):
        """Join the groups this viewer may hear, or refuse.

        A member's own group is joined first, before access
        is checked: a place cancelled or a sign-out meanwhile
        then still reaches this socket, which checks again.
        """
        self.event_id = self.scope['url_route']['kwargs'][
            'event_id']
        self.joined = set()
        user = self.scope['user']
        if user.is_authenticated:
            await self.join({groups.member(user.pk)})
        wanted = await allowed_groups(self.event_id, user)
        if wanted is None:
            await self.join(set())
            await self.close()
            return
        await self.accept()
        await self.join(wanted)

    async def join(self, wanted):
        """Leave groups no longer allowed; join new ones."""
        for group in self.joined - wanted:
            await self.channel_layer.group_discard(
                group, self.channel_name)
        for group in wanted - self.joined:
            await self.channel_layer.group_add(
                group, self.channel_name)
        self.joined = wanted

    async def disconnect(self, code):
        """Leave every group when the page goes away."""
        await self.join(set())

    async def places(self, message):
        """Pass on the places left (public)."""
        await self.send_json(message)

    async def announcement(self, message):
        """Pass on an announcement (holders only)."""
        await self.send_json(message)

    async def door(self, message):
        """Pass on the door's count (organizers only)."""
        await self.send_json(message)

    async def access_changed(self, message):
        """Check access again; join or leave groups."""
        wanted = await allowed_groups(self.event_id,
                                      self.scope['user'])
        if wanted is None:
            await self.close()
            return
        await self.join(wanted)
        await self.send_json({'type': 'access'})

    async def signed_out(self, message):
        """Stop: the member signed out of this browser."""
        await self.join(set())
        await self.close()
