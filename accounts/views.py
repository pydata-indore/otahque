"""The accounts app's own views; allauth has the rest."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ProfileForm
from .models import Profile


@login_required
def profile(request):
    """Show the signed-in member's profile; no id is read."""
    user = request.user
    if request.method == 'POST':
        form = ProfileForm(request.POST)
        if form.is_valid():
            form.save(user)
            messages.success(request, 'Profile saved.')
            return redirect('accounts:profile')
    else:
        form = ProfileForm(initial={
            'display_name': user.display_name,
            'timezone': Profile.of(user).timezone,
        })
    return render(request, 'accounts/profile.html', {
        'form': form,
    })
