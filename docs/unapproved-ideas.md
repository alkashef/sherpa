# Unapproved ideas

The ideas for sherpa that wait for the user, in the order of the objective. The approved work is in
`plan.md`. What is decided or rejected leaves this file. The git history keeps it, up to the tag
`v2026.12.02`: the record of each built and decided change, and the report, presentation and demo
of versions 2 to 5.

## Objective

sherpa builds the planned milestones without interrupting the developer, as fast as possible, with
no loss of quality.

- **Smoother:** a run stops only for a decision that is the developer's to make.
- **Faster:** a run spends less time on tests, repairs and its own checks.
- **Measures:** stops per run, and run time per milestone.

## Open ideas, in order

The order follows the objective and the principle Simplicity of `CLAUDE.md`: an idea with one
case, or with none, waits in Later for a second case. A fault comes first, with any number of
cases: the runner, a hook, a check or a skill of sherpa works against the workflow. It is not a
new rule, so it needs no second case. A case counts in unison, the present runner, before a case
of an older runner. In each group, an idea against stops comes first, then an idea
for quality, then an idea for speed. In Later, the ideas with one case in unison come first, then
the ideas with one case of an older runner, then the ideas with no case. Ideas that can lower
quality come last. The evidence from zuno, pinkman and meas3 is from older runners. unison ran
the runner of November 28, 2026. No gain is measured in a project, except RUN-31 in unison (M24),
which is now approved.

### First: faults (with USER-31, which RUN-61 waits for), then two or more cases in unison

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 1 | RUN-69 | Give the approval of a block to a test session also when the build commit exists | Stops | A fault: the runner breaks step 4.9 of `workflow.md`. unison M16: one more run and one more approval |
| 2 | RUN-70 | Treat an older test against a new requirement as a test fault | Stops | A fault: the build session keeps an older test with a decision, against the rule for test faults. unison M16: three blocks |
| 3 | RUN-68 | Check the types of the written tests | Stops | A fault: the check of the written tests does not run `tsc`. unison M15 stopped |
| 4 | RUN-65 | Delete probe files in `tests/` before a retry | Stops | A fault: a retry starts with the probe files of the try before. unison M13: 151 minutes |
| 5 | RUN-71 | Wait for the answer of a Save before the next step of a UI test | Stops | A fault: a UI test does not wait for the end of a Save. unison M16, the third block |
| 6 | RUN-59 | Give the last review the findings that the repair rejected | Stops | A fault: the last review does not get the rejected findings. unison M9, M10 and M15. No stop yet |
| 7 | RUN-64 | Check the end of the sign-in before a run | Stops | A fault: no start check for the end of the sign-in. No case: a warning only, no stop yet |
| 8 | RUN-51 | Let the runner delete the finished milestone | Stops | A fault: the runner leaves its own step to a session. No case |
| 9 | RUN-60 | Send missing tests of the last review to a test session | Quality | A fault: a missing test goes to a repair, which may not add a test. unison M10, M11 and M13: 7 missing tests dropped |
| 10 | USER-31 | CI on GitHub: is it necessary? | Quality | The user's question. Decide before RUN-61 |
| 11 | RUN-61 | Read the CI result of the last push | Quality | A fault: nobody reads the result of CI. One case: unison M12. Decide USER-31 first |
| 12 | RUN-45 | Keep unused imports during edits | Speed | A fault: the edit hook removes a new import. Seen in 4 unison sessions |
| 13 | RUN-62 | Fail a UI test fast when a control is missing | Speed | A fault: a missing control waits 30 s. One case: unison M14, about 5 minutes |
| 14 | RUN-36 | Add speed rules to `/write-tests` | Speed | A fault: `/write-tests` has almost no rules for speed. No case. Gain unknown |
| 15 | RUN-72 | Keep the log of each run of a milestone | Measures | A fault: a new run writes over the logs of the earlier run. unison M16. No cost to a run |
| 16 | USER-34 | Choose which kinds of tests run at each step | Speed | The user's question. The checks took 87% of the build sessions. Measure first, about 15 minutes |
| 17 | RUN-33 | Skip older tests after a session that only adds tests | Speed | unison M11 to M14: 11 to 21 minutes each time |
| 18 | RUN-39 | Use one session for both kinds of findings | Speed | 3 of 5 unison milestones had both |

### Next: the user's questions, and cases with no cost or gain shown

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 19 | USER-33 | Compare the plugin skills that pinkman used with sherpa's | Quality | The user's question. Decide before RUN-57 |
| 20 | RUN-57 | Keep the project skills in front of plugin skills | Quality | pinkman: 6 of 7 chats used another skill |
| 21 | RUN-38 | Apply the review checklist in the build session | Speed | Repairs: about 40% in unison. Gain unknown |
| 22 | USER-32 | Make a lighter version of sherpa | Speed | The user's idea. Large change, scope not set |

### Later: one case or none, so wait for a second case

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 23 | RUN-50 | Run a failed older test one more time | Stops | One case after RUN-54: unison M9. A second run can hide a real race (M16) |
| 24 | RUN-34 | Skip the tests after a failed static check | Speed | One case: unison M12, 17.1 minutes |
| 25 | RUN-63 | Treat Markdown outside `docs/` like `docs/` | Speed | One case: unison, 16 minutes |
| 26 | RUN-58 | Block when a live requirement loses its last test | Stops | One case, older runner: pinkman M301 |
| 27 | RUN-48 | Let the skills install the approved libraries | Stops | Older runner only. RUN-47 (approved) checks the installs |
| 28 | RUN-66 | Ask what happens to the data of a removed behavior | Quality | One case, older runner: pinkman |
| 29 | RUN-67 | Check the real form of external data in the spec | Quality | One case, older runner: pinkman |
| 30 | RUN-52 | Compare the built screens with the approved ones | Rework | One case, older runner: zuno. Makes a run slower |
| 31 | RUN-42 | Resume a session for a retry or a repair | Speed | No case. Risk: it keeps a wrong idea |
| 32 | RUN-43 | Put the rows of the milestone into the prompt | Speed | No case. Risk: a session reads too little |
| 33 | RUN-37 | Report slow tests against a time budget | Speed | No budget. RUN-53 (approved) logs the times |
| 34 | RUN-46 | Run independent milestones in parallel | Speed | No case. Large change |

### Last: only if lower quality is acceptable

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 35 | USER-30 | Fix severe bugs now, log minor ones | Stops | Known minor bugs stay |
| 36 | RUN-40 | Send no `low` finding to a repair | Speed | More small faults stay |
| 37 | RUN-44 | Set model and effort for each session kind | Speed | Lower effort can lower quality |
| 38 | RUN-41 | Limit the last review to the repairs | Speed | Would miss 9 of 12 unison findings |

The details of the ideas are in "Details of the open ideas", below, in the same order.

## About this file

- An idea is not a requirement: never design, plan, test or build from an idea. It becomes work
  only when the user approves it. Then it leaves the list and becomes a row of `plan.md`, or is
  built in the same commit.
- When an idea is new, approved, built or rejected, change the list in the same commit. A
  rejected idea leaves the file.
- A fault of sherpa that a real run finds becomes an idea here, first in its group. After the
  user approves it, its repair gets one commit, with a test. A repair that changes the workflow
  says so in its idea. The last real run, B3 (unison), ended on December 2, 2026, at the third
  block of M16. Its last fault is RUN-69.
- The next IDs are RUN-73 and USER-35.
- All paths are below `skills/project-init/` unless they start with `tests/` or `docs/`.

## Details of the open ideas

Sources: the logs, the transcripts and the git history of the runs of zuno (55 sessions) and
pinkman (20 sessions, from milestone M283), and a reading of the present code. Both projects ran
older runners, with one session for each milestone. In both, the tests of the sessions, the commit
hook and the waits for background commands took 59% of the runner time with the machine awake. In
unison M1 to M9, with a runner that reviews and repairs, repairs took about 40% of the time
without the waits for the user, the build about 30%, and the runner's own checks about 15%
(from the session transcripts, November 29, 2026). Each idea waits for the user's approval. No
gain of speed below is measured. The two faults of the same review are approved and built: RUN-29 and RUN-30.

More sources, December 2, 2026: the logs, the transcripts and the git history of unison from the
block of M9 to M14 (M14 still ran), and the pinkman chats of November 30 and December 2, 2026. These
pinkman chats hold no session of the runner. In unison M9 to M13 (803 minutes of the runner, with no
waits for the user), the build took 39%, the rebuild and the repairs 36%, the checks of the runner
19%, the test sessions 3% and the reviews 2.5%. In the build, rebuild and repair sessions,
`check.py` and the commit hook took about 87% of the time. meas3 has no run after November 29, 2026.

More sources, December 2, 2026, evening: the logs, the commits and the chat of unison M16, which
blocked three times in three runs (about 150 minutes of the runner, and three approvals). The
sherpa suite ran with 12 processes on the same machine during that time, so a time or a failure
under load in M16 is not clean evidence.

First:

- **RUN-69: the approval of a block by a session does not reach a test session.** A build,
  rebuild or repair session that finds a wrong test reports `BLOCKED:`. After the approval, a
  test session must get the decision before the build goes on (RUN-12, step 4.9 of
  `workflow.md`). In unison M16, the rebuild blocked with a clean tree, so the branch held the
  build commit and no `partial work` commit. After the approval, the runner entered the branch
  as `built`. For `built`, `run_sessions` returns before `tests_before_build`, so the test
  session of the decision did not run. A new review and a repair session got the decision. The
  repair may change no test, so it changed only the code of a `medium` finding. The last review
  then blocked with three `high` findings: the work that the user approved before. Cost: a run
  of 19 minutes and a second approval with the same decision. The chat of unison found the
  cause. The present runner has the same early return. Proposal: for `built`, run the test
  session of the decision when the approved block came from a session, then go on as after any
  such test session. A test with the fake: a rebuild that blocks with a clean tree, an approval,
  and the test session in the next run.
- **RUN-70: a build session keeps an older test against a new requirement with a decision.** In
  unison M16, two older tests failed under the new EMP-024 (ask before the user leaves an unsaved
  change). One of them, from M15, closed the panel with no question while a Save was pending. The
  build session added DEC-069 (`Proposed`), "a pending Save counts as saved", so that the older
  tests pass. That decision goes against the spec, and the rules call such a test a test fault
  (`TESTFAULT:`). In the second run, the first review dropped the same fault because "DEC-069
  records it", and the last review raised it as `high`. Cost: the three blocks of M16, which
  RUN-69 and RUN-71 share. Proposal: the build rules say that an older test that fails because of
  a new requirement is a test fault, never a reason for a decision. The review rules say that a
  `Proposed` decision of the milestone against a requirement is a finding, not a reason to drop
  one. Risk: more rounds of test faults.
- **RUN-68: a type fault in a written test stops a run.** In unison M15, the test writer passed
  `SOLID.key`, typed `unknown`, to a function that takes a `string`, so `tsc` failed with TS2345 in
  `tests/unit/employee-form.test.js`. The folder of a test session has no `node_modules`, so the
  writer cannot run `tsc` (the writer of M16 says so too). The check of the runner (RUN-30) runs
  ESLint and Prettier on the changed JavaScript tests, but not `tsc`, because `tsc` reports each
  import of the missing code. RUN-30 now finds the Prettier faults of the same block. The build
  session may not change a test, so it blocked. Cost: 97 minutes of the runner up to the block, the
  approval of the user, and one more test session. Proposal: after the copy back, the runner also
  runs `tsc --noEmit` in the project, and keeps only the errors in the changed test files whose code
  is not a missing module or export (TS2307, TS2305, TS2724). Such an error goes back to the writer
  for its one round of repair. Risk: the imports of a missing module are `any`, so a type fault in
  their use still shows only in the build.
- **RUN-65: a probe file in `tests/` stops a run.** In unison M13, a build session wrote a probe
  test into `tests/e2e/ui/` with `cat >`, ruff failed on it, and the deny rules refused `rm`. The
  build and its retry ran 151 minutes and failed. The rule against probe files (November 29,
  2026) is prose only, and this probe needed the fixtures of `tests/conftest.py`, so a session can
  break it again. Proposal: before a retry, the runner deletes each file in `tests/` that git does
  not track and that its snapshot does not hold, and writes each one to the log.
- **RUN-71: a UI test does its next step before the Save ends.** In unison, the shared `save()`
  helper of the UI tests only clicks Save, and some tests then open another employee at once. In
  M16, the new rule (a pending Save asks before the user leaves) made
  `test_emp_009_ex_061_panel_keeps_the_manager_after_a_new_id` race the Save, and the rebuild
  blocked: the third block of M16. The helper cannot wait, because the tests that hold a Save use
  it. Proposal: `/write-tests` says that a UI test waits for the answer of a request (for example
  `expect_response`) before a step that needs its result. RUN-62 is a rule of the same kind.
- **RUN-59: the last review raises again a finding that the repair rejected.** In unison M9 and M10,
  the repair rejected a finding with a reason (a ruff rule that permits the code, the ban on
  `noqa`), and the last review raised it again. Neither one blocked. A `high` one costs one more
  repair and review (RUN-20), then a block. Proposal: the runner gives the `REJECTED:` lines to the
  last review, which may raise one again only with evidence against the reason.
  In unison M15, the repair rejected two `medium` findings because a test and the interfaces of
  DEC-068 forbid the change (a `readOk` that hides each 4xx answer, and dead code), and the last
  review raised both again. There the reason was valid and the faults are real: they stay in the
  merged code, and only the logs name them (USER-30, RUN-60).
- **RUN-64: the sign-in of claude can end during a run.** Each unison log since November 29, 2026
  says that the sign-in ends between December 6 and 9, and a run of M14 to M21 started on December
  2. No stop so far. Proposal: a start check reads that warning, warns when the end can come before
  the run finishes, and names the command to sign in again.
- **RUN-51: a session must remove its milestone from the plan.** The build rules tell it to
  delete the row and the block, and a milestone whose row stays did not finish. Proposal: the
  runner removes them in a commit of its own. The loop in chat and `workflow.md` change with it.
  No run showed this fault in the review.
- **RUN-60: the last review finds a missing test, and nobody writes it.** In unison, the last review
  found missing unit tests in M10 (4, `medium`), M11 (2, `medium`) and M13 (1, `low`). None blocked,
  and the repairs changed the code but added no test, so all 7 were dropped. Proposal: the runner
  sends such findings to a test session in the folder of the writer, checks the tests, and runs a
  rebuild only when one fails. Cost: about 12 to 15 minutes in 4 of 5 milestones.
- **USER-31: CI on GitHub.** The user's note of December 2, 2026: "Is it necessary? local test
  runs only?" To review with the other ideas. Facts: each new project gets `check.yml` (at each
  push, a clean Linux machine installs and runs `check.py`) and `mutation.yml` (manual). sherpa has
  `suite.yml` (the suite on a clean Windows machine at each push). The commit hook already runs
  `check.py` locally. `check.yml` is the reason that `check.py` must stay portable, although sherpa
  supports Windows only. In unison, CI took 11.6 to 14.4 minutes for each push, and its failure
  after M12 went unseen (RUN-61). Decide this idea before RUN-61.
- **RUN-61: nobody reads the result of CI.** In unison, `check.yml` failed after the push of M12, on
  NFR-003, and nobody saw it. The same failure stopped M13 later. Proposal: at the start of each
  milestone, the runner reads `gh run list` for the last push, and reports a failure in its log and
  on the dashboard. Open: whether a failure blocks.
- **RUN-45: the edit hook removes an import that no line uses yet.** It runs `ruff check --fix`, so
  an import that a session adds one edit before its use goes away (a probe on December 1, 2026
  showed the removal). Proposal: the edit hook neither repairs nor reports F401, and the full check
  still reports it. Four unison logs (M9 and M12 test fix, M9 and M11 review tests) say it: the hook
  removed each new import before the edit that used it.
- **RUN-62: a UI test waits 30 s for a control that does not exist yet.** In unison M14, 10 new UI
  tests failed with a click `TimeoutError` after 30 s each: about 5 of the 11 minutes of the
  runner's check. The runner counts a `TimeoutError` as a fault of the test, so a test fix and a
  second check of 11 minutes followed. Proposal: `/write-tests` says to assert
  `expect(control).to_be_visible()` before an action, so that a missing control fails as an
  assertion in 5 s.
- **RUN-36: `/write-tests` says little about slow tests.** It forbids only `networkidle` and
  `wait_for_timeout`. Proposal: one server and one browser for a run of the tests, no real sleep,
  and a call in the same process in place of a new program where the requirement permits it.
- **RUN-72: a new run of a milestone writes over the logs of the earlier run.** `write_log`
  writes `M<n>-<kind>.log` again at each run. M14, M15 and M16 ran again after an approval. M16
  lost the log of the rebuild that made its first block, and the log of its first review. The
  transcripts of the sessions still hold the text. Proposal: add the number of the run to the name
  of the log. No cost to a run: it helps only the analysis.
- **USER-34: which tests run at each step?** The user's question of December 2, 2026: "which tests
  to run? unit? e2e? UI?" To review with the other ideas. Facts: a project holds unit tests, e2e
  tests and UI tests (Playwright), in folders such as `tests/unit/` and `tests/e2e/ui/`. Each full
  check of `check.py` runs all of them, except `tests/live/`: in a session, at each commit hook, and
  in CI. The runner runs the new test files and then each older test file after a test session. In
  unison M9 to M13, `check.py` and the commit hook took about 87% of the build, rebuild and repair
  sessions, and the full check grew to 17 to 23 minutes. Open: which kind runs where (for example,
  the unit tests at each commit and all kinds one time for each milestone, before the merge), and
  how a failure of a UI test that a commit did not run is found in time. RUN-32 (approved) covers
  the runs during the work of a session. RUN-33 and RUN-37 also touch which tests run. On December
  2, 2026, the user kept it open: first measure how the time of a full check splits between the
  levels, then decide. The measurement: run the tests of unison one time with
  `pytest --durations=0`, and add the seconds of each level (`unit`, `e2e`, `ui`). About 15
  minutes, by hand, not a feature. The user approved it on December 2, 2026, and the B3 run of
  unison ended the same day, so it can run now.
- **RUN-33: the runner runs the older tests when nothing that they use changed.** After a test
  session it runs each older test file. Proposal: skip that run when the session only added test
  files, and changed no file that existed, no `conftest.py` and no helper. Cost: a failure from
  before (RUN-23) then shows only in the build session. In unison, after test sessions that only
  added files, the older tests ran for 12.1 (M11), 17.1 (M12), 21.4 (M13) and 11.0 minutes (M14).
- **RUN-39: findings about tests and about code start two sessions that change the code.** After the
  test session, a rebuild session makes the changed tests pass, then a repair session gets the
  findings about the code. Proposal: one session does both. In unison, 3 of 5 milestones (M9, M11,
  M13) had both kinds. In M9 and M11, the finding about the code repeated the finding about the
  test: the rebuild repaired it, and the repair rejected it as done. In M13, the rebuild ran 47.6
  minutes and changed no code.

Next:

- **USER-33: are the plugin skills that pinkman used better?** The user's question of December 2,
  2026: "the other skills that pinkman used, are they better? should we replace the skills in
  sherpa with these?" In pinkman, skills of the superpowers plugin (brainstorming,
  subagent-driven development) ran in place of `/write-spec`, `/write-design` and the runner
  (RUN-57). To review with the other ideas. Proposal: compare the two on the same task, as the
  trial of the test writers did (`trials/test-writers/`): the same change, once with each set of
  skills, scored on the faults found, the user's time, the stops and the run time. Then keep
  sherpa's skills, take parts of the others into them, or replace them. Open: the license of the
  plugin, and whether its skills keep the checks of sherpa (the spec as the only source, the tests
  from a folder with no code, the review by another session). Decide this before RUN-57, which
  turns those plugins off in a project.
- **RUN-57: a plugin skill runs in place of a project skill.** In pinkman, a skill of the
  superpowers plugin started 6 of the 7 chats since November 16, 2026. R28, R29 and R30 began with
  its brainstorming skill, not with `/write-spec`; one-off scripts wrote the rows of the spec;
  `/write-design` did not run; and a subagent skill built M300 and M301 in chat, not the runner. The
  user asked two times when the runner could start, and VIE-130 was missed (RUN-58). RUN-15 keeps
  the plugins out of the sessions of the runner only. Proposal: `settings.json` of a project turns
  off the plugins that compete with the workflow (`enabledPlugins`), and `CLAUDE_GOLDEN.md` says
  that the spec, the design, the plan, the build and the review go through `/sherpa` and its skills.
  First check in a real session that the setting of the project wins over the user's. Cost: the user
  loses those plugins in the chats of the project.
- **RUN-38: the build session does not use the review checklist.** Proposal: before its commit,
  the build session checks its diff against the checklist of `/code-review-sherpa`, so that fewer
  findings come back. Cost: a longer build session, which has the blind spots of its own code.
- **USER-32: a lighter version of sherpa.** The user's idea of December 2, 2026: "to make a
  lighter version of the sherpa". To review with the other ideas. Open: what is lighter (fewer
  sessions for each milestone, fewer files in a new project, fewer rules, fewer checks, or a
  shorter workflow for a small project), whether it is a second form of `/project-init` or a
  setting of a project, and which checks it keeps, so that it does not lose quality. RUN-38,
  RUN-39, RUN-40, RUN-41 and RUN-44 each make one part of a run lighter.

Later:

- **RUN-50: a test that fails by chance counts against the milestone.** When an older test fails
  after a test session and passes on the commit before (RUN-23), the test writer gets it. In meas3
  M27, a test passed alone and failed under the load of the whole suite. Proposal: run the failed
  older tests one more time before that, and report each one that then passes. In unison M23, a
  timed test failed under load and passed when it ran again. In M9, a Hypothesis health check failed
  under load and then passed 36 times. With RUN-23 as built, the run on the commit before, under the
  same load, can fail too and stop the run. RUN-54 (approved) puts the timed tests in a pass of
  their own, so the M23 case goes away, and one case of unison stays. In unison M16, a repair
  session called a failure of `test_emp_009_ex_061_panel_keeps_the_manager_after_a_new_id` a
  flake under load, because it passed alone, and the sherpa suite ran on the same machine. After
  the next change of the code, the same test failed from a real race (RUN-71). A second run of
  the failed test would have hidden that race.
- **RUN-34: `check.py` runs the tests after a failed static check.** Proposal: skip pytest and `node
  --test` when ruff, mypy, ESLint or tsc failed. Cost: the session learns of a failed test one run
  later. In unison M12, the check of the runner took 17.1 minutes to report 3 mypy errors, so the
  proposal also covers the check of the written tests in the runner.
- **RUN-63: an edit of a Markdown file outside `docs/` runs the whole suite.** In unison, a commit
  that changed one line of `CLAUDE.md` ran the full check for 16 minutes. Proposal: the hash of
  RUN-26 and RUN-29 also leaves out each `*.md` file outside `src/` and `tests/` (the README,
  `CLAUDE.md`, `.claude/rules/`). Risk: a test that reads one of those files.
- **RUN-58: a requirement that stays can lose its last test.** In pinkman, R28 withdrew 155
  requirements, found by one word. VIE-130 used another word, so it stayed, and M301 deleted its
  last test. The review saw it, and the user got one more question and a spec commit. Proposal:
  after each milestone, the runner compares the coverage of `spec_coverage.py` with the base branch,
  and blocks with "withdraw X?" when a requirement that is not withdrawn lost its last test; for a
  removal, `/write-spec` lists the requirements whose tests are in the files of the removed feature.
  Today `spec_coverage.py M<n>` checks only the Refs of the milestone.
- **RUN-48: the user installs the dependencies by hand.** `/write-plan` tells the user to install
  each one before the run. Proposal: `/write-design` or `/write-plan` installs the approved
  libraries and browsers in the chat, with the user's OK. In unison M24, the user approved the
  install of `pytest-xdist` in the chat. RUN-47 (approved) now checks the installs before the
  first milestone, and the zuno cases are from an older runner.
- **RUN-66: the spec leaves the data of a removed behavior to the user.** In pinkman, R26 removed a
  behavior that added people, and its note said that nothing removes them. On November 30, 2026, the
  user deleted 62 people one at a time in the app (about 124 requests in 7 minutes). On December 2,
  the user asked to merge people, and that became a requirement and a migration. Proposal: for each
  requirement that is withdrawn or changed, `/write-spec` asks one question: keep, convert or delete
  the data that it made. The answer becomes a requirement. Today `/write-design` covers only stored
  data that a change breaks.
- **RUN-67: the spec does not look at the real form of external data.** In pinkman, MTG-013 matched
  people by their exact name, but the calendar gives "Last, First" and the list held "First Last",
  so the app made a duplicate. The first diagnosis was wrong, the user sent 3 screenshots, and the
  repair became a requirement and a migration. Proposal: for a requirement that matches or imports
  external data, `/write-spec` checks the forms in a sample before the approval: formats and counts,
  with no name shown. The rules for user data in `CLAUDE_GOLDEN.md` apply.
- **RUN-52: no step compares the built screens with the approved ones.** zuno passed its
  milestones M1 to M19, then the user found the UI wrong and repaired it in a long chat (with an
  older sherpa, before `/write-ui`). Proposal: the review takes screenshots and compares them with
  `docs/reference/ui/`. Cost: a slower run.
- **RUN-42: each retry and each repair starts a new session, which reads the project again.**
  Proposal: a retry resumes the session that failed, and a repair of the code resumes the build
  session (`claude -p --resume`). A review stays new, and a test session never resumes a session
  that saw the code. Risk: a resumed session keeps a wrong idea of its first try.
- **RUN-43: each session searches for the same rows.** Proposal: the runner puts the block of the
  milestone, and the rows of the spec and the sections of the design that its Refs name, into the
  prompt. Risk: the session reads less of the design than it needs.
- **RUN-37: nobody sees that the suite grows slow.** A full run of the pinkman tests took 2 to 5.5
  minutes. Proposal: `check.py` names the slowest tests, and a suite over a time budget leads to a
  fix milestone. Open: the budget. In unison, the full check grew from 9.5 to 11.3 minutes (M9,
  about 349 tests) to 16.9 to 22.9 minutes (M13, 472 tests). A failure, not a budget, started the
  fix milestones M23 and M24. RUN-53 (approved) logs the time of each full check, so a budget can
  come from that data.
- **RUN-46: the milestones run one at a time.** Proposal: the plan marks the milestones that do
  not depend on each other, and the runner runs them at the same time in worktrees. A large
  change, with conflicts at the merge and ports that two runs share.

Last, only if lower quality is acceptable:

- **USER-30: fix a severe bug now, and log a minor bug for later.** The user's idea of December 1,
  2026: "when a bug is found, classify it and solve it only if it is below threshold and log it for
  later fix if it is above threshold". The same day the user said that the threshold measures the
  severity of the bug, and that the intention is the reverse of these words: sherpa fixes a bug
  above the threshold at once, and logs a bug below it for later. Today a finding of the last review
  that blocks, and a failure from before (RUN-23), stop the run. Open: the value of the threshold,
  the place of the log, and whether a `medium` finding with a requirement ID still blocks (RUN-09).
  A deferred bug with a failing test cannot pass the commit hook, so the design must say what
  happens to that test. RUN-40 is the same rule for review findings only, so decide the two
  together. RUN-54 (approved) already records a failed timed test for later, in the new
  `docs/bugs.md`, and `/write-plan` turns each row into a fix milestone. USER-30 can use the same
  file. Risk: the merged code holds known minor bugs. A review rates wrong behavior against a
  requirement `high` (RUN-10), so a threshold below `high` always fixes it. In unison M9 to M13, 14
  findings of the last review did not block and stay only in the logs. Real bugs are among them: an
  export that sorts IDs as text, and a fast double click that asks for a page after the last one.
- **RUN-40: each finding starts a repair, also a `low` one.** A review with only `low` findings
  leads to a repair session and a last review. Proposal: send no `low` finding to a repair, and list
  them for the user. Cost: more small faults stay in the code. In unison M12, one `low` finding (a
  property that no line used) cost a repair session of 28.5 minutes and a last review of 1.7
  minutes. In pinkman M301, a review gave 4 small findings, repaired in one commit in about 1
  minute.
- **RUN-44: one model and one effort for each session of a milestone.** The runner uses the pair
  of the plan's row for the test, build, review and repair sessions (a test writer can name its
  own). Proposal: set them for each kind of session, for example a lower effort for a small
  repair. Cost: quality.
- **RUN-41: the last review reads the whole milestone again.** Proposal: it reviews the diff of the
  repairs and checks the earlier findings. Cost: it can miss a fault. In unison, the last review
  found real faults in M5 and M6. In M10 to M13, about 9 of its 12 findings were in the code of the
  build, not in the diff of a repair, so this idea would miss them, for a gain of 4 minutes or less
  in each milestone.
