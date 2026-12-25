"""Copy uploaded pictures into the bucket (Chapter 64).

Run once after the bucket is switched on. Files already in the
bucket are kept as they are, so running it again is safe.
"""

import os

from django.conf import settings
from django.core.files import File
from django.core.files.storage import (
    FileSystemStorage,
    default_storage,
)
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    """Copy each picture the bucket does not have."""

    help = (
        'Copy pictures from MEDIA_ROOT into the bucket that '
        'default storage uses. Existing objects are kept.'
    )

    def add_arguments(self, parser):
        """Add --dry-run."""
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Count what would be copied; copy nothing.',
        )

    def handle(self, *args, **options):
        """Copy the pictures, and say how many."""
        if not getattr(settings, 'MEDIA_OBJECT_STORAGE', False):
            raise CommandError(
                'Object storage is off: set DJANGO_S3_BUCKET.'
            )
        source = FileSystemStorage(location=settings.MEDIA_ROOT)
        copied = kept = 0
        for name in self.names(settings.MEDIA_ROOT):
            if default_storage.exists(name):
                kept += 1
                continue
            if not options['dry_run']:
                with source.open(name) as handle:
                    default_storage.save(name, File(handle))
            copied += 1
        verb = 'Would copy' if options['dry_run'] else 'Copied'
        self.stdout.write(
            f'{verb} {copied} picture(s); {kept} already in the '
            'bucket.'
        )

    def names(self, root):
        """Yield each file's name below root, with slashes."""
        for folder, _subfolders, files in os.walk(root):
            for file_name in files:
                path = os.path.join(folder, file_name)
                name = os.path.relpath(path, root)
                yield name.replace(os.sep, '/')
