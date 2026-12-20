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

**Next milestone number: M39**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M21** Use and hidden scenarios | A session uses the software, and scenarios that no build session sees run | opus | high | no | approved |
| **M38** Tests of the faults of the use session | Tests prove the faults that the session `use` gives: each valid finding, no other finding, and a package that does not start | opus | high | no | open |
| **M22** One round of fixes | Each fault becomes a fix milestone, one time | opus | high | no | open |
| **M23** Run report | One page has all that needs the human | sonnet | high | no | open |
| **M24** Release | The release refuses a package with no proof | opus | high | no | open |
| **M25** Measures and causes | Each measure of point 41 has a value, and Sherpa has a version | sonnet | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |
| **M37** Run review | After each run, a session finds the causes of the stops and the blocks, and a script counts them in the cause list | opus | high | no | open |

## Milestones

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
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | skills/project-init/assets/scripts/sherpa/version_checks.py:710 | USE-001 / DEC-130, DEC-111(3): only the claude session gets the empty `real-services` value. The software it uses was started with the runner's environment, by the runner or by `installed()`, so with `SAMPLE_REAL=1` in that environment the software uses the live services | Start the package for the use session with the empty `real-services` value. If the runner has already started it with that setting, report a fault of the kind `tool` instead. (requirement USE-001 in docs/spec.md)
  - FINDING: medium | tests/test_version_checks.py:1166 | USE-001: `check_use_settings` reads only the environment of the session, so it passes when the started software has `SAMPLE_REAL=1` | Also assert from the package log that the `start` command ran with the `real-services` value empty. (requirement USE-001 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/scripts/sherpa/scenarios.py:195 | SCEN-001, the code hides an error: a session that finishes but writes no file that an `e2e`/`ui` row selects saves zero scenarios. It also wipes the old ones and gives no fault, which is the silent case that DEC-132 was written to report | When `scenarios_of(change, rows)` is empty, return one fault of the kind `tool` with the source `scenarios`. Add a test in tests/test_scenarios.py. (requirement SCEN-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the three findings are two real faults. No later
  milestone repairs them. Do only these repairs.
  - Fault 1 (the two findings of USE-001): the software that the session `use` uses can start with
    the setting of the real services. Repair it where the package starts, not in the session: the
    command `start` always gets the setting of the row `real-services` with an empty value.
    - Code: in `skills/project-init/assets/scripts/sherpa/package.py`, `start_package` adds the
      name of the setting of the row `real-services` (`real_setting`) with the value `""` to the
      settings that it gives to `commands.Background`. It does this also when the environment of
      the runner has that setting with a value. When the row has no setting `NAME=value`, the
      settings do not change. So each start of the package uses the fakes: the install of the
      runner, `installed()`, the proof of the build and the update.
    - To prevent an import cycle, move `REAL_SERVICES` and `real_setting` from `live_checks.py` to
      `package.py`. `live_checks.py` and `version_checks.py` import them from `package.py`, so the
      name `live_checks.real_setting` stays.
    - Do not change `os.environ`. Do not change `use_settings`: the session `use` still gets the
      empty value. Add no fault for a runner that has the setting. Do not change the commands
      `install`, `update`, `e2e`, `ui` and `live`.
    - Test: `tests/sample_package.py` writes the field `real` into each entry of its log: the value
      of `SAMPLE_REAL` that the call saw, or null when the variable is not set. In
      `tests/test_version_checks.py`,
      `test_use_001_use_session_gets_the_installed_package_and_the_examples` counts the `start`
      entries of `tmp_path / "package.log.d"` before `version_faults`. After it, the test asserts
      that there is one or more new `start` entry, and that each new one has `real` equal to `""`.
      The environment of the test keeps `SAMPLE_REAL=1`. Change no other assertion. Change another
      test only when the new field makes it fail.
  - Fault 2 (the finding of SCEN-001): a session that finishes and writes no scenario leaves the
    version with no hidden scenario and no fault.
    - Code: in `skills/project-init/assets/scripts/sherpa/scenarios.py`, `write_scenarios`: when
      the session finishes and `scenarios_of(change, rows)` is empty, it gives one fault of the
      kind `tool` with the source `scenarios`. The text says that the session wrote no scenario
      that the row `e2e` or `ui` selects. The hidden folder of an earlier version is still removed,
      as for a session that does not finish (DEC-132). The session gets no second try, because it
      finished. Correct the docstring.
    - Test: in `tests/test_scenarios.py`, add
      `test_scen_001_write_session_that_writes_no_scenario_gives_one_tool_fault`, in the form of
      `test_scen_001_write_session_that_fails_two_times_gives_one_tool_fault`. The steps of the
      role `test` are `WRITE`, then one step that finishes and writes only a file that no row `e2e`
      or `ui` selects. After `write_hidden(version)`, the hidden folder holds `TOTAL_SCENARIO`. The
      second call of `write_scenarios` then gives exactly one fault, with the kind `tool` and the
      source `scenarios`. `hidden_texts(version.home)` is `{}`, and the role `test` had two
      sessions.
  - Design: in `docs/design.md` of the branch, the session that changes the code adds two rows with
    the Status `Proposed` and the next free numbers (DEC-136 and DEC-137 when the last row is
    DEC-135). A row that is there already is not added again. Each Why says 'auto-decided for M21'
    and names the finding of the last review.
    - The first row: an addition to DEC-109 and DEC-134. `package.start_package` gives the command
      `start` the setting of the row `real-services` with an empty value, so the started software
      uses its fakes also when the environment of the runner has the setting. `real_setting` is in
      `package.py`.
    - The second row: an addition to DEC-135, for (7) of DEC-129. A session that finishes and
      writes no scenario that a row `e2e` or `ui` selects gives one fault of the kind `tool` with
      the source `scenarios`, and the hidden folder of an earlier version is still removed.
  - Use no new library, no live service and no real user data.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_version_checks.py:1108 | USE-001: no test checks that a valid FINDING of the `use` session gives a fault with the source `use` (kind `behavior` with the requirement ID, or `quality`/`spec gap`). No test checks that an invalid finding is refused, or that a package that does not install gives a `tool` fault. The suite still passes if `use_faults` drops every fault. | Add a test where the fake `use` session reports one valid and one invalid FINDING, and assert on the faults that come back. Add a second test where the install fails. (requirement USE-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The finding is real, but it is a missing test, not a fault of
  the code: `use_faults` of the branch gives the faults that DEC-130 and DEC-134 of its design
  name. The milestone had its round of repair, and no later milestone of the plan adds these
  tests. The fix milestone M38 adds them, directly after this merge.

### M38 — Tests of the faults of the use session

- **Refs:** USE-001
- **Fixes:** M21
- **Owner:** `skills/project-init/assets/scripts/sherpa/version_checks.py`
- **Tests first:** in `tests/test_version_checks.py`, in its part of USE-001, after the two tests
  of M21 that are there. Change none of those two. Each new test uses `make_version` with
  `[TOTAL_MILESTONE]` and `spec=USE_SPEC`, calls `version_faults(made.root, package)`, and reads
  only the faults whose `source` is `use`. Before the call, each test removes `SHERPA_PACKAGE`
  from the environment (`monkeypatch.delenv("SHERPA_PACKAGE", raising=False)`).
  - `test_use_001_use_session_findings_give_only_the_valid_faults`: the steps are
    `{"use": [{"report": USE_REPORT}]}`. `USE_REPORT` is a new constant with four lines, in this
    order:
    - `FINDING: not elegant | the screen Total | The screen is not elegant. | Draw it again.`
    - `FINDING: CALC-001 | the screen Total | The total of 2 and 2 is 5. | Add the two numbers.`
    - `FINDING: production-level | the screen Total | The app stops when the input is a letter. |
      Show a message.` (one line in the constant)
    - `FINDING: spec gap | the screen Total | The spec does not say what an empty input gives. |
      Add a requirement.` (one line in the constant)
  - The test asserts: one session of the role `use` started. There are exactly three faults with
    the source `use`. Their pairs `(kind, requirement)` are `("behavior", "CALC-001")`,
    `("quality", "")` and `("spec gap", "")`. The `module` of each one is `""`. The text of each
    one holds the third part of its finding (for example `The total of 2 and 2 is 5.`). No fault
    of any source holds the word `elegant` in its text.
  - `test_use_001_package_that_does_not_start_gives_one_tool_fault`: the steps are `{}`. After
    `make_version` (the package builds and starts for its proof), the test sets
    `SAMPLE_BREAK_START` to `1` with `monkeypatch.setenv`, and then calls `version_faults`.
  - The test asserts: there is exactly one fault with the source `use`. Its kind is `tool`, its
    requirement is `""`, and its text holds `the app cannot start`. No session of the role `use`
    started: `made.sessions("use")` is `[]`.
  - In `tests/sample_package.py`, the action `start` reads the variable `SAMPLE_BREAK_START`.
    When it has a value that is not empty, `start` writes its log entry, writes
    `the app cannot start: SAMPLE_BREAK_START has a value` to the standard output and ends with
    the exit code 1, for each config. The docstring of the module says so. The action
    `start-and-write` does not change.
  - Each of the two tests must fail when `use_faults` gives `[]`. They can pass with the code of
    M21: a new test that passes is not a problem of this milestone.
- **Old tests:** none leaves or changes. No older test sets `SAMPLE_BREAK_START`.
- **Build:** no change of the code is expected.
  - `use_faults` in `version_checks.py` has this behavior after M21. When the two new tests and
    the gate pass, change no file below `skills/`, delete the row and the block, and commit.
  - When a new test fails, repair only `use_faults`: each finding that `is_valid_finding` accepts
    gives one fault with the source `use`, the kind of `finding_kind`, the requirement only for
    the kind `behavior`, and a text that holds the parts of the finding. Each other finding gives
    no fault. A package that does not install or start, or that has no proof, gives one fault of
    the kind `tool` with the source `use`, and no session `use` starts.
  - Change no other function, and add no decision: DEC-130 and DEC-134 of `docs/design.md` say
    this already.
  - Use no new library, no live service and no real user data.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M38` pass.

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
