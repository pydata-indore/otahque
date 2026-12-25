"""The events app's forms."""
from collections import namedtuple
from datetime import UTC
from zoneinfo import (
    ZoneInfo, ZoneInfoNotFoundError, available_timezones,
)

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .images import cleaned_image
from .models import (
    CAPACITY_MESSAGE, REMINDER_CHOICES, Announcement, Event,
)

ZONE_CHOICES = [('', _('Choose a time zone'))] + [
    (name, name) for name in sorted(available_timezones())
]


BOX_FORMAT = '%Y-%m-%dT%H:%M'
# Every time the event form reads in the event's zone.
TIMES = ['starts_at', 'ends_at', 'registration_opens_at',
         'registration_closes_at', 'cancellation_deadline']

# The editor's sections, in order: the anchor its link in
# the side rail jumps to, its heading, and its fields.
SECTIONS = [
    ('about', 'About the event',
     ['title', 'capacity', 'format', 'location',
      'meeting_url', 'description']),
    ('when', 'When',
     ['timezone', 'confirm_zone', 'starts_at', 'ends_at']),
    ('registration', 'Registration',
     ['registration_opens_at', 'registration_closes_at',
      'cancellation_deadline', 'phone_required',
      'asks_company', 'asks_college', 'asks_website',
      'reminders']),
    ('checkin', 'Check-in',
     ['checkin_opens', 'checkin_closes']),
]
Section = namedtuple(
    'Section', 'key legend fields errors needed')


def local_input():
    """Make a date-and-time box that the browser fills in."""
    return forms.DateTimeInput(
        attrs={'type': 'datetime-local'},
        format=BOX_FORMAT,
    )


def in_zone(value, zone_name):
    """Read a typed time as a time in the named zone."""
    typed = timezone.make_naive(value)
    zone = ZoneInfo(zone_name)
    first = typed.replace(tzinfo=zone)
    second = typed.replace(tzinfo=zone, fold=1)
    if first.utcoffset() == second.utcoffset():
        return first
    params = {'time': typed.strftime('%H:%M'),
              'zone': zone_name}
    back = first.astimezone(UTC).astimezone(zone)
    if back.replace(tzinfo=None) != typed:
        raise ValidationError(
            '%(time)s does not exist in %(zone)s that '
            'day: the clocks go forward.',
            code='skipped_time', params=params,
        )
    raise ValidationError(
        '%(time)s happens twice in %(zone)s that day: '
        'the clocks go back.',
        code='repeated_time', params=params,
    )


def known_zone(name):
    """Return the zone called name, or None if there is none."""
    try:
        return ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        return None


def reading(moment, zone_name):
    """Say when moment is, in zone_name and in UTC."""
    local = moment.astimezone(ZoneInfo(zone_name))
    utc = moment.astimezone(UTC)
    return (f'{local.day} {local:%B %Y, %H:%M} {zone_name}'
            f' ({utc.day} {utc:%B, %H:%M} UTC)')


class UtcCleaning:
    """Clean typed times under UTC.

    UTC has no clock changes; in_zone() then reads them in
    the event's zone, whatever zone the viewer's page uses.
    """

    def full_clean(self):
        """Run every check with UTC as the current zone."""
        with timezone.override(UTC):
            super().full_clean()


class EventForm(UtcCleaning, forms.ModelForm):
    """An event, created or edited. Status is not a field."""

    timezone = forms.ChoiceField(
        choices=ZONE_CHOICES,
        label='Time zone',
        help_text='Starts and Ends are read in this zone.',
    )
    # Chapter 44: when members holding places are reminded.
    reminders = forms.TypedMultipleChoiceField(
        choices=REMINDER_CHOICES, coerce=int, required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Remind members holding places',
        help_text='By email. A reminder whose time has passed '
                  'when someone registers is not sent.',
    )

    class Meta:
        model = Event
        fields = ['title', 'description', 'timezone',
                  'starts_at', 'ends_at', 'format',
                  'location', 'meeting_url',
                  'capacity', 'registration_opens_at',
                  'registration_closes_at',
                  'cancellation_deadline', 'phone_required',
                  'asks_company', 'asks_college',
                  'asks_website', 'reminders',
                  'checkin_opens', 'checkin_closes']
        labels = {'starts_at': 'Starts', 'ends_at': 'Ends'}
        help_texts = {
            'description': 'Needed before the event can be '
                           'published.',
            'location': "The venue's address. For an online "
                        'event, the platform, such as Zoom.',
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'format': forms.RadioSelect,
        } | {name: local_input() for name in TIMES}

    def clean_format(self):
        """Keep the saved format if none was chosen."""
        return (self.cleaned_data['format']
                or self.instance.format)

    def __init__(self, *args, **kwargs):
        """Show saved times; ask before a zone change."""
        super().__init__(*args, **kwargs)
        self.saved_zone = self.instance.timezone
        self.shown = {}
        # Chapter 46: a form that leaves the check-in window
        # out, such as an older test's, keeps what is saved;
        # so does one that leaves the format out.
        for name in ('checkin_opens', 'checkin_closes',
                     'format'):
            self.fields[name].required = False
        if self.instance.pk:
            self.show_saved_times()
        if self.zone_changed():
            self.fields['confirm_zone'] = forms.BooleanField(
                required=False,
                label='Yes, move the event to this zone',
            )
            self.order_fields(
                ['title', 'timezone', 'confirm_zone']
            )

    def show_saved_times(self):
        """Show stored times as typed in the event's zone.

        A zone saved without validation, from the shell, is
        skipped, so the page still opens to correct it.
        """
        zone = known_zone(self.saved_zone)
        if zone is None:
            return
        for name in TIMES:
            moment = getattr(self.instance, name)
            if moment is None:
                continue
            local = moment.astimezone(zone)
            local = local.replace(tzinfo=None)
            self.initial[name] = local
            self.shown[name] = local.strftime(BOX_FORMAT)
            self.fields[name].help_text = (
                'Saved: ' + reading(moment, self.saved_zone)
            )

    def sections(self, needed=()):
        """Return the editor's sections, each with its state.

        needed holds the fields that publishing still
        needs; a section holding one is marked in the rail,
        as is a section with an error.
        """
        shown = []
        for key, legend, names in SECTIONS:
            names = [name for name in names
                     if name in self.fields]
            fields = [self[name] for name in names]
            shown.append(Section(
                key, legend, fields,
                any(field.errors for field in fields),
                any(name in needed for name in names),
            ))
        return shown

    def zone_changed(self):
        """Return whether an edit changes the saved zone."""
        if not self.is_bound or self.instance.pk is None:
            return False
        return self.data.get('timezone') != self.saved_zone

    def clean_capacity(self):
        """Refuse a capacity below 1 with one message."""
        capacity = self.cleaned_data['capacity']
        if capacity < 1:
            raise ValidationError(CAPACITY_MESSAGE,
                                  code='capacity_too_small')
        return capacity

    def clean(self):
        """Read times in the zone; ask before a new zone."""
        data = super().clean()
        zone = data.get('timezone')
        for name in TIMES:
            if zone and data.get(name):
                try:
                    data[name] = self.read_time(
                        name, data[name], zone
                    )
                except ValidationError as error:
                    self.add_error(name, error)
        starts = data.get('starts_at')
        ends = data.get('ends_at')
        if starts and ends and ends <= starts:
            self.add_error(
                'ends_at',
                'An event must end after it starts.',
            )
        if self.zone_changed() and not data.get(
                'confirm_zone'):
            self.ask_about_zone(data)
        return data

    def read_time(self, name, value, zone):
        """Keep a time left alone; read others in zone.

        A time sent with seconds, even :00, was typed, not
        left alone: the box itself sends minutes only.
        """
        typed = timezone.make_naive(value)
        sent = str(self.data.get(self.add_prefix(name), ''))
        unchanged = (zone == self.saved_zone
                     and sent.count(':') < 2
                     and typed.strftime(BOX_FORMAT)
                     == self.shown.get(name))
        if unchanged:
            return getattr(self.instance, name)
        return in_zone(value, zone)

    def ask_about_zone(self, data):
        """Show both readings before a new zone is saved."""
        zone = data.get('timezone')
        starts = data.get('starts_at')
        if not zone:
            return
        message = 'Tick the box to save the new zone.'
        params = {}
        if starts:
            message = ('Saved now: %(saved)s. With this '
                       'zone: %(new)s. ' + message)
            params = {
                'saved': reading(
                    self.instance.starts_at,
                    self.saved_zone
                    if known_zone(self.saved_zone) else 'UTC',
                ),
                'new': reading(starts, zone),
            }
        self.add_error('timezone', ValidationError(
            message, code='zone_changed', params=params,
        ))


class CopyForm(UtcCleaning, forms.Form):
    """The one thing a copy asks for: when it starts."""

    starts_at = forms.DateTimeField(
        label='New start', widget=local_input(),
    )

    def __init__(self, *args, event, **kwargs):
        """Say which zone the new start is read in."""
        super().__init__(*args, **kwargs)
        self.event = event
        self.fields['starts_at'].help_text = (
            f'Read in {event.timezone}. The copy lasts as '
            'long as the original.'
        )

    def clean_starts_at(self):
        """Read the new start in the event's time zone."""
        return in_zone(self.cleaned_data['starts_at'],
                       self.event.timezone)


class OrganizerForm(forms.Form):
    """An administrator names a member by email."""

    email = forms.EmailField(
        label='Member’s email address'
    )

    def clean_email(self):
        """Find the member with this email, or refuse."""
        email = self.cleaned_data['email'].lower()
        User = get_user_model()
        try:
            self.member = User.objects.get(email=email)
        except User.DoesNotExist:
            raise ValidationError(
                'No member has this email address.'
            ) from None
        return email


class RemoveOrganizerForm(forms.Form):
    """Which current organizer of this event to remove.

    Choices from other events are not valid.
    """

    assignment = forms.ModelChoiceField(queryset=None)

    def __init__(self, *args, event, **kwargs):
        """Offer only this event's current organizers."""
        super().__init__(*args, **kwargs)
        current = event.organizer_assignments.filter(
            revoked_at__isnull=True
        )
        self.fields['assignment'].queryset = current


class VersionForm(forms.Form):
    """The event version the edit page was opened at."""

    version = forms.IntegerField(min_value=1,
                                 widget=forms.HiddenInput)


class PartsForm(forms.Form):
    """Checkboxes that narrow a list, read from the address.

    Nothing ticked means everything. A value that is not
    one of the choices makes the form invalid, and the list
    then shows everything: a bad address is not an error.
    """

    show = forms.MultipleChoiceField(
        label=_('Show'), required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def parts(self):
        """Return the ticked parts; [] for all or invalid."""
        if self.is_bound and self.is_valid():
            return self.cleaned_data['show']
        return []

    def ticked(self):
        """Return the parts to show ticked on the page."""
        return self.parts() or [
            value for value, label
            in self.fields['show'].choices
        ]


class EventFilterForm(PartsForm):
    """The event list's filters (Chapters 28 and 36).

    q and format narrow the list too; like the parts, an
    invalid value shows everything.
    """

    places = forms.ChoiceField(
        choices=[('0', _('All events')),
                 ('1', _('Only events with places left'))],
        required=False,
    )
    q = forms.CharField(label='Search', max_length=100,
                        required=False)
    format = forms.ChoiceField(
        label='Format', required=False,
        choices=[('', _('Any format')), *Event.Format.choices],
    )

    def __init__(self, *args, **kwargs):
        """Name the event list's parts."""
        super().__init__(*args, **kwargs)
        self.fields['show'].choices = [
            ('ongoing', _('On now')),
            ('upcoming', _('Upcoming')),
            ('past', _('Past')),
        ]

    def chosen(self, name):
        """Return a valid filter's value, or '' if none."""
        if self.is_bound and self.is_valid():
            return self.cleaned_data[name]
        return ''

    def places_only(self):
        """Return whether to show only events with places."""
        return self.chosen('places') == '1'

    def search(self):
        """Return the words to search for, or ''."""
        return self.chosen('q')

    def chosen_format(self):
        """Return the format to show, or '' for any."""
        return self.chosen('format')

    def values(self):
        """Return every filter's value, as an address sends it.

        places is always given, so an address built from
        these is read as a choice, not as "use the saved".
        """
        return {
            'show': self.parts(),
            'places': '1' if self.places_only() else '0',
            'q': self.search(),
            'format': self.chosen_format(),
        }


class MyEventsForm(PartsForm):
    """My events' filters (Chapter 36), and a search."""

    q = forms.CharField(label='Search', max_length=100,
                        required=False)

    def search(self):
        """Return the words to search for, or ''."""
        if self.is_bound and self.is_valid():
            return self.cleaned_data['q']
        return ''

    def __init__(self, *args, **kwargs):
        """Name My events' parts."""
        super().__init__(*args, **kwargs)
        self.fields['show'].choices = [
            ('draft', 'Draft'),
            ('published', 'Published'),
            ('cancelled', 'Cancelled'),
            ('past', 'Past'),
        ]


PICTURE_HELP = ('JPEG, PNG, or WebP, up to 5 MB. Otahque keeps '
                'a copy at most 1600 pixels wide, without '
                'location or camera details.')


class PictureForm(forms.Form):
    """One uploaded picture, checked by cleaned_image().

    A FileField, not an ImageField: Django's ImageField
    decodes the file itself, before Otahque's checks.
    """

    image = forms.FileField(
        label='Picture', help_text=PICTURE_HELP,
        widget=forms.FileInput(attrs={
            'accept': 'image/jpeg,image/png,image/webp',
        }),
    )

    def clean_image(self):
        """Return Otahque's own copy of the picture."""
        return cleaned_image(self.cleaned_data['image'])


class GalleryPhotoForm(PictureForm):
    """A gallery photo and what it shows (Chapter 42)."""

    alt_text = forms.CharField(
        label='Description', max_length=200,
        help_text='What the photo shows, for people who '
                  'cannot see it.',
    )


class AnnouncementForm(forms.ModelForm):
    """What organizers write to members (Chapter 43)."""

    class Meta:
        model = Announcement
        fields = ['body', 'public']
        labels = {'body': 'Message'}
        help_texts = {
            'body': 'Plain text, at most 1,000 characters. '
                    'Each member gets their own copy.',
        }
        widgets = {'body': forms.Textarea(attrs={'rows': 5})}
