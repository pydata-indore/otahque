"""The slow, plain answer the report queries must equal."""
# Chapter 55. Written from docs/design/reports.md alone, a
# loop for each number, so each can be checked by reading
# it. It asks the database again for each event and for
# each member who came: use it in tests and on the seed,
# never on a page.


def came(place):
    """Whether the member came: active, check-in not undone."""
    return (place.status == 'active'
            and place.checkin_or_none() is not None)


def came_before(place, within):
    """Whether the member came to a strictly earlier event.

    within is a set of event ids, or None for every event.
    """
    mine = place.member.registrations.select_related(
        'event', 'checkin')
    for other in mine:
        if within is not None and other.event_id not in within:
            continue
        if (other.event.starts_at < place.event.starts_at
                and came(other)):
            return True
    return False


def attendance(events, within=None):
    """Return {event id: the report's numbers}, by loops."""
    numbers = {}
    for event in events:
        places = list(event.registrations.select_related(
            'checkin', 'member'))
        held = [p for p in places if p.status == 'active']
        here = [p for p in held if came(p)]
        numbers[event.pk] = {
            'places': len(held),
            'cancelled': len(places) - len(held),
            'imported': len([p for p in held
                             if p.source == 'import']),
            'came': len(here),
            'waiting': len([e for e in event.waitlist.all()
                            if e.status == 'waiting']),
            'returning': len([p for p in here
                              if came_before(p, within)]),
            'rate': len(here) / len(held) if held else None,
        }
    return numbers


def visits(places):
    """Return {place id: visit number}, by sorting in Python."""
    ordered = sorted((p for p in places if came(p)),
                     key=lambda p: (p.event.starts_at,
                                    p.event_id))
    count, numbers = {}, {}
    for place in ordered:
        count[place.member_id] = count.get(place.member_id,
                                           0) + 1
        numbers[place.pk] = count[place.member_id]
    return numbers
