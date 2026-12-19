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

**Next milestone number: M33**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M15** Mutants and new tests | No test counts without a valid failure | opus | high | no | approved |
| **M31** Kill by a wrong result | A failed test with an error of another kind kills no mutant | opus | high | no | open |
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
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_new_tests.py:737 | TEST-003 (two tests with one name in two classes of one file become one test: `_key` in new_tests.py:484 is (file, name), so a strong `TestAdd.test_x` hides a weak `TestSub.test_x`) | Put the report's class in the key and in `_older_tests`, and add a test with two classes in one file, each with a test of the same name. (requirement TEST-003 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:704 | TEST-003 (in `_test_texts` the lines of a test start at its own name, so its decorators belong to the test above it. A change only to the parametrize line of `test_b` marks `test_b` as older and skips its new cases, and the test above it must then kill a mutant) | Start the lines of a test after the end of the test above it, so they include its decorators. Add a test that changes only the decorator of an older test. (requirement TEST-003 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:942 | TEST-004 (`id_pattern` in new_tests.py:343 lets `_` stand for the first `-` only, so for the ID `API-AUTH-001` the test `test_api_auth_001_x` that the skill asks for does not match, and the tests are refused) | Let `[-_]` stand for each `-` of the ID, and add a case with an ID that has two hyphens. (requirement TEST-004 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:681 | TEST-003 (`mutants.run_tests` reads the JUnit report after each batch, but each batch writes over the LCOV report. When the test files need more than one batch, the lines of the earlier batches get no mutant, and their passing tests are refused) | Combine the LCOV of each batch, or read it after each batch. Add a test with test files that need two batches, for example with a short COMMAND_CHARACTERS. (requirement TEST-003 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:849 | TEST-003 (a case name that is not in the text of its file, such as a describe name before the title, or a name built from a template, matches no file. `_files_of_cases` then gives an empty set, so each test file gets the problem "wrote no report with a test of it" although its tests ran) | Do not give the "no case" problem for a file when some cases of the report match no file. Add a test with case names that are not in the text of their file. (requirement TEST-003 in docs/spec.md)
  - FINDING: medium | skills/project-init/assets/docs/design.md:94 | TEST-003 (the row `wrong-result` is optional, and no skill tells `/write-design` when to write it. Without it, each `failed` case counts as valid, so a `NameError` of the test itself is accepted with a test tool that reports each exception as `failed`) | Say in the template, or in `/write-design`, that a test tool that reports each exception as `failed` needs the row `wrong-result`. (requirement TEST-003 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 2. Repair it in this way: findings 1, 2, 4, 5 and 6 are real, and finding 3
  (`id_pattern`) is wrong. The test session writes the tests below and changes only files in
  `tests/`. The build session makes them pass. The repair session then does the part "Code and
  documents". No session adds a library or changes `docs/spec.md`.
  - Finding 3 is wrong: write `REJECTED` for it, add no test for it, and do not change the pattern.
    An ID of Sherpa has one `-` (`documents.ANY_ID`, and `REQUIREMENT_SHAPE` of
    `spec_coverage.py`). The Refs `API-AUTH-001` give the ID `AUTH-001`, and the pattern finds
    `auth_001` in `test_api_auth_001_x`.
  - `tests/sample_runner.py` gets two additions. (1) In its two forms, it also runs each method
    whose name starts with `test_` of each class of a test file whose name starts with `Test`, on a
    new object of the class. The class of the report is `<dotted path of the file>.<name of the
    class>`, and the name is the name of the method. (2) The option `--titles`, for the form that
    is not the form of pytest: each case gets the class `suite`, and its name is the name of the
    test with a space in place of each `_` (`test calc 001 strong`). Thus no test file holds the
    name of a case.
  - The new tests of findings 1, 2, 4 and 5 are in `tests/test_new_tests.py`. Each one uses the
    fixture `calc` and `check_change`. The IDs of the milestone are in a test file of the change,
    or in the human test of the milestone.
  - Finding 1: `test_test_003_tests_of_one_name_in_two_classes_are_two_tests`. One new test file
    has the classes `TestStrong` and `TestWeak`, each with the method `test_calc_001_sum`. The
    method of `TestStrong` asserts `add(1, 2) == 3`, and the method of `TestWeak` only calls
    `add(1, 2)`. Expected: one or more problems, each problem names `TestWeak`, and no problem
    names `TestStrong`.
  - Finding 1: `test_test_003_changed_test_of_one_name_in_two_classes_is_a_new_test`. A committed
    test file has the class `TestFirst` with `test_calc_001_sum` (`assert add(1, 2) == 3`) and
    then `test_calc_001_more` (`assert add(2, 2) == 4`), and below it the class `TestSecond` with
    `test_calc_001_sum` (`assert add(1, 2) == 3`). The change replaces only the assert of
    `TestSecond` with the call `add(1, 2)`. Expected: one or more problems, each problem names
    `TestSecond`, and no problem names `TestFirst`.
  - Finding 2: `test_test_003_change_of_only_the_decorator_of_a_test_makes_it_a_new_test`. A
    committed test file, `tests/test_decorated.py`, has the functions `keep` and `also`, which give
    back their argument, then `test_older_strong` (`assert add(2, 2) == 4`), then two blank lines,
    then the line `@keep` directly above `test_older_weak`, which only calls `add(2, 2)`. The
    change replaces only `@keep` with `@also`. Expected: one or more problems, each problem names
    `test_older_weak`, and no problem names `test_older_strong`.
  - Finding 4: `test_test_003_test_files_of_two_commands_get_the_mutants_of_their_lines`. The test
    sets `check.COMMAND_CHARACTERS` to 1 with `monkeypatch`, so each test file is one command. The
    change has two new test files. The first one by its name asserts `add(1, 2) == 3`, and the
    second one asserts `same(2, 2)`. Expected: no problem.
  - Finding 5: `test_test_003_case_name_that_no_test_file_holds_is_not_a_missing_report`, with the
    cases `strong` and `weak` of `PASSING`. The `unit` command has the option `--titles`
    (`use_tools`). Expected for `strong`: no problem. Expected for `weak`: one or more problems,
    and each problem holds the name of the case, `test calc 001 weak`.
  - Finding 6: in `tests/test_assets.py`,
    `test_test_003_design_template_says_when_the_row_wrong_result_is_necessary`. The text of
    `skills/project-init/assets/docs/design.md`, with each sequence of white space as one space,
    holds the sentence `Write this row when the test tool gives each exception of a test as a
    failed test.`
  - Code and documents, for the repair session. Change no test. Make the code agree with these
    rules. If the build session chose a different way, change it to these rules:
    1. A test is its file, the class of its report and its name. The name of a test in a problem
       holds the class when the report gives a class that is not the path of the file. A test name
       that the cases of two classes have in one file is not an older test.
    2. In `_test_texts` of `new_tests.py`, the lines of a test start after the last blank line
       above the first line that names it, but not above the line after the first line that names
       the test before it. They end before the first line that names the next test. Thus the lines
       between a blank line and the name of the next test, such as a decorator, are lines of the
       two tests, and a change there makes the two tests new. No rule reads a sign of one
       language, such as `@`.
    3. In `mutants.run_tests`, the LCOV report of each command counts. When the test files need
       two or more commands, keep the text of the LCOV report after each command, and write the
       texts, joined, into the report after the last command. `reports.covered_lines` adds the
       counts of a file that has two records.
    4. When one or more cases of the report are in no test file (no file by the class or the name
       of the case, and no test file whose text holds the name), a test file with no case in the
       report gets no problem.
    5. The docstring of `id_pattern` says that an ID has one `-`.
    6. The new sentence of the template is directly after the sentences on `wrong-result`, and it
       names no tool. The entry `wrong-result` of section 3.1 of `docs/design.md` gets the same
       rule.
    7. Record these changes as DEC-083 in `docs/design.md`: "DEC-082, with these changes", with
       the Status `Proposed` and 'auto-decided in M15, review' in its Why. DEC-082 becomes
       `Superseded`. Add one line to the ideas of `docs/unapproved-ideas.md`: with rule 4, a test
       file with no case gets no problem when the test tool gives case names that no file holds,
       and no case occurred.
- **Blocked:** The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9).
  - FINDING: high | tests/test_new_tests.py:682 | MUT-001 (in `unkilled`, new_tests.py:582, each `failed` case of a mutant run counts as a kill. A test tool that reports each exception as `failed` (pytest and `node --test`, by DEC-082) also reports a mutant that does not compile as `failed` when a test imports the code inside its own body. That mutant then kills the test. `unkilled` also copies the kill rule of `mutants.is_killed` instead of calling it, and the test of MUT-001 in test_mutants.py:167 checks only `is_killed`, which `change_problems` never calls) | Put the kill rule in one function that `unkilled` and `is_killed` share. In it, a `failed` case kills only when the `wrong-result` pattern finds its message or text, if the table has that row. Add a test in which a mutant that does not compile fails a weak test with an error of its own, and that weak test is still refused. (requirement MUT-001 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:867 | TEST-003 (`_unit_files`, new_tests.py:781, runs only the files of the change that the `unit` row selects. A new `e2e` or `ui` test file is never run, so a syntax error in it is accepted, against TEST-003 and EX-044) | Also run the files of the change that the other test rows select (`e2e`, `ui`) with their own commands, and apply the rules of a valid failure to their cases. Add a test with a new `e2e` test file that has a syntax error. (requirement TEST-003 in docs/spec.md)
  - FINDING: high | tests/test_new_tests.py:738 | TEST-003 (`_case_place`, new_tests.py:456-462, gives the first test file whose dotted path starts the class of the report, not the longest. With `tests/test_calc.py` and `tests/test_calc/test_x.py`, a case of class `tests.test_calc.test_x` goes to `tests/test_calc.py` with class `test_x`. The mutants then run only that file, so a strong test in `test_x.py` gets a false problem and the run stops) | Choose the longest form that matches. Add a test with a module and a folder of the same name, each with a test. (requirement TEST-003 in docs/spec.md)
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Merge it as it is: the finding is wrong, or it can wait.
    2. Repair it in this way: <your instruction>.
- **Approval:** 1. Merge it as it is. The milestone had its round of repair, so no session runs
  for M15. Two findings are real faults, and each one gets a fix milestone. One finding gets none.
  - Finding 1 (the kill rule of `unkilled` and `is_killed`) is a real fault of MUT-001. M31
    repairs it.
  - Finding 3 (`_case_place` takes the first file, not the longest path) is a real fault of
    TEST-003. M32 repairs it.
  - Finding 2 (a new `e2e` or `ui` test file does not run before the build) gets no fix
    milestone. The gate of M16 runs `check.py --fast` after the build. It runs the new and
    changed `e2e` and `ui` tests (CHK-005). A test with a syntax error cannot pass there, so the
    gate refuses the milestone (LANE-004), and the test does not get into the version. The
    repair that the finding gives can refuse a valid test: before the build, the fixture of an
    `e2e` test cannot start a part that does not exist yet, and that error is not a wrong result.
    A passing `e2e` test can get no mutant, because only the `unit` command writes an LCOV
    report. M32 records this limit as an idea.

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
