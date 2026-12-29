"""The accounts app's own views; allauth has the rest."""
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from allauth.mfa.models import Authenticator
from allauth.mfa.utils import is_mfa_enabled
from django.contrib import messages
from django.contrib.auth import logout
from django.core.exceptions import (
    PermissionDenied, ValidationError,
)
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.generic import FormView

from config.admin import signed_in_with_two_factor
from events.forms import PictureForm
from events.images import replace
from events.models import initials

from .closing import LastOrganizer, close_account
from .forms import CloseAccountForm, ProfileForm
from .models import Profile

# What events may ask for (Chapters 31 and 38), in order.
ASKED = [('phone', gettext_lazy('phone number')),
         ('company', gettext_lazy('company')),
         ('college', gettext_lazy('college')),
         ('website', gettext_lazy('website'))]


class ProfileView(FormView):
    """Show the signed-in member's profile; no id is read."""

    form_class = ProfileForm
    template_name = 'accounts/profile.html'
    http_method_names = ['get', 'post']

    def get_initial(self):
        """Fill the form from the member and their profile."""
        user = self.request.user
        profile = Profile.of(user)
        return {
            'display_name': user.display_name,
            'timezone': profile.timezone,
            'language': profile.language,
            'phone': profile.phone,
            'company': profile.company,
            'college': profile.college,
            'website': profile.website,
            'announcement_emails': profile.announcement_emails,
        }

    def get_context_data(self, **kwargs):
        """Add the two-factor note, and the gaps."""
        user = self.request.user
        profile = Profile.of(user)
        return super().get_context_data(**kwargs) | {
            'initials': initials(user.display_name),
            'missing': [label for name, label in ASKED
                        if not getattr(profile, name)],
            'two_factor': Authenticator.objects.filter(
                user=user, type=Authenticator.Type.TOTP,
            ).exists(),
            # A member from createsuperuser has no address
            # record at all, which also blocks two-factor.
            'unconfirmed': not EmailAddress.objects.filter(
                user=user, verified=True,
            ).exists(),
        }

    def form_valid(self, form):
        """Save the profile, then show it again."""
        form.save(self.request.user)
        messages.success(self.request, _('Profile saved.'))
        return redirect('accounts:profile')


class ProfilePhotoView(FormView):
    """Add, change, or remove the member's own photo."""

    form_class = PictureForm
    template_name = 'accounts/photo.html'
    http_method_names = ['get', 'post']

    def get_context_data(self, **kwargs):
        """Add the profile, for the current photo."""
        return super().get_context_data(**kwargs) | {
            'profile': Profile.of(self.request.user),
        }

    def post(self, request, *args, **kwargs):
        """Remove the photo, or check and save a new one."""
        if request.POST.get('action') == 'remove':
            replace(Profile.of(request.user), 'photo', None)
            messages.success(request, _('Photo removed.'))
            return redirect('accounts:profile')
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        """Save Otahque's copy; the old file goes after."""
        replace(Profile.of(self.request.user), 'photo',
                form.cleaned_data['image'])
        messages.success(self.request, _('Photo saved.'))
        return redirect('accounts:profile')


def two_factor_required(request):
    """Show staff the one step left before the admin.

    Chapter 59: the admin asks for a session confirmed with
    an authenticator. Without one, set it up; with one, type
    a code from it, which allauth records for this session.
    """
    if not request.user.is_staff:
        raise PermissionDenied
    if signed_in_with_two_factor(request):
        return redirect('admin:index')
    admin_index = reverse('admin:index')
    return render(request, 'accounts/two_factor.html', {
        'has_authenticator': is_mfa_enabled(request.user),
        'confirm_url': reverse('mfa_reauthenticate') + '?'
        + urlencode({'next': admin_index}),
    })


def method(name, about, state, on, url, action):
    """Return one row of the account security page."""
    return {'name': name, 'about': about, 'state': state,
            'tone': 'on' if on else 'off', 'url': reverse(url),
            'action': action}


def security(request):
    """List each way the member signs in, with one action.

    Chapter 59: the profile's list of links, as a page
    that also says whether each one is set up.
    """
    user = request.user
    mine = Authenticator.objects.filter(user=user)
    app = mine.filter(type=Authenticator.Type.TOTP).exists()
    codes = mine.filter(
        type=Authenticator.Type.RECOVERY_CODES).first()
    left = len(codes.wrap().get_unused_codes()) if codes else 0
    confirmed = EmailAddress.objects.filter(
        user=user, verified=True).count()
    linked = user.socialaccount_set.count()
    password = user.has_usable_password()
    methods = [
        method('Password', 'Typed with your email address.',
               'Set' if password else 'Not set', password,
               'account_change_password' if password
               else 'account_set_password',
               'Change password' if password
               else 'Set a password'),
        method('Email addresses',
               'Where we write, and where codes are sent.',
               f'{confirmed} confirmed', confirmed,
               'account_email', 'Manage addresses'),
        method('Authenticator app',
               'A code from your phone after your password.',
               'On' if app else 'Off', app,
               'mfa_index' if app else 'mfa_activate_totp',
               'Manage' if app else 'Set it up'),
    ]
    if app:
        methods.append(method(
            'Recovery codes',
            'Codes that work once, if your phone is lost.',
            f'{left} unused', left, 'mfa_view_recovery_codes',
            'View codes'))
    methods.append(method(
        'Google or GitHub', 'Sign in with another account.',
        f'{linked} connected', linked,
        'socialaccount_connections', 'Manage connections'))
    if user.has_perm('events.add_event'):
        # Chapter 50: tokens for programs, for organizers.
        tokens = user.tokens.active().count()
        methods.append(method(
            'API tokens', 'Let a program act for you.',
            f'{tokens} active', True, 'tokens',
            'Manage tokens'))
    return render(request, 'accounts/security.html',
                  {'methods': methods})


class CloseAccountView(FormView):
    """Say what closing does, then close the account (66)."""

    form_class = CloseAccountForm
    template_name = 'accounts/close.html'
    http_method_names = ['get', 'post']

    def form_valid(self, form):
        """Close the account, sign out, and go home."""
        # A few guesses a minute, as when allauth asks again.
        if not ratelimit.consume(
                self.request, action='reauthenticate',
                user=self.request.user):
            form.add_error(None, _(
                'Too many attempts. Try again in a minute.'))
            return self.form_invalid(form)
        try:
            close_account(self.request.user,
                          form.cleaned_data['password'])
        except PermissionError:
            form.add_error('password',
                           _('The password does not match.'))
        except LastOrganizer:
            form.add_error(None, _(
                'Assign another organizer to your open events '
                'first.'))
        except ValidationError as error:
            # An event was busy: nothing has changed.
            form.add_error(None, error.messages)
        if form.errors:
            return self.form_invalid(form)
        logout(self.request)
        messages.success(self.request,
                         _('Your account is closed.'))
        return redirect('events:home')
