# Plan

The milestones that build [spec.md](spec.md) by [design.md](design.md), in their order.
`scripts/milestones-runner.py` builds them. A milestone leaves this file in the commit that finishes
it, and the git history keeps it. [workflow.md](workflow.md) has the loop, the rules and the
templates. A point is a number of
[design-choices.md](references/sherpa-design/design-choices.md).

Run it on the branch `rebuild`, in a terminal:

```bash
conda activate sherpa
python scripts/milestones-runner.py --end 17
python scripts/milestones-runner.py
```

- M1 is small on purpose. It is the first proof that the runner can take a milestone to its merge
  and its push. If a fault of the runner stops M1, repair the runner before the next run.
- The first call ends with a human test: a real run of the new workflow. The second call builds the
  rest.
- Do not edit the repository during a run.
- If the run stops, it says why. If it left changes in the tree, add `--resume` to continue them.
- A `blocked` milestone has a question in its block. `workflow.md` says how to answer it.
- You can change a model or an effort in the table before a run.

**Next milestone number: M28**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M9** Approvals | One button for each document, and a hash that ends an old approval | sonnet | high | no | approved |
| **M27** Stale text answer | The server answers 409 for a text that changed, and no asset approves by a status | sonnet | medium | no | open |
| **M10** Sessions | One session with its role, its report lines and its waits | opus | high | no | open |
| **M11** Guard | A session cannot keep a change outside its role | opus | high | no | open |
| **M12** Question gate | A fresh session lists the causes of a stop, and `/sherpa` knows the order | sonnet | high | no | open |
| **M13** Start checks | One list shows all the problems before the first session | sonnet | high | no | open |
| **M14** Folder of a test session | Tests come from the spec, with no code, and two changes join | opus | high | no | open |
| **M15** Mutants and new tests | No test counts without a valid failure | opus | high | no | open |
| **M16** Build lane | One milestone from its tests to its merge, with one more try | opus | xhigh | no | open |
| **M17** Two lanes and the runner | The new runner builds a version and does not stop for one milestone | opus | xhigh | yes | open |
| **M18** Installed package | The `e2e` and `ui` tests run on the package that the user gets | opus | high | no | open |
| **M19** Clean machine, update and live checks | The proofs that need another machine, an old release or a real service | opus | high | no | open |
| **M20** Mutation tests and reviews | One review for each milestone, after the last milestone | opus | high | no | open |
| **M21** Use and hidden scenarios | A session uses the software, and scenarios that no build session sees run | opus | high | no | open |
| **M22** One round of fixes | Each fault becomes a fix milestone, one time | opus | high | no | open |
| **M23** Run report | One page has all that needs the human | sonnet | high | no | open |
| **M24** Release | The release refuses a package with no proof | opus | high | no | open |
| **M25** Measures and causes | Each measure of point 41 has a value, and Sherpa has a version | sonnet | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |

## Milestones

### M9 — Approvals

- **Refs:** APPR-001, APPR-002, APPR-003, APPR-004; DEC-006
- **Owner:** `S/sherpa/documents.py` and `S/dashboard.py`
- **Tests first:** in `tests/test_approvals.py`
  - `test_appr_001_one_changed_character_ends_the_approval`
  - `test_appr_001_line_ends_do_not_change_the_hash`: CRLF and LF.
  - `test_appr_002_design_approval_also_approves_the_spec_change`
  - `test_appr_003_post_with_no_token_gets_403`
  - `test_appr_004_document_with_a_problem_has_no_button`
- **Old tests:** a test of the dashboard that reads `Status: Draft` or `Status: Approved` in a
  document changes to the approval of this milestone.
- **Build:** `approve`, `is_approved` and `change_since_approval`, and the two pages.
  - The page of the spec and the page of the design each have one button, Approve. It is there only
    if the document has no problem (`spec_problems`, `consistency_problems`).
  - The page of the design shows the difference of the spec since its approval, and its approval
    approves that difference too.
  - An approval writes `docs/approvals.json` and commits it with the document.
  - The server takes a POST only with the random token of its page.
  - `K/write-spec/SKILL.md` and `K/write-design/SKILL.md` send the human to the page.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M9` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_approvals.py:358 | APPR-002 (and DEC-006): the design `Approve` button also approves a spec that was never approved, because `approve("design")` writes both rows and `change_since_approval("spec")` gives `""`. The page shows no spec text and the server checks no spec approval, so a human who opens `#design-review` early skips the spec gate. The test `test_appr_002_spec_edited_after_the_page_cannot_be_approved_by_the_design_button` locks this behavior in. Remedy: make `approval_block("design")` and `PageHandler.approve` (`dashboard.py:778`, `dashboard.py:1411`) need `is_approved(spec)`, or show the whole spec as a change when it has no approval. Add a test in `tests/test_approvals.py` that a never-approved spec gives no design button and a 409. (requirement APPR-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the design page offers `Approve` only when
  `docs/approvals.json` has a row for the spec, from an earlier approval. A POST to
  `/approve/design` with no such row gets 409, and the server writes nothing. Do not use
  `is_approved(spec)` for this: after an answer of the question gate changes the spec, one button
  still approves the two documents (EX-026). Record the rule in a new DEC. Add tests: a spec that
  was never approved gives no design button and a 409. A spec that was approved, then changed,
  gives a design button that approves the two documents.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_spec_coverage.py:549 | APPR-001: no test sends `approved_by_hash=True` through `consistency_problems` (open question plus approved by hash gives a problem). The only test of the open-question rule still uses `Status: Approved`, so the new hash path in `spec_coverage.py:518` could break and every test would still pass | Change `test_an_approved_spec_defers_no_open_question` to approve the spec with `documents.approve` or an `approvals.json` file, and add a case where the hash is stale and no problem comes (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/scripts/dashboard.py:1420 | APPR-001 / DEC-039: the check of the shown hash (`_stale_text`) and `documents.approve` read the files at different moments, and `APPROVAL_LOCK` does not stop an edit between them. A text the human did not read can be approved | Pass the shown hashes to `documents.approve`, compare them with `approval_rows` before the write, and raise `ValueError` on a mismatch (the server then answers 409). Add a test in `tests/test_approvals.py` that edits the file between the check and the approval (requirement APPR-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way:
  - Tests: `test_an_approved_spec_defers_no_open_question` approves the spec with a row in
    `docs/approvals.json` in place of `Status: Approved`, and has a case where the hash is stale
    and no problem comes. In `tests/test_approvals.py`, add a test where the text changes between
    the check of the shown hash and the write: the server answers 409 and writes nothing.
  - Code: `documents.approve` takes the shown hashes, and compares them with the text that it reads
    before it writes. A mismatch raises `ValueError`, and the server answers 409 for it.
  - Also remove `APPROVED_STATUS` and the `Status: Approved` fallback from `spec_coverage.py`, and
    update its docstring. Four reviews of M9 found it. An approval is the hash only (DEC-006).
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_approvals.py:544 | APPR-001 (DEC-043): no test goes through the server for a text that changes between the shown-hash check and the write. The plan asks for a 409 and no write. The tests call `documents.approve` directly, so a change of `dashboard.py:1433` to always answer 500, or to drop `documents.approve`'s `ValueError`, passes every test. | Add a test that monkeypatches `dashboard._stale_text` to return "" (or edits the file inside `documents.approve`), POSTs with a valid token and hash, and asserts 409, no change to `docs/approvals.json`, and no new commit. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/scripts/sherpa/documents.py:806 | APPR-001 / DEC-043: `approve` compares the hashes against text it read earlier, but `commit_paths` then commits whatever is on disk. An edit between the read and the commit puts text the human never read in the commit, while `approvals.json` holds the old hash and old text. The approval is then false at once. | Re-hash the documents just before the commit and just after it, and roll back with `RuntimeError` on a mismatch, or commit the bytes that were hashed. Add a test in `tests/test_approvals.py` that edits the document inside `commit_paths` (monkeypatch `git_run` for `commit`) and asserts no approval remains. (requirement APPR-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. Change no file and make no commit.
  - The second finding is wrong. An edit after the check of the hash gives a hash that differs from
    the approved hash, so `is_approved` gives False: this is the rule of APPR-001, not a fault.
  - The first finding can wait. The server answers 409 for this error now, and only a test of that
    path is missing.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/dashboard.py:677 | APPR-001 / DEC-039 (found by the built-in review, and I confirmed it): `shown_hash` re-reads the file after `app()` already parsed the text into the page. An edit in that gap puts the hash of the new text on the button while the page shows the old text. `_stale_text` and `documents.approve` both compare against the disk, so both pass and an unread text is approved. The same gap exists for `data-spec-hash` on the design page. Remedy: read each document once per page build and hash those same bytes for the view and for the button. Add a test in `tests/test_approvals.py` that edits the spec between the read of the view and `approval_block`, then checks that the button hash is the hash of the text shown. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | tests/test_approvals.py:544 | APPR-001 (DEC-038): no test covers `_changed_since_read`, `_commit_checked` or `_undo_commit` (the "changed during the approval/commit" errors, and the undo of a commit that was made). Replacing the code with a plain `commit_paths` call, or breaking the undo, passes every test. The user also judged the finding that led to this code wrong, so no entry of the block asks for it. Remedy: add tests that edit the document inside `git_run` for the commit, and that assert `RuntimeError`, no approval, no new HEAD, and the empty-repository branch (`update-ref -d`). Or remove the code. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/.claude/skills/sherpa/SKILL.md:22 | APPR-001 / DEC-006: the Design bullet still says the design is approved when no decision is `Proposed` and no question is open. The Spec bullet next to it was changed to the hash, and the dashboard and `workflow.html` now use the hash of `design.md`. A routing session can treat an unapproved design as approved. Remedy: change the Design bullet to read `is_approved(root, "design")`, and extend the stale-text test in `tests/test_assets.py` to catch this sentence. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | tests/test_approvals.py:441 | APPR-002 (DEC-042): `approval_problems("design")` tests only `"spec" not in read_approvals`. A row such as `{"spec": {}}` (no `sha256`, no `text`) counts as an earlier approval, so the design page offers `Approve` with no spec change shown. Remedy: require a row with a 64-digit `sha256` and a string `text` in `dashboard.py:149`. Add a test in `tests/test_approvals.py` that a spec row with no text gives no design button and a 409. (requirement APPR-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way:
  - Remove the code of commit `6f01f31` (`_changed_since_read`, `_commit_checked` and
    `_undo_commit`). It repaired a finding that the approval before this one rejected. The second
    finding then has no code to test.
  - The first finding: a review page reads each document one time. The view, `data-hash` and
    `data-spec-hash` come from that same text. Add the test that the finding names.
  - The third finding and the fourth finding: repair them as they say, with their tests.
  - Do not repair other races: M27 has the 409 of the server for a text that changed.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_approvals.py:544 | APPR-001 / DEC-039 (the last Approval of the block: "a review page reads each document one time ... Add the test that the finding names"): the code reads once (`_read_with_hash`, `Spec.sha256`, `Design.sha256`), but no test edits the spec or design between the read of the view and `approval_block`. Going back to `shown_hash`, which re-reads the file, passes every test. | Add a test that edits `docs/spec.md` and `docs/design.md` between `read_spec` and `read_design` and the build of the page (monkeypatch `dashboard.read_design` or `approval_block`). It must check that `data-hash` and `data-spec-hash` are the hashes of the text the view shows, not of the disk. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/.claude/skills/sherpa/SKILL.md:71 | APPR-001 / DEC-006 (stale words): the routing rows still say the spec is `Draft` (lines 71-73) or `Approved` (line 92), though the spec has no Status line. Row 4 and row 6 say `/write-spec` and `/write-design` "ask for the approval", while the skills now say "Ask no question about approval in the chat". Row 6 also names only a `Proposed` decision, but the dashboard stage is also true for a design with no approval. | Write the rows with `is_approved(root, "spec")` and `is_approved(root, "design")`, and say that the human presses `Approve`. Widen `SPEC_STATUS` in `tests/test_assets.py` so that it catches a lone `` `Draft` `` or `` `Approved` `` used for the spec. (requirement APPR-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/docs/design.md:126 | APPR-001 / DEC-006: the template of every new project says "The design is approved when no decision is `Proposed` and this table is empty". Approval is now the hash in `docs/approvals.json`. | Rewrite the sentence to say that the design is approved by the button and the hash of its text. Extend the stale-text test in `tests/test_assets.py` to read `assets/docs/design.md` for this sentence. (requirement APPR-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The three findings are real, and they can wait: M27 repairs
  them.

### M27 — Stale text answer

- **Refs:** APPR-001
- **Owner:** `S/sherpa/documents.py`, `S/dashboard.py`, `K/sherpa/SKILL.md` and `A/docs/design.md`
- **Tests first:** in `tests/test_approvals.py` and `tests/test_assets.py`
  - `test_appr_001_text_changed_after_the_check_gets_409_from_the_server`: a POST with a valid
    token and the shown hash, and `documents.approve` raises `documents.StaleTextError` with any
    words. The server answers 409, `docs/approvals.json` does not change, and no commit is made.
  - `test_appr_001_button_hashes_are_the_hashes_of_the_shown_text`: the spec and the design change
    after the page reads them and before it makes the buttons. `data-hash` and `data-spec-hash` are
    the hashes of the text that the view shows, not of the text on the disk.
  - `test_appr_001_no_asset_says_that_a_status_approves_a_document`: `K/sherpa/SKILL.md` and
    `A/docs/design.md` do not say that a spec is `Draft` or `Approved`, or that the design is
    approved when no decision is `Proposed`.
- **Old tests:** none.
- **Build:** `documents.StaleTextError`, a subclass of `ValueError`, and the words of approval.
  - `approve` raises it when a shown hash is not the hash of the text that it reads.
  - The server answers 409 for it by its type, not by the words of its message. Another
    `ValueError` still gets 500.
  - The routing rows of `K/sherpa/SKILL.md` read `is_approved(root, "spec")` and
    `is_approved(root, "design")`, and say that the human presses `Approve`.
  - `A/docs/design.md`, section 6: the design is approved by its button, with the hash of its
    text.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M27` pass.

### M10 — Sessions

- **Refs:** CMD-001, SES-001, SES-002, SES-003; DEC-007, DEC-008
- **Owner:** `S/sherpa/sessions.py`
- **Tests first:** in `tests/test_sessions.py`, with `tests/fake_claude.py`
  - `test_ses_001_usage_limit_waits_and_is_not_a_try`: the fake gives the JSON of `docs/design.md`,
    section 2.7, one time.
  - `test_ses_001_six_hours_of_waits_end_the_session_as_failed`
  - `test_ses_002_session_gets_only_the_skills_of_its_role`: only `build` has `--plugin-dir`.
  - `test_ses_002_session_loads_only_the_settings_of_the_project`
  - `test_ses_003_decision_line_becomes_a_record`
  - `test_ses_003_line_with_too_few_parts_is_recorded_as_broken`
  - `test_cmd_001_session_over_its_time_limit_is_timed_out`
- **Old tests:** none.
- **Build:** `SessionReport` and `run_session`, with the lines, the roles and the records of
  `docs/design.md`, sections 3.4 to 3.6.
  - Move the start of `claude`, its options, its time limit and its tokens from
    `scripts/milestones-runner.py`.
  - The waits are 1, 5 and 15 minutes, then each 15 minutes, up to 6 hours. Each wait is a record.
  - The prompt says that a rule of the prompt is stronger than a rule of a skill: the session does
    not ask, does not use a skill that it does not have, and records a decision.
  - `A/.claude/plugins/build/` gets the skills `systematic-debugging` and
    `verification-before-completion` of superpowers 7.0.2 with no change, its license and a
    `plugin.json`. They are in `~/.claude/plugins/cache/claude-plugins-official/superpowers/7.0.2/`.
    The installer copies them.
  - The tests of the words skip this folder.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M10` pass.

### M11 — Guard

- **Refs:** GUARD-002, GUARD-003, GUARD-004; DEC-011
- **Owner:** `S/sherpa/guard.py` and `S/sherpa/sessions.py`
- **Tests first:** in `tests/test_guard.py`
  - `test_guard_002_guard_refuses`: one case for each rule of Build, with the two shell names.
  - `test_guard_002_guard_permits_a_read_in_the_project`
  - `test_guard_003_changed_locked_file_is_restored_and_recorded`: a changed, a deleted and a new
    file.
  - `test_guard_004_edit_in_a_chat_is_refused_during_a_run`
  - `test_guard_002_settings_start_the_guard_before_each_tool`
- **Old tests:** the tests of `--before-edit` leave.
- **Build:** the hook, the rules of a role and the repair after a session.
  - For a role, the hook refuses a change outside its files, a path outside the project and the
    temporary folder, a git command that changes something, and an install with the program of the
    `install` row. With no role, it refuses an edit during a run.
  - A test writer that is not Claude has no hook. Its folder (M14) and the repair protect the
    project.
  - A shell command can go around the hook. So `run_session` calls `snapshot` before a session and
    `restore` after it, and it records each path as `refused`.
  - `A/.claude/settings.json` starts `guard.py` before each tool. `--before-edit` leaves `check.py`
    and `run-check.sh`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M11` pass.

### M12 — Question gate

- **Refs:** GATE-001, WAY-001, WAY-002; DEC-010
- **Owner:** `S/sherpa/sessions.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_questions.py` and `tests/test_assets.py`
  - `test_gate_001_questions_prints_only_question_lines`: the fake session also writes other text.
  - `test_gate_001_version_of_fixes_needs_no_question_gate`
  - `test_way_001_order_of_the_steps`: the steps in `K/sherpa/SKILL.md` are spec, screens, spec
    approval, design, plan, question gate, design approval, run, run report, release.
  - `test_way_002_new_wish_after_an_approval_goes_to_the_ideas`
- **Old tests:** the tests of the old order of the stages leave.
- **Build:** `ask_questions`, and a new `S/milestones-runner.py` that has only the option
  `--questions`.
  - The session has the role `questions`. It reads the spec, the design and the plan, and prints one
    `QUESTION` line for each probable stop.
  - `K/write-plan/SKILL.md` runs it, shows all the questions to the human at one time, and writes
    the answers into the spec or the design.
  - `K/sherpa/SKILL.md` has the order above. After an approval, a new wish becomes one line of
    `docs/unapproved-ideas.md`. Only a fix of a behavior that the spec states goes to the plan.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M12` pass.

### M13 — Start checks

- **Refs:** START-001, START-002, START-003; DEC-001
- **Owner:** `S/sherpa/start_checks.py`
- **Tests first:** in `tests/test_start_checks.py`
  - `test_start_001_three_problems_show_in_one_list`
  - `test_start_001_spec_with_no_approval_stops_the_start`
  - `test_start_002_install_runs_before_the_checks`
  - `test_start_003_failed_fast_check_becomes_the_first_milestone`
  - `test_start_003_passed_fast_checks_do_not_run_again`
  - `test_start_001_ready_project_has_no_problem`
- **Old tests:** none.
- **Build:** `start_problems` and `first_fix`.
  - First run the command `install`. Then look for each problem: no approval, an open question,
    documents that disagree, an approved part whose Check fails, a tool that does not start, a
    device or a browser that does not start, no Python 3.12, no sign-in of `claude` or `gh`, no
    Tools table, and files with no commit.
  - Then run the fast checks. A failure becomes the first fix milestone, with `add_milestone`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M13` pass.

### M14 — Folder of a test session

- **Refs:** TEST-001, TEST-002
- **Owner:** `S/sherpa/new_tests.py`
- **Tests first:** in `tests/test_new_tests.py`
  - `test_test_001_folder_has_no_code_and_no_plan`: and no git history and no link to the project.
  - `test_test_001_folder_has_the_tests_of_the_earlier_milestones`
  - `test_test_002_change_holds_a_changed_a_new_and_a_deleted_file`
  - `test_test_002_two_milestones_change_one_test_file`: the two new tests are in the file after it.
  - `test_test_002_changes_that_do_not_join_are_named`
- **Old tests:** none.
- **Build:** `ChangedTests`, `make_folder`, `read_change` and `apply_change`.
  - The folder comes from a commit. It has the spec, the design, the test files, the locked files
    and the files of Sherpa that the session needs.
  - The result is a set of changed files, and it stays outside the project until the build.
  - If a test file changed after the folder was made, `git merge-file` joins the two.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M14` pass.

### M15 — Mutants and new tests

- **Refs:** TEST-003, TEST-004, MUT-001; DEC-004, DEC-005
- **Owner:** `S/sherpa/mutants.py` and `S/sherpa/new_tests.py`
- **Tests first:** in `tests/test_mutants.py` and `tests/test_new_tests.py`
  - `test_test_003_passing_test_with_no_killed_mutant_is_a_problem`
  - `test_test_003_error_in_the_test_itself_is_a_problem`: a syntax error does not agree with
    `missing-part`.
  - `test_test_003_message_of_a_missing_part_is_a_valid_failure`
  - `test_test_004_missing_example_is_a_problem`
  - `test_test_004_human_test_covers_its_id`
  - `test_mut_001_file_is_the_same_after_a_mutant`: also if the test command stops at its time
    limit.
  - `test_mut_001_mutant_that_does_not_compile_does_not_count`
  - `test_mut_001_each_line_gets_one_mutant_or_none`
- **Old tests:** none.
- **Build:** `mutants.py`, `change_problems` and the skill.
  - A milestone has its tests if each ID and each example is in the text of a test file, or in its
    human test.
  - A new or changed test counts if it fails with a wrong result, or with a message that
    `missing-part` finds. If it passes, it must fail on one or more mutants of the lines that it
    runs.
  - A mutant changes one line: `==`/`!=`, `<`/`>=`, `>`/`<=`, `&&`/`||`, `and`/`or`, `+`/`-`,
    `true`/`false`, or a whole number plus one. A line that starts with `#`, `//`, `*` or `--` gets
    none.
  - A mutant is always in a worktree, never in the project. Thus no other check sees it.
  - `K/write-tests/SKILL.md` names no tool of a language, and it tells how to write each ID in the
    name of a test. It leaves `NOT_YET`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M15` pass.

### M16 — Build lane

- **Refs:** LANE-001, LANE-002, LANE-003, LANE-004, LANE-005; DEC-004
- **Owner:** `S/sherpa/repository.py` and `S/sherpa/lanes.py`
- **Tests first:** in `tests/test_repository.py` and `tests/test_lanes.py`, with the fake `claude`
  - `test_lane_001_passed_milestone_is_in_the_version_and_not_in_the_plan`
  - `test_lane_001_commit_has_the_four_trailers`
  - `test_lane_002_second_try_starts_from_a_clean_branch`
  - `test_lane_002_second_failed_try_keeps_the_milestone_with_its_reason`
  - `test_lane_003_requirement_that_cannot_be_built_moves_alone`
  - `test_lane_001_session_commit_does_not_reach_the_version`
  - `test_lane_004_gate_refuses_an_id_with_no_passed_test`
  - `test_lane_002_fake_of_a_failed_milestone_stays_in_the_version`
  - `test_lane_005_first_test_fault_is_not_a_try`
- **Old tests:** none.
- **Build:** `repository.py`, then `gate` and `build_milestone` in `lanes.py`.
  - `build_milestone` makes a clean branch from the version, applies the tests, checks them, runs
    the build session and runs the gate. If the gate passes, it removes the milestone from the plan,
    commits and merges into the version.
  - The gate is `check.py --fast`, and each ID of the milestone is in the name of a test that
    passed.
  - A `TESTFAULT` goes to a test session that decides from the spec. The first one in a milestone is
    not a try.
  - The second try is a fresh session on a clean branch. If it fails, `keep_milestone` writes the
    reason, and the tests stay for the next run in `.claude/pending-tests/`. A changed test file
    with no test in the JUnit report is a helper or a fake, and it goes into the version.
  - For `CANNOT`, the requirement and its tests move to a new milestone, and the others continue.
  - No step raises an exception for the fault of one milestone. An exception that nobody expects is
    a `stop` record and a failed `Outcome` for its milestone only.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M16` pass.

### M17 — Two lanes and the runner

- **Refs:** DASH-002, LANE-006, LANE-007, RUN-001, RUN-002; DEC-007, DEC-009
- **Owner:** `S/sherpa/lanes.py`, `S/milestones-runner.py` and `S/dashboard.py`
- **Tests first:** in `tests/test_lanes.py` and `tests/test_runner.py`, with the fake `claude`
  - `test_lane_006_second_test_session_starts_before_the_first_build_ends`
  - `test_lane_007_failed_milestone_stays_and_the_others_continue`
  - `test_lane_007_dependent_milestone_waits_with_its_reason`
  - `test_run_001_run_after_a_kill_keeps_the_merged_milestones`: the test kills the runner in a
    build session.
  - `test_lane_006_tests_that_do_not_join_go_back_one_time`
  - `test_run_002_main_does_not_change`
  - `test_run_002_run_does_not_push`
  - `test_dash_002_live_table_shows_each_milestone_from_the_records`
- **Old tests:** none.
- **Build:** `run_milestones` and `run_version`, the live table and a trial.
  - The test lane is one thread. It runs the test sessions in the order of the plan, and it gives
    each `ChangedTests` to the build lane. It does not touch the project.
  - The build lane calls `build_milestone` in the order of the plan. A milestone with `waits_for`
    waits.
  - `run_version` does the start checks, then the two lanes. It keeps the machine awake and writes
    the lock that the guard reads: move the two from `scripts/milestones-runner.py`.
  - The terminal prints one line for each step, and the last line has the number of stops. The
    dashboard shows the live table from `run.jsonl`.
  - `trials/two_milestones.py <folder>` makes a small Python project with the installer. It has an
    approved spec and design, a Tools table, a local bare repository as its remote, and two
    milestones that do not depend on each other.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M17` pass.
- **Human test:** a real run of the new workflow, with real sessions, in a second terminal.
  - Run `conda activate sherpa`, then `python trials/two_milestones.py C:\temp\two-milestones`.
  - Run `cd C:\temp\two-milestones`, then `python scripts/milestones-runner.py`.
  - Expected: the last line says 0 stops. `git log version/v1` has the two milestones, and `git log
    main` has no new commit.

### M18 — Installed package

- **Refs:** PKG-001, PKG-002, PKG-003
- **Owner:** `S/sherpa/package.py`, `S/sherpa/faults.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_package.py`
  - `test_pkg_001_tests_run_against_the_installed_package`
  - `test_pkg_002_package_that_does_not_start_comes_first`
  - `test_pkg_003_new_commit_ends_the_proof_of_the_package`
  - `test_pkg_001_processes_of_the_package_stop_after_the_tests`
- **Old tests:** none.
- **Build:** `Fault` in `faults.py`, then `build_package` and `installed`.
  - The runner builds the package one time and installs it in a new temporary folder (`{folder}`).
    It starts it, and the `e2e` and `ui` tests of the full checks run with `SHERPA_PACKAGE` set to
    that folder.
  - If the package does not build, install or start, one fix milestone comes first. It is not a part
    of the round.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M18` pass.

### M19 — Clean machine, update and live checks

- **Refs:** RUN-002, CLEAN-001, UPD-001, LIVE-001; DEC-012
- **Owner:** `S/sherpa/package.py` and `S/sherpa/live_checks.py`
- **Tests first:** in `tests/test_package.py` and `tests/test_live_checks.py`, with the fake `gh`
  - `test_run_002_only_the_version_branch_is_pushed`
  - `test_clean_001_failed_test_on_the_clean_machine_is_a_fault`
  - `test_upd_001_first_release_has_no_update_check`
  - `test_upd_001_update_keeps_the_data_of_the_last_release`
  - `test_live_001_different_result_of_fake_and_service_is_a_fake_fault`
  - `test_live_001_live_checks_do_not_run_with_no_ceiling`
- **Old tests:** none.
- **Build:** `clean_machine_faults`, `update_faults` and `live_faults`.
  - The clean machine is the workflow `clean.yml` of the plan step. It runs `check.py --clean`:
    `install`, then `random`. The runner pushes only the branch of the version, waits with `gh run
    watch`, and reads the JUnit report of the run.
  - For the update, `update` installs the package of the last release, writes data, and installs the
    new one. The test that reads the data is an `e2e` test.
  - Each `live` test runs two times: with the fake, and with the real service under the ceiling of
    its row in Approved parts. Two different results are a fault of the fake.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M19` pass.

### M20 — Mutation tests and reviews

- **Refs:** MUT-002, REV-001, REV-002, REV-003; DEC-005
- **Owner:** `S/sherpa/version_checks.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_version_checks.py`
  - `test_rev_001_each_milestone_gets_one_review`
  - `test_rev_001_three_sessions_at_most_at_one_time`
  - `test_rev_002_review_gets_the_surviving_mutants_of_its_lines`
  - `test_rev_003_finding_with_no_name_is_refused`
  - `test_rev_003_finding_with_an_unknown_id_is_refused`
  - `test_rev_001_failed_review_session_gets_one_more_try`
  - `test_mut_002_time_limit_of_the_mutants_is_recorded`
- **Old tests:** the tests of the old review checklist leave.
- **Build:** `version_faults` and `is_valid_finding`, and the skill of the review.
  - All version checks and release checks start at the same time, in threads. Three sessions at most
    run at one time. The reviews wait for the mutation tests.
  - The mutation tests use `make_mutants` on the changed lines of the version that a test runs. The
    time limit is 30 minutes. A mutant that nobody ran in that time is recorded as `not run`.
  - Each milestone gets one review of its commit, in a worktree. One more review reads the diff of
    the version. The prompt gives the lines with no test and the surviving mutants of that diff.
  - A finding counts only if its first part is a requirement ID, a `DEC-NNN`, `production-level`,
    `correct`, `readable`, `tested`, `maintainable` or `spec gap`.
  - `K/code-review-sherpa/` gets the reviewer prompt of superpowers (`requesting-code-review`) and
    the list of point 32. It names no tool of a language, and it leaves `NOT_YET`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M20` pass.

### M21 — Use and hidden scenarios

- **Refs:** SCEN-001, SCEN-002, USE-001
- **Owner:** `S/sherpa/scenarios.py`, `S/sherpa/version_checks.py` and `S/sherpa/guard.py`
- **Tests first:** in `tests/test_scenarios.py` and `tests/test_version_checks.py`
  - `test_scen_001_build_session_cannot_read_a_scenario`
  - `test_scen_002_fault_does_not_hold_the_scenario`
  - `test_scen_002_wrong_scenario_is_corrected_and_runs_again`
  - `test_scen_001_scenario_of_a_staying_requirement_does_not_run`
  - `test_scen_002_second_scenario_is_written_for_a_real_fault`
  - `test_scen_001_scenario_is_not_in_a_commit`
  - `test_use_001_use_session_gets_the_installed_package_and_the_examples`
- **Old tests:** none.
- **Build:** `scenarios.py`, the skills `K/write-scenarios/` and `K/use-software/`, and the use
  session.
  - At the start of a run, one test session writes the scenarios for the requirements of the
    version. They go to `~/.sherpa/<project>-<8 characters of the hash of its path>/scenarios/`.
  - The guard refuses each tool call that names that folder, for the role `build`.
  - After the last milestone, the runner copies them into a temporary worktree and runs them with
    the `e2e` or the `ui` command. The worktree then goes away.
  - A failure goes to one test session that compares it with the spec. The fault has the ID and the
    symptom, and never the text of the scenario.
  - The session `use` gets the folder of the installed package, the examples and the settings with
    the fakes. It uses the servers of `.mcp.json` for the screens.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M21` pass.

### M22 — One round of fixes

- **Refs:** FIX-001, FIX-002, FIX-003, FIX-004
- **Owner:** `S/sherpa/fixes.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_fixes.py`
  - `test_fix_001_three_faults_of_one_module_make_one_milestone`
  - `test_fix_001_module_comes_from_the_milestone_of_the_requirement`
  - `test_fix_002_spec_gap_makes_no_milestone`
  - `test_fix_003_run_has_one_round`: a fault after the round starts no second one.
  - `test_fix_003_check_with_no_changed_file_does_not_run_again`
  - `test_fix_001_fixes_entry_names_the_milestone`
  - `test_fix_004_new_test_must_kill_the_mutant_of_its_fault`
- **Old tests:** none.
- **Build:** `fix_milestones` and `run_round`. The kinds of a fault are `behavior`, `missing test`,
  `wrong test`, `wrong fake`, `tool`, `quality` and `spec gap`.
  - If a fault names only a requirement, its module is that of `built_by`.
  - The round uses `build_milestone`. The test session gets the behavior, not the code. A milestone
    with only `tool` and `quality` faults has no test session.
  - A `missing test` fault holds its mutant. The new test counts only if `is_killed` says yes.
  - After the round, a check runs again only if its `input_hash` changed. The mutation tests run on
    the lines of the round, and one review reads its diff.
  - A fault that is left becomes a milestone of the next run and a question. A `spec gap` is only a
    question. A finding that stays gets a decision record.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M22` pass.

### M23 — Run report

- **Refs:** REP-001, REP-002; DEC-013
- **Owner:** `S/sherpa/run_report.py` and `S/dashboard.py`
- **Tests first:** in `tests/test_run_report.py`
  - `test_rep_001_report_has_the_three_counts`
  - `test_rep_001_report_lists_the_decisions_and_the_findings_that_stay`
  - `test_rep_002_failed_human_test_becomes_a_fix_milestone`
  - `test_rep_002_old_human_test_does_not_prove_a_new_package`
- **Old tests:** none.
- **Build:** `Report` and `run_report`, and its page on the dashboard.
  - The page has the three counts, the decisions, the findings that stay, the questions, the list of
    human tests and the results of the checks. It uses only `run.jsonl` and the plan.
  - Each human test has two buttons, Pass and Fail. The answer is a record with the SHA-256 of the
    package. Fail adds a fix milestone.
  - `K/sherpa/SKILL.md` reads the questions, writes each answer into the spec or the design, and
    sends the human to the approval.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M23` pass.

### M24 — Release

- **Refs:** REL-001, REL-002, REL-003
- **Owner:** `S/release.py`
- **Tests first:** in `tests/test_release.py`
  - `test_rel_001_release_refuses_each_missing_proof`: one case for each proof of Build.
  - `test_rel_001_review_findings_do_not_refuse_a_release`
  - `test_rel_002_without_records_the_id_in_the_row`
  - `test_rel_003_second_call_after_a_failed_push_does_not_publish_again`
  - `test_rel_003_release_publishes_the_package_that_passed`
- **Old tests:** the tests of the archive, of the versions of the packages and of the milestones in
  the commit titles leave.
- **Build:** write `S/release.py` again.
  - It refuses, with a list, if a proof is not there for the last files: the full checks, the hidden
    scenarios, the release checks, the checksum, and a test or a human test that passed for each
    requirement.
  - Then it publishes, merges into `main`, tags, pushes and adds the row to `docs/releases.md`. Each
    step first looks if it is already done, so a second call continues after a failure.
  - The file leaves `NOT_YET`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M24` pass.

### M25 — Measures and causes

- **Refs:** MEAS-001, MEAS-002, MEAS-003, INIT-003; DEC-007
- **Owner:** `S/sherpa/measures.py`, `S/sherpa/VERSION` and `S/dashboard.py`
- **Tests first:** in `tests/test_measures.py`
  - `test_meas_001_measures_have_the_names_and_the_targets_of_the_design`: the test holds a copy of
    the table of point 41, because no test reads `docs/`.
  - `test_meas_001_each_measure_has_a_value_after_a_fake_run`
  - `test_meas_001_measure_with_no_data_shows_no_value`: not 0.
  - `test_meas_002_cause_that_occurs_two_times_is_marked`
  - `test_meas_003_run_record_has_the_version_of_sherpa`: the value of `S/sherpa/VERSION`.
  - In `tests/test_build_instance.py`, `test_init_003_new_project_has_the_version_of_sherpa`: the
    file of the project is equal to the file of the skill.
- **Old tests:** `test_init_001_new_project_has_no_file_for_a_language` gets
  `scripts/sherpa/VERSION` in its fixed list.
- **Build:** `MEASURES`, `values` and the part of the dashboard.
  - `MEASURES` has one entry for each row of the table of point 41: group, name, target and the
    function that gives the value from the records and the trailers of the commits.
  - `S/sherpa/VERSION` holds `unreleased`. The record `run` has the versions of Sherpa (from this
    file), of the plugin and of the models.
  - A stop has a cause key, such as `usage-limit` or `session-failed`. The dashboard counts each key
    over all runs, and it marks a key with a count of two or more as a change to Sherpa.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M25` pass.

### M26 — Documents

- **Refs:** WAY-001, NFR-001, NFR-003
- **Owner:** `A/docs/workflow.md`, `A/docs/workflow.html`, `README.md`, `A/README.md` and
  `CLAUDE.md`
- **Tests first:** in `tests/test_assets.py`
  - `test_way_001_workflow_names_each_step_of_the_design`
  - `test_nfr_003_removed_parts_are_not_named`: a search for each name of `docs/design.md`, section
    2.8, finds nothing in `skills/` and `README.md`. It skips `CLAUDE_GOLDEN.md.646`, which never
    changes.
  - `test_nfr_001_not_yet_is_empty`
- **Old tests:** the tests that compare the old page or the old workflow with a skill leave. The
  test of the hash of the page stays.
- **Build:** write the two files of the workflow again, then the two README files and `CLAUDE.md`.
  - `A/docs/workflow.md` owns the rules of the new workflow. `A/docs/workflow.html` comes from
    `docs/references/sherpa-design/workflow.html`, with no history of Sherpa. The page gets its new
    hash last.
  - `CLAUDE.md` loses the paragraph "Redesign", because the target and the code agree.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M26` pass.

## Trial projects

The last work, after the run, with the human in a chat (point 48). The runner does not do it.

**Needs the human:** the answers of two short interviews, and two approvals for each project.

1. Install the skill from the branch `rebuild` in a second profile of Claude Code
   (`CLAUDE_CONFIG_DIR`). The human signs in there one time.
2. Build two small projects of different types, for example a command-line tool in Python and a
   browser game in TypeScript. Each one has three to five milestones.
3. Record the table of measures of each run as the baseline.
4. In a copy of each project, put one fault of each kind of points 27 and 28 into the code, one at a
   time. See that the check refuses each one.
5. Repair each case that stops a run. Make a general rule only for a cause that occurs two times.
6. Merge `rebuild` into `main`, tag it with the date, and copy the skill to the folder of the user.
   Delete the files of the rebuild in `scripts/`, and put the new workflow in place of
   `docs/workflow.md`. `docs/spec.md` and `docs/design.md` stay for the life of Sherpa.

**Done when:** each run ends with 0 stops, or each stop has a repair and a second run with 0 stops.
