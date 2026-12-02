# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 1 | B3: the real run of the unison project | doing | The runner merges each milestone |
| 2 | C1: repair each fault of sherpa that a real run finds | doing | The B3 run ended, and each fault it found is repaired |
| 10 | USER-34: measure the check time of each test level in unison | waits for the end of B3 | The seconds of each level are in USER-34 of `unapproved-ideas.md` |

- **B3.** In a real interview on November 28, 2026, from an empty folder, the user approved the
  spec, the design and the plan of unison, a web project. The runner of that day builds it. On
  December 2, 2026, 18 of 24 milestones were merged (M1 to M15 and M22 to M24, the last three
  added by the user), and M16 ran: M16 to M21 are left. The blocks so far were real faults that
  the last review found, tests that went against a decision of the design, and faults of format
  and type in written tests (M14, M15; RUN-68). The run goes on alone: Claude records its faults
  when it ends or blocks. The sign-in of claude ends between December 6 and 9, 2026: if the run
  goes on after that, the user runs `claude auth login` first. Claude may read the transcripts of
  the unison project, only to record faults and unclear questions.
- **C1.** Each fault of sherpa that a real run finds gets one commit, with a test. A repair that
  changes the workflow goes into `unapproved-ideas.md` first, as an idea. Nothing is copied into the
  unison project before its run ends, because the run uses the runner of November 28, 2026: the
  changes after it (RUN-20 to RUN-30) ran only in the suite, and the user accepted that.
- **USER-34 measurement.** Approved on December 2, 2026. After the B3 run ends, run the tests of
  unison one time with `pytest --durations=0`, and add the seconds of each level (`unit`, `e2e`,
  `ui`). About 15 minutes, by hand, not a feature. The result goes into USER-34, and the user then
  decides which tests run at each step.
