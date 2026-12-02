"""The API's views (Chapters 47 to 49)."""
# The public reads, written by hand in Chapter 47, are DRF
# generic views since Chapter 48, with the same answers.
# The organizer's own events, at /api/v1/my/events/, are
# one viewset since Chapter 49: list, create, read, change,
# publish, cancel, and delete a draft. Every write goes
# through the model's methods, as the site's pages do.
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
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import (
    OpenApiParameter, OpenApiResponse, extend_schema,
    extend_schema_view,
)
from rest_framework import (
    exceptions, generics, status, viewsets,
)
from rest_framework.decorators import action
from rest_framework.permissions import (
    AllowAny, IsAuthenticated,
)
from rest_framework.response import Response

from audit.models import AuditEvent
from events.models import Event, StaleEdit
from events.views import deny, event_to_manage

from .filters import EventFilter
from .pagination import EventCursor
from .permissions import TokenScope
from .problems import (
    PreconditionFailed, PreconditionRequired, problem,
)
from .representation import absolute, listed, upcoming
from .serializers import (
    EventSerializer, EventWriteSerializer, InvalidSerializer,
    MyEventSerializer, ProblemSerializer, model_checked,
)

# Adds an ETag made from the body, and answers a matching
# If-None-Match with 304 Not Modified and no body.
conditional = decorator_from_middleware(
    ConditionalGetMiddleware)
Action = AuditEvent.Action

# Chapter 49: words for the OpenAPI file, which tools and AI
# agents read as the list of what they can do.
PROBLEM = OpenApiResponse(ProblemSerializer,
                          'What went wrong (RFC 9457).')
INVALID = OpenApiResponse(InvalidSerializer,
                          'Invalid fields, each pointed at.')
DRY_RUN = OpenApiParameter(
    'dry_run', bool,
    description='true: check it, report what it would do, '
                'and save nothing.')
# Chapter 50: missing or bad credentials.
NO_TOKEN = OpenApiResponse(
    ProblemSerializer,
    'Not signed in: send Authorization: Bearer otq_...')
IF_MATCH = OpenApiParameter(
    'If-Match', str, OpenApiParameter.HEADER, required=True,
    description='The ETag you read, such as "v3".')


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
    """Published and cancelled events not yet ended.

    Chapter 51: filtered by the query string (EventFilter),
    and paged by cursor, twenty at a time (EventCursor).
    """

    filter_backends = [DjangoFilterBackend]
    filterset_class = EventFilter
    pagination_class = EventCursor

    def get_queryset(self):
        """Return the events the list starts from."""
        return upcoming()

    @extend_schema(
        operation_id='listEvents',
        summary='List events that have not ended yet.',
        responses={200: EventSerializer(many=True),
                   405: PROBLEM, 406: PROBLEM,
                   422: INVALID})
    def get(self, request):
        """Send one page: next, previous, and results."""
        events = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(events)
        data = self.get_serializer(page, many=True).data
        return self.get_paginated_response(data)


class EventDetail(PublicRead):
    """One published or cancelled event, or 404."""

    @extend_schema(
        operation_id='getEvent',
        summary='Read one published or cancelled event.',
        responses={200: EventSerializer, 404: PROBLEM,
                   405: PROBLEM, 406: PROBLEM})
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


@extend_schema_view(
    list=extend_schema(
        operation_id='listMyEvents',
        summary='List the events you organize, drafts too.',
        responses={200: MyEventSerializer(many=True),
                   401: NO_TOKEN, 403: PROBLEM}),
    create=extend_schema(
        operation_id='createDraft',
        summary='Create a draft event that you organize.',
        request=EventWriteSerializer, parameters=[DRY_RUN],
        responses={201: MyEventSerializer, 401: NO_TOKEN,
                   403: PROBLEM, 422: INVALID}),
    retrieve=extend_schema(
        operation_id='getMyEvent',
        summary='Read one of your events; its ETag is its '
                'version.',
        responses={200: MyEventSerializer, 401: NO_TOKEN,
                   403: PROBLEM, 404: PROBLEM}),
    partial_update=extend_schema(
        operation_id='changeMyEvent',
        summary='Change some fields of one of your events.',
        description='Send the ETag you read in If-Match. A '
                    'new timezone needs starts_at and ends_at '
                    'too. A higher capacity gives places to '
                    'waiting members; a new time or place '
                    'emails members holding places.',
        request=EventWriteSerializer,
        parameters=[DRY_RUN, IF_MATCH],
        responses={200: MyEventSerializer, 401: NO_TOKEN,
                   403: PROBLEM, 404: PROBLEM, 412: PROBLEM,
                   422: INVALID, 428: PROBLEM}),
    destroy=extend_schema(
        operation_id='deleteDraft',
        summary='Delete one of your drafts.',
        parameters=[DRY_RUN],
        responses={204: None, 401: NO_TOKEN,
                   403: PROBLEM, 404: PROBLEM,
                   422: INVALID}),
    publish=extend_schema(
        operation_id='publishMyEvent',
        summary='Publish one of your drafts, if it is ready.',
        request=None, parameters=[DRY_RUN],
        responses={200: MyEventSerializer, 401: NO_TOKEN,
                   403: PROBLEM, 404: PROBLEM, 422: INVALID}),
    cancel=extend_schema(
        operation_id='cancelMyEvent',
        summary='Cancel one of your published events.',
        description='Every member holding a place is '
                    'emailed. Try it with dry_run first.',
        request=None, parameters=[DRY_RUN],
        responses={200: MyEventSerializer, 401: NO_TOKEN,
                   403: PROBLEM, 404: PROBLEM, 422: INVALID}),
)
class MyEventViewSet(viewsets.GenericViewSet):
    """The organizer's own events, at /api/v1/my/events/.

    A viewset holds every action on one resource; the
    router (api/urls.py) gives each its address and method.
    It has only the actions the contract lists: no PUT, and
    no deleting a published event, which a ModelViewSet
    would add (Chapter 49).
    """

    serializer_class = MyEventSerializer
    # Chapter 51: paged as the public list is, soonest first.
    pagination_class = EventCursor
    # Chapter 50: signed in, by session or token, and a
    # token must carry the scope of the action it is used for.
    permission_classes = [IsAuthenticated, TokenScope]
    http_method_names = ['get', 'head', 'post', 'patch',
                         'delete']
    lookup_value_regex = r'\d+'

    def get_queryset(self):
        """Return the events the requester organizes now.

        While the OpenAPI file is made there is no member,
        so drf-spectacular gets an empty queryset.
        """
        if getattr(self, 'swagger_fake_view', False):
            return Event.objects.none()
        return Event.objects.organized_by(self.request.user)

    def get_object(self, action=Action.EDIT_EVENT):
        """Return the event if the requester may change it.

        As on the edit page: 404 for a draft they may not
        see, 403 for an event they do not organize, both
        recorded as an attempt at action (Chapter 30).
        """
        return event_to_manage(self.request,
                               self.kwargs['pk'], action)

    def list(self, request):
        """GET: a page of my events; 403 for members."""
        if not request.user.has_perm('events.change_event'):
            raise exceptions.PermissionDenied(
                'Only organizers have events here.')
        page = self.paginate_queryset(self.get_queryset())
        data = self.get_serializer(page, many=True).data
        return self.get_paginated_response(data)

    def create(self, request):
        """POST: save a draft by the requester."""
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
            'api:my_event-detail', args=[event.pk])
        return with_tag(response, event)

    def retrieve(self, request, pk):
        """GET one: the event, with its version as ETag."""
        event = self.get_object()
        response = Response(MyEventSerializer(event).data)
        return with_tag(response, event)

    def partial_update(self, request, pk):
        """PATCH: change fields, if the ETag still holds."""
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

    def destroy(self, request, pk):
        """DELETE: remove a draft; anything else refused."""
        event = self.get_object(Action.DELETE_EVENT)
        dry_run = is_dry_run(request)
        event.delete_by(request.user, dry_run=dry_run)
        if dry_run:
            return Response({'dry_run': True,
                             'effects': {'deleted': int(pk)}})
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post'])
    def publish(self, request, pk):
        """POST .../publish/: publish a draft that is ready."""
        event = self.get_object(Action.PUBLISH_EVENT)
        dry_run = is_dry_run(request)
        event.publish_by(request.user, dry_run=dry_run)
        return self.answer(event, dry_run, emails=0)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk):
        """POST .../cancel/: cancel; members are emailed."""
        event = self.get_object(Action.CANCEL_EVENT)
        dry_run = is_dry_run(request)
        queued = event.cancel_by(request.user,
                                 dry_run=dry_run)
        return self.answer(event, dry_run, emails=queued)

    def answer(self, event, dry_run, emails):
        """Answer a publish or a cancel, or its dry run."""
        body = MyEventSerializer(event).data
        if dry_run:
            return Response({'dry_run': True, 'event': body,
                             'effects': {'emails': emails}})
        return with_tag(Response(body), event)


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
        # Chapter 51: a filtered list, with the + of an
        # offset written %2B, as an address needs it.
        'filtered': (f'curl "{events}?has_places=true'
                     '&starts_after=2027-01-01T09:00%2B05:30"'),
        'docs': settings.DEBUG,
    })
