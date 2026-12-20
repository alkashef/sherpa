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

**Next milestone number: M34**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M31** Kill by a wrong result | A failed test with an error of another kind kills no mutant | opus | high | no | approved |
| **M33** Kill with no pattern | With no row `wrong-result`, a mutant that ran no line of its file kills no test | opus | high | no | open |
| **M32** File of a case | A case of the report goes to the test file with the longest path that fits | opus | high | no | open |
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

### M31 — Kill by a wrong result

- **Refs:** MUT-001, TEST-003; DEC-005
- **Fixes:** M15
- **Owner:** `S/sherpa/mutants.py`, `S/sherpa/new_tests.py` and `A/docs/design.md`
- **Tests first:** in `tests/test_mutants.py`, `tests/test_new_tests.py` and
  `tests/test_assets.py`
  - `tests/sample_runner.py` gets one addition. In the form of pytest (`--pytest`), a
    `SyntaxError` that a test raises is a `failure`, as each other exception of a test.
  - `test_mut_001_failure_that_is_not_a_wrong_result_kills_no_mutant`: with the fixture `sample`.
    The test commits a Tools table whose `unit` command has the option `--pytest`
    (`runner_rows`), and the test file `tests/test_lazy.py`. The one test of this file imports
    `same` from `calc` in its body, and then it asserts `same(2, 2)`. The calls of `is_killed`
    are in a worktree of HEAD, with this test file. For the mutant of the line `if a == b:` of
    `src/calc.py` (`!=`), the test fails with an `AssertionError`, and `is_killed` gives True.
    For the broken mutant of the same line (`!= =`, as in the test of the mutant that does not
    compile), the import raises a `SyntaxError` in the test, and the test tool gives a failed
    test: `is_killed` gives None. After the calls, the project did not change.
  - `test_test_003_mutant_that_does_not_compile_kills_no_test`: with the fixture `calc`,
    `use_tools` with the option `--pytest`, and `check_change`. The test first commits
    `src/sign.py` with the function `sign(a: int) -> str`. The body of the function is
    `match a:`, then `case -1:` with `return "minus"`, then `return "other"`. No other line of
    the file gets a mutant. The change has two new test files. The name of each test holds
    `calc_001`, and each file holds `EX-001` in a comment. The one test of
    `tests/test_calc_001_lazy_weak.py` imports `sign` from `sign` in its body, and then it only
    calls `sign(-1)`. The one test of `tests/test_calc_001_lazy_strong.py` imports `add` from
    `calc` in its body, and then it asserts `add(1, 2) == 3`. The only mutant of the lines that
    the weak test runs is `case +1:`, which does not compile: the import raises a `SyntaxError`
    in the test. Expected: one or more problems, each problem holds
    `tests/test_calc_001_lazy_weak.py`, and no problem holds
    `tests/test_calc_001_lazy_strong.py`.
  - `test_test_003_design_template_says_what_the_pattern_of_wrong_result_finds`: the text of
    `skills/project-init/assets/docs/design.md`, with each sequence of white space as one space,
    holds these two sentences, the second one directly after the first one: `The pattern finds
    each message of the test tool for a wrong result: a failed assertion, and an expected error
    that did not occur.` `A test that passes at once counts only when it fails on a mutant with a
    message that this pattern finds.`
- **Old tests:** none. Each test of M15 stays as it is.
- **Build:** one rule of a kill, in one place.
  - The fault: in `unkilled` of `new_tests.py` and in `is_killed`, each `failed` case kills a
    mutant. A test tool that gives each exception of a test as a failed test also gives a failed
    test for a mutant that does not compile, when the test loads the code in its body. That
    mutant then kills a weak test, against MUT-001. The rule of a kill is also in two places.
  - The rule: one function of `mutants.py` tells if a case kills a mutant, and `is_killed` and
    `unkilled` call it. A case kills when its state is `failed` and the pattern of the row
    `wrong-result` finds its message or its text. With no row `wrong-result`, each `failed` case
    kills, as before. An `error` never kills.
  - `is_killed` reads the row from the Tools table of the worktree. It gives True when a case
    kills. It gives None when no case kills and a case has an `error`, or a case failed and does
    not kill, or no case passed. Else it gives False.
  - `unkilled` removes a test only when one of its cases kills the mutant.
  - One function reads the pattern of a row (now `_row_pattern` of `new_tests.py`). It is in one
    module, and `mutants.py` and `new_tests.py` use it. `mutants.py` and its comments name no
    tool of a language (NFR-001).
  - `A/docs/design.md` gets the two sentences of the test, directly after the sentence `Write
    this row when the test tool gives each exception of a test as a failed test.` They name no
    tool. In `docs/design.md`, the entry `wrong-result` of section 3.1 gets the same two rules,
    and the comment of `is_killed` in section 4 gets the new case of None.
  - Record the rule in `docs/design.md` as the next free DEC-NNN, with the Status Proposed and
    'auto-decided for M15' in its Why.
  - If a new test fails for another reason, the code has a fault: the build session repairs the
    code, not the test.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M31` pass.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: medium | tests/test_mutants.py:305 | MUT-001: a test passes when the code is wrong. No test calls `is_killed` with the row `wrong-result` and a mutant that compiles but fails the test with no `AssertionError`. If `is_killed` ignored `run.loaded`, each test of `test_mutants.py` would still pass. | Add a test: use `lazy_mutants(sample)` (row present) and `unknown_name` (`if a == c:` gives a `NameError`), and assert that `is_killed` gives True. (requirement MUT-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: the finding is real. The code of the branch is right, and
  one test is missing. The test session adds one test to `tests/test_mutants.py`. It changes no
  other test, no helper and no other file. No session changes `docs/spec.md` or adds a library.
  - The test: `test_mut_001_mutant_that_compiles_and_makes_the_code_raise_is_killed`, with the
    fixture `sample`, directly below `test_mut_001_with_no_row_wrong_result_each_failure_kills`.
    It uses only the helpers that the file has.
  - Its start: `mutant, _ = lazy_mutants(sample)`. The `unit` command has `--pytest`, and the Tools
    table has the rows `coverage` and `wrong-result`. Then `unknown = unknown_name(sample,
    mutant)`: the mutant `if a == c:` of `src/calc.py` compiles, and the test `LAZY` fails on it
    with a `NameError` and no `AssertionError`. Then the test reads `sample.state()`.
  - In a worktree of HEAD (`worktree(project.root, project.git("rev-parse", "HEAD"))`), with the
    tests `["tests/test_lazy.py"]`: the text of `docs/design.md` of the worktree holds
    `wrong-result`. `is_killed(folder, unknown, tests)` is True, because a line of `src/calc.py`
    ran, so the mutant compiles (DEC-085). Then `check_restored(sample, folder, "src/calc.py")`
    and `check_calls(sample, folder, "src/calc.py", unknown)`. After the worktree,
    `sample.state()` is equal to its value from before.
  - The comment of the test says: review of M31, MUT-001 and DEC-085. The pattern of the row
    `wrong-result` does not find the failure, so only the line that ran makes the kill.
  - Expected: the test passes with the code of the branch, and the build session changes no code.
    The test fails when `is_killed` does not give `run.loaded` to `kills`: the result is then
    None. If the test fails with the code of the branch, the code has a fault: the build session
    repairs `is_killed` in `skills/project-init/assets/scripts/sherpa/mutants.py`, not the test.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | skills/project-init/assets/scripts/sherpa/mutants.py:202 | MUT-001: `kills` returns True when `wrong is None` before it reads `loaded`. In `unkilled` a `coverage` row always exists, so `loaded=False` proves the mutant did not compile. Yet with no `wrong-result` row, that broken mutant still kills a weak test that loads the code in its body. This goes against MUT-001 ("not count a mutant that does not compile") and TEST-003. The spec overrides the plan entry "as before". | Make `loaded` three-valued (None when there is no `coverage` row). When `loaded is False`, a failed case kills only when the `wrong-result` pattern finds it, and never when there is no pattern. Change `tests/test_mut_001_with_no_row_wrong_result_each_failure_kills` so it expects None for `broken`. (requirement MUT-001 in docs/spec.md)
  - FINDING: medium | tests/test_mutants.py:305 | MUT-001 (DEC-085 (2)): no test covers the whole-output path of `is_killed`. With `--bare`, a `wrong-result` row and no `coverage` row, a mutant that fails with `AssertionError` only in the output must give True. If `is_killed` passed `""` as the output, it would give None for every real kill and no test would fail. | Add `test_mut_001_empty_failure_element_kills_by_the_output`: `runner_rows` with `--bare` and no `coverage` row. Assert `is_killed` is True for the `!=` mutant, and that the project does not change. (requirement MUT-001 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is: the milestone had its round of repair. The two findings are
  real, and the fix milestone M33 repairs them. No session changes M31.
  - The first finding: with a row `coverage` and no row `wrong-result`, a mutant that does not
    compile kills a test that loads the code in its body, against MUT-001. The words "as before" of
    the Build entry of this block do not agree with the spec, and the spec is right. M33 changes
    the rule. It keeps "each failed case kills" only for a run with no LCOV report, where nothing
    tells if the mutant compiles.
  - The second finding: no test reads the whole output in `is_killed`. The code is right, and M33
    adds the test.
  - One fix milestone holds the two faults, because they are in one module (FIX-001).

### M33 — Kill with no pattern

- **Refs:** MUT-001, TEST-003; DEC-005
- **Fixes:** M31
- **Owner:** `S/sherpa/mutants.py`
- **Tests first:** in `tests/test_mutants.py` and `tests/test_new_tests.py`. Each test uses only
  the helpers that the two files have after M31. The comment of each test says: review of M31.
  - `test_mut_001_with_no_row_wrong_result_mutant_that_ran_no_line_does_not_count`: with the
    fixture `sample`. Its start: `mutant, broken = lazy_mutants(sample, wrong_result=False)`, then
    `unknown = unknown_name(sample, mutant)`, then `sample.state()`. The `unit` command has
    `--pytest`, and the Tools table has the row `coverage` and no row `wrong-result`. The calls
    are in a worktree of HEAD, with the tests `["tests/test_lazy.py"]`. The text of
    `docs/design.md` of the worktree does not hold `wrong-result`. `is_killed` gives True for
    `mutant` (`!=`, an `AssertionError`), then True for `unknown` (`if a == c:`, a `NameError`):
    a line of `src/calc.py` ran. Last, `is_killed` gives None for `broken` (`!= =`, a
    `SyntaxError` in the test): the LCOV report of the run has no line of `src/calc.py`, so the
    mutant does not compile. Then `check_restored`, and `check_calls` with `broken`. After the
    worktree, the project did not change. This test fails with the code of M31, which gives True
    for `broken`.
  - `test_test_003_with_no_row_wrong_result_broken_mutant_kills_no_test`: with the fixture `calc`
    and `check_change`. The test first commits `src/sign.py` with the bytes of `SIGN`. Then it
    commits a Tools table: the rows of `runner_rows` with the option `--pytest` and a log folder
    next to the project (as `use_tools` gives them), but with no row `wrong-result`.
    `make_mutants` gives only `case +1:` for the lines of `src/sign.py`. The change is
    `LAZY_TESTS`. Expected: one or more problems, each problem holds
    `tests/test_calc_001_lazy_weak.py`, and no problem holds
    `tests/test_calc_001_lazy_strong.py`. This test fails with the code of M31: the mutant that
    does not compile kills the weak test, and the list of problems is empty.
  - `test_mut_001_with_no_lcov_report_each_failure_kills`: with the fixture `sample`. Its start:
    `mutant, _ = lazy_mutants(sample, wrong_result=False)`, then `unknown = unknown_name(sample,
    mutant)`. Then the test commits the Tools table again: the rows of `runner_rows` with the
    option `--pytest` and the log folder of the sample, with no row `wrong-result`, and the
    Report cell of the row `coverage` is `.reports/other.lcov`. No command writes that file.
    Then the test reads `sample.state()`. The calls are in a worktree of HEAD, with the tests
    `["tests/test_lazy.py"]`. `is_killed` gives True for `mutant`, then True for `unknown`: the
    run left no LCOV report, so nothing tells if a mutant compiles, and each failed case kills.
    After the calls, `.reports/other.lcov` is not a file of the worktree. Then `check_restored`,
    and `check_calls` with `unknown`. After the worktree, the project did not change. This test
    passes with the code of M31, and it stays so: it fails when a run with no LCOV report counts
    as a run in which the file of the mutant did not run.
  - `test_mut_001_empty_failure_element_kills_by_the_output`: with the fixture `sample`. The test
    commits a Tools table: the rows of `runner_rows` with the option `--bare` and the log folder
    of the sample, with the row `wrong-result` and with no row `coverage`. The mutant is the one
    of `make_mutants` for the line `if a == b:` of `src/calc.py` (`!=`). Then the test reads
    `sample.state()`. The calls are in a worktree of HEAD, with the tests
    `["tests/test_calc.py"]`. The text of `docs/design.md` of the worktree holds `wrong-result`.
    The report has an empty element `<failure/>` for the test that fails, and the
    `AssertionError` is only in the output. `is_killed` gives True: the pattern finds the whole
    output. Then `check_restored`, and `check_calls` with the mutant. After the worktree, the
    project did not change. This test passes with the code of M31, and it stays so: it is the
    missing test of the last review, and it fails when `is_killed` does not give the output of the
    run to the rule of a kill.
- **Old tests:** in `tests/test_mutants.py`,
  `test_mut_001_with_no_row_wrong_result_each_failure_kills` leaves: the first test above takes
  its place. Each other test stays as it is.
- **Build:** the rule of a kill reads the LCOV report of the run, also with no row `wrong-result`.
  - The fault: with no row `wrong-result`, `kills` of `mutants.py` gives True for each `failed`
    case, and it does not read `loaded`. With a test tool that gives each exception of a test as
    a failed test, a mutant that does not compile then kills a test that loads the code in its
    body, in `is_killed` and in `unkilled`. This is against MUT-001 and TEST-003.
  - The rule: `loaded` of `MutantRun` has three values. It is None when the Tools table has no
    row `coverage`, or when the run left no LCOV report at the path of the Report cell of that
    row: nothing tells if the mutant compiles. It is True when the report has a line of the file
    of the mutant that ran. It is False when the report is there and has no such line.
  - `kills(case, wrong, loaded=None, output="")`: a case kills only when its state is `failed`.
    With `loaded` True, it kills. Else, with a pattern (`wrong`), it kills when the pattern finds
    its message or its text, or the output for a case with neither. Else, with no pattern, it
    kills when `loaded` is None, as before, and it does not kill when `loaded` is False. An
    `error` never kills.
  - `is_killed` and `unkilled` keep their rules, and they give `loaded` and the output to `kills`,
    as now. `new_tests.py` changes only when a type needs it.
  - The docstrings of the module, of `MutantRun`, of `mutant_results`, of `kills` and of
    `is_killed` say the new rule. `mutants.py` and its comments name no tool of a language
    (NFR-001).
  - In `docs/design.md`, record the rule as the next free DEC-NNN, with the Status Proposed and
    'auto-decided for M31' in its Why. The decision starts from DEC-085, gives its changes and
    supersedes it: set DEC-085 to Superseded. The entry `wrong-result` of section 3.1 gets one
    sentence: with no row, a failure on a mutant does not count when the LCOV report of the run
    has no line of the file of the mutant. In section 4, `loaded` of `MutantRun` is
    `bool | None`, and `kills` has `loaded: bool | None = None`. `A/docs/design.md` does not
    change.
  - The two tests that pass with the code of M31 need no change of the code. If a new test fails
    for another reason, the code has a fault: the build session repairs the code, not the test.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M33` pass.

### M32 — File of a case

- **Refs:** TEST-003
- **Fixes:** M15
- **Owner:** `S/sherpa/new_tests.py`
- **Tests first:** in `tests/test_new_tests.py`
  - `test_test_003_case_goes_to_the_test_file_with_the_longest_path`: with the fixture `calc`
    and `check_change`, and the cases `strong` and `weak`. The test first commits a Tools table:
    the rows of `runner_rows`, but the Files of the row `unit` are
    `src/*.py, tests/**/test_*.py`, and the Files of the row `test-files` are
    `tests/**/test_*.py`. The change has two new test files: a module, and a file in a folder
    with the name of the module. The name of each test holds `calc_001`, the two names are
    different, and each file holds `EX-001` in a comment. The one test of
    `tests/test_calc_001_sum.py` asserts `add(1, 2) == 3`. The one test of
    `tests/test_calc_001_sum/test_inner.py` asserts `same(2, 2)` (`strong`), or it only calls
    `same(2, 2)` (`weak`). The class of the report of the second test is
    `tests.test_calc_001_sum.test_inner`, and the dotted path of the first file starts it.
    Expected for `strong`: no problem. Expected for `weak`: one or more problems, and each
    problem holds `tests/test_calc_001_sum/test_inner.py`.
- **Old tests:** none. Each test of M15 stays as it is.
- **Build:** `_case_place` of `new_tests.py` takes the file with the longest path that fits.
  - The fault: `_case_place` gives the first test file whose dotted path starts the class of the
    report. With a module and a folder of the same name, a case of the file in the folder goes
    to the module. Then the file in the folder gets the problem that it has no case, and its test
    gets the problem that it fails on no mutant.
  - The rule: `_case_place` looks at each test file of the run, and at each form of its path
    (with `.` and no suffix, with `/` and no suffix, and the path itself). A form fits when it
    is the class of the report, or the class starts with the form and a `.`, or the case has no
    class and its name is the form. The file of the case is the file with the longest form that
    fits. The class in the file is the part of the class of the report after this form. With no
    form that fits, the file is the one test file whose text names the test, as before.
  - Record the rule in `docs/design.md` as the next free DEC-NNN, with the Status Proposed and
    'auto-decided for M15' in its Why.
  - Add this line at the end of the list Ideas of `docs/unapproved-ideas.md`: `- 2026-12-20: the
    check of new tests runs only the test files of the row unit (DEC-081). A new e2e or ui test
    with an error of its own fails only at the gate, after the build. One that passes at once
    counts with no mutant, because only the unit command writes an LCOV report. The last review
    of M15 found it, and no case occurred. A check before the build must not refuse a test whose
    fixture cannot start a part that does not exist yet.`
  - If the new test fails for another reason, the code has a fault: the build session repairs
    the code, not the test.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M32` pass.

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
