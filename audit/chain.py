"""A hash chain over the audit rows (Chapter 66).

Each row stores the fingerprint of the row before it and a
fingerprint of its own fields. A change to a stored row, or
a row removed from the middle, breaks the link at the next
row. The chain has no anchor outside the database, so it
proves that a row changed after it was written; it does not
prove that nobody rewrote the whole chain.
"""
import hashlib
import json

from django.db import connection

# Any fixed number, used for nothing else: the lock that
# lets one transaction at a time add a row.
CHAIN_LOCK = 66


def fingerprint(row, previous):
    """Hash the row's fields together with the previous hash."""
    body = json.dumps({
        'actor_id': row.actor_id,
        'token_id': row.token_id,
        'action': row.action,
        'outcome': row.outcome,
        'target_type': row.target_type,
        'target_id': row.target_id,
        'detail': row.detail,
        'created_at': row.created_at.isoformat(),
        'previous': previous,
    }, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


def stamp(row):
    """Link a new row, not saved yet, to the latest one.

    Call it in a transaction. The lock is held until that
    ends: two requests at once would otherwise both follow
    the same row, and an untouched chain would look broken.

    So lock everything else first: a user row (no_key=True,
    or the row's foreign keys would wait for it), then the
    events by id, then this. Any other order can deadlock.
    """
    from audit.models import AuditEvent

    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)',
                       [CHAIN_LOCK])
    row.previous_hash = (
        AuditEvent.objects.exclude(row_hash='')
        .order_by('-pk').values_list('row_hash', flat=True)
        .first() or '')
    row.row_hash = fingerprint(row, row.previous_hash)


def verify():
    """Walk the chain; return (rows checked, first bad row id).

    Rows with no hash predate the chain, so they are skipped.
    The first hashed row is the anchor: its stored link is
    accepted, so pruning the oldest rows breaks nothing.
    """
    from audit.models import AuditEvent

    checked = 0
    previous = None
    rows = AuditEvent.objects.exclude(row_hash='').order_by('pk')
    for row in rows.iterator():
        if previous not in (None, row.previous_hash):
            return checked, row.pk
        if row.row_hash != fingerprint(row, row.previous_hash):
            return checked, row.pk
        previous = row.row_hash
        checked += 1
    return checked, None
