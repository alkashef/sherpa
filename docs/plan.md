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

**Next milestone number: M36**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M20** Mutation tests and reviews | One review for each milestone, after the last milestone | opus | high | no | approved |
| **M35** Lines that cannot run | A review prompt gives only a line that can run as a line with no test | opus | high | no | open |
| **M21** Use and hidden scenarios | A session uses the software, and scenarios that no build session sees run | opus | high | no | open |
| **M22** One round of fixes | Each fault becomes a fix milestone, one time | opus | high | no | open |
| **M23** Run report | One page has all that needs the human | sonnet | high | no | open |
| **M24** Release | The release refuses a package with no proof | opus | high | no | open |
| **M25** Measures and causes | Each measure of point 41 has a value, and Sherpa has a version | sonnet | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |

## Milestones

### M20 — Mutation tests and reviews

- **Refs:** MUT-002, REV-001, REV-002, REV-003, NFR-001; DEC-005
- **Owner:** `S/sherpa/version_checks.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_version_checks.py`
  - `test_rev_001_each_milestone_gets_one_review`
  - `test_rev_001_three_sessions_at_most_at_one_time`
  - `test_rev_002_review_gets_the_surviving_mutants_of_its_lines`
  - `test_rev_003_finding_with_no_name_is_refused`
  - `test_rev_003_finding_with_an_unknown_id_is_refused`
  - `test_rev_001_failed_review_session_gets_one_more_try`
  - `test_mut_002_time_limit_of_the_mutants_is_recorded`
  - In `tests/test_assets.py`, `test_nfr_001_review_skill_names_no_tool_of_a_language`
- **Old tests:** in `tests/test_assets.py`,
  `test_the_review_checks_the_short_list_of_smells_and_no_polymorphism` leaves.
  `test_the_review_rates_wrong_behavior_against_a_requirement_high` keeps only its sentence on a
  `Proposed` decision. `test_a_milestone_has_a_test_a_build_and_a_review_session` loses its line on
  `code-review-sherpa`.
- **Build:** `version_faults` and `is_valid_finding`, and the skill of the review.
  - All version checks and release checks start at the same time, in threads. Three sessions at most
    run at one time. The reviews wait for the mutation tests.
  - The mutation tests use `make_mutants` on the changed lines of the version that a test runs. The
    time limit is 30 minutes. A mutant that nobody ran in that time is recorded as `not run`.
  - Each milestone gets one review of its commit, in a worktree. One more review reads the diff of
    the version. The prompt gives the lines with no test and the surviving mutants of that diff.
  - A finding counts only if its first part is a requirement ID, a `DEC-NNN`, `production-level`,
    `correct`, `readable`, `tested`, `maintainable` or `spec gap`.
  - `K/code-review-sherpa/SKILL.md` gets the text of the reviewer prompt of superpowers 7.0.2, the
    source of point 21:
    `~/.claude/plugins/cache/claude-plugins-official/superpowers/7.0.2/skills/subagent-driven-development/task-reviewer-prompt.md`.
    Take only the instructions to the reviewer. Leave out the `Subagent` wrapper, the severities
    and each example. The report is the `FINDING` line of the design, section 3.4. Then add the
    list of point 32. `references/checklist.md` leaves with `git rm`. The skill names no tool and
    no file name of a language. Its entry stays in `NOT_YET` until M26.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M20` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/sherpa/version_checks.py:294 | REV-002: a run stopped by its own time limit still goes to `run_killed`. A mutant that makes a later batch hang, or a suite whose batches together run longer than `mutants.TIME_LIMIT`, counts only the passed cases of batch 1. It gets `survived` and goes into the review prompt. M20 caused this: `run_tests` now gives one time budget to all batches. | When `run.timed_out` is true, never return `survived`: return `not run`, or "" (no record and not in a prompt), whichever deadline stopped the run. (requirement REV-002 in docs/spec.md)
  - FINDING: high | tests/test_version_checks.py:655 | REV-002 | Missing test: a mutant whose tests run in two batches, with the second stopped by `mutants.TIME_LIMIT` (made short) while more than that limit of `MUTANTS_TIME` is left, has no `survived` record and is in no review prompt. (requirement REV-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the two findings are one real fault (REV-002, EX-064). A
  mutant whose run was stopped by its own time limit is not a mutant that survived.
  - Code: in `skills/project-init/assets/scripts/sherpa/mutants.py`, function `run_killed`, add
    `if run.timed_out: return None` directly after the check of the cases that kill. A run that
    timed out then gives True when a case of a report kills the mutant, and else None, never False.
    `is_killed` gets the same rule through `run_killed`. Change no other rule of `run_killed`.
  - Do not change the rules of `mutant_state` in
    `skills/project-init/assets/scripts/sherpa/version_checks.py`. It still gives `not run` when
    the time limit of the mutants stopped the run (`run.timed_out`, with less time left than
    `mutants.TIME_LIMIT`). When `mutants.TIME_LIMIT` stopped the run and no case kills, it now
    gives "": the mutant gets no record `mutant` and is in no review prompt, as a mutant that does
    not compile. Correct the docstrings of `run_killed`, `is_killed` and `mutant_state`.
  - Test: in `tests/test_version_checks.py`, add
    `test_rev_002_mutant_stopped_by_its_own_time_limit_is_not_a_survivor`. It calls
    `make_version(tmp_path, monkeypatch, [SLOW_MILESTONE], {})`. Then it sets
    `check.COMMAND_CHARACTERS` to 1, so that `tests/test_calc.py` and `tests/test_slow.py` run in
    two commands, and `mutants.TIME_LIMIT` to 5 seconds. `version_checks.MUTANTS_TIME` stays 1800.
    It calls `version_faults`. The command of `tests/test_calc.py` passes on the mutant of
    `DELAY = 0`, and the command of `tests/test_slow.py` is stopped by `mutants.TIME_LIMIT`. The
    test passes when no record `mutant` has the file `src/slow.py` and the line `DELAY_LINE`, no
    prompt of a review session contains `DELAY = 1`, and the two review sessions start. Change no
    other test.
  - Design: in `docs/design.md` of the branch, add DEC-119 with the Status `Proposed`: DEC-118,
    with this change: a run of a mutant that timed out never gives `survived`. `run_killed` gives
    None for it when no case kills, so the mutant has no record and is in no prompt. Its Why says
    'auto-decided for M20', and that a mutant that makes a later command wait had the state
    `survived` from the cases of the first command. Set DEC-118 to `Superseded`.
  - Use no new library.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/sherpa/version_checks.py:277 | REV-002: `untested_lines` gives as "no test" each changed code line that has no `DA` record with a count of 1 or more. LCOV lists only executable lines, so docstring lines, `else:` and the continuation lines of a multi-line call have no `DA` record. A fully tested function then puts these lines into each review prompt as lines with no test, and the reviewers report false `tested` findings. | Count a line as untested only when the LCOV report has `DA:<line>,0` for it, or when the report does not name its file. Keep the case of DEC-118(2), where no test file is selected. (requirement REV-002 in docs/spec.md)
  - FINDING: high | tests/test_version_checks.py:315 | REV-002 | Missing test: give M1 a function that its test runs fully and that has a multi-line docstring, an `else:` and a multi-line call. Assert that the prompt of the review of M1 does not give these lines as lines with no test, and still gives UNTESTED_LINE. (requirement REV-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The two findings are one real fault (REV-002), but M20 had
  its round of repair, and the fault can wait: it adds lines that cannot run to the lines with no
  test of a review prompt, and no check of the rig reads that list. The fix milestone M35 repairs
  it. M35 runs next, before M21.

### M35 — Lines that cannot run

- **Refs:** REV-002
- **Fixes:** M20
- **Owner:** `skills/project-init/assets/scripts/sherpa/version_checks.py`,
  `skills/project-init/assets/scripts/sherpa/reports.py` and
  `skills/project-init/assets/scripts/sherpa/new_tests.py`
- **Tests first:** in `tests/test_version_checks.py`, after a change of `tests/sample_runner.py`
  - `test_rev_002_line_that_cannot_run_is_not_a_line_with_no_test`. It calls
    `make_version(tmp_path, monkeypatch, [<the milestone>], {})` and then `version_faults`. The
    milestone has the title `Total`, the requirement `CALC-001` and three files: `src/total.py`,
    `TOTAL_FILE` with `TOTAL_TEST`, and `src/spare.py`.
  - The text of `src/total.py` is a new constant. It has the function `total(a, b)` with these
    parts, in this order: a docstring of four lines (a sentence, an empty line, a sentence, and the
    closing quotes on a line of their own), the line `if a == b:`, the line `return b + a`, the
    line `else:`, and one `return max(` call on four lines: `return max(`, then `a + b,` two
    times, then `)`. `TOTAL_TEST` gives 1 and 3, so the test runs the `else` branch, and no test
    runs `return b + a`.
  - The text of `src/spare.py` is a new constant: one function with one `return` line. No test
    file imports it, so the LCOV report has no record of this file.
  - The test finds each line number from the texts of the two constants, not from a fixed number.
  - Expected: two review sessions start (M1 and the version). In each of the two prompts,
    `has_untested_line` is true for the line `return b + a` of `src/total.py`, and false for each
    other line of that file. The message of the assertion names the lines that are wrong: a line of
    the docstring of the function, the `else:` line, an `a + b,` line or the `)` line. In each of
    the two prompts, `has_untested_line` is also true for the `return` line of `src/spare.py`.
  - `tests/sample_runner.py` changes first, in the same test session. A real tool lists in its LCOV
    report each line that can run, with the count 0 when no test ran it. The sample tool lists only
    the lines that ran. After the change, for each file that the tracer counted, `lcov` also writes
    `DA:<line>,0` for each line that can run and that did not run. The lines that can run are the
    line numbers of `co_lines()` of the code object of the file (`compile` of its text) and of each
    code object in its `co_consts`, at each depth. A line number that is None or below 1 does not
    count. `LF` is the count of the `DA` records of the file, and `LH` is the count of those with a
    count of 1 or more. A file with no counted line gets no record, as before. Each call does
    this: there is no new option. The docstring of the tool says so.
- **Old tests:** none leaves or changes. With the changed sample tool, each older test passes
  before the build, because the code of M20 does not read a count of 0. After the build, the older
  tests of REV-002 still get their line with no test, because the report now has it with the
  count 0.
- **Build:** `listed_lines` in `reports.py`, then `ran_lines` and `untested_lines` in
  `version_checks.py`, then DEC-120.
  - `reports.py`: add `listed_lines(report: Path) -> dict[str, dict[int, int]]`. It gives each
    line that the LCOV report lists in a `DA` record, by file and line number, with the sum of its
    counts. A count of 0 stays. The other rules are those of `covered_lines`: a repeated file adds
    its counts, and a `DA` line after `end_of_record` and before the next `SF` belongs to no file.
    `covered_lines` gives the same result as before: the lines of `listed_lines` with a count of 1
    or more, and each file of the report.
  - `version_checks.py`: a changed line of code (not blank and no comment, as before) is a line
    with no test in two cases only. Case 1: the LCOV report of the run at `HEAD` lists the line,
    and the sum of its counts is 0. Case 2: the report has no record of the file of the line. Case
    2 holds the case of DEC-118(2): with no test file, no test runs, so no file has a record, and
    each changed line of code is a line with no test. A line of a file that has a record, with no
    `DA` record of its own, cannot run: it is not a line with no test.
  - The lines that get a mutant do not change: the changed lines with a count of 1 or more.
  - The names of the files of the report map to paths below the folder by the rule of
    `new_tests.code_lines`: a file of the tests, or a file outside the folder, does not count. Use
    one helper for this rule, and do not copy it. `code_lines` gives the same result as before.
  - Correct the docstring of the module `version_checks.py` and the docstrings of `Changed`,
    `ran_lines` and `untested_lines`. The shipped code names no language and no tool (NFR-001).
  - Add DEC-120 to `docs/design.md`, with the Status `Proposed` and `auto-decided for M20` in its
    Why. It is an addition to DEC-119, which stays. It replaces this sentence of DEC-114(3): "A
    line with no test is a changed line that the LCOV report of the `unit` command does not give as
    run." Its text is the two cases above, and the line that cannot run. Its Why says: an LCOV
    report lists only the lines that can run, so each line of a tested function that cannot run
    was a line with no test in each review prompt, and a reviewer reports a finding that is wrong.
    Add `listed_lines` to the list of `sherpa/reports.py` in the same file.
  - Add no library and no service.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M35` pass.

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
- **Old tests:** in `tests/test_assets.py`, `test_project_skills_are_the_seven_slash_commands` gets
  the nine skills, and `test_the_workflow_page_names_every_skill_and_script_of_the_workflow`
  leaves. In `tests/test_build_instance.py`, `PROJECT_SKILLS` gets the two skills.
- **Build:** `scenarios.py`, the skills `K/write-scenarios/` and `K/use-software/`, and the use
  session.
  - At the start of a run, one test session writes the scenarios for the requirements of the
    version. They go to `~/.sherpa/<project>-<8 characters of the hash of its path>/scenarios/`.
    A test sets `USERPROFILE` and `HOME` to `tmp_path`, and the code reads the home folder at each
    call.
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
