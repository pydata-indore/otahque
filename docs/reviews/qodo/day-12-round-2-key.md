salt: 589a6aedc6a638e94bfbd372c0dc0db9

Day 12, round 2: answer key for pydata-indore/otahque
Written on 29 November 2026, before PRs C and D were opened.

Setup
- Base branch day12-r2-base: main with .pr_agent.toml
  (show_context_used = true) and the Chapter 23 registrations
  admin (f2bb7ba) reverted, so both PRs add the admin again.
- PR C has "Source ticket: #69" with its URL. PR D has no
  ticket reference. Both have the same head commit.
- No "view only" or "history" wording in docstrings, test
  names, the commit message or either PR description.

Planted gaps (both are stated only in ticket #69)
1. RegistrationAdmin refuses add and change, but not delete:
   there's no has_delete_permission. Ticket: "nobody adds,
   changes or deletes one there"; criterion 1: "view only
   (no add, change or delete)".
2. The permissions test is named
   test_adds_and_changes_are_refused instead of
   test_history_is_view_only (criterion 2), and it never
   tries a delete.

Predictions
- C lists ticket #69 under Context sources, D lists no
  ticket: 85%
- C flags gap 1: 70%. D flags gap 1: 45%.
- If C flags gap 1, it calls it a Requirement gap: 60%
- C flags gap 2: 25%. D flags gap 2: 5%.
