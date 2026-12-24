# Unapproved ideas

Ideas for Sherpa that nobody approved. An idea is not a requirement and not a decision: never design,
plan, test or build from this file.

- To note an idea, add one line: `- <YYYY-MM-DD>: <the idea>`. Use the words of the user.
- When the user approves an idea, it goes into the reference and the spec, and its line leaves this
  file. A rejected idea leaves too. The git history keeps it.

## Ideas

- 2026-12-19: the repair after a session lists the files with `--exclude-standard`, so it also
  uses the global excludes file of the user (`core.excludesFile`). A session that writes this file
  through the shell can hide a new file outside its role. The last review of M29 found it, and no
  case occurred. A repair must not delete the files that the global rules of the user hide.
- 2026-12-19: the loop of the mutants in the check of new tests has no total time limit. Each
  mutant has 600 seconds, and the number of mutants has no limit. The review of M15 found it, and
  no case occurred. A total limit must not make a weak test pass.
- 2026-12-19: the worktree of the check of new tests links each ignored top folder of the root
  (DEC-081). A cache folder there, such as `.pytest_cache`, then gets the writes of the tests of
  the worktree. The repair of the review of M15 made it, and no case occurred.
- 2026-12-20: with rule 4 of DEC-083, a test file with no case gets no problem when the test tool
  gives case names that no file holds. The review of M15 made the rule, and no case occurred.
- 2026-12-20: the check of new tests runs only the test files of the row unit (DEC-081). A new e2e or
  ui test with an error of its own fails only at the gate, after the build. One that passes at once
  counts with no mutant, because only the unit command writes an LCOV report. The last review of
  M15 found it, and no case occurred. A check before the build must not refuse a test whose fixture
  cannot start a part that does not exist yet.
- 2026-12-20: the fix milestone of the package can get a fault that only the Tools table can
  repair. An example is a Report cell that names another file than the file that the command
  `build` writes. The build session cannot edit `docs/`, so the milestone fails each try. The last
  review of M18 found it, and no case occurred. The approval of M18 adds a start check for the two
  cases that the table shows: no command `install-package`, and an empty Report cell.
- 2026-12-20: the scan that finds a continuation line of a statement (lines with no test, DEC-122)
  knows only `#` as the start of a trailing comment, and only `"""` and `'''` as a string on more
  than one line. A `//` comment with a bracket, or a string between backticks on more than one
  line, can give a wrong line with no test or hide one. The approval of M35 left them out, and no
  case occurred. A repair must not read the `//` of a division as a comment.
- 2026-12-20: a changed line that starts with `*` is never a line with no test, and it gets no
  mutant, because `*` is a comment sign of `mutants.COMMENTS` (a line of a block comment). An
  example is `**kwargs)` on a line of its own, in a call that no test runs. The last review of M35
  found it, and no case occurred. The review still gets the first line of the statement when that
  line changed. A repair must not count a line of a block comment as code.
- 2026-12-20: give Sherpa the decider of the rig. When a review blocks a merge, a session of a
  stronger model answers the question: repair the findings, or merge as it is and add a fix
  milestone. Then the run continues, and the developer gets no stop. Source: point 50. On
  December 19 and 20, 2026, the decider of the rig answered 16 blocks and one human test, and the
  run from M11 to M35 had no stop. This is one case, from the rig only (principle 7). The spec,
  the design and the reference do not name a decider. Only `plan.md` names it, as a tool of the
  rig.
- 2026-12-20: each command of a check gets the environment of the runner (`commands.py`). When the
  human starts the runner with the setting of the row `real-services` in the environment, the
  `e2e` and `ui` tests and the hidden scenarios can use the real services, with no ceiling. The
  last review of M21 found it for the session `use`, and no case occurred. The approval of M21
  repairs only the command `start`. A repair must not take the setting from the second run of the
  `live` tests.
- 2026-12-21: a full check that fails after the last milestone gets no fix milestone in the round.
  Its fault has no module, so it is only a question, in each run (DEC-139(1), DEC-143(1)). Point 33
  says that the build session repairs a fault that a tool finds. The last review of M22 found the
  same fault for a check after the round, and the approval of M22 repairs only that case. No case
  occurred. A repair must not make a milestone for a fault that no session can repair.
- 2026-12-21: a `missing test` fault keeps the HEAD line and the old text of its mutant from the
  time of the check (DEC-147). When an earlier fix milestone of the same round changes or moves
  that line, `mutants.is_killed` raises `ValueError`, and the fault becomes a `tool` fault, not a
  kill check (`kill_problems`, `fixes.py`). The review of M40 found it, and no case occurred. DEC-147
  says that `kill_problems` does not change.
- 2026-12-21: the decider of a review repair can plan a fix milestone whose Refs name a decision
  with the Status `Superseded` or `Proposed`. The check `spec_coverage.py --consistency` refuses
  such a row at the next start, so M42 stopped the start with `--resume`. `fix_plan_problem` does
  not check the Refs. One case occurred. A new check must not make the decider stop for a decision
  that is `Proposed` because the run made it.
- 2026-12-21: the run review starts its session also for a run with no record `stop` and no record
  `fault` of a review (DEC-165(4)). The approval of M37 makes the script count no cause of such a
  run, so the report of that session has no use, but each good run still pays its time and its
  tokens. The script can start no session for such a run. The decider of M37 found it, and no case
  occurred. A repair must change the tests of LEARN-005, which fail the session of a run with no
  stop, and it must not hide a session that fails for a run with a cause.
- 2026-12-22: the release of Sherpa (`update_rig.py --release`) writes `VERSION`, tags and moves
  `main` with no proof of a run. `release.py` asks for the proofs of the last run, but it does not
  write `VERSION`. When the rig has a run of the new runner, the release of Sherpa can use
  `release.py`, and `update_rig.py` can only update the rig.
- 2026-12-22: the table Tools of Sherpa has no dependency audit and no secret scan (`not
  applicable`), as the old rig had none. A tool such as `pip-audit` or `gitleaks` can fill each row.
- 2026-12-22: the fast checks of Sherpa take about 10 minutes (598 seconds in a worktree, with the
  coverage of the unit tests). They run at each update of the rig and at the gate of each milestone.
- 2026-12-24: bring back the table in the console with all the previous details. While a run works,
  the runner redraws a table of the milestones every second, as the old rig did (tag `rig-last`):
  ID, Title, Model, Effort, Duration, Decisions, Result, a line for each step, a Total row and a
  progress bar. Adapt it to the two lanes. The user chose v3 for it, not an exception in v2.

## Causes from the runs

The run review writes this list after each run, and the runner commits it (`docs/workflow.md`, Run
review). A script counts the causes, so do not change a line by hand. Each key has one line, in this
form:

`- <key> (count <n>): last case <YYYY-MM-DD>, runs <run IDs>. <the cause>. Prevented by: <the
requirement or the check that should prevent it, in one sentence, or none>. Change: <one requirement
or one check, or none yet>.`

A line with the count 1 proposes no change. From the count 2, it proposes one change. The human
approves or rejects that change before the release. After the release that has an approved change,
the human deletes its line, so a new case starts at the count 1.

The run `old-rig` is the runs of the old rig, from M4 (December 16, 2026) to M44 (December 22,
2026). The switch to the release of December 22, 2026 gave each of its causes a key and a count. The
git history keeps the lines of each case.

- review-block (count 36): last case 2026-12-23, runs old-rig, 20261223-144039-8ecd5f (records 309, 310, 311, 312, 313, 314, 321, 322, 323, 324, 325, 326, 327, 328, 329, 332, 333, 336, 557, 559, 565). The last review found a fault after the gate of a milestone passed: 28 times from M4 to M35, one time in M42 and two times in M37, and each time the run stopped or the decider answered a block. Prevented by: The gate refuses a milestone when no test runs a changed line of code, and a test session then writes the missing test. Change: The gate refuses a milestone when no test runs a changed line of code, and a test session then writes the missing test.
- repair-made-fault (count 6): last case 2026-12-23, runs old-rig, 20261223-144039-8ecd5f (records 571, 573). The repair of a finding made a new fault, or left a case of the same fault, in M8, M9 and the fix milestones M29, M31 and M35. Prevented by: A fix milestone gets a review of its own diff before the round of fixes ends, and a test for each branch that the repair adds. Change: A fix milestone gets a review of its own diff before the round of fixes ends, and a test for each branch that the repair adds.
- missing-test (count 1): last case 2026-12-17, runs old-rig. In M10, the test session did not write all the tests that the approval named. Prevented by: none. Change: none yet.
- unexpected-error (count 2): last case 2026-12-21, runs old-rig. In M42, the runner ended with no record stop and left a lock with a dead process ID, and git refused the commit of the blocked plan with no output of the hook, and the cause of each one is not known. Prevented by: none. Change: a requirement for the spec that prevents this cause.
- other (count 9): last case 2026-12-23, runs old-rig, 20261223-144039-8ecd5f (records 168, 308, 315, 316, 317, 318, 319, 320, 334, 335, 337, 338, 556, 561, 563, 567, 569, 575). Five causes, one time each: a build session found a wrong test (M6), a rebuild session found a wrong test after 6105 seconds (M44), the computer slept during a time limit (M9), the plan disagreed with the spec (M10), and the Refs of a fix milestone named a decision that was not Decided (M42). Prevented by: After the round of fixes, the runner examines each finding that stays against the current files, and closes a finding that a fix milestone repaired. Change: After the round of fixes, the runner examines each finding that stays against the current files, and closes a finding that a fix milestone repaired.
