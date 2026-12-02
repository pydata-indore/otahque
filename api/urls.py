"""Addresses of the API, under /api/v1/ (Chapters 47 to 49)."""
from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

app_name = 'api'
# Chapter 49: the router gives the viewset's actions their
# addresses: my/events/, my/events/{id}/, and .../publish/
# and .../cancel/ for the two @action methods.
router = SimpleRouter()
router.register('my/events', views.MyEventViewSet,
                basename='my_event')

urlpatterns = [
    path('events/', views.event_list, name='event_list'),
    path('events/<int:event_id>/', views.event_detail,
         name='event_detail'),
    *router.urls,
    path('openapi.yaml', views.openapi, name='openapi'),
    # Last: anything else under /api/v1/ is a 404 in JSON,
    # never the site's HTML page.
    path('<path:rest>', views.not_found, name='not_found'),
]
