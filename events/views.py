"""The events app's views: a function or a class per page."""
from collections import namedtuple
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
from django.core.paginator import InvalidPage, Paginator
from django.db import models, transaction
from django.http import (
    Http404, HttpResponse, HttpResponseBadRequest, QueryDict,
)
from django.shortcuts import (
    get_object_or_404, redirect, render,
)
from django.template.defaultfilters import pluralize
from django.utils import timezone
from django.utils.translation import gettext as _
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
    OrganizerAssignment, StaleEdit,
)
from .structured import event_ics, event_url, page_jsonld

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
    """Show the next published events to every visitor."""
    now = timezone.now()
    events = Event.objects.published().upcoming(now)
    events = events.filter(starts_at__gt=now)
    events = list(events.with_places()[:3])
    return render(request, 'events/home.html', {
        'events': events,
        'next_event': events[0] if events else None,
        'more_events': events[1:],
        'now': now,
    })


@login_not_required
def about(request):
    """Explain Otahque and its organizer access flow."""
    return render(request, 'events/about.html')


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
        # A malformed link shows every event, as PartsForm
        # says, and saves nothing. The search and format
        # are never saved: they live in the address only.
        return sent
    data = request.GET.copy()
    data.setlist('show', session.get('event_parts', []))
    data['places'] = '1' if session.get('places_only') else '0'
    return EventFilterForm(data)


Chip = namedtuple('Chip', 'label address')
Tab = namedtuple('Tab', 'label address current')
CountTab = namedtuple('CountTab', 'label address current count')


def list_address(form, **changes):
    """Return the event list's address with changes made."""
    values = form.values() | changes
    query = QueryDict(mutable=True)
    query.setlist('show', values['show'])
    query['places'] = values['places']
    for name in ('q', 'format'):
        if values[name]:
            query[name] = values[name]
    return '?' + query.urlencode()


def when_tabs(form):
    """Return the list's tabs: All, On now, Upcoming, Past.

    A tab is current when it names exactly what is shown;
    an older link that ticks two parts marks none.
    """
    parts = form.parts()
    choices = form.fields['show'].choices
    every = len(parts) in (0, len(choices))
    tabs = [Tab(_('All'), list_address(form, show=[]), every)]
    for value, label in choices:
        tabs.append(Tab(label, list_address(form, show=[value]),
                        parts == [value]))
    return tabs


def filter_chips(form):
    """Return a chip for each filter, linking to its removal."""
    chips = []
    parts = form.parts()
    labels = dict(form.fields['show'].choices)
    if 0 < len(parts) < len(labels):
        chips.append(Chip(
            ', '.join(str(labels[part]) for part in parts),
            list_address(form, show=[])))
    if form.chosen_format():
        chips.append(Chip(
            Event.Format(form.chosen_format()).label,
            list_address(form, format='')))
    if form.places_only():
        chips.append(Chip(_('Has places left'),
                          list_address(form, places='0')))
    if form.search():
        chips.append(Chip(f'“{form.search()}”',
                          list_address(form, q='')))
    return chips


def search_words(request):
    """Return the words in ?q=, spaces tidied, at most 100.

    They stay in the address and are never saved in the
    session (Chapter 56): a bare /events/ is unsearched.
    """
    return ' '.join(request.GET.get('q', '').split())[:100]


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
        self.words = search_words(request)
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
        if self.form.chosen_format():
            events = events.filter(
                format=self.form.chosen_format())
        # Chapter 56: ranked full text search, from ?q=.
        if self.words:
            events = events.search(self.words)
        return events.in_list_order(self.now,
                                    ranked=bool(self.words))

    def get_context_data(self, **kwargs):
        """Add the filters, tabs, chips, and the time now.

        Close matches are offered only when a search found
        nothing; they ignore the filters, as a hint.
        """
        context = super().get_context_data(**kwargs)
        close = []
        if self.words and not context['paginator'].count:
            close = Event.objects.published().close_to(
                self.words)[:5]
        return context | {
            'form': self.form,
            'now': self.now,
            'words': self.words,
            'close': close,
            'page_numbers': page_numbers(context['page_obj']),
            'tabs': when_tabs(self.form),
            'chips': filter_chips(self.form),
            'clear_address': list_address(
                self.form, show=[], places='0', q='',
                format=''),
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

    def get_template_names(self):
        """Return the places alone when htmx polls for them.

        Chapter 54: the fallback when live updates fail.
        """
        if self.request.htmx.target == 'places-left':
            return ['events/facts.html#places-left']
        return super().get_template_names()

    def get_object(self, queryset=None):
        """Return the event, or 404 if it is hidden."""
        event = super().get_object(queryset)
        if not event.is_visible_to(self.request.user):
            deny(self.request, Action.VIEW_EVENT, event,
                 hidden=True)
        return event

    def get_context_data(self, **kwargs):
        """Add the time, links, pictures, news, and panel.

        An editor of a draft is told how much is left
        before it can be published.
        """
        now = timezone.now()
        user = self.request.user
        event = self.object
        can_edit = event.can_be_edited_by(user)
        left = None
        if can_edit and event.status == Event.Status.DRAFT:
            left = len(event.readiness_problems())
        return super().get_context_data(**kwargs) | {
            'now': now,
            'can_edit': can_edit,
            'left': left,
            # Chapter 62: relative start text, not cached.
            'relative': event.in_relative_window(now),
            # Chapter 62: the link, for this viewer only.
            'meeting': event.meeting_link_for(user),
            # Chapter 62: schema.org data, for search engines.
            'jsonld': page_jsonld(event),
            'photos': self.object.photos.all(),
            'announcements': self.object.announcements.filter(
                public=True)[:5],
        } | registration_panel(self.object, user, now)


@login_not_required
def event_calendar(request, event_id):
    """Return the event as an .ics file (Chapter 62).

    Anyone may download it, and the meeting link is in it
    only for a member holding a place. A draft has no file.
    """
    event = get_object_or_404(Event, pk=event_id)
    if event.status == Event.Status.DRAFT:
        raise Http404
    body = event_ics(event, event_url(event),
                     event.meeting_link_for(request.user),
                     timezone.now())
    response = HttpResponse(
        body, content_type='text/calendar; charset=utf-8')
    response['Content-Disposition'] = (
        f'attachment; filename="event-{event.pk}.ics"')
    # The body depends on the viewer; so must a cache.
    patch_vary_headers(response, ['Cookie'])
    return response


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
    # An unverified member is told to confirm first: the
    # waitlist would refuse them too.
    can_wait = 'full' in codes and not {
        'not_published', 'not_open', 'closed',
        'unverified'} & set(codes)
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
        event = form.save(commit=False)
        event.save_draft(self.request.user)
        messages.success(self.request, 'Draft saved.')
        return redirect(event)

    def get_context_data(self, **kwargs):
        """Add the editor's sections and checklist."""
        context = super().get_context_data(**kwargs)
        return context | editor(context['form'])


def editor(form, event=None):
    """Return the editor's sections and publish checklist.

    The checklist reads the event as saved, not as typed,
    so it never calls a check met before it is saved. A
    new event has nothing saved: every check is still to
    do, and no section is marked for it.
    """
    saved = None
    if event is not None:
        saved = Event.objects.get(pk=event.pk)
    checks = (saved or Event()).readiness()
    needed = set()
    if saved is not None and saved.status == 'draft':
        needed = {c.field for c in checks if not c.met}
    met = sum(check.met for check in checks)
    return {
        'sections': form.sections(needed),
        'checks': checks,
        'met': met,
        'left': len(checks) - met,
    }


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
    """Save the edit form and the questions, through edit().

    Return None once saved, or the form and the question
    formset to show again. Event.edit() holds the lock and
    the version check, records the edit, promotes waiting
    members, and queues the emails (Chapter 48); this page
    only reads the form. Event and questions are saved
    together, or neither is (Chapter 38).
    """
    shown = {}

    def change(locked):
        """Read the form onto the locked event, or refuse."""
        form = EventForm(request.POST, instance=locked)
        questions = QuestionFormSet(request.POST,
                                    instance=locked)
        shown.update(form=form, questions=questions)
        valid = form.is_valid()
        if not (questions.is_valid() and valid):
            raise ValidationError('Correct the form.')
        questions.save()
        return ['questions'] if questions.has_changed() else []

    seen = VersionForm(request.POST)
    version = (seen.cleaned_data['version']
               if seen.is_valid() else None)
    try:
        edit = event.edit(request.user, version, change)
    except StaleEdit:
        messages.error(request, STALE)
        event = Event.objects.get(pk=event.pk)
        return (EventForm(instance=event),
                QuestionFormSet(instance=event))
    except ValidationError:
        if not shown:
            raise  # Busy: the lock was not taken (Chapter 33).
        return shown['form'], shown['questions']
    if edit.promoted:
        count = len(edit.promoted)
        messages.info(request, f'{count} waiting '
                      f'member{pluralize(count)} given places.')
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
            if request.POST.get('then') == 'publish':
                return self.publish(request)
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

    def publish(self, request):
        """Publish once saved, or come back to say why not.

        Save and publish saves first, so nothing typed is
        lost; publish_by() then checks again under the lock
        (Chapter 33), as the Publish button does.
        """
        try:
            self.object.publish_by(request.user)
        except ValidationError as error:
            refuse(request, error)
            return redirect('events:edit', self.object.pk)
        messages.success(request, 'Published.')
        return redirect(self.object)

    def get_context_data(self, **kwargs):
        """Add the title, places taken, and the questions."""
        questions = kwargs.setdefault(
            'questions', QuestionFormSet(instance=self.object)
        )
        context = super().get_context_data(**kwargs)
        return context | {
            'title': self.title,
            'taken': self.object.places_taken(),
            'more_questions': (questions.total_form_count()
                               < questions.max_num),
        } | editor(context['form'], self.object)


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
        """Return this member's events in the ticked parts.

        taken is the places held, for the Registered column.
        """
        events = Event.objects.organized_by(
            self.request.user
        ).organized_parts(self.form.parts(), self.now)
        if self.form.search():
            events = events.matching(self.form.search())
        return events.with_places().annotate(
            taken=models.F('capacity')
            - models.F('places_left'))

    def get_context_data(self, **kwargs):
        """Add the filter form and the tabs with counts."""
        context = super().get_context_data(**kwargs)
        return context | {
            'form': self.form,
            'page_numbers': page_numbers(context['page_obj']),
            'tabs': self.status_tabs(),
        }

    def status_tabs(self):
        """Return All and a tab per part, each with its count.

        The counts ignore the search, so a tab says how many
        events it holds, not how many match.
        """
        counts = Event.objects.organized_by(
            self.request.user).part_counts(self.now)
        parts = self.form.parts()
        choices = self.form.fields['show'].choices
        query = QueryDict(mutable=True)
        if self.form.search():
            query['q'] = self.form.search()
        tabs = [CountTab('All', '?' + query.urlencode(),
                         len(parts) in (0, len(choices)),
                         counts['all'])]
        for value, label in choices:
            query['show'] = value
            tabs.append(CountTab(
                label, '?' + query.urlencode(),
                parts == [value], counts[value]))
        return tabs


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
        event.publish_by(request.user)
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
        event.cancel_by(request.user)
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
            event.delete_by(self.request.user)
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
    """List event teams, with a title search and pages."""
    query = request.GET.get('q', '').strip()[:100]
    current = OrganizerAssignment.objects.filter(
        revoked_at__isnull=True
    ).select_related('member')
    events = Event.objects.order_by(
        '-starts_at', '-pk'
    )
    if query:
        events = events.filter(title__icontains=query)
    events = events.prefetch_related(models.Prefetch(
        'organizer_assignments', queryset=current,
        to_attr='current_organizers',
    ))
    paginator = Paginator(events, 25)
    try:
        page = paginator.page(request.GET.get('page', 1))
    except InvalidPage as error:
        raise Http404('No organizer page matches.') from error
    return render(request, 'events/organizer_events.html',
                  {'events': page, 'page_obj': page,
                   'query': query,
                   'page_numbers': page_numbers(page)})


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
