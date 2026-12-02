"""Which time zone to show a viewer, and times in it."""
from zoneinfo import ZoneInfo, available_timezones

from django.utils import timezone

from .models import Profile

# The cookie site.js writes with the browser's time zone.
COOKIE = 'otahque_tz'
KNOWN = frozenset(available_timezones())
UTC = ZoneInfo('UTC')


def resolve_timezone(request):
    """Return the zone to show times in.

    The member's profile, then the browser's cookie,
    then UTC. A zone tzdata does not know is skipped, so a
    bad saved value cannot break every page.
    """
    user = request.user
    if user.is_authenticated:
        saved = saved_zones(user).first()
        if saved in KNOWN:
            return ZoneInfo(saved)
    return cookie_zone(request)


async def aresolve_timezone(request):
    """Return the same zone, from async code (Chapter 53).

    auser() and afirst() wait for the database without
    holding the event loop.
    """
    user = await request.auser()
    if user.is_authenticated:
        saved = await saved_zones(user).afirst()
        if saved in KNOWN:
            return ZoneInfo(saved)
    return cookie_zone(request)


def saved_zones(user):
    """Return a query for the zone in user's profile."""
    return Profile.objects.filter(
        user=user
    ).values_list('timezone', flat=True)


def cookie_zone(request):
    """Return the browser cookie's zone, or UTC."""
    name = request.COOKIES.get(COOKIE, '')
    if name in KNOWN:
        return ZoneInfo(name)
    return UTC


def to_user_time(value, request):
    """Return value, an aware datetime, in the viewer's zone."""
    zone = resolve_timezone(request)
    return timezone.localtime(value, zone)
