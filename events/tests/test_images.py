"""The checks every uploaded picture passes (Chapter 42)."""
import io
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from config.helpers import bomb, picture
from events.images import (
    NOT_A_PICTURE, TOO_LARGE, TOO_MANY_PIXELS, cleaned_image,
)

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'


def refusal(upload):
    """Return the message cleaned_image() refuses with."""
    try:
        cleaned_image(upload)
    except ValidationError as error:
        return error.messages[0]
    return None


def reopened(content):
    """Open Otahque's copy as a picture again."""
    return Image.open(io.BytesIO(content.read()))


class RefusedTests(SimpleTestCase):
    """Files that are not safe pictures are refused."""

    def test_text_named_like_a_picture(self):
        upload = SimpleUploadedFile('photo.jpg', b'not one')
        self.assertEqual(refusal(upload), NOT_A_PICTURE)

    def test_an_svg_drawing(self):
        upload = SimpleUploadedFile('logo.svg', SVG)
        self.assertEqual(refusal(upload), NOT_A_PICTURE)

    def test_a_format_not_allowed(self):
        upload = picture('photo.gif', kind='GIF', mode='P')
        self.assertEqual(refusal(upload), NOT_A_PICTURE)

    def test_more_than_5_mb(self):
        upload = SimpleUploadedFile(
            'photo.jpg', b'0' * (5 * 1024 * 1024 + 1)
        )
        self.assertEqual(refusal(upload), TOO_LARGE)

    def test_a_decompression_bomb(self):
        self.assertEqual(refusal(bomb()), TOO_MANY_PIXELS)


class CopyTests(SimpleTestCase):
    """What Otahque keeps is a new copy it made."""

    def test_more_pixels_than_otahque_allows(self):
        # Under Pillow's limit, but still too many to decode.
        with mock.patch('events.images.MAX_PIXELS', 100):
            upload = picture(size=(20, 20))
            self.assertEqual(refusal(upload), TOO_MANY_PIXELS)

    def test_location_data_is_removed(self):
        exif = Image.Exif()
        exif[0x010F] = 'Phone maker'
        exif[0x8825] = {1: 'N', 2: (53.0, 48.0, 1.0)}
        upload = picture(exif=exif)
        self.assertIn(0x8825, Image.open(upload).getexif())
        upload.seek(0)
        copy = reopened(cleaned_image(upload))
        self.assertEqual(len(copy.getexif()), 0)

    def test_a_large_picture_is_made_smaller(self):
        upload = picture(size=(4000, 3000))
        copy = reopened(cleaned_image(upload))
        self.assertEqual(copy.size, (1600, 1200))

    def test_a_sideways_phone_photo_is_turned(self):
        exif = Image.Exif()
        exif[0x0112] = 6
        copy = reopened(cleaned_image(picture(exif=exif)))
        self.assertEqual(copy.size, (600, 800))

    def test_a_see_through_png_stays_png(self):
        upload = picture('logo.png', kind='PNG', mode='RGBA')
        content = cleaned_image(upload)
        self.assertEqual(content.name, 'picture.png')
        self.assertEqual(reopened(content).format, 'PNG')
