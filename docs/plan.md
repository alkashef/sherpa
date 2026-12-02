# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 5 | RUN-71 and RUN-62: a UI test does an action before the page is ready for it. unison M16: a test opened another employee before the Save ended (the third block). unison M14: 10 tests clicked a control that did not exist yet and waited 30 s each (about 5 minutes). Add one rule to the `ui:` paragraph of `/write-tests`: before each action, wait with `expect` for the state that the action needs (the control is visible, and the answer to an earlier request arrived, for example with `expect_response`) | - | A test on the text of `/write-tests` passes. The panel of the diagram shows the change |
