"""The attendee table, for the page and the download."""
# Chapter 41: one place decides the columns, so the list
# Sam reads and the file he downloads never disagree.
import csv
from zoneinfo import ZoneInfo

from asgiref.sync import sync_to_async
from django.utils import timezone

from events.models import fact_of

# A cell starting with one of these may run as a formula
# in a spreadsheet (OWASP, CSV injection).
FORMULA = ('=', '+', '-', '@', '\t', '\r')


def shown(value):
    """Return one answer as the attendee list shows it."""
    if isinstance(value, list):
        return ', '.join(value)
    if isinstance(value, dict):
        return 'Agreed'
    return '' if value is None else str(value)


def columns(event):
    """Return the facts and questions the table shows."""
    return event.asked_facts(), list(event.questions.all())


def extra_cells(place, facts, questions):
    """Return a place's fact cells and answer cells."""
    return ([fact_of(place.member, name) for name in facts],
            [shown(place.answers.get(question.key))
             for question in questions])


def headings(event, facts, questions):
    """Return the download's header row."""
    return (['Name', 'Email', 'Phone',
             f'Registered ({event.timezone})']
            + [name.capitalize() for name in facts]
            + [question.label + (' (removed)'
                                 if question.archived else '')
               for question in questions])


def guarded(text):
    """Return text that a spreadsheet shows, never runs.

    The leading apostrophe makes Excel and LibreOffice
    read the cell as text.
    """
    text = str(text)
    return "'" + text if text.startswith(FORMULA) else text


def phone_cell(member):
    """Return the phone number as +44 7700 900123, or ''.

    Written by Otahque from a checked number, so it is not
    guarded: spaced like this, spreadsheets keep it text.
    """
    profile = getattr(member, 'profile', None)
    phone = profile.phone if profile else None
    return phone.as_international if phone else ''


class Echo:
    """A file whose write() hands back what it was given."""

    def write(self, value):
        """Return value, so csv.writer yields each line."""
        return value


def lines(event, places, facts, questions):
    """Yield the download, line by line, starting with a BOM.

    The byte order mark tells Excel the file is UTF-8, so
    names such as Søren arrive intact. places holds each
    place with its member and profile (with_people()), so
    a row needs no further query.
    """
    zone = ZoneInfo(event.timezone)
    writer = csv.writer(Echo())
    yield '\ufeff'
    yield writer.writerow(
        [guarded(cell)
         for cell in headings(event, facts, questions)])
    for place in places:
        yield writer.writerow(row(place, zone, facts,
                                  questions))


async def csv_lines(event, places):
    """Yield the same lines for an ASGI server (Chapter 53).

    An async generator, so the server streams the file as
    it is made. The columns are read first, in a thread;
    places is already read, so no line waits for a query.
    """
    facts, questions = await sync_to_async(columns)(event)
    for line in lines(event, places, facts, questions):
        yield line


def row(place, zone, facts, questions):
    """Return one place's cells, guarded where typed."""
    member = place.member
    registered = timezone.localtime(place.registered_at, zone)
    fact_values, answers = extra_cells(place, facts,
                                       questions)
    return ([guarded(member.display_name),
             guarded(member.email),
             phone_cell(member),
             f'{registered:%Y-%m-%d %H:%M}']
            + [guarded(value) for value in fact_values]
            + [guarded(value) for value in answers])
