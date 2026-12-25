"""Otahque's admin site: staff need a second factor (59).

Chapter 29 let staff sign in through allauth, where
two-factor sign-in is optional. This site also asks
that the session was confirmed with an authenticator,
so a stolen password alone never opens the admin.
"""
from allauth.account.authentication import (
    get_authentication_records)
from allauth.mfa.utils import is_mfa_enabled
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache


def signed_in_with_two_factor(request):
    """Return whether this session used a second factor.

    allauth records each way a session was confirmed:
    'password', 'code', or 'mfa'. An authenticator that
    was only set up, and never used, does not count. The
    admin asks more than once per page, so the answer is
    kept on the request: one query per page, not two.
    """
    if not hasattr(request, 'two_factor'):
        user = request.user
        records = get_authentication_records(request, user)
        request.two_factor = any(
            r.get('method') == 'mfa' for r in records
        ) and is_mfa_enabled(user)
    return request.two_factor


class OtahqueAdminSite(admin.AdminSite):
    """The admin, open to staff who used a second factor."""

    site_header = 'Otahque administration'
    site_title = 'Otahque admin'
    index_title = 'Community data'

    def has_permission(self, request):
        """Ask for staff, as Django does, and two factors."""
        return (super().has_permission(request)
                and signed_in_with_two_factor(request))

    # An override loses the decorators on Django's own
    # login(): without login_not_required, Otahque's
    # LoginRequiredMiddleware (Chapter 39) would answer
    # first, and lose the admin's next address.
    @method_decorator(never_cache)
    @login_not_required
    def login(self, request, extra_context=None):
        """Send staff without a second factor to its page.

        The admin sends everyone who fails has_permission
        here. Signed-out visitors never arrive: allauth's
        secure_admin_login (config/urls.py) sends them to
        the members' sign-in page first.
        """
        user = request.user
        if (user.is_active and user.is_staff
                and not self.has_permission(request)):
            return redirect('accounts:two_factor_required')
        return super().login(request, extra_context)


class ReadOnlySiteAdmin(admin.ModelAdmin):
    """The Sites page shows the row; nobody edits it there.

    The row follows SITE_URL (config/sites.py), so an edit
    here would only be undone at the next migrate. Staff who
    can view the page see it; no one can add, change, or
    delete it.
    """

    list_display = ('domain', 'name')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
