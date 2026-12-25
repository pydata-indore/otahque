"""Addresses of the events app's pages."""
from django.urls import path

from . import reports, views

app_name = 'events'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('events/', views.EventListView.as_view(),
         name='list'),
    path('events/new/', views.EventCreateView.as_view(),
         name='create'),
    path('events/manage/', views.MyEventsView.as_view(),
         name='manage'),
    # Chapter 55: attendance reports.
    path('events/reports/', reports.ReportView.as_view(),
         name='report'),
    path('events/reports/visits/',
         reports.VisitsView.as_view(), name='visits'),
    path('events/reports/all/',
         reports.AllEventsReportView.as_view(),
         name='report_all'),
    path('events/<int:event_id>/',
         views.EventDetailView.as_view(), name='detail'),
    # Chapter 62: the event as a calendar file (.ics).
    path('events/<int:event_id>/calendar.ics',
         views.event_calendar, name='calendar'),
    path('events/<int:event_id>/edit/',
         views.EventUpdateView.as_view(), name='edit'),
    path('events/<int:event_id>/questions/new/',
         views.question_row, name='question_row'),
    path('events/<int:event_id>/publish/',
         views.event_publish, name='publish'),
    path('events/<int:event_id>/cancel/',
         views.event_cancel, name='cancel'),
    path('events/<int:event_id>/delete/',
         views.EventDeleteView.as_view(), name='delete'),
    path('events/<int:event_id>/copy/',
         views.EventCopyView.as_view(), name='copy'),
    path('events/<int:event_id>/pictures/',
         views.event_pictures, name='pictures'),
    path('events/<int:event_id>/pictures/<int:photo_id>/'
         'remove/', views.remove_photo, name='remove_photo'),
    path('events/<int:event_id>/announcements/',
         views.event_announcements, name='announcements'),
    path('events/organizers/', views.organizer_events,
         name='organizer_events'),
    path('events/<int:event_id>/organizers/',
         views.event_organizers, name='organizers'),
    path('events/<int:event_id>/organizers/remove/',
         views.remove_organizer, name='remove_organizer'),
]
