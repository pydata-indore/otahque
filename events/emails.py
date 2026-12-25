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
from django.utils import dateformat, translation
from django.utils.translation import gettext as _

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
    """Return the start, in the event's own zone.

    Chapter 61: Django's date format, not Python's, so the
    day and month are written in the active language.
    """
    start = event.starts_at.astimezone(
        ZoneInfo(event.timezone)
    )
    return (dateformat.format(start, 'l d F Y, H:i')
            + f' {start.tzname()}')


def language_of(member):
    """Return the language member reads emails in (61).

    Chosen on the profile; English without one.
    """
    profile = getattr(member, 'profile', None)
    if profile is None:
        return settings.LANGUAGE_CODE
    return profile.language


def queue_for(member, event, kind, about, write, **extra):
    """Queue write()'s subject and lines for member.

    Chapter 61: write() runs in the member's language, so
    its words, its dates, and the link are all in it.
    """
    with translation.override(language_of(member)):
        subject, lines = write()
        return tasks.queue(member, event, kind, about,
                           subject, lines, **extra)


def facts(event):
    """Return the names an email's sentences fill in."""
    return {'event': event, 'when': when(event),
            'where': event.location}


def place_confirmed(registration):
    """Queue the email that tells a member they have a place."""
    event = registration.event

    def write():
        f = facts(event)
        return _('You have a place: %(event)s') % f, [
            _('You have a place at %(event)s, %(when)s, '
              'at %(where)s.') % f,
            _('If you cannot come, cancel your place on '
              'the event page, so someone else can have '
              'it.'),
        ]

    queue_for(registration.member, event, 'confirmed',
              registration.pk, write)


def place_cancelled(registration):
    """Queue the email that confirms a cancelled place."""
    event = registration.event

    def write():
        f = facts(event)
        return _('Place cancelled: %(event)s') % f, [
            _('Your place at %(event)s is cancelled.') % f,
            _('If that was a mistake, register again while '
              'places are left.'),
        ]

    queue_for(registration.member, event, 'cancelled',
              registration.pk, write)


def event_changed(event, fields):
    """Queue an email to every holder: the event changed.

    When, where, or how they take part (the format) moved.
    Each saved version of the event is its own email, so a
    second change is told too.
    """
    def write():
        f = facts(event)
        lines = [
            _('%(event)s has changed. It now starts '
              '%(when)s, at %(where)s.') % f,
            _('Your place is kept. If you can no longer '
              'come, cancel it on the event page.'),
        ]
        if 'format' in fields:
            # In person, online, or hybrid: said in words.
            way = str(event.get_format_display()).lower()
            lines.insert(1, _('It is now %(way)s.')
                         % {'way': way})
        return _('Changed: %(event)s') % f, lines

    for member in event.holders():
        queue_for(member, event, 'changed',
                  f'{event.pk}v{event.version}', write,
                  needs='place')


def event_cancelled(event):
    """Queue an email to every holder: the event is off."""
    def write():
        f = facts(event)
        return _('Cancelled: %(event)s') % f, [
            _('%(event)s, on %(when)s, is cancelled. The '
              'organizers are sorry.') % f,
        ]

    for member in event.holders():
        queue_for(member, event, 'event_cancelled',
                  event.pk, write)


def announced(announcement):
    """Queue an announcement for each holder who wants them.

    The organizers' words are sent as they wrote them; only
    Otahque's own line is translated.
    """
    event = announcement.event

    def write():
        f = facts(event)
        return _('From the organizers: %(event)s') % f, (
            announcement.body.splitlines() + [
                _('From the organizers of %(event)s. You can '
                  'stop announcements on your profile '
                  'page.') % f,
            ])

    for member in event.announcement_recipients():
        queue_for(member, event, 'announcement',
                  announcement.pk, write, needs='place',
                  announcement=announcement)


def place_from_waitlist(registration):
    """Queue the email that a waiting member has a place (46)."""
    event = registration.event

    def write():
        f = facts(event)
        return _('A place came up: %(event)s') % f, [
            _('A place came up at %(event)s, %(when)s, at '
              '%(where)s, and it is yours.') % f,
            _('If you cannot come, cancel it on the event '
              'page, so the next person waiting can have '
              'it.'),
        ]

    queue_for(registration.member, event, 'promoted',
              registration.pk, write, needs='place')


def waitlist_skipped(entry):
    """Queue the email that a waiting member was passed over."""
    event = entry.event

    def write():
        f = facts(event)
        return _('Answer to keep your turn: %(event)s') % f, [
            _('A place came up at %(event)s, but the event '
              'now asks something you have not answered, so '
              'it went to the next person waiting.') % f,
            _('Answer on the event page to keep your turn.'),
        ]

    queue_for(entry.member, event, 'skipped', entry.pk, write,
              needs='waiting')


def waitlist_closed(entry):
    """Queue the email that the waitlist ended with no place."""
    event = entry.event

    def write():
        f = facts(event)
        return _('No place came up: %(event)s') % f, [
            _('The waitlist for %(event)s has closed, and no '
              'place came up for you.') % f,
            _('Registration has ended or the event was '
              'cancelled. Thank you for waiting.'),
        ]

    queue_for(entry.member, event, 'waitlist_closed',
              entry.pk, write)


def reminder(event, member, hours):
    """Queue a reminder; return (delivery, whether new).

    Its key holds the start it was written for: if the event
    moves, it is skipped, and a reminder with the new time
    is queued when that one is due.
    """
    return queue_for(
        member, event, 'reminder',
        f'{event.pk}h{hours}@{start_stamp(event)}',
        lambda: reminder_text(event, hours), needs='reminder')


def reminder_text(event, hours):
    """Return a reminder's subject and lines.

    Written again when it is sent, so a place or time zone
    changed meanwhile is the one members read. Chapter 61:
    each subject is one whole sentence, in the language
    active when it is called.
    """
    f = facts(event)
    subject = {
        168: _('Reminder: %(event)s is in a week'),
        24: _('Reminder: %(event)s is tomorrow'),
        2: _('Reminder: %(event)s is in two hours'),
    }[hours] % f
    lines = [_('%(event)s starts %(when)s, at %(where)s.') % f]
    # Chapter 62: only members with a place get a reminder.
    if (event.format != event.Format.IN_PERSON
            and event.meeting_url):
        lines.append(_('Join online: %(link)s')
                     % {'link': event.meeting_url})
    lines.append(_('If you cannot come, cancel your place, so '
                   'someone else can have it.'))
    return subject, lines
