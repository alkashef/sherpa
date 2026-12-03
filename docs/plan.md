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
| 2 | RUN-33: after a test session, the runner skips the run of the older test files when the session only added test files, and changed no file that existed, no `conftest.py` and no helper. In unison, after test sessions that only added files, that run took 12.1 (M11), 17.1 (M12), 21.4 (M13) and 11.0 minutes (M14). Cost: a failure from before (RUN-23) then shows only in the build session. Risks that the rule does not see: two test modules with the same base name stop the collection, and a new test can leave state that an older test reads. Build it after the decision of row 1, which can change which tests run after a test session | - | The runner skips that run in this case and still runs it in each other case, a test proves both, and the workflow page shows the change |
