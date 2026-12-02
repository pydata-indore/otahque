"""Addresses of the registrations app's pages."""
from django.urls import path

from . import views

app_name = 'registrations'

urlpatterns = [
    path('events/<int:event_id>/register/',
         views.register, name='register'),
    path('events/<int:event_id>/register/details/',
         views.RegistrationDetailsView.as_view(),
         name='details'),
    path('registrations/',
         views.MyRegistrationsView.as_view(),
         name='mine'),
    path('registrations/<int:registration_id>/cancel/',
         views.CancelRegistrationView.as_view(),
         name='cancel'),
    path('events/<int:event_id>/registrations/',
         views.AttendeesView.as_view(),
         name='attendees'),
    path('events/<int:event_id>/registrations/download/',
         views.AttendeesDownloadView.as_view(),
         name='download'),
    path('registrations/<int:registration_id>/answers/',
         views.AnswersView.as_view(), name='answers'),
    # Chapter 46: the waitlist, codes, and check-in.
    path('events/<int:event_id>/waitlist/',
         views.join_waitlist, name='join_waitlist'),
    path('events/<int:event_id>/waitlist/details/',
         views.WaitlistDetailsView.as_view(),
         name='waitlist_details'),
    path('waitlist/<int:entry_id>/leave/',
         views.leave_waitlist, name='leave_waitlist'),
    path('registrations/<int:registration_id>/code/',
         views.PlaceCodeView.as_view(), name='code'),
    path('events/<int:event_id>/check-in/',
         views.DoorView.as_view(), name='door'),
    path('registrations/<int:registration_id>/check-in/',
         views.check_in, name='checkin'),
    path('registrations/<int:registration_id>/check-in/undo/',
         views.undo_check_in, name='undo_checkin'),
    path('check-in/<str:ref>/', views.ScanView.as_view(),
         name='scan'),
]
