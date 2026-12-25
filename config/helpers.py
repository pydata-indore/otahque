"""Helpers that more than one app's tests use."""

# Not a test module: its name does not start with "test",
# so the test runner never collects it. Each helper makes
# data or a request the way the earlier chapters' tests
# did; one copy here replaces the imports from
# events.tests that broke when the tests moved.

import io
import struct
import tempfile
import time
import zlib
from datetime import UTC, datetime, timedelta
from unittest import mock

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal import auth as totp
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse
from PIL import Image

from audit.models import AuditEvent
from events.forms import EventForm
from events.models import Event, OrganizerAssignment

User = get_user_model()

SAI_PASSWORD = 'a-long-safe-pass-123'


def save_event(**changes):
    """Save a published event; keywords replace defaults."""
    fields = {
        'title': 'Python meetup',
        'starts_at': datetime(2026, 11, 19, 18, 30,
                              tzinfo=UTC),
        'timezone': 'Europe/London',
        'location': 'Leeds Central Library',
        'capacity': 40,
        'status': Event.Status.PUBLISHED,
    }
    fields.update(changes)
    fields.setdefault(
        'ends_at', fields['starts_at'] + timedelta(hours=2)
    )
    return Event.objects.create(**fields)


def save_events(count, first, gap=timedelta(days=1),
                **changes):
    """Save count published events, gap apart from first.

    Titles are numbered from 1 in start order, so a test
    can read the order a page shows them in.
    """
    return [
        save_event(title=f'Event {n + 1:03}',
                   starts_at=first + n * gap, **changes)
        for n in range(count)
    ]


def in_group(email, group, **flags):
    """Add a member with SAI_PASSWORD to the named group."""
    name = email.split('@')[0].title()
    user = User.objects.create_user(
        email, SAI_PASSWORD, display_name=name, **flags
    )
    user.groups.add(Group.objects.get(name=group))
    return user


def confirm_email(user):
    """Mark user's email address confirmed; return user.

    Chapter 59: only a confirmed address can sign in.
    """
    EmailAddress.objects.create(user=user, email=user.email,
                                verified=True, primary=True)
    return user


def staff_sign_in(client, user):
    """Sign staff in as the admin asks: with a second factor.

    Chapter 59: give user an authenticator app, sign in,
    then type its code on allauth's confirm page, as the
    two-factor page asks. A code works once, so call this
    once per member in a test.
    """
    secret = totp.generate_totp_secret()
    if not Authenticator.objects.filter(
            user=user, type=Authenticator.Type.TOTP).exists():
        totp.TOTP.activate(user, secret)
    else:
        secret = totp.decrypt(Authenticator.objects.get(
            user=user, type=Authenticator.Type.TOTP,
        ).data['secret'])
    client.force_login(user)
    # One moment for the code and the check, so a test that
    # runs across a 30-second boundary still passes.
    moment = time.time()
    code = totp.format_hotp_value(
        totp.hotp_value(secret, int(moment) // 30))
    with mock.patch('time.time', return_value=moment):
        client.post(reverse('mfa_reauthenticate'),
                    {'code': code})


def admin_url(model, page, *args):
    """Return an admin page's address, such as an event's."""
    meta = model._meta
    name = f'admin:{meta.app_label}_{meta.model_name}_{page}'
    return reverse(name, args=args)


def event_form(event, **changes):
    """Build what the admin's event page sends; UTC times."""
    data = {
        'title': event.title,
        'status': event.status,
        'starts_at_0': f'{event.starts_at:%Y-%m-%d}',
        'starts_at_1': f'{event.starts_at:%H:%M}',
        'ends_at_0': f'{event.ends_at:%Y-%m-%d}',
        'ends_at_1': f'{event.ends_at:%H:%M}',
        'timezone': event.timezone,
        'location': event.location,
        'format': event.format,
        'meeting_url': event.meeting_url,
        'capacity': event.capacity,
        'questions-TOTAL_FORMS': 0,
        'questions-INITIAL_FORMS': 0,
        'registrations-TOTAL_FORMS': 0,
        'registrations-INITIAL_FORMS': 0,
        'seen_version': event.version,
    }
    # The deadlines it has: a published event may not lose
    # them through a form (Chapter 31's rule, #125).
    for name in ('registration_closes_at',
                 'cancellation_deadline'):
        moment = getattr(event, name)
        if moment is not None:
            data[f'{name}_0'] = f'{moment:%Y-%m-%d}'
            data[f'{name}_1'] = f'{moment:%H:%M}'
    data.update(changes)
    return data


def remove_selected(client, *assignments):
    """Run the admin's Remove selected organizers action."""
    return client.post(
        admin_url(OrganizerAssignment, 'changelist'),
        {'action': 'remove_selected',
         '_selected_action': [a.pk for a in assignments]},
        follow=True,
    )


def as_sent(event, **changes):
    """Return what the edit page sends, before any change."""
    form = EventForm(instance=event)
    data = {}
    for name in form.fields:
        value = form[name].value()
        if isinstance(value, datetime):
            value = f'{value:%Y-%m-%dT%H:%M}'
        # A blank time is sent as an empty box.
        data[name] = '' if value is None else value
    # The version the page was opened at (Chapter 33).
    data['version'] = event.version
    # The question builder's management form, with no
    # questions sent (Chapter 38).
    data['questions-TOTAL_FORMS'] = 0
    data['questions-INITIAL_FORMS'] = 0
    return data | changes


def outcome(response):
    """Name a response as the permission matrix names it."""
    code = response.status_code
    if code == 302 and response.url.startswith(
            reverse('account_login')):
        return 'sign in'
    return {200: 'ok', 302: 'ok'}.get(code, str(code))


def answer(client, method, path):
    """Name how a page answered one request, for a table.

    First outcome()'s name ('sign in', 'ok', or the status
    code), then the Allow header if there is one, then
    'recorded' if a refused attempt was recorded.
    """
    refused = AuditEvent.objects.filter(
        outcome=AuditEvent.Outcome.REFUSED
    )
    before = refused.count()
    response = client.generic(method, path)
    words = [outcome(response)]
    if response.has_header('Allow'):
        words.append(response['Allow'])
    if refused.count() > before:
        words.append('recorded')
    return ' '.join(words)


def answers(path, member, method):
    """Return a page's answers signed out and as member."""
    signed_in = Client()
    signed_in.force_login(member)
    return (answer(Client(), method, path),
            answer(signed_in, method, path))


class TemporaryMedia:
    """Put each test's uploads in a folder of their own.

    Write it before TestCase. A setUp() of the test class's
    own must call super().setUp() first. The folder is
    deleted after each test, so no test sees another's
    files, and none are left in media/.
    """

    def setUp(self):
        """Point MEDIA_ROOT at a new temporary folder."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(
            override_settings(MEDIA_ROOT=folder.name)
        )
        super().setUp()


def picture(name='photo.jpg', size=(800, 600), kind='JPEG',
            mode='RGB', exif=None):
    """Return an uploaded picture made in memory."""
    buffer = io.BytesIO()
    extra = {'exif': exif} if exif is not None else {}
    Image.new(mode, size, 'teal').save(buffer, kind, **extra)
    return SimpleUploadedFile(name, buffer.getvalue())


def bomb():
    """Return a 1-pixel PNG whose header says 12000 x 12000.

    Decoding it would need 144 million pixels; Django's
    ImageField accepts it with only a warning (Chapter 42).
    """
    buffer = io.BytesIO()
    Image.new('L', (1, 1)).save(buffer, 'PNG')
    data = bytearray(buffer.getvalue())
    # The IHDR chunk: its type at bytes 12-15, its width and
    # height at 16-23, and its checksum at 29-32.
    data[16:24] = struct.pack('>II', 12000, 12000)
    data[29:33] = struct.pack(
        '>I', zlib.crc32(bytes(data[12:29]))
    )
    return SimpleUploadedFile('huge.png', bytes(data))


# Chapter 44: tests that check what an email says run each
# task as soon as it is enqueued, instead of queueing it.
RUN_TASKS_NOW = {'default': {
    'BACKEND': (
        'django.tasks.backends.immediate.ImmediateBackend'
    ),
}}
