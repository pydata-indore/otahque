"""An event as structured data and as a calendar file (62).

Search engines read the JSON-LD block on a public event
page, and calendar apps read the .ics file. Neither ever
carries the meeting link: only members see that, on the
page (Event.meeting_link_for). Times carry their offsets.
"""

import json
from datetime import UTC
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils.safestring import mark_safe

from .models import Event

SCHEMA = 'https://schema.org/'
ATTENDANCE = {
    Event.Format.IN_PERSON:
        SCHEMA + 'OfflineEventAttendanceMode',
    Event.Format.ONLINE: SCHEMA + 'OnlineEventAttendanceMode',
    Event.Format.HYBRID: SCHEMA + 'MixedEventAttendanceMode',
}
STATUS = {
    Event.Status.PUBLISHED: 'https://schema.org/EventScheduled',
    Event.Status.CANCELLED: 'https://schema.org/EventCancelled',
}


def local_iso(moment, zone):
    """Return a time in the event's zone, with its offset."""
    return moment.astimezone(ZoneInfo(zone)).isoformat(
        timespec='minutes'
    )


def event_jsonld(event, url):
    """Return the schema.org Event, or None for a draft.

    Online events name the event's own page as the virtual
    location, never the meeting link.
    """
    if event.status not in STATUS:
        return None
    places = []
    if event.format != Event.Format.ONLINE:
        places.append(
            {
                '@type': 'Place',
                'name': event.location or event.title,
            }
        )
    if event.format != Event.Format.IN_PERSON:
        places.append({'@type': 'VirtualLocation', 'url': url})
    return {
        '@context': 'https://schema.org',
        '@type': 'Event',
        'name': event.title,
        'url': url,
        'description': event.description,
        'startDate': local_iso(event.starts_at, event.timezone),
        'endDate': local_iso(event.ends_at, event.timezone),
        'eventStatus': STATUS[event.status],
        'eventAttendanceMode': ATTENDANCE[event.format],
        'location': places,
    }


def jsonld_html(data):
    """Return JSON safe inside a script element.

    < > and & become \\u escapes, so no value can end the
    script element early. Quotes stay as JSON writes them.
    """
    text = json.dumps(data, ensure_ascii=False)
    for char, escape in (
        ('<', '\\u003c'),
        ('>', '\\u003e'),
        ('&', '\\u0026'),
    ):
        text = text.replace(char, escape)
    return mark_safe(text)


def event_url(event):
    """Return the page's address, in the active language."""
    return (
        settings.SITE_URL.rstrip('/') + event.get_absolute_url()
    )


def page_jsonld(event):
    """Return the JSON-LD script body for a page, or ''."""
    data = event_jsonld(event, event_url(event))
    return jsonld_html(data) if data else ''


def escape_text(text):
    """Escape a text value for an .ics line (RFC 5545 3.3.11)."""
    return (
        text.replace('\\', '\\\\')
        .replace(';', '\\;')
        .replace(',', '\\,')
        .replace('\r\n', '\n')
        .replace('\n', '\\n')
    )


def fold(line):
    """Fold a line at 75 octets; a fold starts with a space."""
    parts, current, size = [], '', 0
    for char in line:
        width = len(char.encode('utf-8'))
        if size + width > 75:
            parts.append(current)
            current, size = ' ', 1
        current += char
        size += width
    parts.append(current)
    return '\r\n'.join(parts)


def utc(moment):
    """Return a time as an .ics UTC stamp."""
    return moment.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')


def event_ics(event, url, meeting_url, now):
    """Return the event as an .ics calendar (RFC 5545), in UTC.

    meeting_url is '' for everyone but a member with a place,
    so a public file never carries the link.
    """
    host = urlsplit(settings.SITE_URL).netloc
    lines = [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        'PRODID:-//Otahque//Events//EN',
        'CALSCALE:GREGORIAN',
        'BEGIN:VEVENT',
        f'UID:event-{event.pk}@{host}',
        f'DTSTAMP:{utc(now)}',
        f'DTSTART:{utc(event.starts_at)}',
        f'DTEND:{utc(event.ends_at)}',
        f'SUMMARY:{escape_text(event.title)}',
        f'URL:{url}',
        (
            'STATUS:CANCELLED'
            if event.status == Event.Status.CANCELLED
            else 'STATUS:CONFIRMED'
        ),
    ]
    if event.location:
        lines.append(f'LOCATION:{escape_text(event.location)}')
    text = event.description
    if meeting_url:
        text = f'{text}\n\nJoin online: {meeting_url}'.strip()
    if text:
        lines.append(f'DESCRIPTION:{escape_text(text)}')
    lines += ['END:VEVENT', 'END:VCALENDAR']
    return '\r\n'.join(fold(line) for line in lines) + '\r\n'
