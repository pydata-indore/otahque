"""Addresses of the Webhooks page (Chapter 52)."""
from django.urls import path

from . import views

app_name = 'integrations'

urlpatterns = [
    path('webhooks/', views.endpoints, name='endpoints'),
    path('webhooks/<int:endpoint_id>/', views.endpoint,
         name='endpoint'),
    path('webhooks/<int:endpoint_id>/rotate/', views.rotate,
         name='rotate'),
    path('webhooks/<int:endpoint_id>/switch/', views.switch,
         name='switch'),
    path('webhooks/<int:endpoint_id>/test/', views.send_test,
         name='test'),
]
