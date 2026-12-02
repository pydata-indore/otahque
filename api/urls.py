"""Addresses of the API, under /api/v1/ (Chapters 47, 48)."""
from django.urls import path

from . import views

app_name = 'api'

urlpatterns = [
    path('events/', views.event_list, name='event_list'),
    path('events/<int:event_id>/', views.event_detail,
         name='event_detail'),
    path('my/events/', views.MyEventCreate.as_view(),
         name='my_events'),
    path('my/events/<int:event_id>/',
         views.MyEventDetail.as_view(), name='my_event'),
    path('openapi.yaml', views.openapi, name='openapi'),
    # Last: anything else under /api/v1/ is a 404 in JSON,
    # never the site's HTML page.
    path('<path:rest>', views.not_found, name='not_found'),
]
