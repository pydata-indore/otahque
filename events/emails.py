"""Otahque's emails to members (Chapters 43, 44, and 46)."""

# One function per message. Each queues one email to each
# member, so nobody sees another member's address. Since
# Chapter 44 the functions are called inside the change's
# transaction: they write Delivery rows, and a task sends
# each one after commit (events/tasks.py).

import logging
import smtplib
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

from . import tasks
from .models import start_stamp

log = logging.getLogger('otahque.email')

# The event fields whose change members are told about.
TOLD = ['starts_at', 'ends_at', 'timezone', 'location',
        'format']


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
    except (smtplib.SMTPException, OSError) as error:
        # Only the error's type: its text, such as a refused
        # recipient's, can hold the address.
        log.error('email not sent to member %s: %s (%s)',
                  member.pk, subject, type(error).__name__)
        return False
    return True


def when(event):
    """Return the start, in the event's own zone."""
    start = event.starts_at.astimezone(
        ZoneInfo(event.timezone)
    )
    return f'{start:%A %d %B %Y, %H:%M} {start.tzname()}'


def place_confirmed(registration):
    """Queue the email that tells a member they have a place."""
    event = registration.event
    tasks.queue(
        registration.member, event, 'confirmed', registration.pk,
        f'You have a place: {event}', [
            f'You have a place at {event}, {when(event)}, '
            f'at {event.location}.',
            'If you cannot come, cancel your place on the '
            'event page, so someone else can have it.',
        ])


def place_cancelled(registration):
    """Queue the email that confirms a cancelled place."""
    event = registration.event
    tasks.queue(
        registration.member, event, 'cancelled', registration.pk,
        f'Place cancelled: {event}', [
            f'Your place at {event} is cancelled.',
            'If that was a mistake, register again while '
            'places are left.',
        ])


def event_changed(event, fields):
    """Queue an email to every holder: the event changed.

    When, where, or how they take part (the format) moved.
    Each saved version of the event is its own email, so a
    second change is told too.
    """
    lines = [
        f'{event} has changed. It now starts {when(event)}, '
        f'at {event.location}.',
        'Your place is kept. If you can no longer come, '
        'cancel it on the event page.',
    ]
    if 'format' in fields:
        # In person, online, or hybrid: said in words.
        way = event.get_format_display().lower()
        lines.insert(1, f'It is now {way}.')
    for member in event.holders():
        tasks.queue(member, event, 'changed',
                    f'{event.pk}v{event.version}',
                    f'Changed: {event}', lines, needs='place')


def event_cancelled(event):
    """Queue an email to every holder: the event is off."""
    lines = [f'{event}, on {when(event)}, is cancelled. '
             'The organizers are sorry.']
    for member in event.holders():
        tasks.queue(member, event, 'event_cancelled', event.pk,
                    f'Cancelled: {event}', lines)


def announced(announcement):
    """Queue an announcement for each holder who wants them."""
    event = announcement.event
    lines = announcement.body.splitlines() + [
        f'From the organizers of {event}. You can stop '
        'announcements on your profile page.',
    ]
    for member in event.announcement_recipients():
        tasks.queue(member, event, 'announcement',
                    announcement.pk,
                    f'From the organizers: {event}', lines,
                    needs='place', announcement=announcement)


def place_from_waitlist(registration):
    """Queue the email that a waiting member has a place (46)."""
    event = registration.event
    tasks.queue(
        registration.member, event, 'promoted', registration.pk,
        f'A place came up: {event}', [
            f'A place came up at {event}, {when(event)}, at '
            f'{event.location}, and it is yours.',
            'If you cannot come, cancel it on the event page, '
            'so the next person waiting can have it.',
        ], needs='place')


def waitlist_skipped(entry):
    """Queue the email that a waiting member was passed over."""
    event = entry.event
    tasks.queue(
        entry.member, event, 'skipped', entry.pk,
        f'Answer to keep your turn: {event}', [
            f'A place came up at {event}, but the event now '
            'asks something you have not answered, so it went '
            'to the next person waiting.',
            'Answer on the event page to keep your turn.',
        ], needs='waiting')


def waitlist_closed(entry):
    """Queue the email that the waitlist ended with no place."""
    event = entry.event
    tasks.queue(
        entry.member, event, 'waitlist_closed', entry.pk,
        f'No place came up: {event}', [
            f'The waitlist for {event} has closed, and no '
            'place came up for you.',
            'Registration has ended or the event was '
            'cancelled. Thank you for waiting.',
        ])


# How each reminder speaks of the time left (Chapter 44).
LEFT = {168: 'in a week', 24: 'tomorrow', 2: 'in two hours'}


def reminder(event, member, hours):
    """Queue a reminder; return (delivery, whether new).

    Its key holds the start it was written for: if the event
    moves, it is skipped, and a reminder with the new time
    is queued when that one is due.
    """
    return tasks.queue(
        member, event, 'reminder',
        f'{event.pk}h{hours}@{start_stamp(event)}',
        *reminder_text(event, hours), needs='reminder')


def reminder_text(event, hours):
    """Return a reminder's subject and lines.

    Written again when it is sent, so a place or time zone
    changed meanwhile is the one members read.
    """
    return (f'Reminder: {event} is {LEFT[hours]}', [
        f'{event} starts {when(event)}, at '
        f'{event.location}.',
        'If you cannot come, cancel your place, so '
        'someone else can have it.',
    ])
