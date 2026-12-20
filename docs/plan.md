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

**Next milestone number: M35**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M16** Build lane | One milestone from its tests to its merge, with one more try | opus | xhigh | no | approved |
| **M34** Kept milestone with no change | A milestone that stays again with the same reason gets no stop | opus | xhigh | no | open |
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
    reason, and the tests stay for the next run in `.claude/pending-tests/`, which `A/.gitignore`
    names. A changed test file
    with no test in the JUnit report is a helper or a fake, and it goes into the version.
  - For `CANNOT`, the requirement and its tests move to a new milestone, and the others continue.
  - No step raises an exception for the fault of one milestone. An exception that nobody expects is
    a `stop` record and a failed `Outcome` for its milestone only.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M16` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_lanes.py:501 | LANE-003 | Add a test where the split session changes nothing and one file names CALC-002 and CALC-004. Today `move` (lanes.py:445) removes that file from `job.change` for the first requirement, so the second requirement gets no tests and its tests wait under the wrong milestone. Find the files of each moving requirement before any file leaves the change (DEC-090(4), DEC-092). (requirement LANE-003 in docs/spec.md)
  - FINDING: high | tests/test_lanes.py:585 | LANE-005 | Add a test where the test session that decides ends with exit code 1. `run_test_session` (lanes.py:254) ignores `report.state`. A session that failed or timed out still sets `decided`, its partial files join the change, and the next build is told "The tests are right as they are now." Use no change from a session that did not finish. Set `decided` only after a finished decision, else count the TESTFAULT as a failed try. A split session that fails then leaves the files whole. (requirement LANE-005 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the two findings are real faults. Change only
  `tests/test_lanes.py`, `S/sherpa/lanes.py` and `docs/design.md`. Add no library and no service.
  - Tests, in `tests/test_lanes.py`, with the fake `claude`. A session that fails is a `step` with
    the exit code 1.
    - `test_lane_003_test_file_that_stays_whole_waits_below_each_requirement_that_moves`, with two
      cases. M1 has `THREE_REFS`, and the change holds `TOTAL_FILE` and `MOVING_FILE` with
      `MOVING_TEST`. The build session writes `TOTAL_CODE` and reports `TWO_CANNOT`. Case
      `no-change`: the split session finishes and changes nothing. Case `failed`: the split session
      writes `AVERAGE_TEST` to `MOVING_FILE` and `DIFFERENCE_TEST` to `DIFFERENCE_FILE`, and ends
      with the exit code 1. Expected in each case: the outcome is `passed`. CALC-002 and CALC-004
      each have a new milestone of their own. `lane.waiting` of each of the two milestones is
      `{MOVING_FILE}`, and `lane.pending` gives the bytes of `MOVING_TEST` there. The version has
      `TOTAL_FILE`, and it has no `MOVING_FILE` and no `DIFFERENCE_FILE`.
    - `test_lane_005_test_session_that_fails_decides_nothing`, with two cases. The change holds
      `TOTAL_FILE` with `WRONG_TEST`. The first and the second build session report `TESTFAULT`,
      and the third one writes `TOTAL_CODE`. The first test session ends with the exit code 1, and
      the second one writes `TOTAL_TEST`. Case `no-change`: the first test session changes nothing.
      Case `partial`: it first writes a new file `tests/test_calc_001_half.py`. Expected in each
      case: the outcome is `passed`, with three build sessions and two test sessions. The version
      has `TOTAL_TEST` and `TOTAL_CODE`. The record `milestone` has `tries` 2. The file
      `tests/test_calc_001_half.py` is not in the `files` of a later session and not in the version.
    - `test_lane_002_test_session_that_fails_two_times_keeps_the_milestone`. The change holds
      `TOTAL_FILE` with `WRONG_TEST`. Each build session reports `TESTFAULT`, and each test session
      ends with the exit code 1. Expected: the outcome is `failed`, with two build sessions and two
      test sessions. Its reason has the words `test session`. `check_kept` passes.
      `lane.pending(1, TOTAL_FILE)` gives the bytes of `WRONG_TEST`, and the version has no
      `src/total.py`.
    - `test_lane_002_repair_session_that_fails_is_a_failed_try`. The change holds a test file that
      the check of the tests refuses, such as the syntax error of EX-044. The first test session
      ends with the exit code 1, and the second one writes `TOTAL_TEST` to `TOTAL_FILE`. The build
      session writes `TOTAL_CODE`. Expected: the outcome is `passed`, with two test sessions and
      one build session. The record `milestone` has `tries` 2, and the version has `TOTAL_TEST`.
  - Code, in `S/sherpa/lanes.py`.
    - `run_test_session` reads the report of `sessions.run_session`. When its state is not
      `finished`, the function gives no change, and no file of the folder of the session is used.
    - `decide`: after a session that did not finish, `job.change`, `job.unchecked` and
      `job.decided` stay as they were. The TESTFAULT is then a failed try: `job.tries` goes up by
      one, and `failed_try` gets a reason that has the words `test session` and the state of the
      session. `job.decided` becomes True only after a session that finished. Thus the next
      TESTFAULT goes to a new test session, and the second failure keeps the milestone (LANE-002).
    - `repair`: the same rule. After a session that did not finish, `job.change`, `job.unchecked`
      and `job.repaired` stay as they were, and the session is a failed try with such a reason.
    - `_split`: after a session that did not finish, nothing changes. The files stay whole, and
      this is not a try.
    - `move`: find the files of each requirement that moves (`_naming`) before a file leaves the
      change. Then each requirement gets the part with its files. Only after that, all these files
      leave `job.change` and the branch (`restore`). Thus a file that still names two requirements
      that move waits below the new milestone of each one.
  - Design: add DEC-095 to `docs/design.md` in the branch, with the Status `Proposed` and
    `auto-decided for M16` in its Why. It is an addition to DEC-089(4), DEC-089(7) and DEC-092. It
    says: a test session of the build lane that did not finish gives no change. For a TESTFAULT
    and for the repair of the tests, it is a failed try, so `tries` of the record `milestone`
    counts it too. For a split, the files stay whole. A file that names two requirements that move
    after the split session waits whole below the new milestone of each one.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_lanes.py:380 | LANE-002 | Add a test where M1 already stays with the same reason that the run gives again, for example each build session ends with exit code 1 in two runs. Today `keep()` (lanes.py:557) writes the same plan and stages nothing, so `git commit` fails with "nothing to commit". The run then gets a `stop` record (`unexpected-error`), and `save_pending` does not run. Repair in `repository.commit_milestone`: when the staged tree is the tree of the version, do no commit and no merge (or use `--allow-empty`). (requirement LANE-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The finding is a real fault, but M16 had its round of
  repair, and the fault can wait: it occurs only in a second run of a milestone that already
  stays. The fix milestone M34 repairs it. M34 runs next, before M17.

### M34 — Kept milestone with no change

- **Refs:** LANE-002
- **Fixes:** M16
- **Owner:** `S/sherpa/repository.py`
- **Tests first:** in `tests/test_repository.py` and `tests/test_lanes.py`, with the fake `claude`
  - `test_lane_002_commit_with_no_change_makes_no_commit`, in `tests/test_repository.py`, with
    the fixture `project`. The test calls `start_version(root)` and `start_milestone(root, 1)`,
    changes no file, and calls `commit_milestone(root, total)` with M1 of the plan. Expected: no
    exception. The result is the commit of `version/v1`, and that branch has the same commit as
    before the call. Then `merge_milestone(root, 1)` raises no exception: `version/v1` still has
    that commit, it is the current branch, and the branch `milestone/M1` is gone.
  - `test_lane_002_milestone_that_stays_again_with_the_same_reason_gets_no_stop`, in
    `tests/test_lanes.py`, with the fixture `lane`. Each build session is one `step` that writes
    `WRONG_CODE` to `src/total.py` and ends with the report `STOPPED` and the exit code 1. The
    test calls `build_milestone` two times for M1, as two runs do. The first change holds
    `TOTAL_FILE` with `WRONG_TEST`. Before the second call, the test reads M1 again from the plan
    of the project (`milestone(lane, 1)`) and makes a new change (`change_of`) that holds
    `TOTAL_FILE` with `TOTAL_TEST`. Expected: each outcome is `failed`, and the two reasons are
    equal. `read(lane.root, "stop")` is empty. The branch of the version has the same commit after
    the first call and after the second call. `check_kept` passes. `lane.pending(1, TOTAL_FILE)`
    gives the bytes of `TOTAL_TEST`. The project has no branch `milestone/*`, and the version has
    no `src/total.py`.
- **Old tests:** none.
- **Build:** `commit_milestone` in `repository.py`, then DEC-096.
  - `commit_milestone`: after `git add --all`, compare the staged files with the commit of the
    version: `check.run_git(root, "diff", "--cached", "--quiet", base, codes=(0, 1))`. With the
    exit code 0, nothing changed: make no commit, and give the commit of the version. With the
    exit code 1, commit as before. Do not use `--allow-empty`: the version gets no commit that
    changes nothing.
  - `merge_milestone` needs no change. The branch `milestone/M<n>` then names the commit of the
    version, so the fast-forward merge adds nothing, the version is checked out, and the branch
    goes away.
  - `keep` in `S/sherpa/lanes.py` needs no change to its steps: `save_pending` runs after the
    commit, so the tests of the second run wait. The docstrings of `commit_milestone` and of
    `keep` say what a commit with no change gives.
  - Add DEC-096 to `docs/design.md`, with the Status `Proposed` and `auto-decided for M16` in its
    Why. It is an addition to DEC-095, which keeps (2) and (6) of DEC-089. It says: when the
    files of the commit of a milestone are the files of the version, `commit_milestone` makes no
    commit and gives the commit of the version. Thus a milestone that stays again with the same
    reason and the same helpers adds no commit to the version. Its tests wait as before, and the
    run gets no record `stop`.
  - Add no library and no service.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M34` pass.

### M17 — Two lanes and the runner

- **Refs:** DASH-002, LANE-006, LANE-007, RUN-001, RUN-002, START-003; DEC-007, DEC-009
- **Owner:** `S/sherpa/lanes.py`, `S/milestones-runner.py` and `S/dashboard.py`
- **Tests first:** in `tests/test_lanes.py` and `tests/test_runner.py`, with the fake `claude`
  - `test_lane_006_second_test_session_starts_before_the_first_build_ends`
  - `test_lane_007_failed_milestone_stays_and_the_others_continue`
  - `test_lane_007_dependent_milestone_waits_with_its_reason`
  - `test_run_001_run_after_a_kill_keeps_the_merged_milestones`: the test kills the runner in a
    build session.
  - `test_lane_006_tests_that_do_not_join_go_back_one_time`
  - `test_run_002_main_does_not_change`
  - `test_run_002_remote_gets_no_main_and_no_milestone_branch`
  - `test_dash_002_live_table_shows_each_milestone_from_the_records`
  - `test_start_003_fix_of_the_start_is_built_first`
- **Old tests:** none.
- **Build:** `run_milestones` and `run_version`, the live table and a trial.
  - The test lane is one thread. It runs the test sessions in the order of the plan, and it gives
    each `ChangedTests` to the build lane. It does not touch the project.
  - The build lane first builds the milestone of `first_fix`, then calls `build_milestone` in the
    order of the plan. A milestone with `waits_for` waits.
  - `run_version` does the start checks, then the two lanes. It keeps the machine awake and writes
    the lock that the guard reads: move the two from `scripts/milestones-runner.py`.
  - The terminal prints one line for each step, and the last line has the number of stops. The
    dashboard shows the live table from `run.jsonl`.
  - `trials/two_milestones.py <folder>` makes a small Python project with the installer
    (`--no-github`). It has an approved spec with the version name `v1`, an approved design, a
    Tools table that uses only the tools of the environment of the run and installs nothing, a
    local bare repository as its remote, and two milestones that do not depend on each other. A
    test runs the script with the fakes, and `start_problems` gives no problem for the folder.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M17` pass.
- **Human test:** a real run of the new workflow, with real sessions, in a second terminal.
  - Run `python trials/two_milestones.py C:/temp/two-milestones` with the Python of the run. Do not
    call `conda`.
  - In `C:/temp/two-milestones`, run `python scripts/milestones-runner.py` and wait for its end.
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
