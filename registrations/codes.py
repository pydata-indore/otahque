"""Check-in codes as QR pictures (Chapter 46)."""
import qrcode
from django.utils.safestring import mark_safe
from qrcode.image.svg import SvgPathImage


def qr_svg(text):
    """Return text as a QR code: an <svg> for the page.

    One path, no style element, so it obeys the page's
    security policy (Chapter 59) and scales with CSS. The
    text is an address Otahque made, so it is safe.
    """
    image = qrcode.make(text, image_factory=SvgPathImage,
                        border=2)
    return mark_safe(image.to_string(encoding='unicode'))
