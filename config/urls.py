"""URL configuration for the Otahque project."""
from allauth.account.decorators import secure_admin_login
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path
from django.views.generic import TemplateView

from api import pages as api_pages
from api import views as api_views
from audit import views as audit_views

from . import views

# Staff sign in through allauth's page, with its limits and
# two-factor sign-in; the admin's own form is never used.
# Since Chapter 59, admin.site is Otahque's own site
# (config/admin.py), which also asks for a second factor.
admin.site.login = secure_admin_login(admin.site.login)

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path('', include('accounts.urls')),
    path('accounts/', include('allauth.urls')),
    path('', include('events.urls')),
    path('', include('registrations.urls')),
    path('', include('integrations.urls')),
    path('api/v1/', include('api.urls')),
    path('developers/', api_views.developers,
         name='developers'),
    # Chapter 50: tokens that let programs act for you.
    path('accounts/tokens/', api_pages.tokens, name='tokens'),
    path('accounts/tokens/<int:token_id>/revoke/',
         api_pages.revoke_token, name='revoke_token'),
    path('media/<str:folder>/<str:name>', views.media,
         name='media'),
    # For crawlers, who are never signed in. The admin's
    # address is not listed: it would give it away.
    path('robots.txt', login_not_required(
        TemplateView.as_view(
            template_name='robots.txt',
            content_type='text/plain; charset=utf-8',
        )), name='robots_txt'),
    # Chapter 59: browsers' reports of what the CSP blocked.
    path('csp-report/', audit_views.csp_report,
         name='csp_report'),
]

# Chapter 57: the debug toolbar's pages, only when it is on.
if settings.DEBUG_TOOLBAR:
    from debug_toolbar.toolbar import debug_toolbar_urls
    urlpatterns += debug_toolbar_urls()

# The 500 page shows the request's reference (Chapter 39).
handler500 = 'config.views.server_error'
# Chapter 60: a request Django cannot trust, such as an
# unknown Host, gets Otahque's 400 page.
handler400 = 'config.views.bad_request'
