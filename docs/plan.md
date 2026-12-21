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

**Next milestone number: M42**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M22** One round of fixes | Each fault becomes a fix milestone, one time | opus | high | no | approved |
| **M39** Numbers in the round of fixes | A requirement that moves in the round keeps its milestone | opus | high | no | open |
| **M40** Missing test of a mutant | A finding at a mutant that survived is a missing test with its mutant | opus | high | no | open |
| **M41** No package after the round | The e2e and ui checks do not run again when the package does not build | opus | high | no | open |
| **M23** Run report | One page has all that needs the human | sonnet | high | no | open |
| **M24** Release | The release refuses a package with no proof | opus | high | no | open |
| **M25** Measures and causes | Each measure of point 41 has a value, and Sherpa has a version | sonnet | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |
| **M37** Run review | After each run, a session finds the causes of the stops and the blocks, and a script counts them in the cause list | opus | high | no | open |

## Milestones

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
  - The runner calls `write_scenarios` with the milestones of the run before the first session, and
    `scenario_faults` with the package after the last milestone, with the other version checks
    (DEC-131). Their faults go into the round.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M22` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/sherpa/fixes.py:397 | EX-071 / FIX-003: a full check that fails after the round (for example `unit` or `security`) gives a `tool` fault with no module and no requirement. `planned` drops it, so `_next_plan` makes no fix milestone for the next run, and the fault is only a question. The module docstring (lines 13-15) says that such a fault becomes a fix milestone of the next run, which is not true. | Give the fault of a failed full check a module (the files of its failed cases, or the module of the round's fix milestone), or change DEC-139(1) and EX-071 with the user's approval.
  - FINDING: high | tests/test_fixes.py:501 | EX-071 / FIX-003: `test_fix_003_check_whose_file_changed_runs_again_and_its_failure_is_left` checks only that the failure of `security` is a question. It passes when the next run gets no fix milestone. | Assert that the plan of the version holds one fix milestone of the next run for the failed check, in the commit `Plan of the next run`.
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the two findings are one real fault. EX-071 and point 33
  give a check that fails after the round a fix milestone of the next run, and the code gives only
  a question. No later milestone repairs it. Do only this repair.
  - The rule (the new DEC-145): for the plan of the next run, a fault after the round that is not
    a `spec gap` and that has no module after `built_by` gets the module of the round. The module
    of the round is the module of the first fix milestone of the round, in its order, that passed.
    So the fault gets a fix milestone of the next run, together with the other faults of that
    module (FIX-001). The fault is still a question too: the fault that `run_round` gives back and
    its record `fault` that stays do not change, and they keep their empty module.
    - The rule applies to each fault that `checks_after` gives: a full check that failed, a
      finding of the review of the round with no requirement, a fault of the update, of the clean
      machine or of the `live` tests, and the fault of an error (DEC-143(2), DEC-144(1)).
    - When no fix milestone of the round passed, the fault is only a question, as before.
    - The round itself does not change. A fault with no module makes no milestone in the round
      (DEC-139(1)). This includes the fault of a full check that failed before the round
      (DEC-143(1)).
  - Code: in `skills/project-init/assets/scripts/sherpa/fixes.py`:
    - `planned(root, faults, place="")`: a fault that has no module after `module_of` gets the
      module `place`. With an empty `place`, it makes no milestone, as before.
    - `_next_plan(root, faults, place)` makes the milestones with `planned(root, faults, place)`
      and gives them to `commit_plan`. The rest of `_next_plan` stays (DEC-144(2)).
    - `_round` gives `_next_plan` the module of the round: the `module` of the milestone of the
      first item of `_round_work` for which `build_fix` gave the state `lanes.PASSED`, or `""`
      when none passed. `left_after` can give it together with the faults that are left.
    - `fix_milestones(root, faults)` keeps its form and its result. `_round_work`, `module_of`,
      `fixes_of`, `full_again`, `record_left`, and `full_checks` of `milestones-runner.py` do not
      change.
    - Correct the docstrings of `planned`, `_next_plan` and `run_round`. Then the last sentence of
      the docstring of the module is true.
  - Design: in `docs/design.md` of the branch, add the row DEC-145 below DEC-144, with the Status
    `Proposed`. Its text is the rule above, as an addition to DEC-139(1) and DEC-139(5). Its Why:
    the last review of M22 found that a full check that failed after the round gave a fault with
    no module, so the next run got no fix milestone, against EX-071. The round changed a file that
    the check reads, so the module of the round is the nearest place. End the Why with
    `auto-decided for M22`.
  - Tests: in `tests/test_fixes.py`, change one test and add one test. Write the rule in the
    comment of each one. `check_next_run_committed` can get a parameter that selects the
    milestone.
    - Change `test_fix_003_check_whose_file_changed_runs_again_and_its_failure_is_left`: keep each
      assertion, and add these. In the plan of the version
      (`made.version_plan(tmp_path / "version-plan")`), exactly one milestone has a build step
      that names the check `security`. Its module is `src/total.py`, and its `fixes` hold 1. The
      version has exactly one commit whose subject starts with `Plan of the next run`. The subject
      is `Plan of the next run: M<n>` with the number of that milestone. The body has
      `Sherpa-Run:` and no `Sherpa-Milestone:`. `git status --porcelain -- docs/plan.md` gives no
      line.
    - Add `test_fix_003_fault_with_no_module_after_the_round_gets_a_fix_milestone_of_the_next_run`,
      in the form of `test_fix_003_run_has_one_round`. The project is
      `make_total(tmp_path, monkeypatch, steps, WRONG_CODE)`, and the call is
      `run_round(made.root, [WRONG_TOTAL])`. The steps are `TEST_STEP` for the role `test`,
      `REPAIR_STEP` for the role `build`, and one step for the role `review`. The report of that
      step is one line with four parts, in the form of the constant `FINDING` of the file: the
      first part is `production-level`, the second is `src/total.py:6`, the third is
      `The total stops when a number is a text.`, and the fourth is
      `Give an error with a message.`. The test asserts these: the round started one test
      session, one build session and one review session. The faults that `run_round` gives
      back hold exactly one fault with the source `review`: its kind is `quality`, and it has no
      requirement. Exactly one record `fault` of the kind `quality` with the source `review`
      stays. In the plan of the version, exactly one milestone has a build step that holds
      `The total stops when a number is a text.`, and its module is `src/total.py`. The commit
      `Plan of the next run: M<n>` and `docs/plan.md` are as in the test above.
    - Change no other test. If the rule makes an assertion of an older test wrong, correct only
      that assertion.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_fixes.py:969 | LANE-003 / FIX-001 | `_round_work` (skills/project-init/assets/scripts/sherpa/fixes.py:558) gives numbers to all fix milestones (for example M10 and M11), then writes back the plan file with its old counter. When M10's build session gives a CANNOT line, `finish` calls `add_milestone(moved_milestone(...))`, and the counter gives the moved requirement M11. That commit goes into the version. Then `clean_branch` for the fix M11 finds an M11 already and adds no block, so the build session reads the block of the moved requirement, and `finish` removes the wrong milestone. Repair: give each fix milestone its number only on its own clean branch, just before its build (or keep the counter above the round's numbers). Add a test with two modules where the first fix milestone sends a CANNOT line, and assert that the moved milestone and the second fix milestone get different numbers. (requirement LANE-003 in docs/spec.md)
  - FINDING: high | tests/test_fixes.py:947 | FIX-004 | No code makes a fault `Fault(kind="missing test", mutant=...)`. `version_checks.finding_kind` (skills/project-init/assets/scripts/sherpa/version_checks.py:574) gives only `behavior`, `quality` or `spec gap`, and a mutant that survives goes only into the review prompt. So `kill_problems` always gives `[]`, and point 31 ("the script checks that the new test kills the mutant") does not happen in a real run. `test_fix_004_new_test_must_kill_the_mutant_of_its_fault` makes the fault by hand, so it passes. Repair: turn a finding about a mutant that survived into a `missing test` fault that holds the `Mutant` (`finding_fault` / `mutation_tests`). Add a test that starts from a mutant that survived and goes through `run_round`, with no fault made by hand. (requirement FIX-004 in docs/spec.md)
  - FINDING: high | tests/test_fixes.py:540 | PKG-001 | In `rows_again` (skills/project-init/assets/scripts/sherpa/fixes.py:434), when `build_package` fails after the round, `full_again(root, names)` still runs `e2e` or `ui` when their hash changed. They run with no `SHERPA_PACKAGE`, so `{folder}` is the root, not the installed package. The runner skips the full checks after a second fault of the package (DEC-116(1)). Repair: in the branch with no package, remove `check.CHANGED_ONLY` from `names`. Add a test with a build command that fails after the round and a changed `e2e` file, and assert that `e2e` does not run again. (requirement PKG-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The milestone had its round of repair (the Approval above),
  so the three findings do not block the merge. Each finding is a real fault, and no later
  milestone of the plan repairs it. Each one has a fix milestone below, which runs next:
  - M39: the milestone of a requirement that moves in the round gets the number of the next fix
    milestone, and that fix milestone removes it (LANE-003).
  - M40: no code makes a `missing test` fault with its mutant, so no new test is checked on a
    mutant in a real run (FIX-004).
  - M41: the `e2e` and `ui` checks run again on the files of the project when the package does
    not build after the round (PKG-001).

### M39 — Numbers in the round of fixes

- **Refs:** LANE-003
- **Fixes:** M22
- **Owner:** `S/sherpa/fixes.py`
- **Tests first:** in `tests/test_fixes.py`
  - `test_lane_003_requirement_that_moves_in_the_round_keeps_its_milestone`: write the rule of
    Build in its comment.
    - The project is `make_project` with `LANE_SPEC` and two built milestones. M1 is Total, with
      the refs `CALC-001, CALC-002, EX-001, EX-002`, the module `src/total.py`, and the file
      `src/total.py` with `WRONG_CODE`. M2 is Product, with the refs `CALC-003, EX-003`, the
      module `src/product.py`, and the file `src/product.py` with `PRODUCT_CODE` in which `a * b`
      is `a + b`.
    - The call is `run_round` with three faults of the kind `behavior`, in this order:
      `WRONG_TOTAL`, a fault of CALC-002 with the module `src/total.py`, and a fault of CALC-003
      with the module `src/product.py`. The text of a fault names no other requirement.
    - The steps of the role `test`: one with the `when` `CALC-001`, which writes `TOTAL_FILE` with
      `TOTAL_TEST` and `AVERAGE_FILE` with `AVERAGE_TEST`, and one with the `when` `CALC-003`,
      which writes `PRODUCT_FILE` with `PRODUCT_TEST`.
    - The steps of the role `build`: one with the `when` `CALC-001`, which writes `src/total.py`
      with `TOTAL_CODE` and reports the line of the constant `CANNOT` of `tests/test_lanes.py`
      (the session cannot build CALC-002), and one with the `when` `CALC-003`, which writes
      `src/product.py` with `PRODUCT_CODE`.
    - The test asserts these. In the version, `src/total.py` holds `TOTAL_CODE`, `src/product.py`
      holds `PRODUCT_CODE`, `TOTAL_FILE` holds `TOTAL_TEST`, `PRODUCT_FILE` holds `PRODUCT_TEST`,
      and `AVERAGE_FILE` is not there. In the plan of the version (`made.version_plan`), exactly
      one milestone holds CALC-002: it has a Stays reason, and it does not hold CALC-001. No
      milestone of that plan holds CALC-003. The records `milestone` (`made.ended()`) are two,
      each with the state `passed`, with two different numbers, and neither number is the number
      of the milestone of CALC-002.
- **Old tests:** none.
- **Build:** each fix milestone of the round gets its number just before its build.
  - The fault: `_round_work` gives each fix milestone of the round its number at the start, and
    then writes back the plan file with its old counter (DEC-141(2)). When the build session of a
    fix milestone reports a CANNOT line, `lanes.finish` adds the milestone of the moved
    requirement with the next number of the plan. That number is the number of the next fix
    milestone of the round. Then `lanes.clean_branch` adds no block for that fix milestone, and
    its `finish` removes the milestone of the moved requirement.
  - The rule: in `left_after`, before `build_fix`, the item gets a new number from `add`: the
    next free number of the plan of the root at that time, above each record `milestone`. Then
    the plan file gets back its text from before, as in `_round_work`. So a milestone that an
    earlier fix milestone of the round put into the plan of the version (a moved requirement, or
    a fix milestone that stays) never has the number of a later fix milestone.
  - The rest of DEC-141(2) stays: the root holds no change of the plan while the round works,
    and only the clean branch of a fix milestone holds its block. Change only `fixes.py`:
    `lanes.py`, `documents.py` and the runner do not change. Correct the docstrings of
    `_round_work` and `left_after`.
  - Design: add one row to the table Decisions of `docs/design.md`, with the next free number
    and the Status `Proposed`. Its text is the rule above, as an addition to DEC-141(2). Its Why
    is the fault above, and it ends with `auto-decided for M22`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M39` pass.

### M40 — Missing test of a mutant

- **Refs:** FIX-004
- **Fixes:** M22
- **Owner:** `S/sherpa/version_checks.py` and `S/sherpa/fixes.py`
- **Tests first:** in `tests/test_version_checks.py` and `tests/test_fixes.py`. Write the rule of
  Build in the comment of each test. A finding below is one line of a report, in the form of the
  constant `FINDINGS_REPORT` of `tests/test_version_checks.py`, with four parts.
  - In `tests/test_version_checks.py`,
    `test_fix_004_finding_at_a_mutant_that_survived_is_a_missing_test`:
    - The project is `make_version` with `SURVIVOR_MILESTONE`, and the call is
      `version_faults(made.root, package)`. The mutant of line 6 of `src/total.py` (`IF_LINE`,
      `MUTANT_TEXT`) survives, and the mutant of line 8 does not.
    - The one step of the role `review` reports three findings, each with the first part
      `CALC-001`. The first: `src/total.py:6`, then
      `Missing test: no test gives the total of two equal numbers.`, then
      `Add a test of the numbers 2 and 2.`. The second: `src/total.py:8`, then
      `Missing test: no test gives the total of two large numbers.`, then
      `Add a test of two large numbers.`. The third: `src/total.py:6`, then
      `The total of 2 and 2 is 5.`, then `Add the two numbers.`.
    - The test asserts these, for the faults with the source `review`. One or more faults hold
      `two equal numbers` in their text. Each one has the kind `missing test`, the requirement
      `CALC-001`, and a mutant with the file `src/total.py`, the line 6 and `MUTANT_TEXT` in its
      new line. One or more faults hold `two large numbers`, and one or more hold
      `The total of 2 and 2 is 5.`. Each of these has the kind `behavior`, the requirement
      `CALC-001` and no mutant.
  - In `tests/test_fixes.py`, `test_fix_004_missing_test_of_a_review_must_kill_its_mutant`, with
    the two cases `weak` and `strong`. No fault is made by hand.
    - The project is `make_project` with `LANE_SPEC` and one built milestone: M1, Total, with the
      refs `CALC-001, EX-001`, the module `src/total.py`, and two files: `src/total.py` with
      `TOTAL_CODE`, and `tests/test_calc_001_zero.py` with one test, which asserts
      `total(2, 0) == 2`. So the mutant of line 6 (`return a - b`) survives.
    - The steps of the role `review` are three. The first and the second report one finding:
      `CALC-001`, then `src/total.py:6`, then
      `Missing test: no test gives the total of two numbers above 0.`, then
      `Add a test of the numbers 1 and 3.`. The third reports `Done.`, for the review of the
      round.
    - The one step of the role `test` writes `TOTAL_FILE`. `strong`: with `TOTAL_TEST`, which
      kills the mutant. `weak`: with one test of CALC-001 that asserts `total(5, 0) == 5`, which
      passes on the mutant.
    - The test first calls `version_faults(made.root, None)` and asserts: one or more faults have
      the source `review`, and each one has the kind `missing test`, the requirement `CALC-001`,
      and a mutant with the file `src/total.py`, the line 6 and `a - b` in its new line. Then it
      calls `run_round` with these faults.
    - Then it asserts these. The prompt of the first test session holds
      `no test gives the total of two numbers above 0` and does not hold `a - b`, and its folder
      has no file below `src/`. `strong`: `TOTAL_FILE` in the version holds `TOTAL_TEST`, and no
      fault of CALC-001 is left. `weak`: `TOTAL_FILE` is not in the version, and one or more
      faults of CALC-001 are left, each with the kind `missing test`.
- **Old tests:** none.
- **Build:** a finding of a review at a mutant that survived becomes a `missing test` fault that
  holds the mutant.
  - The fault: no code makes a fault of the kind `missing test` with its mutant. `finding_fault`
    gives only `behavior`, `quality` or `spec gap`, so `kill_problems` of `fixes.py` checks no new
    test on a mutant in a real run (point 31).
  - The rule: a valid finding of a review is a `missing test` when these three are true. (1) Its
    first part is a requirement ID. (2) Its third part starts with the words `missing test`, in
    any case, after its spaces. (3) Its second part, with no space at its ends, is the
    `<file>:<line>` of a mutant that survived, as the prompt of this review shows it
    (`shown_line`). Then the fault has the kind `missing test`, the requirement of the first
    part, and that mutant in its field `mutant`. Its text, its source and its module are as they
    are now. Each other finding gives the fault that it gives now.
  - Code: in `version_checks.py`, `finding_fault` gets the `Changed` of `run_reviews` and applies
    the rule. `review_prompt` gets one more line, which tells the review how to report a mutant
    that changes a behavior of the spec: the requirement ID, then the `<file>:<line>` of the
    mutant from the list of the prompt, then a fault that starts with `Missing test:` and says
    the behavior that no test examines, with no text of the code. `version_checks.py` and
    `fixes.py` use one constant for the kind. `kill_problems` and the round do not change.
    Change no skill file.
  - Design: add one row to the table Decisions of `docs/design.md`, with the next free number
    and the Status `Proposed`. Its text is the rule above, as an addition to the decision that
    gives the kind of a finding (`finding_kind`) and to DEC-139(3). Its Why is the fault above,
    and it ends with `auto-decided for M22`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M40` pass.

### M41 — No package after the round

- **Refs:** PKG-001
- **Fixes:** M22
- **Owner:** `S/sherpa/fixes.py`
- **Tests first:** in `tests/test_fixes.py`
  - `test_pkg_001_e2e_and_ui_do_not_run_again_when_the_package_does_not_build`: write the rule
    of Build in its comment.
    - The project is `make_total` with no step and `TOTAL_CODE`, then `add_package`, which gives
      the log folder of the package tool.
    - Then the version gets one more commit. The Tools table gets the rows of `lane_rows`, the
      rows of `package_rows` with that log folder, and a row `dependencies` with the command
      `made.project.tool("scan", "dependencies")` and the Files cell `config/*.txt`. The file
      `config/settings.txt` is new. The file `app/MANIFEST` gets the manifest of
      `FAILURES["build"]` of `tests/test_package.py`, which names a missing file, so the command
      `build` fails.
    - The call is `rows_again(made.root, ["dependencies", "e2e", "ui"])` of `sherpa.fixes`, in
      `without_error`.
    - The test asserts these. The package tool has no call with the action `check` (`calls` of
      `tests/test_package.py`), so neither `e2e` nor `ui` ran on the files of the project. The
      scan `dependencies` ran one time (`made.project.calls`). The faults hold exactly one fault
      with the source `build`, and no fault with the source `e2e` or `ui`.
- **Old tests:** none.
- **Build:** with no package after the round, the `e2e` and `ui` checks do not run again.
  - The fault: in `rows_again`, when the package does not build after the round (`new_package`
    gives a fault), `full_again(root, names)` still runs `e2e` and `ui` when their hash changed.
    They run with no `SHERPA_PACKAGE`, so `{folder}` is the root: the tests run on the files of
    the project, not on the installed package (PKG-001). After a second fault of the package,
    the runner runs no full check for the same reason (DEC-109(4)).
  - The rule: when `new_package` gives a fault, the names of `check.CHANGED_ONLY` (`e2e` and
    `ui`) leave `names` before `full_again`. Each other check whose hash changed still runs
    again (FIX-003), and the fault of the package stays in the result. A project with no command
    `build` (`new_package` gives None) does not change: its `e2e` and `ui` tests run on the files
    of the project (DEC-021).
  - Change only `rows_again` of `fixes.py` and its docstring.
  - Design: add one row to the table Decisions of `docs/design.md`, with the next free number
    and the Status `Proposed`. Its text is the rule above, as an addition to DEC-140(3). Its Why
    is the fault above, and it ends with `auto-decided for M22`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M41` pass.

### M23 — Run report

- **Refs:** REP-001, REP-002; DEC-013
- **Owner:** `S/sherpa/run_report.py` and `S/dashboard.py`
- **Tests first:** in `tests/test_run_report.py`
  - `test_rep_001_report_has_the_three_counts`
  - `test_rep_001_report_lists_the_decisions_and_the_findings_that_stay`
  - `test_rep_002_failed_human_test_becomes_a_fix_milestone`
  - `test_rep_002_old_human_test_does_not_prove_a_new_package`
- **Old tests:** in `tests/test_dashboard.py`,
  `test_the_other_pages_show_the_plan_the_build_and_the_release` loses its lines on `M1.log`.
  `test_the_stage_is_the_first_true_rule` and `test_the_panel_shows_the_stages_the_links_and_the_files`
  change to the new order.
- **Build:** `Report` and `run_report`, and its page on the dashboard.
  - The page has the three counts, the decisions, the findings that stay, the questions, the list of
    human tests and the results of the checks. It uses only `run.jsonl` and the plan.
  - When a milestone with a human test passes its gate, `build_milestone` adds a record `human`
    with the state `open`, the requirement IDs and the steps, because the block leaves the plan.
    The list comes from these records. Each one has two buttons, Pass and Fail. They send a POST
    with the token of DEC-037, and a POST with no token gets 403. The answer is a record `human`
    with the SHA-256 of the package. Fail adds a fix milestone with the steps.
  - `STAGES` and `stage_of` of `S/dashboard.py` get the order of `/sherpa`: design, plan, design
    approval, run, run report, release.
  - `K/sherpa/SKILL.md` reads the questions, writes each answer into the spec or the design, and
    sends the human to the approval.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M23` pass.

### M24 — Release

- **Refs:** REL-001, REL-002, REL-003, NFR-001
- **Owner:** `S/release.py`
- **Tests first:** in `tests/test_release.py`
  - `test_rel_001_release_refuses_each_missing_proof`: one case for each proof of Build.
  - `test_rel_001_review_findings_do_not_refuse_a_release`
  - `test_rel_002_without_records_the_id_in_the_row`
  - `test_rel_003_second_call_after_a_failed_push_does_not_publish_again`
  - `test_rel_003_release_publishes_the_package_that_passed`
  - In `tests/test_assets.py`, `test_nfr_001_release_script_names_no_tool_of_a_language`
- **Old tests:** each older test of `tests/test_release.py` changes to the command with no `M<n>`,
  or leaves when the new release has no such part (the archive, the versions of the packages, the
  milestones in the commit titles). In `tests/test_dashboard.py`,
  `test_the_other_pages_show_the_plan_the_build_and_the_release` and
  `test_a_released_version_leads_to_the_next_version` change to the new command and the new row.
- **Build:** write `S/release.py` again.
  - It refuses, with a list, if a proof is not there for the last files: the full checks, the hidden
    scenarios, the release checks, the checksum, and a test or a human test that passed for each
    requirement.
  - Then it publishes, merges into `main`, tags, pushes and adds the row to `docs/releases.md`. Each
    step first looks if it is already done, so a second call continues after a failure.
  - The command is `python scripts/release.py [--without ID ...]`, with no milestone.
    `K/sherpa/SKILL.md`, `A/docs/releases.md`, `skills/project-init/SKILL.md` and the release page
    of `S/dashboard.py` name it so. The row of a release has the cell Without, with the IDs of
    `--without`.
  - Its entry stays in `NOT_YET` until M26.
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
- **Old tests:** in `tests/test_build_instance.py`, `check_shared_folder` compares each file of
  `S/sherpa/`, not only `*.py`. `test_init_001_new_project_has_no_file_for_a_language` needs no
  change. In `tests/test_dashboard.py`, `REMOVED_TEXTS` loses `Measures`.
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
