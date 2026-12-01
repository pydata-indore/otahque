"""Otahque's emails to members (Chapter 43).

One function per message. Each sends one email to each
member, so nobody sees another member's address, and is
called with after_commit(), once the change it describes
has really been saved.
"""
import logging
import smtplib
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

log = logging.getLogger('otahque.email')

# The event fields whose change members are told about.
TOLD = ['starts_at', 'ends_at', 'timezone', 'location']


def after_commit(function, *args):
    """Call function(*args) once the transaction commits."""
    transaction.on_commit(lambda: function(*args))


def send(member, subject, lines, path):
    """Send one message to member; return whether it went.

    lines are the message's paragraphs; path is the page
    its link opens. A failure is logged with the member's
    id, not their address, and undoes nothing: the place,
    change, or announcement stands.
    """
    context = {
        'member': member, 'lines': lines,
        'link': settings.SITE_URL + path,
        'site_name': settings.SITE_NAME,
    }
    text = render_to_string('emails/message.txt', context)
    html = render_to_string('emails/message.html', context)
    message = EmailMultiAlternatives(
        f'[{settings.SITE_NAME}] {subject}', text,
        to=[member.email],
    )
    message.attach_alternative(html, 'text/html')
    try:
        message.send()
    except (smtplib.SMTPException, OSError):
        log.exception('email not sent to member %s: %s',
                      member.pk, subject)
        return False
    return True


def when(event):
    """Return the start, in the event's own zone."""
    start = event.starts_at.astimezone(
        ZoneInfo(event.timezone)
    )
    return f'{start:%A %d %B %Y, %H:%M} {start.tzname()}'


def place_confirmed(registration):
    """Tell a member they have a place."""
    event = registration.event
    send(registration.member, f'You have a place: {event}', [
        f'You have a place at {event}, {when(event)}, '
        f'at {event.location}.',
        'If you cannot come, cancel your place on the '
        'event page, so someone else can have it.',
    ], event.get_absolute_url())


def place_cancelled(registration):
    """Tell a member their place is cancelled."""
    event = registration.event
    send(registration.member, f'Place cancelled: {event}', [
        f'Your place at {event} is cancelled.',
        'If that was a mistake, register again while places '
        'are left.',
    ], event.get_absolute_url())


def event_changed(event, fields):
    """Tell every holder that the time or place changed."""
    lines = [
        f'{event} has changed. It now starts {when(event)}, '
        f'at {event.location}.',
        'Your place is kept. If you can no longer come, '
        'cancel it on the event page.',
    ]
    for member in event.holders():
        send(member, f'Changed: {event}', lines,
             event.get_absolute_url())


def event_cancelled(event):
    """Tell every holder that the event is off."""
    lines = [f'{event}, on {when(event)}, is cancelled. '
             'The organizers are sorry.']
    for member in event.holders():
        send(member, f'Cancelled: {event}', lines,
             event.get_absolute_url())


def announced(announcement):
    """Send an announcement to each holder who wants them."""
    event = announcement.event
    lines = announcement.body.splitlines() + [
        f'From the organizers of {event}. You can stop '
        'announcements on your profile page.',
    ]
    for member in event.announcement_recipients():
        send(member, f'From the organizers: {event}', lines,
             event.get_absolute_url())
