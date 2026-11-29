"""Admin pages for members and the admin's log."""
from django.contrib import admin
from django.contrib.admin.models import LogEntry

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """Members' details and access; never passwords."""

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
        return self.readonly_fields + [
            'is_staff', 'groups', 'user_permissions',
        ]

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
