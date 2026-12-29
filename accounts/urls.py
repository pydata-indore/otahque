"""Addresses of the accounts app's own pages."""
from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('accounts/profile/', views.ProfileView.as_view(),
         name='profile'),
    path('accounts/profile/photo/',
         views.ProfilePhotoView.as_view(), name='photo'),
    # Chapter 59: each way to sign in, and its state.
    path('accounts/security/', views.security,
         name='security'),
    # Chapter 66: close the account, with the password.
    path('accounts/close/', views.CloseAccountView.as_view(),
         name='close_account'),
    # Chapter 59: where the admin sends staff who have not
    # used a second factor in this session.
    path('accounts/two-factor-required/',
         views.two_factor_required,
         name='two_factor_required'),
]
