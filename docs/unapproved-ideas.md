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

The order follows the objective. In each group, an idea against stops comes first, then an idea
for quality, then an idea for speed. Ideas that can lower quality come last. The evidence from zuno, pinkman and meas3 is from older
runners. unison ran the runner of November 28, 2026. No gain is measured in a project, except
RUN-31 in unison (M24).

### First: the strongest cases

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 1 | RUN-53 | Log the time of each `check.py` run | Measures | Shows the gain of each later idea |
| 2 | RUN-47 | Check the installs before the first milestone | Stops | Installs: 5 of 6 blocks in zuno |
| 3 | RUN-54 | Run the timed tests in their own pass | Stops | unison M13 stopped; 85 minutes of the user |
| 4 | RUN-55 | Keep the machine awake during a run | Stops | unison M23 slept 102 minutes; pinkman M303 failed |
| 5 | RUN-49 | Give each test a time limit | Stops | zuno: one test hung for 27 minutes |
| 6 | RUN-31 | Run the tests in parallel | Speed | unison M24: full check 17 minutes to 9 |
| 7 | RUN-56 | Run long commands in the background, and wait | Speed | unison M9 to M13: about 54 minutes lost |
| 8 | RUN-32 | Run only the failing tests during the work | Speed | About 3 full runs in each session |
| 9 | RUN-35 | Raise the command time limit to 10 minutes | Speed | 22 of 75 sessions reached 2 minutes |

### Next: gain not proven, or a larger change

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 10 | RUN-48 | Let the skills install the approved libraries | Stops | The same installs as RUN-47 |
| 11 | RUN-50 | Run a failed older test one more time | Stops | Two cases now. Can hide a random fault |
| 12 | RUN-58 | Block when a live requirement loses its last test | Stops | pinkman M301: one more question |
| 13 | RUN-65 | Delete probe files in `tests/` before a retry | Stops | unison M13: the prompt rule can fail |
| 14 | RUN-68 | Check the types of the written tests | Stops | unison M15 stopped: tsc ran only in the build |
| 15 | USER-33 | Compare the plugin skills that pinkman used with sherpa's | Quality | The user's question. Decide before RUN-57 |
| 16 | RUN-57 | Keep the project skills in front of plugin skills | Quality | pinkman: 6 of 7 chats used another skill |
| 17 | RUN-60 | Send missing tests of the last review to a test session | Quality | unison: 7 missing tests dropped |
| 18 | USER-31 | CI on GitHub: is it necessary? | Quality | The user's question. Decide before RUN-61 |
| 19 | RUN-61 | Read the CI result of the last push | Quality | unison: CI failed on M12, nobody saw it |
| 20 | RUN-66 | Ask what happens to the data of a removed behavior | Quality | pinkman: the user deleted 62 rows by hand |
| 21 | RUN-38 | Apply the review checklist in the build session | Speed | Repairs: about 40% in unison |
| 22 | RUN-39 | Use one session for both kinds of findings | Speed | 3 of 5 unison milestones had both |
| 23 | RUN-33 | Skip older tests after a session that only adds tests | Speed | unison: 11 to 21 minutes each time |
| 24 | RUN-45 | Keep unused imports during edits | Speed | Seen in 4 unison sessions |
| 25 | RUN-42 | Resume a session for a retry or a repair | Speed | Risk: it keeps a wrong idea |

### Later: weak evidence, small gain or large change

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 26 | RUN-52 | Compare the built screens with the approved ones | Rework | One case. Makes a run slower |
| 27 | RUN-51 | Let the runner delete the finished milestone | Stops | No run showed this fault |
| 28 | RUN-59 | Give the last review the findings that the repair rejected | Stops | Seen in 3 milestones, no stop yet |
| 29 | RUN-64 | Check the end of the sign-in before a run | Stops | A warning only, no stop yet |
| 30 | RUN-67 | Check the real form of external data in the spec | Quality | One case. Rules for user data apply |
| 31 | RUN-62 | Fail a UI test fast when a control is missing | Speed | unison M14: about 5 minutes and a test fix |
| 32 | RUN-36 | Add speed rules to `/write-tests` | Speed | Small change, gain unknown |
| 33 | RUN-34 | Skip the tests after a failed static check | Speed | Test results come one run later |
| 34 | RUN-63 | Treat Markdown outside `docs/` like `docs/` | Speed | unison: one line of CLAUDE.md, 16 minutes |
| 35 | RUN-43 | Put the rows of the milestone into the prompt | Speed | Risk: a session reads too little |
| 36 | RUN-37 | Report slow tests against a time budget | Speed | The budget is not set |
| 37 | RUN-46 | Run independent milestones in parallel | Speed | Large change |
| 38 | USER-32 | Make a lighter version of sherpa | Speed | The user's idea. Large change, scope not set |

### Last: only if lower quality is acceptable

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 39 | USER-30 | Fix severe bugs now, log minor ones | Stops | Known minor bugs stay |
| 40 | RUN-40 | Send no `low` finding to a repair | Speed | More small faults stay |
| 41 | RUN-44 | Set model and effort for each session kind | Speed | Lower effort can lower quality |
| 42 | RUN-41 | Limit the last review to the repairs | Speed | Would miss 9 of 12 unison findings |

The details of the ideas are in "Details of the open ideas", below, in the same order.

## About this file

- An idea is not a requirement: never design, plan, test or build from an idea. It becomes work
  only when the user approves it. Then it leaves the list and becomes a row of `plan.md`, or is
  built in the same commit.
- When an idea is new, approved, built or rejected, change the list in the same commit. A
  rejected idea leaves the file.
- The next IDs are RUN-69 and USER-34.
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

First:

- **RUN-53: the time of the checks is not measured.** `sessions.csv` holds the time of each
  session, not of the tests in it. Proposal: `check.py` writes the duration and the result of each
  run to `.claude/logs/`. Recommendation: build it before the other ideas of speed, to show what
  each one gains.
- **RUN-47: a run starts although a library or a browser is missing.** The start checks look at
  the tools, git and the documents. Installs caused 5 of the 6 blocks of zuno. Proposal: before
  the first milestone, check that each approved library and each browser of Playwright is
  installed, and that `check.py` passes on the base branch. Cost: one full check at each start.
- **RUN-54: a timed test fails at random.** A test that asserts an elapsed time runs under coverage
  and with the load of the other tests. In unison, NFR-003 (a limit of 2.0 s) took 2.36 s with
  coverage and 0.88 s without it. It failed in the build of M13, at the commit hook of M13 and in CI
  after M12, and at 3.65 s under load without coverage (M23). Cost: the stop of M13, 151 minutes of
  build tries and 85 minutes of the user. The user then built a fix in unison (M23). Proposal: a
  `timed` marker in `pytest.ini`; `/write-tests` puts it on each test that asserts a time;
  `check.py` runs `-m "not timed"` with coverage, then `-m timed` without coverage in one process;
  the runner takes its passes from `check.py`, so that the two stay the same (unison does this); and
  the test command that `build_instance.py` writes into `CLAUDE.md` becomes `python
  scripts/check.py`, not pytest with coverage. Risk: a timed test with no marker still runs under
  coverage.
- **RUN-55: the machine sleeps during a run.** Nothing keeps it awake. In unison M23, it slept about
  102 of 210 minutes, and the chat asked the user 6 times to keep it awake and on power; the timed
  tests that failed ran on battery. In pinkman M303, the claude CLI stopped for 50.7 minutes between
  two retries planned 39 seconds apart, and the session failed after 3649 s; the user then finished
  M303 in a chat of 38 minutes. The waits of RUN-27 also stop while the machine sleeps. Proposal:
  while it works, the runner calls `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`,
  and a start check warns when `GetSystemPowerStatus` says battery. About 15 lines, Windows only. A
  closed lid still makes the machine sleep.
- **RUN-49: a test that hangs stops the work.** No test has a time limit (`pytest.ini`, the `test`
  script of `package.json`). In zuno, a commit hook ran about 27 minutes on a test, and the user
  stepped in. Proposal: `pytest-timeout`, and `--test-timeout` of `node --test`. Open: the limit. No
  test hung in unison from M9 on. Playwright already limits each action of a UI test to 30 s.
- **RUN-31: the tests run in one process.** `check.py` and the runner run pytest without
  `pytest-xdist`, and `requirements.txt` of a new project does not name it. The suite of sherpa
  takes about 20 minutes in one process (`README.md`). With 12 processes, it took 4 minutes 37
  seconds on December 1, 2026. Proposal: add `pytest-xdist`, and run the tests in parallel in
  `check.py` and in the runner. Risk: tests that share a port or a file fail in parallel. Check it
  with the coverage settings and with `pytest-socket`. In unison, the user built it as M24:
  `pytest-xdist` with 4 processes, for the untimed tests only (RUN-54). A full check took 16 to 17
  minutes before, and 8.6 and 10.4 minutes after, with the same coverage (98%, 482 tests). CI on
  GitHub got slower (14.4 minutes against 11.6 to 12.3), so the number of processes must be small or
  a setting.
- **RUN-56: a session kills or polls a long command.** In unison M9 to M13, each `check.py` in the
  foreground reached the limit of 10 minutes and went to the background. Then the sessions polled it
  with sleep, `until`, `pgrep` and Monitor, more than 20 times. About 54 minutes were lost: a wait
  loop that found its own process (12 minutes), `timeout 590` that killed a check at 9.8 minutes,
  and three commits killed at 10 minutes. Proposal: the build, rebuild and repair prompts say to run
  `check.py` and `git commit` with `run_in_background`, to wait for the notification, and never to
  kill them or to wait on a process name. RUN-35 does not repair this, because the checks took 14 to
  23 minutes. Decide the two together.
- **RUN-32: a session runs the whole suite many times.** In zuno and pinkman, a session ran it about
  3 times, and up to 8, and the commit hook ran it too. The prompts hold no rule about this.
  Proposal: the build, rebuild and repair prompts say to run the failing tests while the session
  works, and `check.py` one time at the end. With RUN-29, the hook can then skip the tests. In
  unison M9 to M13, 14 build, rebuild and repair sessions ran 23 full checks, and the hook ran 17
  times. `check.py` and the hook took about 524 of the 603 minutes of those sessions.
- **RUN-35: a test run passes the time limit of a command.** The default is 2 minutes. Claude Code
  then moves the command to the background, and the session waits for it or runs it again. 22 of the
  75 sessions of zuno and pinkman reached the limit. Proposal: set `BASH_DEFAULT_TIMEOUT_MS` to
  600000 in `env` of `settings.json` (it covers Bash and PowerShell). Check in a real session that
  the setting applies. In unison the sessions already passed a limit of 10 minutes, and the checks
  took 14 to 23 minutes, so they reached it anyway (RUN-56).

Next:

- **RUN-48: the user installs the dependencies by hand.** `/write-plan` tells the user to install
  each one before the run. Proposal: `/write-design` or `/write-plan` installs the approved
  libraries and browsers in the chat, with the user's OK. In unison M24, the user approved the
  install of `pytest-xdist` in the chat.
- **RUN-50: a test that fails by chance counts against the milestone.** When an older test fails
  after a test session and passes on the commit before (RUN-23), the test writer gets it. In meas3
  M27, a test passed alone and failed under the load of the whole suite. Proposal: run the failed
  older tests one more time before that, and report each one that then passes. In unison M23, a
  timed test failed under load and passed when it ran again. In M9, a Hypothesis health check failed
  under load and then passed 36 times. With RUN-23 as built, the run on the commit before, under the
  same load, can fail too and stop the run.
- **RUN-58: a requirement that stays can lose its last test.** In pinkman, R28 withdrew 155
  requirements, found by one word. VIE-130 used another word, so it stayed, and M301 deleted its
  last test. The review saw it, and the user got one more question and a spec commit. Proposal:
  after each milestone, the runner compares the coverage of `spec_coverage.py` with the base branch,
  and blocks with "withdraw X?" when a requirement that is not withdrawn lost its last test; for a
  removal, `/write-spec` lists the requirements whose tests are in the files of the removed feature.
  Today `spec_coverage.py M<n>` checks only the Refs of the milestone.
- **RUN-65: a probe file in `tests/` stops a run.** In unison M13, a build session wrote a probe
  test into `tests/e2e/ui/` with `cat >`, ruff failed on it, and the deny rules refused `rm`. The
  build and its retry ran 151 minutes and failed. The rule against probe files (C1, November 29,
  2026) is prose only, and this probe needed the fixtures of `tests/conftest.py`, so a session can
  break it again. Proposal: before a retry, the runner deletes each file in `tests/` that git does
  not track and that its snapshot does not hold, and writes each one to the log.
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
- **RUN-60: the last review finds a missing test, and nobody writes it.** In unison, the last review
  found missing unit tests in M10 (4, `medium`), M11 (2, `medium`) and M13 (1, `low`). None blocked,
  and the repairs changed the code but added no test, so all 7 were dropped. Proposal: the runner
  sends such findings to a test session in the folder of the writer, checks the tests, and runs a
  rebuild only when one fails. Cost: about 12 to 15 minutes in 4 of 5 milestones.
- **RUN-61: nobody reads the result of CI.** In unison, `check.yml` failed after the push of M12, on
  NFR-003, and nobody saw it. The same failure stopped M13 later. Proposal: at the start of each
  milestone, the runner reads `gh run list` for the last push, and reports a failure in its log and
  on the dashboard. Open: whether a failure blocks.
- **USER-31: CI on GitHub.** The user's note of December 2, 2026: "Is it necessary? local test
  runs only?" To review with the other ideas. Facts: each new project gets `check.yml` (at each
  push, a clean Linux machine installs and runs `check.py`) and `mutation.yml` (manual). sherpa has
  `suite.yml` (the suite on a clean Windows machine at each push). The commit hook already runs
  `check.py` locally. `check.yml` is the reason that `check.py` must stay portable, although sherpa
  supports Windows only. In unison, CI took 11.6 to 14.4 minutes for each push, and its failure
  after M12 went unseen (RUN-61). Decide this idea before RUN-61.
- **RUN-66: the spec leaves the data of a removed behavior to the user.** In pinkman, R26 removed a
  behavior that added people, and its note said that nothing removes them. On November 30, 2026, the
  user deleted 62 people one at a time in the app (about 124 requests in 7 minutes). On December 2,
  the user asked to merge people, and that became a requirement and a migration. Proposal: for each
  requirement that is withdrawn or changed, `/write-spec` asks one question: keep, convert or delete
  the data that it made. The answer becomes a requirement. Today `/write-design` covers only stored
  data that a change breaks.
- **RUN-38: the build session does not use the review checklist.** Proposal: before its commit,
  the build session checks its diff against the checklist of `/code-review-sherpa`, so that fewer
  findings come back. Cost: a longer build session, which has the blind spots of its own code.
- **RUN-39: findings about tests and about code start two sessions that change the code.** After the
  test session, a rebuild session makes the changed tests pass, then a repair session gets the
  findings about the code. Proposal: one session does both. In unison, 3 of 5 milestones (M9, M11,
  M13) had both kinds. In M9 and M11, the finding about the code repeated the finding about the
  test: the rebuild repaired it, and the repair rejected it as done. In M13, the rebuild ran 47.6
  minutes and changed no code.
- **RUN-33: the runner runs the older tests when nothing that they use changed.** After a test
  session it runs each older test file. Proposal: skip that run when the session only added test
  files, and changed no file that existed, no `conftest.py` and no helper. Cost: a failure from
  before (RUN-23) then shows only in the build session. In unison, after test sessions that only
  added files, the older tests ran for 12.1 (M11), 17.1 (M12), 21.4 (M13) and 11.0 minutes (M14).
- **RUN-45: the edit hook removes an import that no line uses yet.** It runs `ruff check --fix`, so
  an import that a session adds one edit before its use goes away (a probe on December 1, 2026
  showed the removal). Proposal: the edit hook neither repairs nor reports F401, and the full check
  still reports it. Four unison logs (M9 and M12 test fix, M9 and M11 review tests) say it: the hook
  removed each new import before the edit that used it.
- **RUN-42: each retry and each repair starts a new session, which reads the project again.**
  Proposal: a retry resumes the session that failed, and a repair of the code resumes the build
  session (`claude -p --resume`). A review stays new, and a test session never resumes a session
  that saw the code. Risk: a resumed session keeps a wrong idea of its first try.

Later:

- **RUN-52: no step compares the built screens with the approved ones.** zuno passed its
  milestones M1 to M19, then the user found the UI wrong and repaired it in a long chat (with an
  older sherpa, before `/write-ui`). Proposal: the review takes screenshots and compares them with
  `docs/reference/ui/`. Cost: a slower run.
- **RUN-51: a session must remove its milestone from the plan.** The build rules tell it to
  delete the row and the block, and a milestone whose row stays did not finish. Proposal: the
  runner removes them in a commit of its own. The loop in chat and `workflow.md` change with it.
  No run showed this fault in the review.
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
- **RUN-67: the spec does not look at the real form of external data.** In pinkman, MTG-013 matched
  people by their exact name, but the calendar gives "Last, First" and the list held "First Last",
  so the app made a duplicate. The first diagnosis was wrong, the user sent 3 screenshots, and the
  repair became a requirement and a migration. Proposal: for a requirement that matches or imports
  external data, `/write-spec` checks the forms in a sample before the approval: formats and counts,
  with no name shown. The rules for user data in `CLAUDE_GOLDEN.md` apply.
- **RUN-62: a UI test waits 30 s for a control that does not exist yet.** In unison M14, 10 new UI
  tests failed with a click `TimeoutError` after 30 s each: about 5 of the 11 minutes of the
  runner's check. The runner counts a `TimeoutError` as a fault of the test, so a test fix and a
  second check of 11 minutes followed. Proposal: `/write-tests` says to assert
  `expect(control).to_be_visible()` before an action, so that a missing control fails as an
  assertion in 5 s.
- **RUN-36: `/write-tests` says little about slow tests.** It forbids only `networkidle` and
  `wait_for_timeout`. Proposal: one server and one browser for a run of the tests, no real sleep,
  and a call in the same process in place of a new program where the requirement permits it.
- **RUN-34: `check.py` runs the tests after a failed static check.** Proposal: skip pytest and `node
  --test` when ruff, mypy, ESLint or tsc failed. Cost: the session learns of a failed test one run
  later. In unison M12, the check of the runner took 17.1 minutes to report 3 mypy errors, so the
  proposal also covers the check of the written tests in the runner.
- **RUN-63: an edit of a Markdown file outside `docs/` runs the whole suite.** In unison, a commit
  that changed one line of `CLAUDE.md` ran the full check for 16 minutes. Proposal: the hash of
  RUN-26 and RUN-29 also leaves out each `*.md` file outside `src/` and `tests/` (the README,
  `CLAUDE.md`, `.claude/rules/`). Risk: a test that reads one of those files.
- **RUN-43: each session searches for the same rows.** Proposal: the runner puts the block of the
  milestone, and the rows of the spec and the sections of the design that its Refs name, into the
  prompt. Risk: the session reads less of the design than it needs.
- **RUN-37: nobody sees that the suite grows slow.** A full run of the pinkman tests took 2 to 5.5
  minutes. Proposal: `check.py` names the slowest tests, and a suite over a time budget leads to a
  fix milestone. Open: the budget. In unison, the full check grew from 9.5 to 11.3 minutes (M9,
  about 349 tests) to 16.9 to 22.9 minutes (M13, 472 tests). A failure, not a budget, started the
  fix milestones M23 and M24.
- **RUN-46: the milestones run one at a time.** Proposal: the plan marks the milestones that do
  not depend on each other, and the runner runs them at the same time in worktrees. A large
  change, with conflicts at the merge and ports that two runs share.
- **USER-32: a lighter version of sherpa.** The user's idea of December 2, 2026: "to make a
  lighter version of the sherpa". To review with the other ideas. Open: what is lighter (fewer
  sessions for each milestone, fewer files in a new project, fewer rules, fewer checks, or a
  shorter workflow for a small project), whether it is a second form of `/project-init` or a
  setting of a project, and which checks it keeps, so that it does not lose quality. RUN-38,
  RUN-39, RUN-40, RUN-41 and RUN-44 each make one part of a run lighter.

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
  together. Risk: the merged code holds known minor bugs. A review rates wrong behavior against a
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
