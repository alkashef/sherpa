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

**Next milestone number: M30**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M11** Guard | A session cannot keep a change outside its role | opus | high | no | approved |
| **M29** Git files in the repair | A session cannot keep a change of `.git/config` or `.git/info/exclude` | opus | high | no | open |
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
  - `A/.claude/settings.json` starts `guard.py` before each tool. `--before-edit` and `--runner`
    leave `check.py` and `run-check.sh`, and `K/sherpa/SKILL.md` loses its line on
    `check.py --runner`.
  - A run is the file `.claude/logs/runner.lock` with the process ID of a runner that is alive. The
    guard reads it, and the runner of M17 writes it.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M11` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_guard.py:48 | GUARD-002 (DEC-059: "the word before `install`" is taken from the first simple command of the `install` row, not from the whole row) | `install_programs` stops at the first simple command that is not a change of folder. A row such as `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` gives only `{"python"}`, so `pip install requests` and `.venv/Scripts/pip install requests` are permitted. A row such as `corepack enable && pnpm install` gives `{"corepack"}`, so `pnpm add left-pad` is permitted. Add these rows to `INSTALL_ROWS`. Then repair `skills/project-init/assets/scripts/sherpa/guard.py:378` so that it looks for `install` in every simple command of the row, and adds the program of that command. (requirement GUARD-002 in docs/spec.md)
  - FINDING: medium | tests/test_guard.py:424 | GUARD-003 (DEC-059: repair the session's folder, and write the records in the root) | No test calls `run_session` with a separate folder (the fifth argument). Code that repairs `root` in place of `job.folder`, or writes the records `refused` in the folder, passes the suite. Add a case where the fake session changes files in a separate folder. Assert that the files of that folder come back, that the root stays the same, and that the records `refused` are in the root. (requirement GUARD-003 in docs/spec.md)
  - FINDING: medium | tests/test_guard.py:262 | GUARD-002 (plan M11: "a path outside the project and the temporary folder"; DEC-058) | No test checks that the guard permits a path in the temporary folder, or a read of `<CLAUDE_CONFIG_DIR>/projects/...`. No test checks that the guard refuses an `Edit` there. A guard that refuses all temporary files, or that permits writes to the config folder, passes the suite. Add these cases to the permit test, and add the refused `Edit` to `refusal_cases`. (requirement GUARD-002 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the three findings are real, and no later milestone repairs them. The test session changes only `tests/test_guard.py`, as the items below say. The build session after it sees only the tests, so each new test states its rule in its docstring. Change nothing else.
  - Finding 1 (GUARD-002), the rule: each simple command of the `install` row gives programs of the row, not only the first one. A simple command that only changes the folder (`cd web`) gives none. Each other simple command gives its first program that is not a shell, and the word before `install` when it has that word. What an install is stays the same: the word `install`, or `i` or `add` as the first argument that is no option.
  - Finding 1, the tests: add these three rows to `INSTALL_ROWS` (the row, the installs that are refused, the other commands that are permitted). Row 1: `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt`; refused `pip install requests`, `.venv/Scripts/pip install requests` and `python -m pip install requests`; permitted `pip list` and `python -m venv .venv`. Row 2: `corepack enable && pnpm install`; refused `pnpm add left-pad`, `pnpm install` and `pnpm i left-pad`; permitted `pnpm test` and `corepack enable`. Row 3: `nvm use && npm ci`; refused `npm install left-pad` and `npm i left-pad`; permitted `npm test` and `nvm use`. Write the rule above into the docstring of `test_guard_002_guard_refuses_each_install_with_the_program_of_the_row`, and write there that the rule changes the words "the first program of the `install` row" of DEC-059, so that the build session records a new decision.
  - Finding 1, the code: `install_programs` in `skills/project-init/assets/scripts/sherpa/guard.py` reads each list of `commands_of(tool.command)` and adds the programs of each one by the rule. It does not stop at the first. The build session adds the rule to `docs/design.md` as the next free DEC-NNN, with the Status Proposed.
  - Finding 2 (GUARD-003): add the test `test_guard_003_separate_folder_is_repaired_and_the_records_are_in_the_root`. It uses the fixture `session_project` and a second copy of the project in a folder outside the root (a git worktree of the project, or a copy of its folder). It calls `run_session(root, "build", "Do the work of the milestone.", MILESTONE, folder)` with `BUILD_CHANGES`, which the fake `claude` makes in the folder. It asserts four things: in the folder, each file of `REFUSED["build"]` is as before the session and each other change stays; in the root, each file of `BUILD_CHANGES` is as before the session; `report.refused` is `REFUSED["build"]`; the records `refused` of the root name `REFUSED["build"]`, and the folder has no record `refused`.
  - Finding 3 (GUARD-002, DEC-058): `Project.env` sets `CLAUDE_CONFIG_DIR` to `<base>/config`. In `test_guard_002_guard_permits_a_read_in_the_project`, add three calls for each role: a `Read` of `<base>/temp/notes.txt`, a `Write` of `<base>/temp/notes.txt`, and a `Read` of `<base>/config/projects/project/session/tool-results/output.txt`. In `refusal_cases`, add three cases for the role `build`: an `Edit` and a `Write` of `<base>/config/projects/project/session/tool-results/output.txt`, and a `Read` of `<base>/config/settings.json`.
  - The tests of findings 2 and 3 pass with the code of the branch. If one fails, the code has a fault: the build session repairs the code, not the test.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_guard.py:408 | GUARD-003 (a file outside the role that changed is put back) | The repair does not read `.git/`. A session can run `echo '[core] hooksPath = x' >> .git/config` or edit `.git/info/exclude` through the shell. The deny rules catch only `git *core.hooksPath*`, so `restore` reports nothing and the later commits skip the hooks. Add a `.git/config` change to `BUILD_CHANGES` and expect it in `REFUSED["build"]`. Then add `.git/config` and `.git/info/exclude` to the list of files that `snapshot` reads (`skills/project-init/assets/scripts/sherpa/guard.py:128`), and record the change as a new DEC. (requirement GUARD-003 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. M11 had its round of repair. The finding is a real fault: no role may change a file in `.git/`, but the repair does not read `.git/config` and `.git/info/exclude`, so a change of them through the shell stays (GUARD-003). The fix milestone M29, directly below, repairs it. Change no file of M11 for this finding: `BUILD_CHANGES` stays as it is, because the session of the worktree test has no folder `.git/`.

### M29 — Git files in the repair

- **Refs:** GUARD-003; DEC-011
- **Fixes:** M11
- **Owner:** `S/sherpa/guard.py`
- **Tests first:** in `tests/test_guard.py`
  - `test_guard_003_git_config_and_exclude_are_restored_and_recorded`: with the fixture
    `session_project`, the role `build` and the fake `claude` (`FAKE_CLAUDE_CHANGES`). Before the
    session, the test writes `.git/info/exclude` with the text `# none`, and reads the bytes of
    the two files of git. The session makes four changes. `.git/config` gets its text, then the
    lines `[core]` and `hooksPath = none`. `.git/info/exclude` gets the line `docs/hidden.md`.
    `docs/hidden.md` is a new file. `src/app.py` gets a new text. After the session, the two
    files of git have the bytes from before the session, `docs/hidden.md` is not there, and the
    change of `src/app.py` stays. `report.refused` and the records `refused` of the root name
    `.git/config`, `.git/info/exclude` and `docs/hidden.md`, and no other path. The docstring
    states the rule of Build.
- **Old tests:** none. Each test of `tests/test_guard.py` stays as it is.
- **Build:** the repair after a session also reads two files of git.
  - `snapshot` and `restore` also read `.git/config` and `.git/info/exclude` of the folder of the
    session, for each role, as they read `.claude/settings.local.json`. A changed or a deleted
    one comes back, and a new one is deleted. Its path in the result, in `SessionReport.refused`
    and in a record `refused` is `.git/config` or `.git/info/exclude`.
  - `restore` puts the two files back before it lists the files of the project. Thus a new file
    outside the role that a changed `exclude` hides is deleted and recorded too.
  - The repair reads no other file of `.git/`, because git and the runner change them. When
    `.git` is a file (a git worktree) or is not there, the repair reads no file of git. Do not
    look for the git folder of a worktree: another session can use it at the same time.
  - The hook and its rules do not change.
  - Record the rule in `docs/design.md` as the next free DEC-NNN, with the Status Proposed.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M29` pass.

### M12 — Question gate

- **Refs:** GATE-001, WAY-001, WAY-002; DEC-010
- **Owner:** `S/sherpa/sessions.py` and `S/milestones-runner.py`
- **Tests first:** in `tests/test_questions.py` and `tests/test_assets.py`
  - `test_gate_001_questions_prints_only_question_lines`: the fake session also writes other text.
  - `test_gate_001_version_of_fixes_needs_no_question_gate`
  - `test_way_001_order_of_the_steps`: the steps in `K/sherpa/SKILL.md` are spec, screens, spec
    approval, design, plan, question gate, design approval, run, run report, release.
  - `test_way_002_new_wish_after_an_approval_goes_to_the_ideas`
- **Old tests:** in `tests/test_assets.py`,
  `test_sherpa_the_workflow_and_the_page_name_the_stages_of_the_dashboard` leaves, and
  `test_appr_001_routing_rows_5_and_6_read_the_hash_and_do_not_overlap` and
  `test_a_decision_of_a_milestone_waits_for_the_end_of_the_build` change to the rows of the new
  order. In `tests/test_build_instance.py`, `OLD_SCRIPTS` loses `milestones-runner.py`.
- **Build:** `ask_questions`, and a new `S/milestones-runner.py` that has only the option
  `--questions`.
  - The session has the role `questions`. It reads the spec, the design and the plan, and prints one
    `QUESTION` line for each probable stop.
  - `K/write-plan/SKILL.md` runs it, shows all the questions to the human at one time, and writes
    the answers into the spec or the design.
  - `K/sherpa/SKILL.md` has the order above. After an approval, a new wish becomes one line of
    `docs/unapproved-ideas.md`. Only a fix of a behavior that the spec states goes to the plan.
  - Until M23, `K/sherpa/SKILL.md` does not say that the dashboard marks the same stage. Its
    section 4 names no `--start` and no `--end`.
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
  - Then run the fast checks. A failure becomes one fix milestone: `first_fix` adds it with
    `add_milestone` and gives it back. The runner of M17 builds it before each other milestone.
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

- **Refs:** TEST-003, TEST-004, MUT-001, NFR-001; DEC-004, DEC-005
- **Owner:** `S/sherpa/mutants.py`, `S/sherpa/new_tests.py` and `S/sherpa/repository.py` (only
  `worktree`; M16 makes the rest)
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
  - In `tests/test_assets.py`, `test_nfr_001_test_skill_names_no_tool_of_a_language`
- **Old tests:** in `tests/test_assets.py`,
  `test_a_ui_test_waits_for_the_state_that_each_action_needs` and
  `test_a_rule_for_all_inputs_gets_a_property_test` change: they keep the rule and lose the names
  of the tool. `test_a_milestone_has_a_test_a_build_and_a_review_session` loses its line on `src/`.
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
    name of a test. Its entry stays in `NOT_YET` until M26.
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
    reason, and the tests stay for the next run in `.claude/pending-tests/`, which `A/.gitignore`
    names. A changed test file
    with no test in the JUnit report is a helper or a fake, and it goes into the version.
  - For `CANNOT`, the requirement and its tests move to a new milestone, and the others continue.
  - No step raises an exception for the fault of one milestone. An exception that nobody expects is
    a `stop` record and a failed `Outcome` for its milestone only.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M16` pass.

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
