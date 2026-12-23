"""Otahque's settings for Django's own apps (Chapter 59)."""
from django.contrib.admin.apps import AdminConfig


class OtahqueAdminConfig(AdminConfig):
    """The admin app, with Otahque's site as admin.site.

    Every app's @admin.register then registers its pages
    on Otahque's site, Django's own Group page included.
    """

    default_site = 'config.admin.OtahqueAdminSite'
