"""Create the bucket on the local object store (Chapter 64).

The local store starts empty each time it runs, so the stack
calls this before it serves pictures. It refuses to run unless
an endpoint is set: a real cloud bucket is made in the console,
never by this command.
"""

from botocore.exceptions import ClientError
from django.conf import settings
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    """Create the bucket, only on a store of our own."""

    help = 'Create the media bucket on a local endpoint.'

    def handle(self, *args, **options):
        """Create the bucket unless it is there."""
        if not getattr(settings, 'MEDIA_OBJECT_STORAGE', False):
            raise CommandError(
                'Object storage is off: set DJANGO_S3_BUCKET.'
            )
        if not settings.AWS_S3_ENDPOINT_URL:
            raise CommandError(
                'No local endpoint is set: this command only '
                'creates buckets on a local store.'
            )
        client = default_storage.connection.meta.client
        bucket = settings.AWS_STORAGE_BUCKET_NAME
        try:
            client.head_bucket(Bucket=bucket)
        except ClientError:
            client.create_bucket(Bucket=bucket)
            self.stdout.write(f'Created bucket {bucket}.')
        else:
            self.stdout.write(f'Bucket {bucket} already exists.')
