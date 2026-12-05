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
quality come last. The evidence from zuno, pinkman, design-kb and meas3 is from older runners.
unison ran the runner of November 28, 2026. No gain is measured in a project, except RUN-31 in
unison (M24), which is now approved.

### First: faults (with USER-31, which RUN-61 waits for), then two or more cases in unison

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 1 | RUN-60 | Send missing tests of the last review to a test session | Quality | A fault: a missing test goes to a repair, which may not add a test. unison M10, M11 and M13: 7 missing tests dropped |
| 2 | USER-31 | CI on GitHub: is it necessary? | Quality | The user's question. Decide before RUN-61 |
| 3 | RUN-61 | Read the CI result of the last push | Quality | A fault: nobody reads the result of CI. One case: unison M12. Decide USER-31 first |
| 4 | RUN-79 | Measure the minutes that a stop costs, and put the human tests at the end of a run | Stops | 13 blocked runs in unison: a block comes after 55 minutes, not after 2 as in zuno and pinkman |
| 5 | RUN-75 | Build RUN-36 now, with pinkman and design-kb as its second case | Speed | unison M9 to M13: the checks took 87% of the sessions. A test of pinkman or design-kb is 4 to 36 times faster |

### Next: the user's questions, and cases with no cost or gain shown

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 6 | USER-33 | Compare the plugin skills that pinkman used with sherpa's | Quality | The user's question. Decide before RUN-57 |
| 7 | RUN-57 | Keep the project skills in front of plugin skills | Quality | pinkman: 6 of 7 chats used another skill |
| 8 | USER-32 | Make a lighter version of sherpa | Speed | The user's idea. Scope not set: waits for the approved lighter rows and their measures |
| 9 | USER-37 | Write the sherpa version into each new project | Quality | The user's request. Build it after the trial runs of USER-36, so that they run the tagged version |

### Later: one case or none, or no cost yet, so wait for more evidence

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 10 | RUN-59 | Give the last review the findings that the repair rejected | Stops | Three unison cases (M9, M10, M15), but no stop and no cost yet. The proposal can drop real faults (M15) |
| 11 | RUN-50 | Run a failed older test one more time | Stops | One case after RUN-54: unison M9. A second run can hide a real race (M16) |
| 12 | RUN-74 | Skip the runner's run of the written tests after a failed static check | Speed | One case: unison M12. Costs a round of repair: the writer gets only one |
| 13 | RUN-77 | Give `/write-plan` a size guide for a milestone | Speed | unison: 542 code lines for each milestone, not 116 to 204. No gain today, because each milestone has a fixed cost. Waits for RUN-75 |
| 14 | RUN-58 | Block when a live requirement loses its last test | Stops | One case, older runner: pinkman M301 |
| 15 | RUN-48 | Let the skills install the approved libraries | Stops | Older runner only. RUN-47 (approved) checks the installs |
| 16 | RUN-66 | Ask what happens to the data of a removed behavior | Quality | One case, older runner: pinkman |
| 17 | RUN-67 | Check the real form of external data in the spec | Quality | One case, older runner: pinkman |
| 18 | RUN-52 | Compare the built screens with the approved ones | Rework | One case, older runner: zuno. Makes a run slower |
| 19 | RUN-78 | Give a small version a short path | Speed | One case, older runner: pinkman, 39 change rounds. unison ran one version |
| 20 | RUN-64 | Check the end of the sign-in before a run | Stops | No case: a warning only, no stop yet. Signing in again by hand removes the risk |
| 21 | RUN-51 | Let the runner delete the finished milestone | Stops | No case. The deleted row is the signal that the build finished |
| 22 | USER-38 | Find more kinds of duplicate code in the review, and let a duplicate stay | Quality | The user's request after a study of `/code-chef`. No case |
| 23 | RUN-73 | Write the tests and the code at the same time | Speed | No case. Gain about 3% of the runner time. Risk: more rebuilds |

### Last: only if lower quality is acceptable

| # | ID | Idea | Helps | Why here |
| --- | --- | --- | --- | --- |
| 24 | USER-30 | Fix severe bugs now, log minor ones | Stops | Known minor bugs stay |
| 25 | RUN-40 | Send no `low` finding to a repair | Speed | More small faults stay. Waits for the count of RUN-38 |
| 26 | RUN-76 | Review only the milestones that the plan marks as a risk | Speed | Goes against the principle Independence. No count of the real faults that a review finds |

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
- The next IDs are RUN-80 and USER-40.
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

More sources, December 5, 2026: the docs, the git history and `timings.csv` of zuno, pinkman,
design-kb and unison, and one run of the test suites of zuno, pinkman and design-kb on that day.
design-kb ran an older runner with two sessions for each milestone (tests, then build) and no
review. A code line is a line added or deleted under `src/`. The pinkman log starts at M136. All
four projects used mostly `sonnet`, so the model does not explain the differences. The zuno suite
did not finish in that run: 2 tests crashed, and 2 test files did not end in 10 minutes, on a busy
machine. The log of design-kb names its 2 blocked runs `failed`. RUN-75 to RUN-79 come from this
comparison.

| Measure | zuno | pinkman | design-kb | unison |
| --- | --- | --- | --- | --- |
| Sessions for a milestone | 1 | 1 | 2 | 3 to 8 |
| Median runner time of a milestone | 8.8 min | 10.2 min | 5.2 min | 100 min |
| Median code lines of a milestone | 204 | 156 | 116 | 542 |
| Code lines for each runner minute | 19 | 30 | 33 | 6 |
| Full test suite | 540 tests, not finished | 3,470 tests, 3 min | 180 tests, 80 s | 510 tests, 15 min |
| Runs that blocked | 6 of 56 | 16 of 179 | 2 of 33 | 13 of 31 |
| Median time before a block | 1.8 min | 2.2 min | 6 min | 55 min |
| Runner time in runs that did not finish | 17% | 17% | 14% | 43% |

First:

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
- **RUN-79: a stop costs minutes, and no measure shows them.** In unison, 13 of 31 runs blocked, and
  the median time before a block was 55 minutes, because a block comes when the review ends. In zuno
  it was 1.8 minutes and in pinkman 2.2 minutes, because a block came at the start of the session.
  The runs that did not finish took 43% of the runner time in unison, and 14% to 17% in the older
  projects. The measures of Autonomy count the stops and the wait for the user, not the runner time
  that a stop loses. Proposal, two changes:
  1. The Build page gets the measure "Time of the runs that did not finish" for each milestone, from
     `timings.csv`. Example: M9 blocks after 55 minutes, and its second run takes 40 minutes. Today
     the page shows 1 blocked stop. With the change, it also shows the 55 minutes.
  2. The runner does not wait at a human test. It lists the human tests at the end of the run, and
     the user confirms each one there. Example: M3 and M7 have a human test. Today the run stops
     after M3 until the user answers. With the change, the run builds M3 to M9, then shows the two
     tests.
  Costs of change 2: a fault that a human test finds comes later, after more milestones. It changes
  the workflow (step 4.11) and the text of the principle Autonomy. zuno and design-kb listed their
  human checks at the end (7 and 19), and no record shows that somebody did them, so the list needs
  a record of each answer. Nobody counted the waits at a human test in unison. Open, from USER-39
  (the principle Cost names the time, built on December 5, 2026): whether "Time of the milestone"
  gets the target "falling" on the dashboard.
- **RUN-75: RUN-36 waits for a second project, and two older projects are that case.** RUN-36
  (`plan.md`, row 6) gives `/write-tests` speed rules: one server and one browser for a run of the
  tests, and a call in the same process. It waits for the trial runs (USER-36), because unison was
  its only case. The comparison of December 5, 2026 gives the case on two other stacks. pinkman
  (Python and plain JavaScript) runs 3,470 tests in 3 minutes: 0.05 seconds for each test. design-kb
  (FastAPI, Jinja and HTMX) runs 180 tests in 80 seconds: 0.4 seconds for each test, because a route
  test calls the app in the test process. unison needs 1.8 seconds for each test, and each of its 61
  UI tests starts its own server. In unison M9 to M13, the checks took about 87% of the build,
  rebuild and repair sessions. Proposal: the user decides RUN-36 again now, not after the trial
  runs. Example: a test of "the list shows the new task". As in unison, it starts a server and a
  browser, and takes about 6 seconds. As in design-kb, it calls the route in the test process and
  reads the page, in less than 1 second. A requirement about the behavior of the browser still needs
  a `ui` test. Costs: the trial runs then need a new tag, because RUN-36 changes the version that
  they measure. Nobody measured a run with the rules: the evidence is only the time of the tests.
  zuno shows the other side: its browser tests run in 4 browsers and take 2 to 10 seconds each. The
  budget of a full check (`check_budget_minutes`, USER-35b) stays without a default number.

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
- **USER-32: a lighter version of sherpa.** The user's idea of December 2, 2026: "to make a
  lighter version of the sherpa". To review with the other ideas. Open: what is lighter (fewer
  sessions for each milestone, fewer files in a new project, fewer rules, fewer checks, or a
  shorter workflow for a small project), whether it is a second form of `/project-init` or a
  setting of a project, and which checks it keeps, so that it does not lose quality. RUN-40
  makes one part of a run lighter, and RUN-38 and RUN-39 (approved) too.
  On December 3, 2026, the user decided that it waits: first build the approved rows of `plan.md`
  that make a run lighter, then measure them (USER-35), then set the scope from that data. The
  user's suggestion of that day became RUN-73.
- **USER-37: a new project does not show the sherpa version that made it.** The user's
  request of December 3, 2026. To check the version of a trial project (USER-36), the user
  can only look for a line of the newest change, such as `COVERAGE_LOG` in
  `scripts/check.py`. That proves "this version or a later one", not the exact version.
  Proposal: `/project-init` writes the tag or the commit of the skill into
  `config/sherpa.json`, such as `"sherpa_version": "v2026.12.03"`, and the dashboard shows
  it. Open: how the installed copy of the skill knows its version (a file that the copy
  carries, written at the tag). Build it after the trial runs, so that they run the tagged
  version.

Later:

- **RUN-59: the last review raises again a finding that the repair rejected.** In unison M9 and M10,
  the repair rejected a finding with a reason (a ruff rule that permits the code, the ban on
  `noqa`), and the last review raised it again. Neither one blocked. A `high` one costs one more
  repair and review (RUN-20), then a block. Proposal: the runner gives the `REJECTED:` lines to the
  last review, which may raise one again only with evidence against the reason.
  In unison M15, the repair rejected two `medium` findings because a test and the interfaces of
  DEC-068 forbid the change (a `readOk` that hides each 4xx answer, and dead code), and the last
  review raised both again. There the reason was valid and the faults are real: they stay in the
  merged code, and only the logs name them (USER-30, RUN-60).
  On December 2, 2026, the user moved it to Later, for two reasons. First, no finding that came
  back was `high`, so none blocked and none started a second repair. Second, the proposal can
  lower quality: in M15, the rule "raise again only with evidence against the reason" would drop
  real faults. The problem of M15 is a fault that a test or a decision protects, which a repair
  cannot fix: RUN-60 and USER-30 are about it.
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
  the next change of the code, the same test failed from a real race (RUN-71, approved). A second
  run of the failed test would have hidden that race.
- **RUN-74: the runner runs the written tests after a failed static check.** The rest of
  RUN-34, which `check.py` now does (December 3, 2026). In unison M12, mypy found 3 type errors in
  about one minute, but the tests still ran, and the check of the runner reported after 17.1
  minutes. Cost: the writer gets one round of repair. If the first check skips the tests, the
  writer repairs only the static problems, a test problem first shows in the second check, and
  the try fails. Ways: skip only in the last check, or give one more round of repair after a
  skip. Wait for the trial runs (USER-36) to show how often a written test fails a static check.
- **RUN-77: a unison milestone is 3 to 5 times larger than a milestone of the older projects.** The
  median milestone changed 542 code lines in unison, 204 in zuno, 156 in pinkman and 116 in
  design-kb. The Size section of `assets/.claude/skills/write-plan/references/milestone-guide.md`
  gives no size: it asks whether one session can finish the milestone in one commit. A large
  milestone loses more when it blocks, and its review reads more code. Proposal: the Size section
  gets a guide, not a check: one behavior, and about 100 to 200 code lines. Example: "Login" is one
  milestone of 540 code lines and 12 tests. With the guide, M5 is "check the password" and M6 is
  "lock after 5 wrong tries", with about 150 code lines each. No gain today: each milestone has a
  fixed cost of 3 to 8 sessions and their full checks, so two small milestones take longer than one
  large milestone. Thus the large milestones of unison are a correct answer to that cost, and this
  idea waits for RUN-75 and USER-34. Open: why the plan of unison made larger milestones (one
  possible cause is the rule "Put the requirements of one acceptance example in one milestone"), and
  whether the number is general, because it comes from three small projects.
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
- **RUN-78: a small wish needs a full version.** pinkman has 39 change rounds. Each round was one
  approval and one commit (the spec rows, a design note and the plan), then 1 to 5 milestones and a
  look at the app. Example: on December 2, 2026, the commit of the spec change R38 is from 15:55,
  and the commit of M322 is from 16:48. In sherpa today, a wish goes to `unapproved-ideas.md` and
  waits for the release. Then it needs a version with all its stages: spec draft, spec review,
  design, design review and plan, with two approvals on two review pages. Proposal: a version with
  few requirements gets one review page that shows the spec change and the design change together,
  and one approval. Example: the wish "cut a long title in the lists" becomes version `v2` with one
  requirement, one approval and one milestone. The rule "No going back" stays: the wish still waits
  for the release of the version that runs. Costs: the user approves the design with less attention,
  and the workflow gets a second path. Not taken from pinkman: its build notes went into
  `design.md`, which grew to 5,030 lines. Open: the limit of "few requirements". No case in sherpa:
  unison ran one version, so nobody measured the cost of a second version.
- **RUN-64: the sign-in of claude can end during a run.** Each unison log since November 29, 2026
  says that the sign-in ends between December 6 and 9, and a run of M14 to M21 started on December
  2. No stop so far. Proposal: a start check reads that warning, warns when the end can come before
  the run finishes, and names the command to sign in again. On December 2, 2026, the user moved it
  to Later: no case, and it is not a fault. To sign in again before the next run removes the risk.
- **RUN-51: a session must remove its milestone from the plan.** The build rules tell it to
  delete the row and the block, and a milestone whose row stays did not finish. Proposal: the
  runner removes them in a commit of its own. The loop in chat and `workflow.md` change with it.
  No run showed this fault in the review. On December 2, 2026, the user moved it to Later: no
  case, and `judge_build` uses the deleted row as the signal that the build session finished, so
  the runner would need another signal (for example the `M<n>:` commit).
- **USER-38: the review finds more kinds of duplicate code, and can let a duplicate stay.** The
  user's request of December 5, 2026, after a study of the `/code-chef` skill (a read-only review
  of the Duplicate Code smell). Today the Duplicate Code row of
  `assets/.claude/skills/code-review-sherpa/references/checklist.md` finds only new code that the
  project already has. Proposal, two changes to that checklist:
  1. The row also finds the same rule written in two different ways. Example: `due_on < today` in
     `rules.py` and `due_on.before(now)` in `pages.py`.
  2. A finding can have the severity `ignore`, and the report lists the safe ignores: a duplicate
     that stays because a shared helper would make the code less clear.
  Not taken from `/code-chef`: its refactorings with design patterns (Template Method, Extract
  Superclass, Pull Up Method), which the checklist forbids; and its parameterized tests, which
  would join the tests of more than one requirement under one name, against the trace. The count
  of duplicate code stays with `jscpd` (USER-35e), a tool, not a review. No case.
- **RUN-73: the test session and the build session run one after the other.** The user's
  suggestion of December 3, 2026. Proposal: both start at the same time, and each reads only the
  spec and the design. The runner merges the two branches, runs the tests, and sends each failed
  test to a rebuild. Gain: in unison M9 to M13, the test sessions took 3% of the runner time, about
  5 minutes of a milestone. Risks: the build session has no tests to aim at, so more tests fail
  after the merge (the rebuilds and the repairs already took 36%). Also, each failure needs a
  decision between a wrong test and wrong code, which the build session can see and block on
  today. Good point: the build session never sees the tests. No case.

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
  On December 3, 2026, the user decided that it waits for the measures: the count of RUN-38 (plan
  row 5) shows how many `low` findings stay, and then the user decides RUN-40 with USER-30. A `low`
  finding is a small loss of readability, never wrong behavior.
- **RUN-76: each milestone gets a review session, with its repairs and a last review.** zuno,
  pinkman and design-kb ran with no review session, and their median milestone took 5 to 10 minutes.
  A unison milestone took 100 minutes, in 3 to 8 sessions. In unison M9 to M13, the rebuild and the
  repair sessions took 36% of the runner time. Proposal: a milestone runs a test session and a build
  session. A review runs for a milestone that the plan marks as a risk, and one time before a
  release, on the whole diff. Example: today M5 "CSV export" runs a test session, a build, a review,
  a repair and a last review. With the change, M5 runs a test session and a build. M7 "payment" has
  the risk mark, so it also gets the review. Costs: the change goes against the principle
  Independence ("one reviews it"), so that text changes too. More faults reach the base branch: the
  older projects merged faults that no session found (RUN-52 in zuno, RUN-58 in pinkman). The other
  causes of the 100 minutes stay: the slow tests (RUN-75) and the size of a milestone (RUN-77).
  First step: count in the unison logs how many findings of the reviews were real faults. This idea
  is one possible scope for USER-32. RUN-38, RUN-39 and RUN-40 cut the repeats and keep the review.
