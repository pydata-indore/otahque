---
name: book-listing-conformance
description: >-
  Check that the code for an Otahque book chapter matches the files
  that chapter prints on otahque.tech, and that the ticket's named
  tests, test count, and Django checks hold. Use after writing or
  changing code for a "Chapter NN" ticket or pull request, before
  committing, opening or updating the pull request, or reporting
  the task done, and whenever someone asks whether the code
  "matches the book".
---

# Book listing conformance

The book prints this repository's code, and readers retype it
(see `docs/BOOK_SYNC.md`). Tests passing is not enough: code that
works but differs from the printed listing breaks the book. This
check compares every file the ticket names with the chapter's
listings, then proves the ticket's tests and checks ran.

It does not replace the Qodo review in the quality gate
(`AGENTS.md`). Its result is separate evidence.

## Inputs

- The chapter number `NN` and the ticket number, for example
  `23` and `70`. Take them from the invocation; otherwise from the
  pull request title "Chapter NN: ..." and its "Closes #N" line.
- The working tree to check, at the repository root (beside
  `manage.py`), with `uv` installed and `gh` signed in.
- Network access to https://otahque.tech and GitHub.

## Stop and ask

Stop, say which step stopped and what is needed, and mark the
run incomplete when:

- the chapter or ticket number is missing or the two disagree
  (the ticket title must start "Chapter NN:");
- the script exits with code 2 (book unreachable, or the chapter
  prints none of the ticket's files);
- the ticket says a file is written "as the book prints it" but
  the script reports it `not printed`;
- the ticket gives no expected test count, or the count you get
  differs from it. Report both numbers and the tests that make the
  difference; never add, drop, or skip tests to reach the number;
- a difference cannot be classified with the rules in step 4.

## Steps

All commands run from the repository root, in any shell.

1. **Record the version and the base.** Run `git rev-parse HEAD`,
   `git status --short`, and `git merge-base HEAD origin/main`
   (after `git fetch origin main`). The merge base is `BASE`
   below. The check covers the working tree as it is, committed
   or not; say which.

2. **Read the ticket.**

   ```
   gh issue view N -R pydata-indore/otahque --json title,body
   ```

   Replace `N` with the ticket number (for example `70`).
   Note: the files under `## Runner` (`files:`), which of them the
   acceptance criteria say are "as the book prints it", every test
   class and method name, and the expected test count ("80 tests
   OK").

3. **Compare the files with the book.** Pass the chapter number
   and every `files:` path. Pass a file the ticket does not say is
   "as the book prints it" (usually `README.md`) with
   `--not-printed` instead:

   ```
   python .claude/skills/book-listing-conformance/scripts/check_listings.py NN path/one.py path/two.md --not-printed README.md --base BASE
   ```

   For Chapter 23 that is `... check_listings.py 23
   accounts/admin.py ... --not-printed README.md`.

   If the script itself was changed, first run its offline tests,
   `python -m unittest discover -s
   .claude/skills/book-listing-conformance/scripts`, and expect
   `OK`.

   It reads `https://otahque.tech/chapters/chapterNN.html` and its
   section pages, and writes `conformance/chapterNN/report.md`,
   `report.json`, and each listing under `listings/` (ignored by
   Git). For each file it reports the listing lines the file lacks,
   the lines no listing prints (only when the book prints the whole
   file), every line added since `BASE` that no listing prints
   (this is what finds an extra test or method in a file the book
   prints only as "add at the end" fragments), and lines over 65
   characters. Exit 0 means no difference.
   Exit 1 also covers a named file the book does not print: if the
   ticket requires it printed, stop (see "Stop and ask"); never
   move a file to `--not-printed` to change the exit code.

4. **Classify every difference.** Read the listing text in
   `listings/` beside the file. Each difference is exactly one of:

   - **Replaced**: a later listing of the same file says
     "replaced" and its lines are present (the report names it).
   - **Deliberate**: the repository differs on purpose, and the
     reason is written down in this branch's commit messages, the
     ticket, or an `AGENTS.md` rule the printed text breaks. The
     usual case is rule 6: the book's method summary is not a
     command ("Members sign up on the site, not here."), so the code
     says "Refuse adds: members sign up on the site.". Name the
     rule or commit. `docs/BOOK_SYNC.md` makes it a proposed book
     revision, so list it for the author. Quote the source in
     the summary (commit SHA and its sentence, the ticket line,
     or the rule number and its words) beside the listing line
     and the code line. Without a quotable source it is a Defect.
     The label is your claim, not a decision: the author accepts
     or rejects each one.
   - **Defect**: anything else. Change the code to match the
     listing, then rerun step 3 and classify again.

   Code in files the ticket does not name is out of scope; list any
   difference you happen to see there for a human, unchanged.

5. **Prove the named tests ran.**

   ```
   uv run python manage.py test -v 2 > conformance/chapterNN/tests.txt 2>&1
   ```

   If the shell refuses the redirect, run the command without it
   and save its full output to that path with your file-writing
   tool. Never skip the evidence file; if it cannot be written,
   say so in the summary and mark the run incomplete.

   For every test method the ticket names, find its line, for
   example `test_member_is_refused (config.tests.AdminAccessTests.
   test_member_is_refused) ... ok`. Each must end in `ok`. Read the
   last lines: `Ran N tests` and `OK`. Compare N with the ticket.

6. **Run the project checks.**

   ```
   uv run python manage.py check
   uv run python manage.py makemigrations --check --dry-run
   ```

   Expect `System check identified no issues (0 silenced).` and
   `No changes detected`. Append both outputs to
   `conformance/chapterNN/checks.txt`.

7. **Write the evidence.** Create `conformance/chapterNN/SUMMARY.md`:

   ```
   # Chapter NN conformance, ticket #N
   Code version: <sha> (<clean | uncommitted changes>)
   Script exit code: <0 | 1 | 2>
   | File | Result | Differences and class |
   Named tests: <k of k ok>; Ran <N> tests (ticket: <M>)
   check: <result>; makemigrations --check: <result>
   Book revisions to propose: <list or none>
   Result: <pass | fail | incomplete>, and why
   ```

   **Pass** only when every difference is Replaced or Deliberate
   with a quoted source, every named test is `ok`, the count
   matches the ticket, and both checks are clean. With any
   Deliberate difference, write "pass, N deliberate differences
   for the author to accept".

8. **Report.** Give the summary and the paths of the evidence
   files. Do not call the task done: the Qodo review in the
   quality gate still has to cover the head commit.
