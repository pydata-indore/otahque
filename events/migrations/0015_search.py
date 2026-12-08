"""Search for events (Chapter 56).

Adds the pg_trgm and unaccent extensions, a text search
configuration otahque_search (simple's words with accents
removed), and the stored search column. The column is added
to every row at once: PostgreSQL rewrites the table under an
exclusive lock while it does (see Chapter 64 for big tables).
"""
from django.contrib.postgres.operations import (
    TrigramExtension, UnaccentExtension,
)
from django.contrib.postgres.search import (
    SearchVector, SearchVectorField,
)
from django.db import migrations, models

CONFIG = 'otahque_search'
MAKE_CONFIG = f'''
CREATE TEXT SEARCH CONFIGURATION {CONFIG} (COPY = simple);
ALTER TEXT SEARCH CONFIGURATION {CONFIG}
  ALTER MAPPING FOR hword, hword_part, word
  WITH unaccent, simple;
'''
DROP_CONFIG = f'DROP TEXT SEARCH CONFIGURATION {CONFIG};'


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0014_checkin_window'),
    ]

    operations = [
        TrigramExtension(),
        UnaccentExtension(),
        migrations.RunSQL(MAKE_CONFIG, DROP_CONFIG),
        migrations.AddField(
            model_name='event',
            name='search',
            field=models.GeneratedField(
                expression=(
                    SearchVector('title', weight='A',
                                 config=CONFIG)
                    + SearchVector('description', 'location',
                                   weight='B', config=CONFIG)
                ),
                output_field=SearchVectorField(),
                db_persist=True,
            ),
        ),
    ]
