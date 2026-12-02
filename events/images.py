"""The checks every uploaded picture passes (Chapter 42)."""

# Covers, members' photos, and gallery photos all come here.
# A picture is a file from a stranger's computer, so Otahque
# keeps only a new copy that it made itself.

import io
import uuid
import warnings

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
LONGEST_SIDE = 1600
# Decoded, 25 megapixels take about 100 MB; Pillow's own
# warning comes only at about 89 megapixels.
MAX_PIXELS = 25_000_000
FORMATS = {'JPEG', 'PNG', 'WEBP'}
NOT_A_PICTURE = 'Choose a JPEG, PNG, or WebP picture.'
TOO_LARGE = 'Choose a picture of 5 MB or less.'
TOO_MANY_PIXELS = ('This picture has too many pixels. Choose '
                   'one of at most 25 megapixels.')


def opened(upload):
    """Open the picture, reading only its header.

    Pillow warns, but does not refuse, between its pixel
    limit (Image.MAX_IMAGE_PIXELS) and twice that limit;
    Otahque refuses both, before any pixel is decoded.
    """
    with warnings.catch_warnings():
        warnings.simplefilter(
            'error', Image.DecompressionBombWarning
        )
        try:
            image = Image.open(upload)
        except (Image.DecompressionBombWarning,
                Image.DecompressionBombError):
            raise ValidationError(TOO_MANY_PIXELS) from None
        except (UnidentifiedImageError, OSError):
            raise ValidationError(NOT_A_PICTURE) from None
    # The size comes from the header: nothing is decoded yet.
    if image.width * image.height > MAX_PIXELS:
        raise ValidationError(TOO_MANY_PIXELS)
    return image


def cleaned_image(upload):
    """Return a safe copy of an uploaded picture.

    Raise ValidationError if it is too large, has too many
    pixels, or is not a JPEG, PNG, or WebP picture. The copy
    is turned the right way up, at most LONGEST_SIDE pixels
    wide and high, and has no metadata (no GPS position).
    """
    if upload.size > MAX_BYTES:
        raise ValidationError(TOO_LARGE)
    image = opened(upload)
    if image.format not in FORMATS:
        raise ValidationError(NOT_A_PICTURE)
    try:
        image.verify()
        upload.seek(0)
        image = Image.open(upload)
        image = ImageOps.exif_transpose(image)
        image.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    except (OSError, SyntaxError, ValueError):
        raise ValidationError(NOT_A_PICTURE) from None
    return encoded(image)


def encoded(image):
    """Save image again: PNG if it is see-through, else JPEG.

    Only the pixels are written, so no metadata survives.
    """
    buffer = io.BytesIO()
    if image.mode in ('RGBA', 'LA', 'P'):
        image.convert('RGBA').save(buffer, 'PNG')
        extension = 'png'
    else:
        image.convert('RGB').save(buffer, 'JPEG', quality=85)
        extension = 'jpg'
    return ContentFile(buffer.getvalue(),
                       name=f'picture.{extension}')


def stored_name(folder, filename):
    """Return a random name in folder, keeping the extension.

    The member's own file name is never used: it may hold
    their name, or characters a file system dislikes.
    """
    extension = filename.rsplit('.', 1)[-1].lower()
    return f'{folder}/{uuid.uuid4().hex}.{extension}'


def cover_name(instance, filename):
    """Name an event's cover file."""
    return stored_name('covers', filename)


def photo_name(instance, filename):
    """Name a member's photo file."""
    return stored_name('photos', filename)


def gallery_name(instance, filename):
    """Name a gallery photo file."""
    return stored_name('gallery', filename)


def delete_later(field_file):
    """Delete a stored file once the transaction commits.

    If the transaction is rolled back, the file stays, and
    the row that still names it keeps working.
    """
    name, storage = field_file.name, field_file.storage
    if name:
        transaction.on_commit(lambda: storage.delete(name))


def replace(instance, field, content):
    """Store content in field, or clear it if content is None.

    The old file is deleted after the save commits. Its
    name is read again under the row's lock: another
    request may have replaced it meanwhile.
    """
    with transaction.atomic():
        saved = type(instance).objects.select_for_update(
        ).get(pk=instance.pk)
        delete_later(getattr(saved, field))
        setattr(instance, field, content or '')
        instance.save(update_fields=[field])
