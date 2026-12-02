# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 2 | C1: repair each fault of sherpa that a real run finds | - | Each fault that the B3 run found is repaired: RUN-69 is open |
| 10 | USER-34: measure the check time of each test level in unison | - | The seconds of each level are in USER-34 of `unapproved-ideas.md` |

- **C1.** Each fault of sherpa that a real run finds gets one commit, with a test. A repair that
  changes the workflow goes into `unapproved-ideas.md` first, as an idea. B3, the real run of
  unison, ended on December 2, 2026: the user stopped it at the third block of M16. The last
  fault that it found is RUN-69, in `unapproved-ideas.md`.
- **USER-34 measurement.** Approved on December 2, 2026. The B3 run ended. Run the tests of
  unison one time with `pytest --durations=0`, and add the seconds of each level (`unit`, `e2e`,
  `ui`). About 15 minutes, by hand, not a feature. The result goes into USER-34, and the user then
  decides which tests run at each step.
