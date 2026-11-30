"""Addresses of the events app's pages."""
from django.urls import path

from . import views

app_name = 'events'

urlpatterns = [
    path('', views.home, name='home'),
    path('events/', views.event_list, name='list'),
    path('events/new/', views.event_create,
         name='create'),
    path('events/manage/', views.event_manage,
         name='manage'),
    path('events/<int:event_id>/', views.event_detail,
         name='detail'),
    path('events/<int:event_id>/edit/', views.event_edit,
         name='edit'),
    path('events/<int:event_id>/publish/',
         views.event_publish, name='publish'),
    path('events/<int:event_id>/cancel/',
         views.event_cancel, name='cancel'),
    path('events/<int:event_id>/delete/',
         views.event_delete, name='delete'),
    path('events/<int:event_id>/copy/', views.event_copy,
         name='copy'),
]
