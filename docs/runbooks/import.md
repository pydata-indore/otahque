# Runbook: importing places from a spreadsheet

Status: Drafted in Chapter 41, for review. Not approved.
Command: import_registrations. Decisions: D41.1-D41.3,
N41.7 (DECISIONS.md).

## Before

1. Ask the organizer for a CSV file, saved as UTF-8,
   with an email column. Other columns are ignored.
2. Find the event's id: the number in its address,
   /events/<id>/.
3. Check that the file holds only the people who agreed
   to have a place. An import is not proof of consent.

## Run

    uv run python manage.py import_registrations <id> \
        people.csv --dry-run

Read each row's outcome. Then run it again without
--dry-run. The real run repeats every check.

## Outcomes

| Outcome                     | Meaning and action        |
|-----------------------------|---------------------------|
| imported                    | A place, source=import    |
| skipped: already has a place| Nothing to do             |
| refused: no member has...   | Ask them to sign up first |
| refused: unverified         | They confirm their email  |
| refused: full               | Capacity reached          |
| refused: answers_needed     | They register on the site |
| refused: not_published      | Publish the event first   |
| refused: started            | The event has started     |

The registration window is ignored; the start and
capacity are not.
The command exits with an error when any row is refused,
after saving the rows that were imported. A second run
of the same file imports nothing new.

## After

Delete the file. It holds people's email addresses.
