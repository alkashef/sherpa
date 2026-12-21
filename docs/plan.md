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
| **M42** Proofs of a release | The runner records each group of checks that passed, so that a version can be released | opus | high | no | approved |
| **M43** Proof of the hidden scenarios | A stop of the writing of the hidden scenarios gives no proof of that group | opus | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |
| **M37** Run review | After each run, a session finds the causes of the stops and the blocks, and a script counts them in the cause list | opus | high | no | open |

## Milestones

### M42 — Proofs of a release

- **Refs:** REL-001
- **Owner:** `S/milestones-runner.py` and `S/sherpa/fixes.py`
- **Tests first:** in `tests/test_runner.py`
  - `test_rel_001_checks_that_pass_give_a_proof_for_each_group`: after the checks after the last
    milestone, the last run has one record `proof` for each group (`full checks`,
    `hidden scenarios`, `release checks`), with the commit of `HEAD`, the checksum of
    `run_report.package_checksum` and the requirement IDs of the passed cases.
  - `test_rel_001_group_with_a_fault_that_is_left_gives_no_proof`
  - `test_rel_001_round_of_fixes_gives_the_proofs_of_its_commit`: after the round of fixes, the
    proofs name the commit of `HEAD` after the round.
  - `test_rel_001_release_of_a_run_with_its_proofs_is_not_refused`: a run with no fault that is
    left, then `release_problems` gives `[]`.
- **Old tests:** none.
- **Build:** the runner adds the records `proof` of DEC-152(1), with the checksum of DEC-155(1).
  - The checks after the last milestone, and again the checks after the round of fixes (DEC-139),
    keep the names of their passed cases for each group, not only their faults.
  - A group with no fault that is left gets one record `proof`. A check that does not apply passes.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M42` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/milestones-runner.py:491 | REL-001, DEC-158(2): with a package, `Proofs(scenarios=True)` is set even when no hidden scenario ran. For example, `start_scenarios` stops on an unexpected error and returns `[]` with no fault, so `runnable` is empty, `scenario_faults` gives `[]`, and the `hidden scenarios` group gets a proof without any scenario having run | Set `scenarios` true only when `scenarios.SOURCE` is in `proofs.passed`, or when no scenario was due (no `e2e`/`ui` row selects one). Make the stop in `start_scenarios` also give a `scenarios` fault. (requirement REL-001 in docs/spec.md)
  - FINDING: high | tests/test_runner.py:1178 | REL-001: no test catches a `hidden scenarios` proof when the project has a command `build` but no scenario ran | Add a test: a package project whose scenario writer stops, or writes no scenario. Assert that the last run has no `hidden scenarios` proof, and that `release_problems` names that group. (requirement REL-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is (the user chose this on December 21, 2026). The milestone had
  its round of repair, so the two findings do not block the merge. Finding 1 is a real fault of
  REL-001: a release can pass with no hidden scenario run. Finding 2 is the test that is missing for
  that fault. No later milestone of the plan repairs them, so the fix milestone M43 below runs
  next. It does not turn the stop of `start_scenarios` into a fault, because DEC-143(3) says that
  this stop gives no fault. In that run, the group `hidden scenarios` gets no proof instead.

### M43 — Proof of the hidden scenarios

- **Refs:** REL-001
- **Fixes:** M42
- **Owner:** `S/milestones-runner.py`
- **Tests first:** in `tests/test_runner.py`. Write the rule of Build in the comment of each test.
  - `test_rel_001_scenario_writer_that_stops_gives_no_hidden_scenarios_proof`:
    - The project is `make_package_proof_run` with the total `total 4\n`, as in the test of the
      checksum of the package file. The session that writes the hidden scenarios stops on an error
      that nobody expects (DEC-143(3)), so no scenario is written.
    - The test asserts these. The log has one record `stop` with the cause `unexpected-error`. The
      last run has a record `proof` for `full checks` and for `release checks`, and none for
      `hidden scenarios`, after the checks and after the round of fixes. `release_problems` gives
      a line that names `hidden scenarios`.
  - `test_rel_001_package_with_no_scenario_to_write_keeps_its_hidden_scenarios_proof`: the project
    is the same package sample with no row `e2e` and no row `ui` that has a command, so no
    scenario is due. The last run has one record `proof` for each of the three groups.
- **Old tests:** none.
- **Build:** a stop of the writing of the hidden scenarios gives no proof of that group.
  - The fault: `checked_faults` gives `Proofs(full=True, scenarios=True)` after a package builds.
    When the writing stops on an error that nobody expects, `start_scenarios` returns `[]`. Then
    `scenario_faults` has no scenario to run and gives `[]`, so the group `hidden scenarios` gets a
    proof, but no scenario ran (REL-001, DEC-158(2)).
  - The rule: when `start_scenarios` stops, the run has no proof of the group `hidden scenarios`,
    after the checks and after the round. The stop gives no fault, so the round and DEC-143(3) do
    not change, and the stop stays a record `stop`. The release then refuses and names the group.
    A package with no scenario to write, and a project with no command `build`, still get the
    proof (DEC-158(2)).
  - The stop has no fault, so the runner needs another sign of it for `checked_faults`. Change only
    the runner.
  - Design: add one row to the table Decisions of `docs/design.md`, with the next free number and
    the Status `Proposed`. Its text is the rule above, as an addition to DEC-158(2) and
    DEC-143(3). Its Why is the fault above, and it ends with `auto-decided for M42`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M43` pass.

### M26 — Documents

- **Refs:** WAY-001, NFR-001, NFR-003
- **Owner:** `A/docs/workflow.md`, `A/docs/workflow.html`, `README.md`, `A/README.md` and
  `CLAUDE.md`
- **Tests first:** in `tests/test_assets.py`
  - `test_way_001_workflow_names_each_step_of_the_design`: `A/docs/workflow.md` names these steps
    in this order: spec, screens, spec approval, design, plan, question gate, design approval, run,
    run report, release.
  - `test_nfr_003_removed_parts_are_not_named`: the test holds a copy of the names, because no test
    reads `docs/`: `ste_lint.py`, `cleanup.py`, `bugs.md`, `find-bugs`, `mutation.yml`,
    `check.yml`, `--tests-only`, `--review-only` and `SCN-`. It finds none in the files of
    `skills/` that git tracks, and none in `README.md`. It skips `CLAUDE_GOLDEN.md.646`.
  - `test_nfr_001_not_yet_is_empty`: `tests/helpers.py` has no `NOT_YET` and no `is_not_yet`. In
    the same change, `test_nfr_001_new_project_names_no_language` and
    `test_nfr_001_shipped_scripts_name_no_language` lose the call.
- **Old tests:** each test of `tests/test_assets.py` that reads `A/docs/workflow.md` or
  `A/docs/workflow.html` leaves. A test that also reads a skill keeps its lines on the skill.
  `test_the_other_pages_show_the_plan_the_build_and_the_release` loses its line on the known bugs.
  The test of the hash of the page stays.
- **Build:** write the two files of the workflow again, then the two README files and `CLAUDE.md`.
  - `A/docs/workflow.md` owns the rules of the new workflow. `A/docs/workflow.html` comes from
    `docs/references/sherpa-design/workflow.html`, with no history of Sherpa, no point number and
    no name of `principles.md` or `design-choices.md`: it cites `docs/workflow.md`. The page gets
    the stamp `workflow-md-sha256` with its new hash last.
  - `S/dashboard.py` loses the table of `docs/bugs.md`.
  - `CLAUDE.md` loses the paragraph "Redesign", because the target and the code agree.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M26` pass.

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
