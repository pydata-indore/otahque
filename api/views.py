"""The API's views (Chapters 47 and 48)."""
# The public reads, written by hand in Chapter 47, are DRF
# generic views since Chapter 48, with the same answers.
# The organizer's own events, at /api/v1/my/events/, are
# new: create a draft, read it, and change it. Every write
# goes through the model's methods, as the site's pages do.
import re

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import FileResponse
from django.middleware.http import ConditionalGetMiddleware
from django.shortcuts import render
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.utils.decorators import decorator_from_middleware
from django.views.decorators.http import require_safe
from rest_framework import exceptions, generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from audit.models import AuditEvent
from events.models import Event, StaleEdit
from events.views import deny, event_to_manage

from .problems import (
    PreconditionFailed, PreconditionRequired, problem,
)
from .representation import absolute, listed, upcoming
from .serializers import (
    EventSerializer, EventWriteSerializer, MyEventSerializer,
    model_checked,
)

# Adds an ETag made from the body, and answers a matching
# If-None-Match with 304 Not Modified and no body.
conditional = decorator_from_middleware(
    ConditionalGetMiddleware)
Action = AuditEvent.Action


class PublicRead(generics.GenericAPIView):
    """A public read: GET and HEAD only, revalidated.

    AllowAny is said here, on purpose: DRF's default, set
    in the settings, is to refuse anyone not signed in.
    """

    permission_classes = [AllowAny]
    serializer_class = EventSerializer
    http_method_names = ['get', 'head']

    def finalize_response(self, request, response, *args,
                          **kwargs):
        """Ask clients to revalidate a stored copy."""
        patch_cache_control(response, no_cache=True)
        return super().finalize_response(
            request, response, *args, **kwargs)


class EventList(PublicRead):
    """Published and cancelled events not yet ended."""

    def get(self, request):
        """Send the list, as {"results": [...]}."""
        events = self.get_serializer(upcoming(), many=True)
        return Response({'results': events.data})


class EventDetail(PublicRead):
    """One published or cancelled event, or 404."""

    def get(self, request, event_id):
        """Send the event, or a problem 404."""
        event = listed().filter(pk=event_id).first()
        if event is None:
            raise exceptions.NotFound(
                'No published event has this id.')
        return Response(self.get_serializer(event).data)


event_list = conditional(EventList.as_view())
event_detail = conditional(EventDetail.as_view())


def is_dry_run(request):
    """Return whether the client asked only to try it."""
    return request.query_params.get('dry_run') == 'true'


def versions_in(request):
    """Return the versions an If-Match lists, or refuse.

    No If-Match is 428. It may list several tags (RFC 9110
    13.1.1); a tag that is not one of ours, such as a weak
    W/ tag, can never match, so a list with none of ours
    is 412.
    """
    header = request.headers.get('If-Match')
    if header is None:
        raise PreconditionRequired
    found = [int(tag.group(1)) for tag in
             re.finditer(r'(?:^|,)\s*"v(\d+)"\s*(?=,|$)',
                         header)]
    if not found:
        raise PreconditionFailed
    return found


def version_in(request, event):
    """Return the If-Match version that event has, if any.

    Otherwise the first listed, which Event.edit() refuses
    as stale.
    """
    versions = versions_in(request)
    return (event.version if event.version in versions
            else versions[0])


def with_tag(response, event):
    """Give response the organizer's ETag for event."""
    response['ETag'] = f'"v{event.version}"'
    return response


class MyEventCreate(generics.GenericAPIView):
    """POST /api/v1/my/events/: create a draft."""

    http_method_names = ['post']

    def post(self, request):
        """Save a draft by the requester, or say why not."""
        if not request.user.has_perm('events.add_event'):
            deny(request, Action.CREATE_EVENT)
        data = EventWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        event = Event(**data.validated_data)
        model_checked(event)
        dry_run = is_dry_run(request)
        event.save_draft(request.user, dry_run=dry_run)
        body = MyEventSerializer(event).data
        if dry_run:
            # Rolled back: the draft has no id and no page.
            body['id'] = body['url'] = None
            return Response({'dry_run': True, 'event': body})
        response = Response(body, status.HTTP_201_CREATED)
        response['Location'] = reverse(
            'api:my_event', args=[event.pk])
        return with_tag(response, event)


class MyEventDetail(generics.GenericAPIView):
    """GET and PATCH /api/v1/my/events/{id}/."""

    http_method_names = ['get', 'head', 'patch']

    def get_object(self):
        """Return the event if the requester may change it.

        As on the edit page: 404 for a draft they may not
        see, 403 for an event they do not organize, both
        recorded (Chapter 30).
        """
        return event_to_manage(self.request,
                               self.kwargs['event_id'],
                               Action.EDIT_EVENT)

    def get(self, request, event_id):
        """Send the event, with its version as the ETag."""
        event = self.get_object()
        response = Response(MyEventSerializer(event).data)
        return with_tag(response, event)

    def patch(self, request, event_id):
        """Change the fields sent, if the ETag still holds."""
        event = self.get_object()
        version = version_in(request, event)

        def change(locked):
            """Check the fields sent, and set them on locked."""
            data = EventWriteSerializer(
                locked, data=request.data, partial=True)
            data.is_valid(raise_exception=True)
            for name, value in data.validated_data.items():
                setattr(locked, name, value)
            model_checked(locked)
            return []

        dry_run = is_dry_run(request)
        try:
            edit = event.edit(request.user, version, change,
                              dry_run=dry_run)
        except StaleEdit:
            raise PreconditionFailed from None
        body = MyEventSerializer(edit.event).data
        if dry_run:
            return Response({'dry_run': True, 'event': body,
                             'effects': {
                                 'changed': edit.changed,
                                 'promoted': len(edit.promoted),
                                 'emails': edit.emails}})
        return with_tag(Response(body), edit.event)


@login_not_required
@require_safe
def openapi(request):
    """Send the contract for programs, openapi.yaml."""
    path = settings.BASE_DIR / 'docs/api/openapi.yaml'
    response = FileResponse(open(path, 'rb'),
                            content_type='application/yaml')
    patch_cache_control(response, no_cache=True)
    return response


@login_not_required
def not_found(request, rest):
    """Answer any other address under /api/v1/ with 404."""
    return problem(404, 'No such address. Addresses end '
                   'with a slash, as /api/v1/events/ does.')


@login_not_required
@require_safe
def developers(request):
    """Show the page for people who write programs."""
    events = absolute(reverse('api:event_list'))
    return render(request, 'api/developers.html', {
        'example': f'curl {events}',
    })
