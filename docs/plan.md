# Plan

The milestones that build [spec.md](spec.md) by [design.md](design.md), in their order.
`scripts/milestones-runner.py` builds them. A milestone leaves this file in the commit that finishes
it, and the git history keeps it. [workflow.md](workflow.md) has the loop, the rules and the
templates. A point is a number of
[design-choices.md](references/sherpa-design/design-choices.md).

Run it on the branch `rebuild`, in a terminal:

```bash
conda activate sherpa
python scripts/milestones-runner.py
```

- One call builds all the milestones, with no `--end`, so that a fix milestone that the run adds
  is in the range.
- The decider of `workflow.md` answers each question and does the human test of M17. The user
  approved its decisions in advance (December 19, 2026). Read `.claude/logs/decisions.log` after
  the run.
- Do not edit the repository during a run.
- If the run stops, it says why. If it left changes in the tree, add `--resume` to continue them.
- A `blocked` milestone has a question in its block. `workflow.md` says how to answer it.
- You can change a model or an effort in the table before a run.

**Next milestone number: M44**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M37** Run review | After each run, a session finds the causes of the stops and the blocks, and a script counts them in the cause list | opus | high | no | blocked |

## Milestones

### M37 — Run review

- **Refs:** LEARN-001, LEARN-002, LEARN-003, LEARN-004, LEARN-005; DEC-123, DEC-124, DEC-125,
  DEC-126
- **Owner:** `S/sherpa/run_review.py`, `S/sherpa/measures.py`, `S/milestones-runner.py`,
  `A/docs/unapproved-ideas.md`, `A/docs/workflow.md` and `A/docs/workflow.html`
- **Tests first:** in `tests/test_run_review.py`
  - `test_learn_001_stop_and_block_give_two_lines_with_the_count_1`: EX-082.
  - `test_learn_001_known_key_raises_its_count_and_adds_no_line`
  - `test_learn_001_key_that_is_not_in_the_list_counts_as_other`
  - `test_learn_001_review_run_option_reviews_only_the_named_run`
  - `test_learn_002_line_with_the_count_1_proposes_no_change`: EX-083.
  - `test_learn_003_line_with_the_count_2_proposes_one_change`: EX-084.
  - `test_learn_004_run_review_changes_no_spec_design_or_plan`: EX-085.
  - `test_learn_005_failed_session_gives_a_fault_record_and_no_stop`: EX-086.
  - In `tests/test_assets.py`, `test_learn_001_ideas_file_has_the_cause_list`:
    `A/docs/unapproved-ideas.md` has the section "Causes from the runs".
- **Old tests:** `test_way_001_workflow_names_each_step_of_the_design` gets the step run review
  between run report and release. The test of the hash of `A/docs/workflow.html` stays.
- **Build:**
  - `CAUSE_KEYS` in `S/sherpa/measures.py` (DEC-124). MEAS-002 reads the same keys.
  - `S/sherpa/run_review.py` with `causes_of`, `add_causes` and `run_review` (DEC-123,
    DEC-125). The prompt of the session gives the records with their numbers, the keys, and the
    form of a `CAUSE` line.
  - The runner calls `run_review` after the run report, and it has the option `--review-run RUN`
    (DEC-126).
  - `A/docs/unapproved-ideas.md` gets the empty section "Causes from the runs", with the form of a
    line.
  - `A/docs/workflow.md` gets the step run review after the run report, and the gate of the
    release: the human approves or rejects each proposed change. `A/docs/workflow.html` shows the
    step, and its stamp gets the new hash last.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M37` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_run_review.py:450 | LEARN-001 (DEC-165(4)) | `run_review` counts each CAUSE line the model gives, even for a run with no stop and no review fault, so the list can get a cause that does not exist. Add a test: a clean run plus a CAUSE line must leave the list unchanged. Repair in `run_review.py:444`: count no cause when `has_cause(root, run)` is False. (requirement LEARN-001 in docs/spec.md)
  - FINDING: medium | tests/test_release.py:406 | REL-001 (DEC-165(8)) | No test covers `release._same_files`. Add one: proofs of commit C still count after a "Run review of" commit that changes only `docs/unapproved-ideas.md`, and stop counting after a commit that changes another file. (requirement REL-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the two findings are real. Add the two tests below, and
  repair only what the first one needs. DEC-165(4) and DEC-165(8) of the branch already say the two
  behaviors, so add no decision, and change no other test and no other behavior.
  - Finding 1 (LEARN-001, DEC-165(4)): the test session adds
    `test_learn_001_run_with_no_stop_and_no_block_adds_no_cause` to `tests/test_run_review.py`,
    with the helpers of that file. `write_log` writes a run with no record `stop` and no record
    `fault`: `("run", START)`, `("milestone", PASSED)`, `("run", END)`. `FAKE_CLAUDE_REPORT` is a
    `cause_report` with one complete CAUSE line of the key `usage-limit`, whose record number is
    the line of the record `milestone` of that run in `run.jsonl` (a record of the run, so the
    test fails before the repair). The test asserts: `run_review(project.root, RUN_A)` is True,
    the bytes of `docs/unapproved-ideas.md` are the same as before, `git rev-parse HEAD` is the
    same as before, and the log has no record `fault` with the source `run-review`.
  - The repair of finding 1 is in `run_review` of
    `skills/project-init/assets/scripts/sherpa/run_review.py`: when `has_cause(root, run)` is
    False, it counts no cause. It does not call `add_causes`, it does not commit, it adds no
    record for the CAUSE line, and it gives True when the session finished. The session still
    starts for each run, and a session that does not finish still gives the record `fault`
    (LEARN-005, DEC-126). A run with a record `stop` or a record `fault` of a review does not
    change.
  - Finding 2 (REL-001, DEC-165(8)): the test session adds
    `test_rel_001_proofs_count_below_a_commit_of_the_cause_list_alone` to `tests/test_release.py`,
    with the helpers of that file. `prove(project)` writes the proofs of the commit of the version.
    Then `project.commit("docs/unapproved-ideas.md", <a text>, "Run review of run-1")` adds a
    commit that changes only that file: `release_problems(project.root, ())` is `[]`. Then
    `project.commit("src/total.py", "TOTAL = 1\n", "Change the total")` adds a commit that changes
    another file: `release_problems(project.root, ())` has a line that names each group of
    `GROUPS`, and `check_refused(project)` passes. The code has this behavior, so the test can pass
    at once. If it fails, the build session repairs `_same_files` or `counted_proofs` in
    `skills/project-init/assets/scripts/release.py`, and the test does not change.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | skills/project-init/assets/scripts/milestones-runner.py:653 | LEARN-001: an error that the code hides, and a comment that disagrees with the code | Only `check.CheckError` is suppressed. `recover` → `version_branch` → `repository.version_name` can raise ValueError (and the read of the spec can raise OSError). The run review and the last line then do not run, and the runner ends with a traceback, although the comment says "the review still runs". Catch `(check.CheckError, ValueError, OSError)`, as `enter_version` does. (requirement LEARN-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.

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
