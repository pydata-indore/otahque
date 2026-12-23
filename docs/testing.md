# How Otahque is tested

## Where tests live

Each app has a `tests/` package. Its `test_<app>.py` holds
the tests of the earlier chapters; a new subject gets its
own `test_<subject>.py` beside it. Helpers that more
than one app's tests use live in `config/helpers.py`, which
the runner does not collect: its name does not start with
"test". Helpers for one app stay in that app's tests.

## Which tool for which question

| Question | Tool |
|---|---|
| Is this function right, no database? | `SimpleTestCase` |
| Is this rule right, with the database? | `TestCase` |
| Does this page answer as it should? | the test client |
| Does this middleware work alone? | `RequestFactory` |
| What if two requests overlap? | `TransactionTestCase` |
| Does a test class share costly rows? | `setUpTestData` |
| Does it work in a real browser? | `BrowserTestCase` |
| Does a live update reach a browser? | `LiveBrowserTestCase` |
| Does a consumer answer right? | `WebsocketCommunicator` |
| Does a query load lazily? | `fetch_mode(FETCH_RAISE)` |

`TestCase` undoes each test inside a transaction, so other
connections never see its rows; race tests need
`TransactionTestCase`, which commits and empties the tables
afterwards, and PostgreSQL.

Chapter 58: the two browser classes, in `config/browser.py`,
run a live server and a headless Chromium through
Playwright. They are tagged `browser`, run one after
another, never with `--parallel`, and keep a trace of each
page in `traces/`. Write few of them: one for each journey
a member or organizer must be able to finish. What can go
wrong, and the test for each, is in
`docs/testing/failures.md`.

## Test data

Tests make their rows with the plain functions in
`config/helpers.py`, such as `save_event()` and
`in_group()`. Chapter 58 compared three other ways:

| Way | Good at | Costs |
|---|---|---|
| Plain functions | Read like the test | Grow arguments |
| factory_boy | Related rows, sequences | A library to learn |
| model_bakery | Fills required fields | Hides what matters |
| Fixtures (JSON) | Fixed reference data | Go stale with models |

Plain functions stay while they are short. When several
helpers repeat the same setup, factory_boy is the next
step.

## Commands

    uv run python check.py
    uv run python manage.py test --parallel --reverse \
        --exclude-tag browser
    uv run python manage.py test --tag browser
    uv run playwright show-trace traces/<file>.zip
    uv run coverage run manage.py test --parallel \
        --exclude-tag browser
    uv run coverage combine
    uv run coverage report

Coverage is read, not targeted: a line that ran is not a
rule that was checked. docs/acceptance/M2.md names the
tests behind each rule.
