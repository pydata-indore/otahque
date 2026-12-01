"""Addresses of the accounts app's own pages."""
from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('accounts/profile/', views.ProfileView.as_view(),
         name='profile'),
    path('accounts/profile/photo/',
         views.ProfilePhotoView.as_view(), name='photo'),
]
