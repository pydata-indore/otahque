"""The accounts app's own views; allauth has the rest."""
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views.generic import FormView

from .forms import ProfileForm
from .models import Profile


class ProfileView(LoginRequiredMixin, FormView):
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
            'phone': profile.phone,
            'company': profile.company,
            'college': profile.college,
            'website': profile.website,
        }

    def get_context_data(self, **kwargs):
        """Add the two-factor and email notes."""
        user = self.request.user
        return super().get_context_data(**kwargs) | {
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
        messages.success(self.request, 'Profile saved.')
        return redirect('accounts:profile')
