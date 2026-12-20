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

**Next milestone number: M38**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M36** Quote with no closing quote | A bracket after a quote with no closing quote on its line counts in the scan of a statement | opus | high | no | open |
| **M21** Use and hidden scenarios | A session uses the software, and scenarios that no build session sees run | opus | high | no | open |
| **M22** One round of fixes | Each fault becomes a fix milestone, one time | opus | high | no | open |
| **M23** Run report | One page has all that needs the human | sonnet | high | no | open |
| **M24** Release | The release refuses a package with no proof | opus | high | no | open |
| **M25** Measures and causes | Each measure of point 41 has a value, and Sherpa has a version | sonnet | high | no | open |
| **M26** Documents | The shipped docs show the new workflow | sonnet | high | no | open |
| **M37** Run review | After each run, a session finds the causes of the stops and the blocks, and a script counts them in the cause list | opus | high | no | open |

## Milestones

### M36 — Quote with no closing quote

- **Refs:** REV-002
- **Fixes:** M35
- **Owner:** `skills/project-init/assets/scripts/sherpa/version_checks.py`
- **Tests first:** in `tests/test_version_checks.py`
  - `test_rev_002_bracket_after_a_quote_with_no_closing_quote_counts`, with three texts, in this
    order. For each text, the test calls the helper `lines_with_no_test(tmp_path, <the lines>,
    <the counts>)` of that file and compares the result with a list. The number after each line
    below is its level of indent, and each level is four spaces. Nothing compiles the texts. The
    texts 1 and 2 are code of a language in which a `'` is not always a string sign.
  - Text 1, a `(` after the quote: `fn pick(x: i32, y: i32) -> i32 {` (0), `if x > 0 {` (1),
    `return g::<'a>(` (2), `y,` (3), `);` (2), `}` (1), `0` (1) and `}` (0). The lines 1, 2 and 7
    have the count 1, line 3 has the count 0, and the lines 4, 5, 6 and 8 have no record.
    Expected: `[3, 4, 5]`.
  - Text 2, a `)` after the quote: `fn pick(x: i32) -> i32 {` (0), `if x > 0 {` (1),
    `y = keep(g::<'a>(x));` (2), `} else {` (1), `y = 0;` (2), `}` (1), `y` (1) and `}` (0). The
    lines 1, 2, 5 and 7 have the count 1, line 3 has the count 0, and the lines 4, 6 and 8 have
    no record. Expected: `[3]`.
  - Text 3, the `\` case of DEC-122(1), which stays: `def text(x):` (0), `if x:` (1),
    `y = "a (b \` (2), `c"` (0), `else:` (1), `y = ""` (2) and `return y` (1). The lines 1, 2, 6
    and 7 have the count 1, line 3 has the count 0, and the lines 4 and 5 have no record.
    Expected: `[3, 4]`.
  - Before the build, text 1 gives `[3]` and text 2 gives `[3, 4]`, so the test fails. Text 3
    gives `[3, 4]` before and after the build.
- **Old tests:** none leaves or changes.
- **Build:** `_scan_line` in `version_checks.py`, then DEC-123.
  - Change `_scan_line` (and `_past_string`, if that is simpler) for one case only. The case is a
    `"` or a `'` that the scan finds out of a string and out of a trailing comment, and that has
    no closing quote on its line. The rule of `_past_string` finds the closing quote: a sign after
    a `\` does not close the string.
    1. When the line, with the spaces at its end removed, ends with `\`: no change. The string
       stays open on the next line (DEC-122(1)).
    2. In each other case, the quote is a usual character. The scan continues at the character
       after the quote and reads the rest of the line as code: a bracket counts, a `#` starts the
       trailing comment, and a later quote can open a string.
  - Change no other case. A string between three quotes, a string between one quote that closes
    on its line, and a string that a `\` joined from the line before stay as they are. The rules
    of `_counted_line`, `has_no_test`, `untested_lines` and `is_code_line` stay, and the lines
    that get a mutant do not change.
  - Do not add the cases that DEC-122 and the ideas of `docs/unapproved-ideas.md` leave out: a
    `//` trailing comment, a string between backticks, and a line that starts with `*` in
    `is_code_line`.
  - Docstrings: correct the docstring of `_scan_line`, and of `_past_string` if it changes. In
    the docstring of the module and of `_counted_line`, replace "a tool such as coverage.py" with
    words that name no tool, such as "some test tools". The first approval of M35 said so, and
    the repair did not do it. The shipped code names no language and no tool.
  - Design: in `docs/design.md`, add DEC-123 (or the next free number, if a decision has this
    number) with the Status `Proposed`, and set DEC-122 to `Superseded`. Its text: DEC-122, with
    this change to (1): a `"` or a `'` with no closing quote on its line opens no string when the
    line does not end with `\`; it is a usual character, and the brackets, the `#` and the quotes
    after it count; when the line ends with `\`, the string stays open on the next line, as
    before; the rest of DEC-122 stays; supersedes DEC-122. Its Why: the last review of M35 found
    that a quote that is no string sign made the rest of its line the text of a string, so a `(`
    after it hid a changed continuation line with no test, and a `)` after it gave a wrong line
    with no test (REV-002, EX-064); auto-decided for M35.
  - Add no library and no service: `re` and the methods of `str` are sufficient.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M36` pass.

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
