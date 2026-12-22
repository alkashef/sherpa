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

## Causes from the rig

Each stop and fault of a run of the rig (`docs/workflow.md`, After a run). A line is a fact, not an
idea: it needs no approval. A change to Sherpa that it starts needs the approval of the user.

- 2026-12-16, M4: the last review found a fault, and the run stopped. Prevented by the reviews after
  the last milestone and the one round of fixes (REV-001, FIX-001).
- 2026-12-16, M5: the last review found a fault, and the run stopped. The second time. Prevented by
  REV-001 and FIX-001.
- 2026-12-16, M6: a build session found a wrong test (a fixed list of files with no
  `.gitattributes`), and the run stopped. Prevented by LANE-005, LANE-002 and LANE-007: a test
  session decides one time, and the run continues with the other milestones.
- 2026-12-16, M8: the last review found a fault, and the run stopped. The third time. The repair of
  an earlier finding (two parsers of the plan) made the fault: the new parser drops a line with no
  indent. Prevented by REV-001 and FIX-001.
- 2026-12-16, M8: after the approved repair, the last review found two faults, and the run stopped
  again. The fourth time. The last review before it gave the same two faults as medium. Each last
  review of M8 found other cases of a parser or a check that is not complete. Prevented by REV-001
  and FIX-001.
- 2026-12-16, M9: the computer went to sleep at 19:21, during the check of the new tests, and woke
  at 10:52 on the next day. The time limit of 30 minutes counts the time of the sleep, so the runner
  stopped the check, and the run failed. The tests do not hang: the file runs in 39 seconds.
  Prevented by none. The first time.
- 2026-12-17, M9: the last review found a fault, and the run stopped. The fifth stop by the last
  review. The design button approved a spec that had no approval. Prevented by REV-001 and
  FIX-001.
- 2026-12-17, M9: after the approved repair, the last review found two faults, and the run stopped
  again. The sixth stop by the last review. One fault was in the last review before it, as low:
  the same finding changes its severity from one review to the next, the second time (M8).
  Prevented by REV-001 and FIX-001.
- 2026-12-17, M9: after the approved repair, the last review found two faults, and the run stopped
  again. The seventh stop by the last review, and the fourth of M9. The repair of a race made a
  new race finding, and one finding was wrong. The approval merges it as it is. The merge keeps a test
  that is missing (the 409 of the server for a text that changed) and the low findings. Prevented
  by REV-001 and FIX-001.
- 2026-12-17, M9: the approval said to merge as it is, but the repair session repaired the finding
  that the approval rejected. Then the last review found four faults, and the run stopped. The
  eighth stop by the last review, and the fifth of M9. Prevented by REV-001 and FIX-001. The rig
  now merges with no session for this answer.
- 2026-12-17, M9: after the approved repair, the last review found three faults (a missing test
  and stale words in two assets), and the run stopped. The ninth stop by the last review, and the
  sixth of M9. M9 merges as it is, and M27 repairs the three. Prevented by REV-001 and FIX-001.
- 2026-12-17, M10: the last review found that the copied plugin names `npm` and a `.ts` file,
  against NFR-001. The plan said to copy it with no change, and its test skipped the folder. The
  tenth stop by the last review, and the first of M10. The user decided that the spec is stronger
  than the plan, and the repair trims the plugin. Prevented by none: the plan and the spec
  disagreed, and no check compares them.
- 2026-12-17, M10: the approved repair did not remove the skip in `test_nfr_001`, and the last
  review found it, with five new faults. The rig sends a finding by the file of the finding, and
  that file was `docs/spec.md`, so the repair session got the change to the test and did not make
  it. The eleventh stop by the last review, and the second of M10. Prevented by REV-001 and
  FIX-001. The first time that an approval named a test file in a finding about another file.
- 2026-12-17, M10: after the second approved repair, the last review found that three of its
  items have code but no test, and that the `%` check skips the folder. The twelfth stop by the
  last review, and the third of M10. M10 merges as it is, and M28 adds the tests and the check.
  The test session did not write all the tests that the approval named. Prevented by REV-001 and
  FIX-001.
- 2026-12-19, M11: the last review found three faults, and it blocked the merge. The thirteenth block by the last review, and the first of M11. The guard read only
  the first command of the `install` row, and two rules of the guard had no test. The decider
  answered, and the run did not stop. Prevented by REV-001 and FIX-001.
- 2026-12-19, M29: the last review found two faults, and it blocked the merge. The first block of
  M29. `restore` listed the ignore files before it put back a broken `.git/config`, so a new
  `.gitignore` stayed. The second finding (the global excludes file of the user) is not in
  GUARD-003, and it is an idea above. The decider answered, and the run did not stop. Prevented by
  REV-001 and FIX-001.
- 2026-12-19 and 2026-12-20, the run from M11 to M35: the last review blocked the merge 16 times
  (the 13th to the 28th block). The decider answered each block, and the run had no stop. Prevented
  by REV-001 and FIX-001. The blocks of each milestone:
  - M11, M29, M15, M31, M16, M20 and M35: two blocks each. The decider repaired the first, and it
    merged the milestone as it is with a fix milestone at the second (M29, M30, M31 and M32, M33,
    M34, M35, M36).
  - M12 and M18: one block each, and the repair passed the review.
  - Three fix milestones (M29, M31 and M35) blocked again, and each one gave a new fix milestone.
- 2026-12-20, the runs from M4 to M35: the last review found faults 28 times after the tests and
  the check passed. In M8, M9 and the fix milestones M29, M31 and M35, the repair made a new fault
  or left a case of the same fault. In M10, the test session did not write all the tests that the
  approval named. The test sessions and the repair sessions do not catch these faults. Prevented
  by none: REV-001 and FIX-001 limit the stops, but they do not prevent the faults. This cause
  occurs more than two times, so it needs a change to Sherpa (point 40).
- 2026-12-21, M42: the run ended after the test session of M42. The log has no record `stop`, and
  the file `.claude/logs/runner.lock` kept a process ID that was dead. The runner process was gone
  at 09:47. The cause is not known. Prevented by none. The first time.
- 2026-12-21, M42: the start with `--resume` stopped at the check `spec_coverage.py --consistency`.
  The Refs of M42 named DEC-152 (`Superseded`) and DEC-155 (`Proposed`). The review repair of M24
  wrote the row (commit 542a4ce). The Refs of M42 now name only REL-001. Prevented by none. The
  first time.
- 2026-12-21, M42: the run stopped at the block of M42, because git refused the commit of the
  blocked plan on `rebuild` (the pre-commit hook runs `check.py`). The log has no output of the
  hook, and `check.py` passes on the same commit afterward. The cause is not known. Prevented by
  none. The first time.
- 2026-12-21, M42: the last review found a fault after the round of repair: a release could pass
  with no hidden scenario run. The user merged M42 as it is, and M43 repairs the fault. Prevented
  by none. It is the cause of the entry of 2026-12-20 (the faults that the last review finds).
- 2026-12-21, M37: the last review blocked the merge for the first time. The two findings were
  real. `run_review` counted a CAUSE line for a run with no stop and no fault of a review
  (LEARN-001), and no test covered `release._same_files` (REL-001). The decider repaired both, and
  the run had no stop. Prevented by REV-001 and FIX-001 for the stop, and by none for the faults.
  It is the cause of the entry of 2026-12-20 (the faults that the last review finds).
- 2026-12-21, M37: the last review blocked the merge a second time, after the round of repair. In
  `run_started`, the code hid only `check.CheckError` of `recover`. A `ValueError` or an `OSError`
  ended the runner with a traceback, although the comment said that the review still runs
  (LEARN-001). The decider merged M37 as it is, and the fix milestone M44 repairs the fault. The
  run had no stop. Prevented by REV-001 and FIX-001 for the stop, and by none for the fault. The
  same cause as the entry above.
- 2026-12-22, M44: the rebuild session blocked the milestone at a test that looks wrong:
  `test_learn_001_run_review_runs_when_the_root_cannot_go_back_to_the_version`. In that test, M2
  builds and merges after M1 stops, so the run ends on `version/v1`, where `recover` rightly does
  nothing (DEC-009). No right code could pass the test. The block came after 6105 seconds, and after
  a build, a review, two rebuild sessions and a session for the test fault. The decider changed the
  test, and the run had no stop. Prevented by none: the test session wrote the test, and the first
  session that saw the fault was a rebuild session. The first time.
