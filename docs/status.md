# Status of the finish

The state of each step of `completion-plan.md`, and of each other item that is open. Claude
updates this file when a status changes. Status: `-` to do, `doing`, `done`. A step is done when
it is built, committed and pushed, nothing still runs, and no issue is open.

The order follows the dependencies, so that no work is done two times: first the runs that can
find faults, then the repairs (C1), then the steps that check or write the README and the docs,
and the release last.

The Model and effort column recommends the Claude model and the effort for the session that
does the step, by the rule of `/write-plan`: the smallest that fit. `opus` is for a step that
judges or repairs the framework, or writes much text that must agree with the code. `sonnet` is
for a step that follows written steps. The aliases mean the latest model of each family.

Last update: December 2, 2026. The section after the table says what each step is.

| # | Step | Model and effort | Status |
| --- | --- | --- | --- |
| 1 | D1 | `sonnet`, medium | done |
| 2 | B5 | `opus`, high | done |
| 3 | Hosted LLM provider | `opus`, high | done |
| 4 | RUN-19 | `opus`, medium | done |
| 5 | B3 | `opus`, high | doing |
| 6 | B4 | `sonnet`, high | done |
| 7 | C1 | `opus`, high | doing |
| 8 | USER-25 to USER-29 | `opus`, high | done |
| 9 | D2 | `sonnet`, medium | done |
| 10 | D3 | `sonnet`, low | done |
| 11 | RUN-20 | `opus`, high | done |
| 12 | RUN-21 | `opus`, high | done |
| 13 | RUN-22 | `opus`, medium | done |
| 14 | RUN-23 | `opus`, high | done |
| 15 | RUN-24 | `opus`, medium | done |
| 16 | RUN-25 | `opus`, high | done |
| 17 | RUN-26 | `opus`, high | done |
| 18 | RUN-27 | `opus`, medium | done |
| 19 | Run metrics | `opus`, high | done |
| 20 | RUN-29 | `opus`, medium | done |
| 21 | RUN-30 | `opus`, high | done |
| 22 | E1 | `opus`, high | done |
| 23 | E2 | `opus`, medium | done |
| 24 | E3 | `sonnet`, low | done |

## What each step is, and why it is in its place

### 1. D1

CI workflow (Windows only, by the user's decision). It needs nothing, and every later run uses it.

### 2. B5

Other modules: `llm`, `validation`, `logging` and `live_checks.py` in a real run; the others accepted as suite-only.

### 3. Hosted LLM provider

B5 used a local model only. On November 25, 2026, a run used an OpenAI model with the user's key, kept outside the project, and a ceiling of 1 USD. Its live check passed, and the key is in no file, output or transcript. A run can find faults, so it comes before C1.

### 4. RUN-19

No rule or deny rule stopped an unattended session from reading `config/.env`, so a real key could land in a session transcript. Found while row 3 was planned. Option A, approved by the user on November 25, 2026: deny rules and a rule line, checked in real sessions with a fake key. Recorded in C1.

### 5. B3

Real interview, the only test of "zero lines of code" from the first step. 2 hours of the user's time. It can find faults, so it comes before C1. The interview ended on November 28, 2026: the user approved the spec, the design and the plan of the unison project (21 milestones). The runner started the same day. Its review blocked M1 two times: the user approved a repair, then the merge, and a milestone M22 was added to repair two findings. On November 29, 2026 at 15:45, M1 to M7 and M22 were merged (8 of 22), M8 was approved after a block, and 14 milestones were left (M8 to M21). The sessions took 9.2 hours, about 70 minutes for each milestone, and the waits for the user took more (M8 waited 9 hours). Six blocks so far, each one right: M1 two times; M5 and M6 two times by the last review, for real faults in the logic, repaired by the user's approval; M8 by a build session that found a test whose expected order went against DEC-055. No code was lost: it stayed in its milestone branch. The plan's estimate of 1 hour of runs is too low for 21 milestones. At 17:30, M8 was merged, and M9 blocked for the same fault as M8: a test sorted an accented word against the design (RUN-21 is for this). The logs also say that the sign-in of claude ends between December 6 and 9, 2026: if the run goes on after that, the user runs `claude auth login` before it. On December 2, 2026: M9 to M13, M23 and M24 were merged (16 of 24), and M14 ran. M23 and M24 came from the user, after a timed test failed under coverage (RUN-54 and RUN-31 in `unapproved-ideas.md`). Done when the runner merges each milestone.

### 6. B4

GitHub run on the project of B5: `check.yml`, `mutation.yml`, `/find-bugs` and a release. It can find faults, so it comes before C1.

### 7. C1

Repairs of the faults that steps 2 to 6 find, and of RUN-19. After all the runs, so each repair is made one time. It opens again when a run finds a fault. Opened by B3 on November 25, 2026: old personal copies of the project skills would have run in place of the project's own. Moved to a backup folder, and the README install steps now say so. It closes when the B3 interview runs the project's own skills. B3 also found that step 1 of `/project-init` ran plain `python` (the Microsoft Store stub) before the fallback to Miniconda; repaired, with a test. On November 26, 2026, the dashboard of the B3 project stopped with WinError 10013 because another program held port 8765: it now falls back to a free port. It also got a side panel of links and grouped needs, by the user's request. The new `dashboard.py` is in the B3 project; the user committed it there. The consistency lines of the dashboard showed "milestone milestone M1 in plan.md", because `spec_coverage.py` already writes "milestone" before the ID; repaired, with a test. On November 28, 2026, the user noted three faults of the interview (questions all at once, long replies, empty sections in the end report). The user first decided to repair them after B3, then started the repairs the same day, after the interview: the run uses the skills that the unison project holds. All three are repaired: `/write-spec` puts one open item in each message, in a draft and a review too, and `CLAUDE.md` now makes a message with a question short, with no report, and leaves out a report line with nothing in it. The small faults that the checks left are in `completion-plan.md`. On November 29, 2026, the logs of meas3 (a project of the user with the skills of November 14, 2026) showed three faults that the current assets already repair: the hook refused a blocked commit because the failing tests of the test session were in the tree (the milestone branches repair it), the runner's `Glob` deny rules matched nothing, and a new test failed on a Playwright error, not on a wrong value (the runner now refuses such a failure). The logs of both projects also show a warning that does no harm: claude ignores the `allow` rules of a folder it does not trust, and the runner uses `bypassPermissions`. No new fault in unison so far. The finished meas3 run, read the same day, found five faults that the current assets still have, to repair in C1: (1) on Windows the time limit does not stop a session: `subprocess.run` kills `claude` but then waits for its child processes (M30 ran 139 minutes against a limit of 90), and the runner's own pytest runs have no time limit (repaired on November 29, 2026: at the limit the runner stops the whole tree, with `taskkill /T` on Windows, and each command of its own checks has a limit of 30 minutes); (2) no tool stops a test from using the network or the user's real files (an older test downloaded a book and read a real PDF for about 15 milestones); the rule is prose only (repaired on November 29, 2026: `pytest.ini` of a new project refuses, with pytest-socket, a connection to any host but this machine, and `live_checks.py` lifts it for `tests/live/`); (3) `/write-tests` tells the writer to run the whole suite, which cannot work in a folder with no `src/`, and the runner already runs the older tests (repaired on November 29, 2026: the step now says not to run them); (4) a session left a probe file in `tests/`, and a retry ran only to delete it: no rule sends throwaway files to the temp folder (repaired on November 29, 2026: a rule in the build, rebuild and repair prompts and in `/write-tests`); (5) `spec_coverage.py --consistency` does not see a requirement ID written outside a table (repaired on November 29, 2026: it reports each requirement ID that the spec names and no table row defines). Its ideas are RUN-21 (wider) and RUN-22 to RUN-28 in Part 2, section E, of `unapproved-ideas.md`. The user decided each on November 29, 2026: RUN-21 (wider) and RUN-22 to RUN-27 approved (rows 12 to 18), RUN-28 rejected (the unison run shows few shell writes). Nothing is copied into the unison project before its run ends. C1 stays open while the run of B3 goes on.

### 8. USER-25 to USER-29

The user's workflow ideas of B3 (November 28, 2026), in Part 2, section H, of `unapproved-ideas.md`: one review of the inputs in a document for the human, approvals in the chat are enough, the spec in two passes, a UI design step, and the dashboard shows the stage of each version. The user decides each one, one at a time. All five are approved on November 28, 2026 (Part 1 of `unapproved-ideas.md`). The same day the user approved the build plan (7 steps, 0 to 6), decided its open points, and replaced the two passes of USER-27 with one approval of the spec. Step 0 (the decisions recorded) and step 1 (USER-26, checked in a real session) are done. Step 2 (the document forms and checks) is done. Step 3 (the dashboard: stages, review pages, Refresh in place, `--background`, started by `/project-init`; the version name in `release.py`) is done. Step 4 (USER-28, the skill `/write-ui`, checked in a real session) is done. Step 5 (the flow: the version first, one approval of the spec and of the design on the dashboard, no approval of the plan, no going back; `/sherpa` in the stage order of the dashboard; the workflow and its page; checked in real sessions) is done. Step 5 also put the rules modules into the one approval of the design (the user's answer of November 29, 2026). Step 6 (the README and the record of the real sessions) is done, so the build is done. On November 29, 2026, the user accepted that no long real run checks the new stages in this version: the unison run started with the old flow, and only five short sessions checked the new one. After C1, because they change the workflow that the repairs touch. Before E1 and E2, because those describe the workflow. An approved idea that adds files opens D3 again.

### 9. D2

Clean clone install: the README setup steps on a new user profile. After the repairs, because they can change those steps. Done on November 25, 2026: it found four faults (a folder of one machine in `SKILL.md`, the terms of Anaconda, the git identity, the module syntax), now repaired, and the second run of `/project-init` passed `check.py`.

### 10. D3

README file tree. After every step that adds files, so the tree is written one time. Open again on November 29, 2026: USER-25 to USER-29 add files (`dashboard.html`, `.claude/dashboard.json`, the skill `write-ui/`, `docs/reference/ui/`). Step 6 of row 8 closed it on November 29, 2026: the tree and the table of the README name the new files.

### 11. RUN-20

Fewer stops of a run, so that the user is not asked when the answer is clear (the user's objective of November 29, 2026). In unison, 5 of the 6 blocks came from the last review (M1 two times, M5, M6 two times). In M5 and the second block of M6, the user approved the repair that the finding named. Proposal in Part 2, section E, of `unapproved-ideas.md`: when each finding of the last review names a repair that changes no requirement, no `Decided` decision and no row of the tables Libraries and External services, the runner runs one more repair session and one more last review, and blocks only for a finding that is left. Approved by the user on November 29, 2026, as proposed. Built on November 29, 2026: the runner, `workflow.md`, its page and the README, with tests. Not after an approval: then the last review blocks as before (RUN-08).

### 12. RUN-21

Fewer stops of a run (the same objective). In unison M8, a build session blocked for a test whose expected order went against DEC-055, and the user approved the change of the test. meas3 M34 stopped for a fault of a test too. Proposal in Part 2, section E, of `unapproved-ideas.md`: a build session that finds a test that goes against the spec or a `Decided` decision writes a `TESTFAULT:` line; the runner gives it to a test session, which does not see the code and may change only that test; then the build goes on. The runner blocks only when the test session does not agree. Approved by the user on November 29, 2026, as proposed (Part 1 of `unapproved-ideas.md`). Widened the same day, after the meas3 run: a `TESTFAULT:` line also covers a test that no right code can pass (in meas3, 4 of the 5 blocks), with the error as the evidence, and the build session undoes each change that it made only to fit that test. Built on November 29, 2026: the build rule, the runner (a `test-fault` session, then the build again), `workflow.md`, its page, the README and the dashboard, with tests. With RUN-20, for the same reasons.

### 13. RUN-22

Fewer stops of a run. In meas3, M27 blocked because no line told its test session to change the older test of a requirement that had changed; after meas3 named such tests in the plan, M34 to M37 ran with no block. `/write-plan` adds to the Tests first entry of a milestone a line for each older test whose requirement or decision the milestone changes, and the test session changes those tests. Approved by the user on November 29, 2026, as proposed. Built on November 29, 2026: `/write-plan`, `/write-tests` and the block template of `workflow.md`.

### 14. RUN-23

Fewer stops of a run. In meas3 M30, an older browser test failed 3 of 3 times on the commit of M29, and the milestone ran 3.6 hours and failed; in M27 an older test passed alone and failed under the load of the whole suite. When an older test fails, the runner runs it again on the base commit; if it fails there too, the runner stops with "a failure from before: plan a fix milestone", and blames neither the test writer nor the build session. Approved by the user on November 29, 2026, as proposed. Built on November 29, 2026: the runner's check of the older tests, `workflow.md`, its page and the README, with a test.

### 15. RUN-24

Fewer stops of a run. In meas3, 3 of the 6 stops were mistakes of Playwright in a test: a regex passed to `label=` (M28), a locator that found two elements (M34), `networkidle` with a 5 second wait under load (M30). About five lines in `/write-tests`: use `expect(locator).to_have_...`, which waits; scope a locator to a region; one new browser context for each profile; never `networkidle` or `wait_for_timeout`; only the argument types of the Playwright docs. Approved by the user on November 29, 2026, as proposed. Built on November 29, 2026, in `/write-tests`.

### 16. RUN-25

Fewer stops of a run. In meas3 M4, the user's chat edits appeared in the tree of a running session; M4 counted as failed although it was pushed, and its retry was lost. The runner writes `.claude/logs/runner.lock` with its process ID, and `/sherpa` and the skills refuse to edit while that process lives. Approved by the user on November 29, 2026, as proposed. Built on November 30, 2026: the lock in the runner, a hook before each edit (`check.py --before-edit`) in `settings.json`, the lock check of `/sherpa` (`check.py --runner`), `workflow.md`, its page and the README, with tests. A skill other than `/sherpa` does not check the lock first: the hook refuses its edit.

### 17. RUN-26

Shorter runs. In meas3 M27 the whole suite ran four times for one commit (the writer, the runner, the build session, the hook; one run took 482 s). After a full pass, `check.py` saves one hash of the tree that it tested (`git write-tree`) and of the installed versions (`pip freeze`, and `npm ls --all` when the project has `package.json`); the hook skips pytest only when both give the same hash. The versions are in the hash so that a package installed after the pass makes the hook run the tests again. Approved by the user on November 29, 2026, with that guard. Built on November 30, 2026, in `check.py`, with tests: the hash covers the files that the tests see (staged or not, as `git add -A` into a copy of the index gives them, so the real index does not change), the Python version and the installed packages; it skips `node --test` too. A file that git ignores is not in the hash.

### 18. RUN-27

Fewer stops of a run. In meas3 M30, the first build session got "Connection error" for 50 minutes and ended with `API Error: Connection refused`, which used up the one retry. When the last line of a session's output starts with `API Error:`, the runner waits and runs the try again without counting it: at most 3 times, after 1, 5 and 15 minutes; a longer outage still stops the run. Approved by the user on November 29, 2026, with that limit. Built on November 29, 2026, in the runner, with a test.

### 19. Run metrics

The user's request of November 29, 2026: for each milestone, the tokens, the number of sessions, and the time of tests, build, repairs, reviews, the runner's own checks and the wait for the user, as a share with the time in brackets, in a table of the dashboard. The runner now calls claude with `--output-format json`, writes the report to the log, and adds a row for each session to `.claude/logs/sessions.csv`; the Build page of the dashboard shows the table, with a Total row. One real call checked the JSON form. A backfill from the session transcripts (read only, in the scratchpad) gave the numbers of the runs so far. unison, M1 to M9: 83 sessions, 86.1M tokens (with the subagents of the reviews), 24 h 48 m in all: waiting 55%, repairs 18%, build 14%, the runner's checks 7%, reviews 3%, tests 2%. meas3, M1 to M37 (an old runner with no review): 72 sessions, 177.2M tokens, 51 h 26 m: waiting 67% (M27 and M28 alone 34 h), build 26%, tests 6%. The tokens count input, cache write, cache read and output; the cache reads are most of them. On the same day the user asked for the columns in the order of the runner's table and of a run, and for the meaning of each column on the page: done. The tokens come from `modelUsage` of the JSON result, because its `usage` leaves out the subagents (one real call: 36,823 cache reads in `usage`, 103,843 in `modelUsage`).

### 20. RUN-29

Shorter runs. At the commit of a build session, the hook runs the whole suite again: the session deletes its milestone from `docs/plan.md` after the checks pass, and that edit changes the hash of RUN-26. Found on December 1, 2026, by a reading of the code and a probe of the hash, in the review of the zuno and pinkman runs. Approved by the user the same day. Built on December 2, 2026: `check.py` leaves `docs/` out of the hash, with a test; `workflow.md`, its page and the README say so. Before E1 and E2, because those describe the workflow.

### 21. RUN-30

Fewer stops of a run, and tests that are checked in each project. The runner checks the tests of a test session only for Python, so a broken JavaScript test can reach the build session. Found and approved with row 20. After RUN-29, which is smaller. Before E1 and E2, for the same reason. Built on December 2, 2026: after a test session, ESLint and Prettier check the JavaScript files of `tests/` that changed, each new `*.test.js` runs with node's JUnit report and must fail for a valid reason (the rules of a Python test), and the older `*.test.js` files must pass, also on the commit before the session (RUN-23). ESLint and Prettier run in the project after the copy back, because the folder of the writer has no `node_modules`; neither one reads the imported code. tsc is left to `check.py` at the build: it would report each import of the code that does not exist yet. With tests that use the real node; `workflow.md`, its page, `/write-tests` and the README say so.

### 22. E1

`docs/v5/`: report, presentation and demo. After parts B to D, so it is written one time. On November 25, 2026, the user decided that it waits until B3 is done. Row 8 is done. On December 2, 2026, the user decided to do it before B3 ends. Done the same day: `docs/v5/` shows the workflow as built (`completion-plan.md`, E1). The ideas that are open are not in it.

### 23. E2

Last README pass. After E1, and after every row of the paths table is closed. Done on December 2, 2026: the user accepted the README.

### 24. E3

Release tag. Last. Done on December 2, 2026: `v2026.12.02`, with its release notes on GitHub.
