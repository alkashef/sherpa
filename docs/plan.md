# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 1 | USER-34: choose which kinds of tests run at each step. Measure first: run the tests of unison one time with `pytest --durations=0`, and add the seconds of each level (`unit`, `e2e`, `ui`), about 15 minutes by hand. Then decide which kind runs where (for example, the unit tests at each commit hook and all kinds once for each milestone, before the merge), and how a run finds in time a failed UI test that a commit did not run. Today each full check of `check.py` runs all kinds except `tests/live/`, in a session, at each commit hook and in CI. In unison M9 to M13, `check.py` and the commit hook took about 87% of the build, rebuild and repair sessions, and the full check grew to 17 to 23 minutes. The change that follows the decision becomes a new row | - | The seconds of each level are in this row, and the user chose the kinds of tests for each step |
