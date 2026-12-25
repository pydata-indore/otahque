"""Admin pages for events and their organizers."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.utils import timezone

from accounts.admin import ReauthenticateFirst
from audit.models import AuditEvent, record
from registrations.models import (
    Registration, RegistrationQuestion,
)

from .models import (
    REASONS, Event, OrganizerAssignment, organizer_problem,
)

UTC_HELP = "In UTC, not the event's own time zone."


class RegistrationInline(admin.TabularInline):
    """An event's registrations, shown as history."""

    model = Registration
    fields = ['member', 'status', 'registered_at',
              'cancelled_at']
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        """Refuse adds: members register on the site."""
        return False

    def has_change_permission(self, request, obj=None):
        """Refuse changes: registrations are history."""
        return False

    def get_queryset(self, request):
        """Fetch each registration's member at once."""
        queryset = super().get_queryset(request)
        return queryset.select_related('member')


class QuestionInline(admin.TabularInline):
    """An event's questions, for the administrator to read.

    Organizers change them on the site's edit page.
    """

    model = RegistrationQuestion
    fields = ['label', 'kind', 'required', 'archived']
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        """Refuse adds: questions are added on the site."""
        return False

    def has_change_permission(self, request, obj=None):
        """Refuse changes: questions are read-only here."""
        return False


class WhenFilter(admin.SimpleListFilter):
    """Upcoming or past, by the end time, as on the site."""

    title = 'when'
    parameter_name = 'when'

    def lookups(self, request, model_admin):
        """Offer the two choices."""
        return [('upcoming', 'Not yet ended'),
                ('past', 'Ended')]

    def queryset(self, request, queryset):
        """Narrow the list to the choice, if any."""
        now = timezone.now()
        if self.value() == 'upcoming':
            return queryset.filter(ends_at__gt=now)
        if self.value() == 'past':
            return queryset.filter(ends_at__lte=now)
        return queryset


class EventAdminForm(forms.ModelForm):
    """The admin's event form, with the version check."""

    seen_version = forms.IntegerField(
        widget=forms.HiddenInput, required=False
    )

    def __init__(self, *args, **kwargs):
        """Send the version the page is opened at."""
        super().__init__(*args, **kwargs)
        self.fields['seen_version'].initial = (
            self.instance.version
        )

    def clean(self):
        """Refuse a save from an out-of-date page."""
        cleaned = super().clean()
        if (self.instance.pk is not None
                and cleaned.get('seen_version')
                != self.instance.version):
            raise ValidationError(
                'This event was changed after you opened '
                'this page. Reload it and make your changes '
                'again.', code='stale',
            )
        return cleaned


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    """Events, with local start times and places left."""

    list_display = ['title', 'status', 'start_utc',
                    'local_start', 'places', 'capacity']
    list_filter = ['status', 'format', WhenFilter]
    search_fields = ['title', 'location']
    ordering = ['-starts_at']
    date_hierarchy = 'starts_at'
    fields = ['title', 'description', 'status',
              'starts_at', 'ends_at',
              'timezone', 'local_start', 'location',
              'format', 'meeting_url',
              'capacity', 'registration_opens_at',
              'registration_closes_at',
              'cancellation_deadline', 'phone_required',
              'asks_company', 'asks_college', 'asks_website',
              'seen_version']
    # Status changes only through the site's Publish and Cancel
    # pages, which check readiness and record the change.
    readonly_fields = ['local_start', 'status']
    form = EventAdminForm
    inlines = [QuestionInline, RegistrationInline]
    actions = None

    def get_queryset(self, request):
        """Count places left in the same query."""
        queryset = super().get_queryset(request)
        return queryset.with_places()

    def has_delete_permission(self, request, obj=None):
        """Refuse deleting events here; the site's page does it.

        The Delete page checks that the person organizes the
        event, deletes only a draft nobody registered for, and
        records it. The admin would skip all three.
        """
        return False

    def get_form(self, request, obj=None, **kwargs):
        """Say on the form that its times are in UTC."""
        kwargs['help_texts'] = dict.fromkeys(
            ['starts_at', 'ends_at', 'registration_opens_at',
             'registration_closes_at',
             'cancellation_deadline'], UTC_HELP,
        )
        return super().get_form(request, obj, **kwargs)

    def get_object(self, request, object_id, from_field=None):
        """Lock the event while a change is saved.

        The admin saves inside a transaction, so the lock
        lasts until the save is committed.
        """
        event = super().get_object(request, object_id,
                                   from_field)
        if event is not None and request.method == 'POST':
            # locked() waits at most LOCK_TIMEOUT, as the
            # site's pages do, then raises "busy".
            return event.locked()
        return event

    def changeform_view(self, request, object_id=None,
                        form_url='', extra_context=None):
        """Show the form, or say Otahque is busy and reload."""
        try:
            return super().changeform_view(
                request, object_id, form_url, extra_context
            )
        except ValidationError as error:
            if error.messages != [REASONS['busy']]:
                raise
            messages.error(request, REASONS['busy'])
            # Keep the list's filters and popup mode.
            return HttpResponseRedirect(
                request.get_full_path()
            )

    def save_model(self, request, obj, form, change):
        """Save a change through Event.edit(), as the site does.

        Chapter 52: until now an admin edit only counted a new
        version. Through edit() it is also recorded, gives
        waiting members new places, tells holders of a new
        time or place, and sends webhooks. A new event is
        saved as before.
        """
        if not change:
            super().save_model(request, obj, form, change)
            return

        def copy(locked):
            """Copy the form's changes onto the locked event."""
            for name in form.changed_data:
                setattr(locked, name, getattr(obj, name))
            return []

        obj.version = obj.edit(request.user, obj.version,
                               copy).event.version

    @admin.display(description='Start (UTC)',
                   ordering='starts_at')
    def start_utc(self, event):
        """Return the start as stored, in UTC."""
        return event.starts_at

    @admin.display(description='Local start')
    def local_start(self, event):
        """Return the start in the event's zone, or None."""
        try:
            zone = ZoneInfo(event.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            return None
        if event.starts_at is None:
            return None
        local = timezone.localtime(event.starts_at, zone)
        return local.strftime('%a %d %b %Y, %H:%M %Z')

    @admin.display(description='Places left',
                   ordering='places_left')
    def places(self, event):
        """Return the places left the queryset counted."""
        return event.places_left


class AssignmentForm(forms.ModelForm):
    """The admin's add form, with the page's rules."""

    def clean_member(self):
        """Refuse and record a member who cannot organize."""
        member = self.cleaned_data['member']
        problem = organizer_problem(member)
        if problem:
            event = self.cleaned_data.get('event')
            record(self.request.user,
                   AuditEvent.Action.ADD_ORGANIZER, event,
                   AuditEvent.Outcome.REFUSED,
                   member=member.pk)
            raise ValidationError(problem)
        return member


@admin.register(OrganizerAssignment)
class OrganizerAssignmentAdmin(ReauthenticateFirst,
                               admin.ModelAdmin):
    """Assign organizers; revoke, but never delete."""

    list_display = ['event', 'member', 'assigned_at',
                    'revoked_at']
    list_filter = [
        ('revoked_at', admin.EmptyFieldListFilter),
    ]
    list_select_related = ['event', 'member']
    autocomplete_fields = ['event', 'member']
    form = AssignmentForm
    actions = ['remove_selected']

    def get_fields(self, request, obj=None):
        """Return the event and member to add; all after."""
        if obj is None:
            return ['event', 'member']
        return ['event', 'member', 'assigned_at',
                'revoked_at']

    def get_readonly_fields(self, request, obj=None):
        """After adding, every field is read-only."""
        if obj is None:
            return []
        return ['event', 'member', 'assigned_at',
                'revoked_at']

    def get_form(self, request, obj=None, **kwargs):
        """Give the form the request, for its record."""
        form = super().get_form(request, obj, **kwargs)
        form.request = request
        return form

    def save_model(self, request, obj, form, change):
        """Record each organizer added here."""
        super().save_model(request, obj, form, change)
        if not change:
            record(request.user,
                   AuditEvent.Action.ADD_ORGANIZER,
                   obj.event, member=obj.member_id)

    def has_delete_permission(self, request, obj=None):
        """Refuse deletes: revoke an assignment instead."""
        return False

    @admin.action(description='Remove selected organizers',
                  permissions=['change'])
    def remove_selected(self, request, queryset):
        """Revoke each current assignment chosen."""
        current = queryset.filter(revoked_at__isnull=True)
        for assignment in current.select_related('event'):
            try:
                assignment.revoke(request.user)
            except ValidationError as error:
                self.message_user(
                    request,
                    f'{assignment}: {error.messages[0]}',
                    messages.ERROR,
                )
            else:
                self.log_change(request, assignment,
                                'Removed.')
                self.message_user(
                    request, f'Removed: {assignment}.'
                )
