"""The events app's views: a function or a class per page."""
from functools import wraps

from allauth.account.decorators import (
    reauthentication_required,
)
from django.contrib import messages
from django.contrib.auth.decorators import (
    login_not_required,
)
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import (
    PermissionDenied, ValidationError,
)
from django.db import models, transaction
from django.forms.models import model_to_dict
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.template.defaultfilters import pluralize
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.decorators import method_decorator
from django.views.generic import (
    CreateView, DeleteView, DetailView, FormView, ListView,
    UpdateView,
)
from django.views.decorators.http import (
    require_GET, require_http_methods, require_POST,
)

from audit.models import AuditEvent, record
from registrations.forms import QuestionFormSet

from . import emails
from .forms import (
    AnnouncementForm, CopyForm, EventFilterForm, EventForm,
    GalleryPhotoForm, MyEventsForm, OrganizerForm,
    PictureForm, RemoveOrganizerForm, VersionForm,
)
from .images import replace
from .models import (
    GALLERY_FULL, GALLERY_LIMIT, REASONS, Event,
    OrganizerAssignment,
)

Action = AuditEvent.Action


def deny(request, action, event=None, hidden=False):
    """Record a refused attempt, then refuse it.

    Only a signed-in person's attempt is recorded. The answer
    is 404 if the event is hidden, else 403.
    """
    if request.user.is_authenticated:
        record(request.user, action, event,
               AuditEvent.Outcome.REFUSED)
    if hidden:
        raise Http404('No event matches the given query.')
    raise PermissionDenied


@login_not_required
def home(request):
    """Welcome visitors to Otahque."""
    return render(request, 'events/home.html')


def page_numbers(page):
    """Return the page numbers a list links to.

    The first and last pages, the current page and one each
    side; gaps show as an ellipsis (Paginator.ELLIPSIS).
    """
    return page.paginator.get_elided_page_range(
        page.number, on_each_side=1, on_ends=1
    )


def list_filters(request):
    """Return the event list's filter form, bound.

    If the address names a filter, a valid choice is saved
    in the session; a bare /events/ uses the saved choice.
    Viewing alone saves nothing (Chapter 28).
    """
    session = request.session
    if 'show' in request.GET or 'places' in request.GET:
        sent = EventFilterForm(request.GET)
        if sent.is_valid():
            choice = {'event_parts': sent.cleaned_data['show'],
                      'places_only': sent.places_only()}
            # Saved only when it changes, so a reload does not
            # write the session again.
            for key, value in choice.items():
                if session.get(key) != value:
                    session[key] = value
        else:
            # A malformed link shows every event, as PartsForm
            # says, and saves nothing.
            return sent
    return EventFilterForm({
        'show': session.get('event_parts', []),
        'places': '1' if session.get('places_only') else '0',
    })


@method_decorator(login_not_required, name='dispatch')
class EventListView(ListView):
    """Published events, twelve to a page (Chapter 36).

    Events not yet ended come first, soonest first; ended
    events follow, the latest first, shown faded.
    """

    template_name = 'events/list.html'
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        """Read the filters, then let ListView do the rest.

        The answer depends on the HX-Request header, so a
        cache must keep the page and the results apart.
        """
        self.now = timezone.now()
        self.form = list_filters(request)
        response = super().get(request, *args, **kwargs)
        patch_vary_headers(response, ['HX-Request'])
        return response

    def get_template_names(self):
        """Return the results alone for htmx (Chapter 45).

        Only a request that targets the results gets them
        alone; going back in history gets the whole page.
        """
        htmx = self.request.htmx
        if (htmx and htmx.target == 'results'
                and not htmx.history_restore_request):
            return [f'{self.template_name}#results']
        return super().get_template_names()

    def get_queryset(self):
        """Return the filtered events in the list's order."""
        events = Event.objects.published().with_places()
        events = events.showing(self.form.parts(), self.now)
        if self.form.places_only():
            events = events.filter(ends_at__gt=self.now,
                                   places_left__gt=0)
        return events.in_list_order(self.now)

    def get_context_data(self, **kwargs):
        """Add the filter form and the time it is now."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'now': self.now,
            'page_numbers': page_numbers(context['page_obj']),
        }


@method_decorator(login_not_required, name='dispatch')
class EventDetailView(DetailView):
    """Show an event its viewer may see, or 404.

    DetailView loads the event by the number in the address
    (pk_url_kwarg); get_object() adds the visibility check
    and the refused record. Methods are answered as by the
    View class it replaces (D35.4).
    """

    pk_url_kwarg = 'event_id'
    template_name = 'events/detail.html'

    def get_queryset(self):
        """Return events with places_left, as the page shows."""
        return Event.objects.with_places()

    def get_object(self, queryset=None):
        """Return the event, or 404 if it is hidden."""
        event = super().get_object(queryset)
        if not event.is_visible_to(self.request.user):
            deny(self.request, Action.VIEW_EVENT, event,
                 hidden=True)
        return event

    def get_context_data(self, **kwargs):
        """Add the time, links, pictures, news, and panel."""
        now = timezone.now()
        user = self.request.user
        return super().get_context_data(**kwargs) | {
            'now': now,
            'can_edit': self.object.can_be_edited_by(user),
            'photos': self.object.photos.all(),
            'announcements': self.object.announcements.filter(
                public=True)[:5],
        } | registration_panel(self.object, user, now)


def registration_panel(event, user, now):
    """Return what the event page says about registering.

    Since Chapter 46: a member already waiting sees their
    turn; a full event that is still open offers its
    waitlist instead of saying only "full".
    """
    if not user.is_authenticated:
        codes = event.open_problems(now)
        return {'reasons': [REASONS[c] for c in codes]}
    place = event.place_of(user)
    entry = None if place else event.waitlist.waiting(
    ).filter(member=user).first()
    codes = [] if place or entry else (
        event.registration_problems(user, now))
    can_wait = 'full' in codes and not {
        'not_published', 'not_open', 'closed'} & set(codes)
    asks = {'phone_missing', 'answers_needed'}
    # A full event that offers its waitlist says so itself.
    shown = [c for c in codes if c not in asks
             and not (can_wait and c == 'full')]
    deadline = event.cancellation_deadline
    return {
        'place': place,
        'entry': entry,
        'can_wait': can_wait,
        'reasons': [REASONS[c] for c in shown],
        'needs_details': bool(asks & set(codes)),
        'unverified': 'unverified' in codes,
        'can_see_attendees': event.can_see_attendees(user),
        # For the cancel dialog (Chapter 45).
        'started': now >= event.starts_at,
        'late': deadline is not None and now >= deadline,
    }


class EventCreateView(CreateView):
    """Create an event, for members who may add events.

    The middleware has sent visitors to sign in; dispatch()
    refuses a member without add_event, recorded.
    """

    form_class = EventForm
    template_name = 'events/form.html'
    http_method_names = ['get', 'post']

    def dispatch(self, request, *args, **kwargs):
        """Refuse members who may not add events."""
        if not request.user.has_perm('events.add_event'):
            deny(request, Action.CREATE_EVENT)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        """Save the draft; its author becomes an organizer."""
        with transaction.atomic():
            event = form.save()
            event.add_organizer(self.request.user)
            record(self.request.user, Action.CREATE_EVENT,
                   event)
        messages.success(self.request, 'Draft saved.')
        return redirect(event)


def event_to_manage(request, event_id, action):
    """Return the event, if this member may change it.

    A refusal is recorded as an attempt at action.
    """
    event = get_object_or_404(Event, pk=event_id)
    if not event.is_visible_to(request.user):
        deny(request, action, event, hidden=True)
    if not event.can_be_edited_by(request.user):
        deny(request, action, event)
    return event


class ManageEventMixin:
    """Fetch the address's event if this member may change it.

    Write it left of the generic view: this mixin, then the
    view. A refusal is recorded
    as an attempt at manage_action: 404 if the event is
    hidden, 403 if not (Chapter 30).
    """

    manage_action = None

    def get_object(self, queryset=None):
        """Return the event, or refuse with deny()."""
        return event_to_manage(self.request,
                               self.kwargs['event_id'],
                               self.manage_action)


STALE = ('This event was changed after you opened this '
         'page, so your changes were not saved. The form '
         'now shows the event as it is: make them again.')


def save_edit(request, event):
    """Save the edit form and the questions under the lock.

    Return None once saved, or the form and the question
    formset to show again. The lock makes the capacity
    floor count the places taken now; the version shows
    whether anyone saved the event after this page was
    opened. Event and questions are saved together, or
    neither is (Chapter 38).
    """
    with transaction.atomic():
        event = event.locked()
        seen = VersionForm(request.POST)
        if (not seen.is_valid()
                or seen.cleaned_data['version']
                != event.version):
            messages.error(request, STALE)
            return (EventForm(instance=event),
                    QuestionFormSet(instance=event))
        before = model_to_dict(event)
        form = EventForm(request.POST, instance=event)
        questions = QuestionFormSet(request.POST,
                                    instance=event)
        valid = form.is_valid()
        if not (questions.is_valid() and valid):
            return form, questions
        event.version += 1
        form.save()
        questions.save()
        after = model_to_dict(event)
        # confirm_zone is a form field only, not one of
        # the event's.
        changed = [name for name in form.fields
                   if name in before
                   and before[name] != after[name]]
        if questions.has_changed():
            changed.append('questions')
        record(request.user, Action.EDIT_EVENT, event,
               fields=changed)
        # Chapter 46: places added by a higher capacity go to
        # waiting members, under this same lock (N46.10).
        moved = event.fill_from_waitlist(timezone.now())
        if moved:
            messages.info(request, f'{len(moved)} waiting '
                          f'member{pluralize(len(moved))} '
                          'given places.')
        # Chapter 43: tell members holding places if the time
        # or the place changed; since Chapter 44, queued in
        # this transaction and sent by a task after commit.
        told = [name for name in changed if name in emails.TOLD]
        if told and event.status == Event.Status.PUBLISHED:
            emails.event_changed(event, told)
    return None


class EventUpdateView(ManageEventMixin, UpdateView):
    """Edit the event, for those who may change it.

    GET is UpdateView's own. post() keeps save_edit(), so
    the form is checked on the locked row (Chapter 33).
    """

    form_class = EventForm
    template_name = 'events/edit.html'
    manage_action = Action.EDIT_EVENT
    http_method_names = ['get', 'post']

    def get_object(self, queryset=None):
        """Fetch the event; keep its title for the page."""
        event = super().get_object(queryset)
        self.title = event.title
        return event

    def post(self, request, *args, **kwargs):
        """Save under the lock, or show the forms again."""
        self.object = self.get_object()
        try:
            shown = save_edit(request, self.object)
        except ValidationError as error:
            refuse(request, error)
            # Keep the version this page was opened at, so a
            # retry is still checked against later saves.
            seen = VersionForm(request.POST)
            if seen.is_valid():
                self.object.version = (
                    seen.cleaned_data['version'])
            shown = (EventForm(request.POST,
                               instance=self.object),
                     QuestionFormSet(request.POST,
                                     instance=self.object))
        if shown is None:
            messages.success(request, 'Changes saved.')
            return redirect(self.object)
        form, questions = shown
        if not form.is_bound:
            # Refused as out of date: the new form holds the
            # event as saved, read under the lock, so the
            # heading and count come from it too.
            self.object = form.instance
            self.title = self.object.title
        return self.render_to_response(self.get_context_data(
            form=form, questions=questions,
        ))

    def get_context_data(self, **kwargs):
        """Add the title, places taken, and the questions."""
        questions = kwargs.setdefault(
            'questions', QuestionFormSet(instance=self.object)
        )
        return super().get_context_data(**kwargs) | {
            'title': self.title,
            'taken': self.object.places_taken(),
            'more_questions': (questions.total_form_count()
                               < questions.max_num),
        }


@require_GET
def question_row(request, event_id):
    """Return one more blank question for the edit page.

    Chapter 45. The page sends how many question forms it
    has (TOTAL_FORMS); the new one gets the next number,
    and the count goes up by one, so the formset reads
    every form when the page is saved.
    """
    event = event_to_manage(request, event_id,
                            Action.EDIT_EVENT)
    questions = QuestionFormSet(instance=event)
    name = f'{questions.prefix}-TOTAL_FORMS'
    try:
        index = int(request.GET[name])
    except (KeyError, ValueError):
        return HttpResponseBadRequest('No form count sent.')
    index = max(index, 0)
    context = {'event': event, 'swapped': True,
               'prefix': questions.prefix}
    if index < questions.max_num:
        form = questions.empty_form
        form.prefix = questions.add_prefix(index)
        context |= {'question': form, 'total': index + 1}
    else:
        context['total'] = index
    context['more_questions'] = (context['total']
                                 < questions.max_num)
    return render(request, 'events/question_row.html',
                  context)


class MyEventsView(PermissionRequiredMixin, ListView):
    """My events: what this member organizes now.

    The middleware sends a visitor to sign in first;
    PermissionRequiredMixin refuses a member without
    change_event with 403.
    """

    permission_required = 'events.change_event'
    template_name = 'events/manage.html'
    paginate_by = 12

    def get(self, request, *args, **kwargs):
        """Read the ticked parts from the address."""
        self.now = timezone.now()
        self.form = MyEventsForm(request.GET or None)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        """Return this member's events in the ticked parts."""
        return Event.objects.organized_by(
            self.request.user
        ).organized_parts(
            self.form.parts(), self.now
        ).with_places()

    def get_context_data(self, **kwargs):
        """Add the filter form."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'page_numbers': page_numbers(context['page_obj']),
        }


def refuse(request, error):
    """Show why a change was refused; nothing changed."""
    for message in error.messages:
        messages.error(request, message)


@require_POST
def event_publish(request, event_id):
    """Publish the event, or say why not."""
    event = event_to_manage(request, event_id,
                            Action.PUBLISH_EVENT)
    try:
        with transaction.atomic():
            event.publish()
            record(request.user, Action.PUBLISH_EVENT,
                   event)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Published.')
    return redirect(event)


@require_POST
def event_cancel(request, event_id):
    """Cancel the event, or say why not."""
    event = event_to_manage(request, event_id,
                            Action.CANCEL_EVENT)
    try:
        with transaction.atomic():
            event.cancel()
            record(request.user, Action.CANCEL_EVENT,
                   event)
            emails.event_cancelled(event)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Event cancelled.')
    return redirect(event)


class EventDeleteView(ManageEventMixin, DeleteView):
    """Confirm, then delete a draft; or say why not.

    Only GET and POST: DeleteView would answer DELETE by
    calling Event.delete() directly, without form_valid(),
    so without the draft rule and the record.
    """

    template_name = 'events/delete.html'
    manage_action = Action.DELETE_EVENT
    http_method_names = ['get', 'post']

    def get(self, request, *args, **kwargs):
        """Confirm a draft; send anything else back."""
        self.object = self.get_object()
        if self.object.status != Event.Status.DRAFT:
            refuse(request, ValidationError(
                'Only a draft can be deleted.'
            ))
            return redirect(self.object)
        return self.render_to_response(
            self.get_context_data()
        )

    def form_valid(self, form):
        """Record, then delete the draft; or say why not."""
        event = self.object
        try:
            with transaction.atomic():
                # Recorded first: deleting clears event.pk.
                record(self.request.user,
                       Action.DELETE_EVENT, event,
                       title=event.title)
                event.delete_draft()
        except ValidationError as error:
            refuse(self.request, error)
            return redirect(event)
        messages.success(self.request, 'Draft deleted.')
        return redirect('events:manage')


class EventCopyView(ManageEventMixin, FormView):
    """Ask for a start, then copy the event as a draft.

    A FormView never calls get_object(), so get() and
    post() fetch the event first; the method check still
    comes before them, in dispatch().
    """

    form_class = CopyForm
    template_name = 'events/copy.html'
    manage_action = Action.COPY_EVENT
    http_method_names = ['get', 'post']

    def get(self, request, *args, **kwargs):
        """Fetch the event, then show the form."""
        self.object = self.get_object()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        """Fetch the event, then check the form."""
        self.object = self.get_object()
        return super().post(request, *args, **kwargs)

    def get_object(self, queryset=None):
        """Return the event; a copy also needs add_event.

        A copy is a new event, as on the New event page.
        """
        event = super().get_object(queryset)
        if not self.request.user.has_perm('events.add_event'):
            deny(self.request, Action.COPY_EVENT, event)
        return event

    def get_form_kwargs(self):
        """Give the form the event, for its default start."""
        return super().get_form_kwargs() | {
            'event': self.object
        }

    def get_context_data(self, **kwargs):
        """Add the event to the page."""
        return super().get_context_data(**kwargs) | {
            'event': self.object
        }

    def form_valid(self, form):
        """Copy the event as a draft, then open it to edit."""
        with transaction.atomic():
            copy = self.object.copy_as_draft(
                self.request.user,
                form.cleaned_data['starts_at'],
            )
            record(self.request.user, Action.COPY_EVENT,
                   copy, source=self.object.pk)
        messages.success(self.request,
                         'Copied as a new draft.')
        return redirect('events:edit', copy.pk)


def organizer_access(view):
    """Allow only holders of events.manage_organizers.

    Anyone else gets 403, and the attempt is recorded.
    """
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.has_perm(
                'events.manage_organizers'):
            deny(request, Action.MANAGE_ORGANIZERS)
        return view(request, *args, **kwargs)
    return wrapper


@organizer_access
def organizer_events(request):
    """List every event with its current organizers."""
    current = OrganizerAssignment.objects.filter(
        revoked_at__isnull=True
    ).select_related('member')
    events = Event.objects.order_by(
        '-starts_at'
    ).prefetch_related(models.Prefetch(
        'organizer_assignments', queryset=current,
        to_attr='current_organizers',
    ))
    return render(request, 'events/organizer_events.html',
                  {'events': events})


@organizer_access
@reauthentication_required(allow_get=True)
def event_organizers(request, event_id):
    """List an event's organizers; add one by email."""
    event = get_object_or_404(Event, pk=event_id)
    form = OrganizerForm(request.POST or None)
    if form.is_valid():
        try:
            event.grant_organizer(form.member, request.user)
        except ValidationError as error:
            form.add_error('email', error)
        else:
            messages.success(request, 'Organizer added.')
            return redirect('events:organizers', event.pk)
    # Current organizers first, on SQLite and PostgreSQL.
    assignments = event.organizer_assignments.order_by(
        models.F('revoked_at').asc(nulls_first=True),
        'assigned_at',
    ).select_related('member')
    return render(request, 'events/organizers.html', {
        'event': event,
        'form': form,
        'assignments': assignments,
    })


@require_POST
@organizer_access
@reauthentication_required
def remove_organizer(request, event_id):
    """Remove one current organizer, if allowed."""
    event = get_object_or_404(Event, pk=event_id)
    form = RemoveOrganizerForm(request.POST, event=event)
    if not form.is_valid():
        raise Http404('No current organizer matches.')
    try:
        form.cleaned_data['assignment'].revoke(request.user)
    except ValidationError as error:
        refuse(request, error)
    else:
        messages.success(request, 'Organizer removed.')
    return redirect('events:organizers', event.pk)


@require_http_methods(['GET', 'POST'])
def event_pictures(request, event_id):
    """Show and change the cover and gallery, for organizers.

    One page, three forms; each POST names its action. Every
    change is recorded as an edit of the event.
    """
    event = event_to_manage(request, event_id,
                            Action.EDIT_EVENT)
    cover = PictureForm(prefix='cover')
    photo = GalleryPhotoForm(prefix='photo')
    action = request.POST.get('action')
    if action == 'cover':
        cover = PictureForm(request.POST, request.FILES,
                            prefix='cover')
        if cover.is_valid():
            replace(event, 'cover', cover.cleaned_data['image'])
            return saved(request, event, 'cover',
                         'Cover saved.')
    elif action == 'remove_cover' and event.cover:
        replace(event, 'cover', None)
        return saved(request, event, 'cover', 'Cover removed.')
    elif action == 'photo':
        photo = GalleryPhotoForm(request.POST, request.FILES,
                                 prefix='photo')
        if photo.is_valid():
            try:
                event.add_photo(photo.cleaned_data['image'],
                                photo.cleaned_data['alt_text'])
            except ValidationError as error:
                photo.add_error(None, error)
            else:
                return saved(request, event, 'photos',
                             'Photo added.')
    return render(request, 'events/pictures.html', {
        'event': event, 'cover': cover, 'photo': photo,
        'photos': event.photos.all(), 'limit': GALLERY_LIMIT,
        'full': GALLERY_FULL,
    })


def saved(request, event, field, message):
    """Record the change, say so, and show the page again."""
    record(request.user, Action.EDIT_EVENT, event,
           fields=[field])
    messages.success(request, message)
    return redirect('events:pictures', event.pk)


@require_POST
def remove_photo(request, event_id, photo_id):
    """Remove one gallery photo, for the event's organizers."""
    event = event_to_manage(request, event_id,
                            Action.EDIT_EVENT)
    photo = get_object_or_404(event.photos, pk=photo_id)
    photo.remove()
    return saved(request, event, 'photos', 'Photo removed.')


def with_counts(announcements):
    """Add how many of each one's emails are in each state.

    "Sent" means a mail server accepted it, not that the
    member received it (Chapter 43).
    """
    def count(status):
        """Return a count of deliveries in status."""
        return models.Count('deliveries', filter=models.Q(
            deliveries__status=status))
    return announcements.annotate(
        sent=count('sent'), queued=count('queued'),
        failed=count('failed'),
    )


@require_http_methods(['GET', 'POST'])
def event_announcements(request, event_id):
    """Write to the members who hold places, for organizers.

    The announcement is stored, recorded, and emailed after
    commit, one message to each member who wants them.
    """
    event = event_to_manage(request, event_id, Action.ANNOUNCE)
    form = AnnouncementForm()
    if request.method == 'POST':
        form = AnnouncementForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    sent = event.announce(
                        request.user, **form.cleaned_data)
                    record(request.user, Action.ANNOUNCE, event)
                    emails.announced(sent)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, 'Announcement sent.')
                return redirect('events:announcements', event.pk)
    return render(request, 'events/announcements.html', {
        'event': event, 'form': form,
        'announcements': with_counts(event.announcements),
        'recipients': event.announcement_recipients().count(),
    })
