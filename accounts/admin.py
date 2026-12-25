"""Admin pages for members, groups, and the admin's log."""
from allauth.account.decorators import (
    reauthentication_required)
from django import forms
from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import admin as auth_admin
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.utils.decorators import method_decorator

from audit.models import AuditEvent, record
from events.models import ORGANIZERS, lock_events_run_by

from .models import User


def current_places(member):
    """Return member's current organizer assignments."""
    return member.organizer_assignments.filter(
        revoked_at__isnull=True
    ).select_related('event')


class ReauthenticateFirst:
    """Ask for the password again before these pages (59).

    For the pages that change who may do what: add,
    change, and delete ask before the form opens, so
    nothing typed is lost. The list asks only when an
    action is run. allauth counts a re-authentication as
    recent for five minutes.
    """

    @method_decorator(reauthentication_required)
    def changeform_view(self, request, *args, **kwargs):
        """Open the add or change form after asking."""
        return super().changeform_view(
            request, *args, **kwargs)

    @method_decorator(reauthentication_required)
    def delete_view(self, request, *args, **kwargs):
        """Open the delete page after asking."""
        return super().delete_view(request, *args, **kwargs)

    @method_decorator(
        reauthentication_required(allow_get=True))
    def changelist_view(self, request, *args, **kwargs):
        """Show the list; ask before an action runs."""
        return super().changelist_view(
            request, *args, **kwargs)


class UserForm(forms.ModelForm):
    """The admin's member form, with its group rule.

    Only a superuser may change groups other than
    Organizers, so no administrator can promote anyone.
    """

    def clean_groups(self):
        """Keep every group but Organizers as it was.

        Leaving Organizers ends the member's assignments, so
        it waits while they are an event's last organizer.
        """
        groups = self.cleaned_data['groups']
        member = self.instance
        was = bool(member.pk) and member.groups.filter(
            name=ORGANIZERS).exists()
        leaving = was and not groups.filter(
            name=ORGANIZERS).exists()
        if leaving:
            last = [place.event.title
                    for place in current_places(member)
                    if place.is_last()]
            if last:
                raise ValidationError(
                    'Assign another organizer first to: '
                    + ', '.join(last) + '.'
                )
        if self.request.user.is_superuser:
            return groups
        kept = self.instance.groups.exclude(name=ORGANIZERS)
        asked = groups.exclude(name=ORGANIZERS)
        if set(kept) != set(asked):
            raise ValidationError(
                'Only the Organizers group can be changed '
                'here.'
            )
        return groups


@admin.register(User)
class UserAdmin(ReauthenticateFirst, admin.ModelAdmin):
    """Members' details and access; never passwords."""

    form = UserForm
    list_display = ['email', 'display_name', 'is_staff',
                    'is_active']
    list_filter = ['is_staff', 'is_active']
    search_fields = ['email', 'display_name']
    ordering = ['email']
    fields = ['email', 'display_name', 'is_active',
              'is_staff', 'groups', 'user_permissions',
              'last_login', 'date_joined']
    readonly_fields = ['last_login', 'date_joined']
    filter_horizontal = ['groups', 'user_permissions']

    def get_readonly_fields(self, request, obj=None):
        """Return the fixed fields; access is for superusers.

        Without this, a staff member allowed to change members
        could give their own account any permission.
        """
        if request.user.is_superuser:
            return self.readonly_fields
        return [*self.readonly_fields, 'is_staff',
                'user_permissions']

    def get_form(self, request, obj=None, **kwargs):
        """Give the form the request, for its group rule."""
        form = super().get_form(request, obj, **kwargs)
        form.request = request
        return form

    def has_change_permission(self, request, obj=None):
        """Refuse changes to a superuser, except by a superuser.

        Otherwise a staff member allowed to change members could
        deactivate the superuser or change their email.
        """
        if (obj is not None and obj.is_superuser
                and not request.user.is_superuser):
            return False
        return super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        """Refuse adds: members sign up on the site."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Refuse deletes: deactivate members instead."""
        return False

    def save_related(self, request, form, formsets, change):
        """Record joining or leaving Organizers.

        The member's row is locked first, as a grant locks
        it, so no assignment can slip in between the group
        change and the revocations below.
        """
        member = form.instance
        User.objects.select_for_update(
            no_key=True).get(pk=member.pk)
        organizers = member.groups.filter(name=ORGANIZERS)
        before = organizers.exists()
        super().save_related(request, form, formsets, change)
        after = organizers.exists()
        if before and not after:
            lock_events_run_by(member)
        if before != after:
            action = (AuditEvent.Action.JOIN_ORGANIZERS
                      if after else
                      AuditEvent.Action.LEAVE_ORGANIZERS)
            record(request.user, action, member)
        if before and not after:
            # Leaving the group ends every current assignment,
            # so the attendee lists close to them too. The form
            # already refused a last organizer; revoke() checks
            # again under the event's lock and records each.
            for place in current_places(member):
                place.revoke(request.user)


# Django's own Group page, with the same question first.
admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(ReauthenticateFirst, auth_admin.GroupAdmin):
    """Groups and their permissions, after asking."""


@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    """The admin's change log, read-only."""

    list_display = ['action_time', 'user', 'content_type',
                    'object_repr', 'action_flag', 'message']
    list_filter = ['action_flag', 'content_type', 'user']
    search_fields = ['object_repr', 'change_message']
    list_select_related = ['user', 'content_type']

    @admin.display(description='Message')
    def message(self, entry):
        """Return the change message in plain words."""
        return entry.get_change_message()

    def has_add_permission(self, request):
        """Refuse adds: only the admin writes the log."""
        return False

    def has_change_permission(self, request, obj=None):
        """Refuse changes: log entries are never edited."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Refuse deletes: log entries are kept."""
        return False
