"""Otahque's settings for Django's own apps (Chapter 59)."""
from django.apps import apps
from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.db.models.signals import post_migrate


class OtahqueAdminConfig(AdminConfig):
    """The admin app, with Otahque's site as admin.site.

    Every app's @admin.register then registers its pages
    on Otahque's site, Django's own Group page included.
    """

    default_site = 'config.admin.OtahqueAdminSite'

    def ready(self):
        """Replace the Sites page with a read-only one (62).

        super().ready() first: it imports every app's admin
        module, which registers Django's own SiteAdmin. The
        Site row follows SITE_URL, so staff only look at it.
        """
        super().ready()
        # Imported here: the Site model needs the app registry.
        from django.contrib.sites.models import Site
        from config.admin import ReadOnlySiteAdmin
        from config.sites import sync_site
        if admin.site.is_registered(Site):
            admin.site.unregister(Site)
        admin.site.register(Site, ReadOnlySiteAdmin)
        post_migrate.connect(
            sync_site,
            sender=apps.get_app_config('sites'),
            dispatch_uid='otahque_sync_site',
        )
