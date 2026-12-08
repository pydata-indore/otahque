"""Indexes for search, built without blocking writes (56).

CREATE INDEX CONCURRENTLY lets saves continue while the
index is built, but cannot run inside a transaction, so
this migration is not atomic.
"""
from django.contrib.postgres.indexes import GinIndex, OpClass
from django.contrib.postgres.operations import (
    AddIndexConcurrently,
)
from django.db import migrations


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('events', '0015_search'),
    ]

    operations = [
        AddIndexConcurrently(
            model_name='event',
            index=GinIndex(fields=['search'],
                           name='event_search'),
        ),
        AddIndexConcurrently(
            model_name='event',
            index=GinIndex(OpClass('title', name='gin_trgm_ops'),
                           name='event_title_trgm'),
        ),
    ]
