# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 1 | RUN-69: for `ENTRY_BUILT`, `run_sessions` returns before `tests_before_build`, so the retest of an approved block by a session does not run (step 4.9 of `workflow.md`). Run `retest` when `running.retest` is set, then judge the build. When the retest changes a test that the build commit fails, start a rebuild. Cost in unison M16: a run of 19 minutes and a second approval | - | A test with the fake: a rebuild blocks with a clean tree, the user approves, and the retest runs in the next run. The diagram and its panel show the change |
| 2 | RUN-70: a build session kept an older test against a new requirement with a `Proposed` decision (unison M16, DEC-069). Add one sentence to `TEST_FAULT_RULE` (an older test that fails because of a new requirement is a test fault), one to rule (i) of `BUILD_RULES` (a decision never makes a test pass against the spec), and one to `/code-review-sherpa` (a `Proposed` decision of the milestone against a requirement is a finding, not a reason to drop one) | - | Tests on the prompt text and the skill text pass. The panels of the diagram show the change |
| 3 | RUN-68: the check of the written tests runs no type check on JavaScript tests (unison M15: a TS2345 in a test stopped the build, 97 minutes and an approval). After the copy back, run `tsc --noEmit` in the project, keep only the errors in the changed test files, and drop TS2307, TS2305, TS2724 and TS2614 (a missing module or export). A kept error goes back to the writer for its one round of repair | - | A test with a fake tsc output: a kept error goes to the writer, a dropped code does not. The panel of the diagram shows the change |
| 4 | RUN-65: a probe file in `tests/` failed a build and its retry (unison M13, 151 minutes): the deny rules stopped the session from deleting it. Before a retry, the runner deletes each file in `tests/` that `git ls-files --others --exclude-standard` lists and that the snapshot does not hold, and writes each one to the log | - | A test with the fake: a probe file in `tests/` before a retry is deleted and logged, and the tests in the snapshot and the ignored files stay. The panel of the diagram shows the change |
| 5 | RUN-71 and RUN-62: a UI test does an action before the page is ready for it. unison M16: a test opened another employee before the Save ended (the third block). unison M14: 10 tests clicked a control that did not exist yet and waited 30 s each (about 5 minutes). Add one rule to the `ui:` paragraph of `/write-tests`: before each action, wait with `expect` for the state that the action needs (the control is visible, and the answer to an earlier request arrived, for example with `expect_response`) | - | A test on the text of `/write-tests` passes. The panel of the diagram shows the change |
