"""Delete stored pictures that no row names (Chapter 42)."""
# A file can be left behind when a save fails after the file
# was written, or when a row is deleted outside Otahque's own
# code, such as in the admin. Files newer than an hour are
# kept, because their row may not be saved yet.
from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Profile
from events.models import Event, EventPhoto

FOLDERS = ['covers', 'gallery', 'photos']


def named_files():
    """Return the names of every file a row points to."""
    names = set(Event.objects.values_list('cover', flat=True))
    names |= set(EventPhoto.objects.values_list('image',
                                                flat=True))
    names |= set(Profile.objects.values_list('photo',
                                             flat=True))
    return names


def strays(older_than):
    """Yield stored files no row names, older than the time."""
    named = named_files()
    for folder in FOLDERS:
        if not default_storage.exists(folder):
            continue
        for file in default_storage.listdir(folder)[1]:
            name = f'{folder}/{file}'
            changed = default_storage.get_modified_time(name)
            if name not in named and changed < older_than:
                yield name


class Command(BaseCommand):
    """List or delete stored files that no row names."""

    help = 'Delete stored pictures that no row names.'

    def add_arguments(self, parser):
        """Declare --dry-run."""
        parser.add_argument(
            '--dry-run', action='store_true',
            help='List the files, and delete nothing.',
        )

    def handle(self, *args, dry_run=False, **options):
        """List or delete each stray, then count them."""
        hour_ago = timezone.now() - timedelta(hours=1)
        found = list(strays(hour_ago))
        for name in found:
            self.stdout.write(name)
            if not dry_run:
                default_storage.delete(name)
        verb = 'Would delete' if dry_run else 'Deleted'
        self.stdout.write(f'{verb} {len(found)} files.')
