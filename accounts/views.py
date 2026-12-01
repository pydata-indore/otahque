"""The accounts app's own views; allauth has the rest."""
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import FormView

from events.forms import PictureForm
from events.images import replace
from events.models import initials

from .forms import ProfileForm
from .models import Profile

# What events may ask for (Chapters 31 and 38), in order.
ASKED = [('phone', 'phone number'), ('company', 'company'),
         ('college', 'college'), ('website', 'website')]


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
            'phone': profile.phone,
            'company': profile.company,
            'college': profile.college,
            'website': profile.website,
            'announcement_emails': profile.announcement_emails,
        }

    def get_context_data(self, **kwargs):
        """Add the two-factor and email notes, and gaps."""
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
        messages.success(self.request, 'Profile saved.')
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
            messages.success(request, 'Photo removed.')
            return redirect('accounts:profile')
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        """Save Otahque's copy; the old file goes after."""
        replace(Profile.of(self.request.user), 'photo',
                form.cleaned_data['image'])
        messages.success(self.request, 'Photo saved.')
        return redirect('accounts:profile')
