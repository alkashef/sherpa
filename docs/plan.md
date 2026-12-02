# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing`, `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row in the commit that finishes it.

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 1 | B3: the real run of the unison project | doing | The runner merges each milestone |
| 2 | C1: repair each fault of sherpa that a real run finds | doing | The B3 run ended, and each fault it found is repaired |
| 3 | RUN-53: log the time of each full check | - | `check.py` writes the row, with a test |
| 4 | RUN-47: check the installs before the first milestone | - | The three start checks stop a run, with tests |
| 5 | RUN-54: run the timed tests in their own pass, as a warning | - | The two passes, the clock check and `docs/bugs.md` work, with tests |
| 6 | RUN-55: keep the machine awake during a run | - | The flag is set for the whole run, and the battery warning shows, with tests |
| 7 | RUN-31: run the tests in parallel, with `config/sherpa.json` | - | The untimed pass runs with the processes of the config, with tests |
| 8 | RUN-56: run long commands in the background, and wait | - | The probe passed, and the three prompts hold the rule, with tests |
| 9 | RUN-32: run only the failing tests during the work | - | The three prompts hold the rule, with tests |
| 10 | USER-34: measure the check time of each test level in unison | - | The seconds of each level are in USER-34 of `unapproved-ideas.md` |

- **B3.** In a real interview on November 28, 2026, from an empty folder, the user approved the
  spec, the design and the plan of unison, a web project. The runner of that day builds it. On
  December 2, 2026, 18 of 24 milestones were merged (M1 to M15 and M22 to M24, the last three
  added by the user), and M16 ran: M16 to M21 are left. The blocks so far were real faults that
  the last review found, tests that went against a decision of the design, and faults of format
  and type in written tests (M14, M15; RUN-68). The run goes on alone: Claude records its faults
  when it ends or blocks. The sign-in of claude ends between December 6 and 9, 2026: if the run
  goes on after that, the user runs `claude auth login` first. Claude may read the transcripts of
  the unison project, only to record faults and unclear questions.
- **C1.** Each fault of sherpa that a real run finds gets one commit, with a test. A repair that
  changes the workflow goes into `unapproved-ideas.md` first, as an idea. Nothing is copied into the
  unison project before its run ends, because the run uses the runner of November 28, 2026: the
  changes after it (RUN-20 to RUN-30) ran only in the suite, and the user accepted that.
- **RUN-53.** Approved on December 2, 2026. Today nothing measures the time of the checks:
  `sessions.csv` holds the time of each session only. At the end of a full check, `check.py` adds
  one row to `.claude/logs/checks.csv`: the start time, the total seconds, the result, the caller
  (commit hook, runner or session, from an environment variable that the hook and the runner
  set), and the seconds of each check (ruff, mypy, pytest, ESLint, tsc, node tests). `--edited`,
  `--before-edit` and `--runner` write no row. No dashboard panel: the file is read by hand to
  compare runs. Build it before the other ideas of speed, to show what each one gains.
- **RUN-47.** Approved on December 2, 2026. Installs caused 5 of the 6 blocks of zuno (an older
  runner). Today `preflight()` checks no library. Three start checks, before the first milestone:
  1. Libraries: for each row of the table Libraries of `design.md`, the runner checks that the
     package is installed in the conda environment or in `node_modules`. A missing one stops the
     run, with the install command. `/write-design` writes the install name in backticks in the
     Library column (`fastapi`). A row with no name in backticks gets a warning, not a stop.
  2. Browsers: when Playwright is in the table, the runner starts each browser that the design
     names (Chromium when it names none) one time, headless. A missing browser stops the run, with
     its `playwright install` command. In zuno, a missing WebKit made a test hang for 27 minutes.
     This check covers that case, so RUN-49 (a time limit for each test) was rejected.
  3. Base branch: the runner runs `check.py` on the base branch, and a failure stops the run. The
     tests run only when the hash of `tested.txt` does not match, so the usual cost is the static
     checks.
  The steps of `workflow.md`, `/write-plan` (the install note) and `workflow.html` change with it.
- **RUN-54.** Approved on December 2, 2026. A test that asserts an elapsed time failed at random
  in unison: NFR-003 (a limit of 2.0 s) took 0.88 s alone, 2.36 s with coverage, and 3.65 s under
  load on battery. It failed in M13 (build and commit hook), in CI after M12, and in M23. Cost:
  the stop of M13, 151 minutes of build tries and 85 minutes of the user. Only a requirement with
  a time limit makes such a test. The change:
  1. A `timed` marker in `pytest.ini`. `/write-tests` puts it on each test that asserts a time.
  2. `check.py` runs `-m "not timed"` with coverage, then `-m timed` without coverage.
  3. The runner takes the two passes from `check.py`, so that the two stay the same.
  4. The test command in the built `CLAUDE.md` becomes `python scripts/check.py`.
  5. Clock check: `check.py` fails a test that reads the clock (`perf_counter`, `monotonic`,
     `time.time`) and has no `timed` marker.
  6. A failed timed pass gives `WARN`, not `FAIL`: the commit and the checks pass.
  7. `check.py` adds one row to `.claude/logs/timed.csv`: the date, the test, the requirement ID,
     the seconds, and battery or mains. This file only passes the failures to the runner. Git
     ignores the folder, so the commit hook leaves the tree clean.
  8. A new document in each project, `docs/bugs.md`, is the record: one row for each known bug,
     with the ID, the requirement, what fails, the evidence, the first and the last date seen.
  9. At the end of each milestone, the runner writes the new rows of the log into `docs/bugs.md`,
     in a commit of its own before the merge, and writes the warning in its log. One row for each
     test: a second failure updates the last date, and adds no row.
  10. In a chat, `check.py` prints the `WARN` line, and a rule in `CLAUDE.md` says to add the row
      to `docs/bugs.md` in the same commit.
  11. When the plan has no open milestone and `docs/bugs.md` has rows, `/sherpa` starts
      `/write-plan`. It turns each row into a fix milestone and removes the row.
  12. `/find-bugs` reads `docs/bugs.md` and runs `pytest -m timed` again. A limit that still fails
      gets a `BUG:` line, and thus a fix milestone.
  The dashboard, `workflow.md`, `workflow.html` and the tests of the built files change with it.
  CI on Linux records nothing: its warning stays in the CI log. A real slow-down reaches the end of
  the plan before somebody acts. USER-30 stays open for the other kinds of faults, and can use the
  same file.
- **RUN-55.** Approved on December 2, 2026. Nothing keeps the machine awake. In unison M23, it
  slept about 102 of 210 minutes. In pinkman M303, the claude CLI stopped for 50.7 minutes between
  two retries planned 39 seconds apart, and the session failed. The waits of RUN-27 also stop while
  the machine sleeps. The change:
  1. While it runs, the runner calls `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)`
     through `ctypes`. The flag ends when the runner ends, also after a crash.
  2. A start check reads `GetSystemPowerStatus`. On battery, the runner warns, and the run starts.
  3. The start message says to keep the lid open: a closed lid still makes the machine sleep.
  About 15 lines, Windows only.
- **RUN-31.** Approved on December 2, 2026. Measured in two projects: in unison M24, the user ran
  the untimed tests with `pytest-xdist` and 4 processes, and a full check went from 16 to 17
  minutes to 8.6 and 10.4 minutes, with the same coverage. The sherpa suite went from about 20
  minutes to 4 minutes 37 seconds with 12 processes. CI in unison got slower (14.4 minutes
  against 11.6 to 12.3), and that is accepted. The change:
  1. `pytest-xdist` joins the tools of each new project, and the approved check tools that the
     prompts of the runner name.
  2. A new file in each project, `config/sherpa.json`, holds each setting of sherpa:
     `test_writer` (the writer, its model and its effort, from `config/test-writer.json`, which
     goes away) and `test_processes`, 4 by default. 4 is the only value measured in a project.
     RUN-53 logs the time of each check, so the value can change later from data.
  3. The untimed pass of `check.py` (RUN-54) runs with `-n <test_processes>`, 4 when the file or
     the key is missing. The timed pass stays in one process. The runner takes the same passes.
  4. The runner reads the test writer from `config/sherpa.json`. `--test-writer` still overrides
     it for one run. An old project keeps its old runner, so no fallback to the old file.
  `build_instance.py`, `workflow.md`, `workflow.html`, the README and their tests change with it.
  No rule for tests that share a port or a file: unison had no such failure.
- **RUN-56.** Approved on December 2, 2026. In unison M9 to M13, each `check.py` in the
  foreground reached the limit of 10 minutes and went to the background. The sessions then polled
  it more than 20 times, and about 54 minutes were lost: a wait loop that found its own process
  (12 minutes), `timeout 590` that killed a check at 9.8 minutes, and three commits killed at 10
  minutes. With RUN-31, the check still takes 8.6 to 10.4 minutes. The change:
  1. Probe first: a `claude -p` session runs `sleep 60` with `run_in_background`, waits for the
     notification, then writes a file. If the session exits before the file exists, stop and ask
     the user before any build.
  2. The build, rebuild and repair prompts say: run `check.py` and `git commit` with
     `run_in_background`, wait for the notification, never kill them, and never wait on a process
     name.
  No rule for `timeout`: one case.
- **RUN-32.** Approved on December 2, 2026. In zuno and pinkman, a session ran the whole suite
  about 3 times, and up to 8. In unison M9 to M13, 14 build, rebuild and repair sessions ran 23
  full checks. The build, rebuild and repair prompts say: while you work, run only the test files
  of this milestone and the tests that failed, and run `check.py` one time, before the commit. The
  commit hook still runs the full check, so a regression still stops the commit. Prose only: no
  tool counts the checks of a session. USER-34 (which kinds of tests run where) stays an idea.
- **USER-34 measurement.** Approved on December 2, 2026. After the B3 run ends, run the tests of
  unison one time with `pytest --durations=0`, and add the seconds of each level (`unit`, `e2e`,
  `ui`). About 15 minutes, by hand, not a feature. The result goes into USER-34, and the user then
  decides which tests run at each step.
