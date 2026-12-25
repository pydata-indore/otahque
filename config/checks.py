"""Otahque's own system checks (Chapter 40)."""
# Django runs every registered check before runserver,
# migrate, and the tests, and on manage.py check. Checks
# registered with deploy=True run only on check --deploy,
# the command a release runs (Chapter 64): they describe
# production settings, which a laptop and the tests do
# not have.
from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache.backends.db import DatabaseCache
from django.core.checks import Error, Tags, Warning, register
from django.db import DatabaseError, connections
from django.utils.module_loading import import_string

# Django's own default, from django/conf/global_settings.py.
DJANGO_FROM_EMAIL = 'webmaster@localhost'
# Otahque's own default for SITE_URL (Chapter 43).
LOCAL_SITE_URL = 'http://127.0.0.1:8000'
# DRF's HTML pages for each API address (Chapter 49).
BROWSABLE = 'rest_framework.renderers.BrowsableAPIRenderer'


@register('otahque')
def check_time_zone(app_configs, **kwargs):
    """Require aware times, shown in UTC by default."""
    if settings.USE_TZ and settings.TIME_ZONE == 'UTC':
        return []
    return [Error(
        'Otahque stores and, by default, shows times in UTC.',
        hint="Set USE_TZ = True and TIME_ZONE = 'UTC'; each "
             'member chooses their own zone (Chapter 28).',
        id='otahque.E001',
    )]


@register('otahque', deploy=True)
def check_admin_url(app_configs, **kwargs):
    """Warn when the admin is at the address everyone tries."""
    if settings.ADMIN_URL != 'admin/':
        return []
    return [Warning(
        'The admin is at /admin/, the first address an '
        'attacker tries.',
        hint='Set DJANGO_ADMIN_URL to a path that is hard to '
             'guess (Chapter 23).',
        id='otahque.W002',
    )]


@register('otahque', deploy=True)
def check_from_email(app_configs, **kwargs):
    """Warn when emails would come from Django's default."""
    if settings.DEFAULT_FROM_EMAIL != DJANGO_FROM_EMAIL:
        return []
    return [Warning(
        f'Emails would be sent from {DJANGO_FROM_EMAIL}, '
        'which nobody reads.',
        hint='Set DJANGO_FROM_EMAIL to an address members can '
             'reply to.',
        id='otahque.W003',
    )]


@register('otahque', deploy=True)
def check_site_url(app_configs, **kwargs):
    """Warn when links in emails would point to a laptop."""
    if settings.SITE_URL != LOCAL_SITE_URL:
        return []
    return [Warning(
        f'Links in emails would point to {LOCAL_SITE_URL}.',
        hint='Set DJANGO_SITE_URL to the address members '
             'use, such as https://otahque.tech.',
        id='otahque.W004',
    )]


@register('otahque', deploy=True)
def check_browsable_api(app_configs, **kwargs):
    """Warn when DRF's browsable pages are on in production."""
    renderers = settings.REST_FRAMEWORK.get(
        'DEFAULT_RENDERER_CLASSES', [])
    if settings.DEBUG or BROWSABLE not in renderers:
        return []
    return [Warning(
        "DRF's browsable API is on.",
        hint='It shows a form for every address; keep it for '
             'development (config/settings/base.py, '
             'Chapter 49).',
        id='otahque.W005',
    )]


@register(Tags.database, deploy=True)
def check_site_row(app_configs, databases=None, **kwargs):
    """Warn when the Site row and SITE_URL disagree (62).

    migrate sets the row from SITE_URL, so a disagreement
    means someone changed the row by hand, or the row was
    never synced. It reads the database, so it runs only
    when a database is named, as the other database checks
    do: check --deploy --database default, which a release
    runs. With no table yet, it stays quiet.
    """
    from django.contrib.sites.models import Site
    from config.sites import site_domain
    if not databases:
        return []
    expected = site_domain()
    warnings = []
    for alias in databases:
        try:
            domain = (Site.objects.using(alias)
                      .filter(pk=settings.SITE_ID)
                      .values_list('domain', flat=True).first())
        except DatabaseError:
            continue  # not migrated yet
        if domain not in (None, expected):
            warnings.append(Warning(
                f"The Site row says '{domain}', not "
                f"'{expected}' from SITE_URL.",
                hint='Run: python manage.py migrate, which sets '
                     'the row from SITE_URL (Chapter 62).',
                id='otahque.W008',
            ))
    return warnings


@register(Tags.database)
def check_cache_tables(app_configs, databases=None,
                       **kwargs):
    """Require a table for each database cache (Chapter 58).

    Database checks run only when asked to look at a
    database: manage.py check --database default, and
    migrate, which a release runs. A missing table would
    otherwise be found by the first member who signs in.
    It has only the database tag: check --tag otahque,
    which needs no database, leaves it out.
    """
    if not databases:
        return []
    errors = []
    for alias in databases:
        tables = connections[alias].introspection.table_names()
        for name, cache in settings.CACHES.items():
            backend = import_string(cache['BACKEND'])
            if (issubclass(backend, DatabaseCache)
                    and cache['LOCATION'] not in tables):
                errors.append(Error(
                    f"Cache '{name}' has no table "
                    f"{cache['LOCATION']}.",
                    hint='Run: python manage.py '
                         'createcachetable',
                    id='otahque.E006',
                ))
    return errors


@register(Tags.database)
def check_staff_emails(app_configs, databases=None,
                       **kwargs):
    """Warn about staff without a verified email (59).

    allauth sets up an authenticator only for a verified
    address, and the admin needs one. createsuperuser
    makes no email row, so its accounts start here.
    """
    if not databases:
        return []
    warnings = []
    for alias in databases:
        tables = connections[alias].introspection.table_names()
        if EmailAddress._meta.db_table not in tables:
            continue  # not migrated yet
        staff = get_user_model().objects.using(alias).filter(
            is_staff=True, is_active=True,
        ).exclude(emailaddress__verified=True)
        for user in staff.order_by('email'):
            warnings.append(Warning(
                f'Staff member {user.email} has no verified '
                'email address, so cannot use the admin.',
                hint='Run: python manage.py '
                     f'verify_staff_email {user.email}',
                id='otahque.W007',
            ))
    return warnings
