"""URL configuration for the Otahque project."""
from allauth.account.decorators import secure_admin_login
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import TemplateView

from api import pages as api_pages
from api import views as api_views
from audit import views as audit_views
from events.sitemaps import EventSitemap, PageSitemap

from . import views

# Staff sign in through allauth's page, with its limits and
# two-factor sign-in; the admin's own form is never used.
# Since Chapter 59, admin.site is Otahque's own site
# (config/admin.py), which also asks for a second factor.
admin.site.login = secure_admin_login(admin.site.login)

# Chapter 61: addresses for programs, staff, and files stay
# as they are, in no language.
urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    # Chapter 61: the language form posts here.
    path('language/', views.choose_language,
         name='set_language'),
    path('', include('integrations.urls')),
    # Chapter 62: the sitemap, which robots.txt names.
    path('sitemap.xml', login_not_required(sitemap),
         {'sitemaps': {'events': EventSitemap,
                       'pages': PageSitemap}},
         name='sitemap'),
    # Chapter 63: the container health check; no sign-in.
    path('ready/', views.ready, name='ready'),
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
            extra_context={'site_url':
                           settings.SITE_URL.rstrip('/')},
            content_type='text/plain; charset=utf-8',
        )), name='robots_txt'),
    # Chapter 59: browsers' reports of what the CSP blocked.
    path('csp-report/', audit_views.csp_report,
         name='csp_report'),
]

# Chapter 61: the pages members read, in each language.
# English keeps today's addresses; Hindi adds /hi/ in front.
urlpatterns += i18n_patterns(
    # Chapter 62: the page members land on after sign-in.
    path('dashboard/', views.dashboard,
         name='dashboard'),
    path('', include('accounts.urls')),
    path('accounts/', include('allauth.urls')),
    path('', include('events.urls')),
    path('', include('registrations.urls')),
    prefix_default_language=False,
)

# Chapter 57: the debug toolbar's pages, only when it is on.
if settings.DEBUG_TOOLBAR:
    from debug_toolbar.toolbar import debug_toolbar_urls
    urlpatterns += debug_toolbar_urls()

# The 500 page shows the request's reference (Chapter 39).
handler500 = 'config.views.server_error'
# Chapter 60: a request Django cannot trust, such as an
# unknown Host, gets Otahque's 400 page.
handler400 = 'config.views.bad_request'
