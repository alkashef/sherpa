"""Run the milestones of docs/plan.md one after another, each in its own branch.

This is the runner of the rebuild of sherpa itself: a copy of the runner that a new project gets
(skills/project-init/assets/scripts/milestones-runner.py, December 15, 2026). The milestones change
that one, and never this one. The copy differs only in these parts:

- docs/workflow.md is the workflow of this repository. No session changes the spec, that file, the
  reference in docs/references/, the tools in scripts/ or the configs of the linters.
- scripts/spec_coverage.py looks for each test of the block by its exact name.
- The code is in skills/, not in src/. The Owner entry names a script as `S/sherpa/records.py` (S
  is the folder of the shipped scripts) or `P/build_instance.py` (P is skills/project-init/scripts).
- The sessions get the rules of scripts/run-settings.json, so a chat in this repository keeps its
  own settings. There is no hook for an edit: do not edit the repository during a run.
- The prompts name no skill of a project, because this repository has none.
- The usage limit of the account is an outage: the runner waits until the limit ends, up to 24
  hours, and the wait is not a retry. A push that fails is tried again after a wait.
- Zero stops (December 19, 2026). The user approved in advance the decisions of a session of
  DECIDER_MODEL, a stronger model. A question of a blocked milestone goes to it: it writes the
  Approval entry, and the runner checks it, commits it, pushes and goes on. A human test goes to
  it too, and a failed human test becomes a fix milestone that runs next. A milestone that fails
  runs again from its work, two times, the last time with DECIDER_MODEL. --no-auto-decide
  turns this off. The run stops only at a limit: MAX_AUTO_DECISIONS Approval entries in one
  block, MAX_HUMAN_FIXES fix milestones for human tests, or a decider that fails two times.
- With no --end, a fix milestone that the run adds is in the range, also with a higher number.
- A test that a rebuild or repair session calls wrong goes one time to a test session, as for a
  build session, and only then blocks the milestone.
- One session may run 180 minutes, not 90: the suite of sherpa takes about five minutes.

The text below is that of the original. Where it says src/, read skills/.

Each milestone of the table "Milestones at a glance" runs in fresh sessions with the model and
effort its row names, following the loop of docs/workflow.md (Execute). The branch where the run
starts is the base branch. The runner reads the table from the plan of that branch
(`git show <base>:docs/plan.md`). For each milestone it makes the branch `milestone/M<n>` from the
base branch, and records the base branch in the git setting `branch.milestone/M<n>.base`.

1. The test session writes the milestone's tests in a temporary folder outside the project: the
   docs, the rules, the tool configs and tests/, but no src/ and no .git. The AI that `test_writer`
   of config/sherpa.json names writes them (--test-writer overrides it): claude (the default, with
   the row's model and effort, through /write-tests), codex, antigravity or copilot (they read one
   AGENTS.md made from CLAUDE.md, the rules files and /write-tests). The runner copies tests/ back,
   with docs/plan.md and docs/design.md when they changed, and runs its own checks: ruff and mypy
   on tests/ in the folder, ESLint and Prettier on the JavaScript files of tests/ that changed,
   each new test file with a JUnit report, by pytest or `node --test` (a failure is valid when it
   is a wrong value, an error that src/ raised, or a missing module that the Owner entry names),
   and each older test file, Python and JavaScript, which must pass. It never judges a writer by
   its exit code.
   With problems, the writer gets one round of repair in the same folder, with the type and the
   message of each problem. Then the runner writes the milestone's block and the SHA-256 of every
   file under tests/ (not __pycache__, and with CRLF line ends read as LF) to
   .claude/logs/M<n>-tests.json.
2. The build session makes the tests pass and may not edit tests/. It deletes the milestone's row
   and block from the plan and commits. It does not push.
3. The review session runs in a temporary git worktree of the branch, which the runner deletes
   after it: a change that the review makes only adds a warning to the log. It reports each
   finding as a `FINDING:` line that names the file of the fix. A finding about tests/ goes to a
   test session in the folder of the test writer; if it changed a test, a build session makes the
   tests pass and commits `M<n>: test repairs`. Any other finding goes to a repair session (it may
   not edit tests/ and commits `M<n>: review repairs`). Then a last review runs. A finding of the
   last review blocks the milestone when its severity is high, or medium with a requirement ID
   as its rule.
   The other findings stay: the table counts them. A milestone has at most two reviews in one
   run. After the user approves a block of the last review, the next run gives the decision and
   the findings of the block to the repairs, and no new review runs: when the repairs change
   nothing, the milestone merges; when they commit a change, the last review checks it, and its
   findings block as usual. The approval covers the code that the user saw.

After a build, rebuild or repair session, the runner does its own checks. It compares the hashes
of tests/. It runs `python scripts/spec_coverage.py M<n>` over a temporary copy of
docs/spec.md and tests/, with the saved block. It compares docs/spec.md, and
the `Decided` rows of docs/design.md, with the base branch: only the user makes a decision
`Decided`, so a session may change such a row only to set its Status to `Superseded`. It also
compares the tables Libraries and External services of docs/design.md: a row there is the user's
approval of a library or a service, so no session changes one. A test file that changed, was
added or was removed, a failed coverage check, a changed spec, a changed `Decided` row or a
changed row of those tables means that the session did not finish. A review that ended with an
error did not finish either. The same holds for a session that left its branch.

Timed tests (RUN-54): the runner runs the older test files in the two passes of check.py, which it
imports. `-m "not timed"` must pass, and a failure of `-m timed` is a warning. check.py writes
each timed test that failed to .claude/logs/timed.csv. Before the merge, the runner adds those
tests to docs/bugs.md (a second failure of a test changes only its Last seen date), commits
`M<n>: known bugs`, deletes the file, and prints the warning, which also goes to
.claude/logs/M<n>-bugs.log.

Then the runner merges: `git checkout <base>`, `git merge --ff-only milestone/M<n>`, `git push`
and `git branch -d milestone/M<n>`. If the fast-forward or the push fails, the run stops and the
branch stays. After the push, when the saved block has a Human test entry, the runner prints it
and waits. The answer `yes` continues the run. Any other answer, or no input, stops it.

A session blocks its milestone in the plan and commits nothing. The runner then restores
docs/plan.md in the milestone branch and commits the other changes there as `M<n>: partial work`
(with --no-verify: the hook checks the base branch, not this branch). It commits the blocked plan
alone on the base branch as `M<n>: blocked` (through the hook), pushes, and prints the block with
its question. A milestone that the last review blocks keeps its commits in its branch; the runner
writes the Blocked entry with the findings into the plan of the base branch, and commits and
pushes it in the same way. The user adds an Approval entry, sets the Status to `approved`,
commits, and runs again. When the Approval of a block by the last review chooses option 1 (it
starts with `1.`), no session runs: the milestone merges as it is. After the approval of a block
that a session made (not the last review), a test session gets the decision first: only a test
session may change a test, and it changes one only when the decision says so. Then the build goes
on from the kept work.

A branch `milestone/M<n>` that exists when its milestone starts is left from an earlier run. The
runner handles these states:

1. The row of the base plan is `blocked`: the run stops and waits for the approval.
2. The working tree is dirty (only with --resume): the sessions continue on the branch.
3. The last commit of the branch is `M<n>: partial work`: the runner rebases the branch on the
   base branch and puts the work back in the working tree (`git reset --mixed <base>`). The
   sessions continue from it. A rebase conflict stops the run.
4. The tree is clean and the row left the plan of the branch: the build commit exists. Only the
   runner's checks, the review and the merge run. When the row is `approved` and the base branch
   moved (a review blocked the milestone), the runner first rebases the branch on the base
   branch; a conflict in docs/plan.md takes the base plan without the milestone.
5. The tree is clean and the branch has no commit of its own: the branch moves to the base
   branch, and the milestone runs from its start.
6. The tree is clean and the branch has other commits: the sessions continue on the branch.

Sessions that continue skip the test session when the hashes file of the milestone exists.

Before the first milestone, the runner checks the conda environment, the settings file, the commit
hook, a clean git tree, the upstream of the base branch, .gitignore,
`python scripts/spec_coverage.py --consistency` (it also refuses a milestone whose Refs name a
`Proposed` decision), that `python` on the PATH of a session is the
project's environment, and that a test writer other than claude answers one short prompt. Three
start checks cover the installs (RUN-47): each library of the table Libraries of docs/design.md
(its install name in backticks) is installed in the conda environment or in node_modules, each
browser that the design names (Chromium when it names none) starts one time, headless, when
Playwright is in that table, and `python scripts/check.py` passes on the base branch, when HEAD
is on it and the tree is clean. A missing library or browser stops the run with its install
command, and a row with no name in backticks gives a warning. Each
session gets the folders of the conda environment first on its PATH. It stops at a row whose
Status is `blocked`. A session that did not finish is tried again (--retries, default 1) in a new
session that resumes from the changes the first one left; its prompt gets the reason why the
earlier try did not count. A retry repeats only that session. A session that runs over
--timeout-minutes counts as not finished. If the last try also fails, the run stops and HEAD
stays on the milestone branch; --resume starts the next run on a dirty tree. When the range is
done, the runner runs `python scripts/live_checks.py` and prints its last line; failed live
checks end the run with exit code 1.

The runner clears the screen and shows a table that it redraws every second: a row for each
milestone of the run that finished, then the one that runs now, then each planned milestone of the
range in very dark grey (`-` in Duration, Decisions and Findings, and `planned` in Result). Under
the milestone that runs now or that stopped, each step (Tests first, Code, Check & commit,
Review, Merge & push) has a line with its time and its state. The state is done, running,
failed, blocked, or `-` for a step that did not start. Check & commit starts at the first full
run of check.py in the build session: the runner deletes .claude/logs/check-started.txt when
Code starts, and check.py makes it again. Under the rows, a Total row gives the total time under
Duration, and a last row gives a progress bar over the width of the table, the percent and the
count of the milestones done. A fix milestone that the run adds counts in the total. Its row
stands where the plan puts it, so the table shows the rows in the order that they run. The
Decisions column counts the DECISION lines of the reports, and the Findings column counts the
FINDING lines of the last review. It logs each
session to .claude/logs/ (M<n>-test.log, M<n>-test-fix.log, M<n>.log, M<n>-review.log,
M<n>-review-tests.log, M<n>-rebuild.log, M<n>-repair.log and M<n>-review-last.log, with -<try>
for a retry; a log of an earlier run of the milestone moves to .claude/logs/earlier/ as
<stem>.<n>.log), and appends a timing to .claude/logs/timings.csv. Each session of claude writes its
report and its token counts in one JSON object (--output-format json): the runner puts the report
in the log, and appends a row to .claude/logs/sessions.csv (milestone, kind, try, model, effort,
start, seconds, and the input, cache write, cache read and output tokens). The dashboard reads
both files for its table of the time and the tokens of each milestone. The runner also adds the
records of the run to .claude/logs/run.jsonl (DEC-007 of docs/design.md): the start and the end,
each session, each result of a milestone, each decision, each human test and a stop. It writes
them with the records.py of Sherpa, which it loads one time at the start, so that the run review
of a released Sherpa can read the runs of the rig (design choices, point 51). A record that
cannot be written gives one warning, and the run goes on.

The runner writes no code, no test and no text of the plan except the Blocked entry of a review:
the sessions do that. Its git work is the branch, the worktree of a review, the merge, the push
and the commits of a blocked milestone. The git pre-commit hook still runs every check and test on
each commit of a session. Each session starts with permission prompts off, so its guard rails are
the rules in .claude/settings.json, plus the --disallowedTools of its kind: the runner refuses to
start without that file. Each Claude session loads only the settings of the project
(`--setting-sources project,local`), so the plugins and the hooks of the user's own settings stay
out of a run (RUN-15). It loads no MCP server of the user's account either (`--strict-mcp-config`):
only the servers of the project's .mcp.json, when its folder holds one (RUN-16).

While it runs the milestones, the runner writes its process ID to .claude/logs/runner.lock, and
deletes the file when it stops (RUN-25). The Claude Code hook before an edit refuses an edit of
the project while that process lives, because an edit from a chat goes into the tree of the
running session. Each session gets the process ID in SHERPA_RUNNER, so that it may edit.

While it runs the milestones, the runner also keeps the machine awake: Windows ends the flag
when the runner ends, also after a crash (RUN-55). A closed lid still makes the machine sleep,
and so the start message says to keep it open. On battery, the runner warns, and the run starts.

One step of a milestone in chat (docs/workflow.md, Execute) uses the same guards:
`--tests-only M<n>` runs the test session in the current branch and commits nothing, and
`--review-only M<n>` runs the review in a worktree of HEAD and prints its findings. With
`--review-findings`, `--tests-only` repairs the findings about tests of the last review.

Run, after `conda activate sherpa`:
    python scripts/milestones-runner.py [--start N] [--end N] [--retries N] [--resume]
        [--timeout-minutes N] [--test-writer NAME]
    python scripts/milestones-runner.py --tests-only M<n> [--review-findings]
    python scripts/milestones-runner.py --review-only M<n>
"""

import argparse
import csv
import ctypes
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import astuple, dataclass, field, replace
from functools import cache, partial
from importlib import metadata
from pathlib import Path
from types import ModuleType, TracebackType
from typing import Final, NoReturn, Self
from urllib.parse import urlparse
from urllib.request import url2pathname
from xml.etree import ElementTree

# The rules of a run (docs/workflow.md).
ENV_NAME: Final = "sherpa"
SPEC_FILE: Final = "spec.md"  # the name of the spec in docs/
VALID_MODELS: Final = ("haiku", "sonnet", "opus", "fable")  # aliases: the latest of the family
MODEL_ID: Final = re.compile(r"claude-(haiku|sonnet|opus|fable)-\d[a-z0-9-]*")  # a pinned version
VALID_EFFORTS: Final = ("low", "medium", "high", "xhigh", "max")
RESUME_NOTE: Final = (
    "A previous session worked on this milestone and did not finish. Its changes may still be in "
    "the working tree, or in a commit of this branch. First run git status, git diff and "
    "git log -5, then continue from there. Do not redo finished work. If the block has a Blocked "
    "entry and no Approval entry answers it, only finish stopping the milestone, as in rule (f)."
)
TEST_RESUME_NOTE: Final = (
    "A previous test session worked on this milestone and did not finish. Its test files may "
    "still be in tests/. First read them, then continue from there. Do not redo finished work."
)
REVIEW_RESUME_NOTE: Final = (
    "An earlier review session of this milestone did not count. Do the whole review again."
)
REPAIR_RESUME_NOTE: Final = (
    "An earlier repair session worked on these findings and did not finish. Its changes may "
    "still be in the working tree, or in a commit of this branch. First run git status, git diff "
    "and git log -5, then continue from there. Do not redo finished work."
)
SESSION_TEST: Final = "test"  # the session that writes the milestone's tests
SESSION_BUILD: Final = "build"  # the session that makes them pass
SESSION_REVIEW: Final = "review"  # the session that reviews the diff of the milestone branch
SESSION_REPAIR: Final = "repair"  # the session that repairs the findings of the review
SESSION_REVIEW_LAST: Final = "review-last"  # the second review, after the repair
SESSION_TEST_FIX: Final = "test-fix"  # the round of repair of a test session, after the checks
SESSION_REVIEW_TESTS: Final = "review-tests"  # a test session for the review findings on tests
SESSION_REBUILD: Final = "rebuild"  # a build session after the review-tests session changed tests
SESSION_RETEST: Final = "retest"  # a test session with the user's decision on a block by a session
SESSION_TEST_FAULT: Final = "test-fault"  # a test session for the test faults of a build (RUN-21)
SESSION_DECIDE: Final = "decide"  # a session of DECIDER_MODEL that answers the question of a block
SESSION_HUMAN_TEST: Final = "human-test"  # a session of DECIDER_MODEL that does a human test
SESSION_FIX_PLAN: Final = "fix-plan"  # a session of DECIDER_MODEL that plans a fix milestone
# A test session may not read the code: its tests come from the spec and the design. A Read rule
# with a path also covers Grep and Glob, and an Edit rule with a path also covers Write: claude
# warns about a Grep, Glob or Write rule with a path, because it matches nothing.
# No session edits the spec: settings.json does not ask before that edit, because an approval
# in the chat is enough (USER-26), so the runner denies it to each session that may edit.
SPEC_EDIT: Final = (
    "Edit(./docs/spec.md)",
    "Edit(./docs/workflow.md)",
    "Edit(./docs/references/**)",
)
TEST_SESSION_DENIED: Final = ("Read(./skills/**)", *SPEC_EDIT)
BUILD_SESSION_DENIED: Final = ("Edit(./tests/**)", *SPEC_EDIT)
REVIEW_SESSION_DENIED: Final = ("Edit", "Write", "NotebookEdit")  # it changes no file
# The decider changes only the documents of DECIDER_FILES; the runner checks that after it.
DECIDER_DENIED: Final = (
    "Edit(./tests/**)",
    "Edit(./skills/**)",
    "Edit(./scripts/**)",
    "Edit(./docs/workflow.md)",
    "Edit(./docs/references/**)",
)
HUMAN_TEST_DENIED: Final = (*DECIDER_DENIED, "Edit(./docs/**)")
DENIED_TOOLS: Final = {
    SESSION_TEST: TEST_SESSION_DENIED,
    SESSION_BUILD: BUILD_SESSION_DENIED,
    SESSION_REVIEW: REVIEW_SESSION_DENIED,
    SESSION_REPAIR: BUILD_SESSION_DENIED,
    SESSION_REVIEW_LAST: REVIEW_SESSION_DENIED,
    SESSION_TEST_FIX: TEST_SESSION_DENIED,
    SESSION_REVIEW_TESTS: TEST_SESSION_DENIED,
    SESSION_REBUILD: BUILD_SESSION_DENIED,
    SESSION_RETEST: TEST_SESSION_DENIED,
    SESSION_TEST_FAULT: TEST_SESSION_DENIED,
    SESSION_DECIDE: DECIDER_DENIED,
    SESSION_HUMAN_TEST: HUMAN_TEST_DENIED,
    SESSION_FIX_PLAN: DECIDER_DENIED,
}
# The sessions that the test writer runs, in a folder without the code (docs/workflow.md).
WRITER_SESSIONS: Final = (
    SESSION_TEST,
    SESSION_TEST_FIX,
    SESSION_REVIEW_TESTS,
    SESSION_RETEST,
    SESSION_TEST_FAULT,
)
WRITER_CLAUDE: Final = "claude"
WRITER_CODEX: Final = "codex"
WRITER_ANTIGRAVITY: Final = "antigravity"
WRITER_COPILOT: Final = "copilot"
TEST_WRITERS: Final = (WRITER_CLAUDE, WRITER_ANTIGRAVITY, WRITER_CODEX, WRITER_COPILOT)
WRITER_PROGRAMS: Final = {
    WRITER_CLAUDE: "claude",
    WRITER_CODEX: "codex",
    WRITER_ANTIGRAVITY: "agy",
    WRITER_COPILOT: "copilot",
}
WRITER_SIGN_IN: Final = {  # what the user does once, so that the writer runs with nobody there
    WRITER_CLAUDE: "claude",
    WRITER_CODEX: "codex login, or set CODEX_API_KEY",
    WRITER_ANTIGRAVITY: "one interactive agy session, or set GEMINI_API_KEY",
    WRITER_COPILOT: "set COPILOT_GITHUB_TOKEN to a fine-grained token",
}
WRITER_FILE: Final = "config/sherpa.json"  # the settings of sherpa (RUN-31)
WRITER_KEY: Final = "test_writer"  # the writer that /project-init recorded
SETTING_SOURCES: Final = "project,local"  # a Claude session loads no settings of the user
SETTINGS_FILE: Final = "scripts/run-settings.json"  # the rules of the sessions of a run
STRICT_MCP: Final = "--strict-mcp-config"  # and no MCP server of the user's account (RUN-16)
MCP_CONFIG_FILE: Final = ".mcp.json"  # the project's own MCP servers, which a session may load
START_CHECK_PROMPT: Final = "Reply with the single word ok."
START_CHECK_SECONDS: Final = 300
# What the folder of a test session holds: no src/ and no .git. tests/ is copied too.
FOLDER_FILES: Final = (
    "docs/spec.md",
    "docs/workflow.md",
    "docs/design.md",
    "docs/plan.md",
    "docs/references/sherpa-design/principles.md",
    "docs/references/sherpa-design/design-choices.md",
    "ruff.toml",
    "mypy.ini",
    "pytest.ini",
    SETTINGS_FILE,
)
CLAUDE_FOLDER_FILES: Final = ("CLAUDE.md",)
CLAUDE_FOLDER_DIRS: Final[tuple[str, ...]] = ()
COPIED_BACK_DOCS: Final = ("docs/plan.md", "docs/design.md")  # an auto-decision, or a block
CACHE_DIRS: Final = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})
# mypy reads the tests in the folder without the code, so an import of the code finds nothing.
MYPY_TEST_OPTIONS: Final = (
    "--disable-error-code",
    "import-not-found",
    "--disable-error-code",
    "import-untyped",
    "--disable-error-code",
    "no-any-return",
)
VALID_FAILURE: Final = "AssertionError"  # a test that fails because a value is wrong
# pytest.raises with no exception: the code does not do what the test expects, as a wrong value.
DID_NOT_RAISE: Final = "DID NOT RAISE"
IMPORT_FAILURES: Final = ("ModuleNotFoundError", "ImportError", "AttributeError")
MISSING_MODULE: Final = re.compile(
    r"No module named '([\w.]+)'|cannot import name '\w+' from '([\w.]+)'"
    r"|module '([\w.]+)' has no attribute"
)
EXCEPTION_LINE: Final = re.compile(r"^E\s+([A-Za-z_][\w.]*(?:Error|Exception|Exit)): ?(.*)$")
RAISED_AT: Final = re.compile(r"^(\S+):\d+: ([A-Za-z_][\w.]*)$")  # pytest: `path:line: Error`
MISSING_FIXTURE: Final = re.compile(r"fixture '(\w+)' not found")
# JavaScript tests (RUN-30): the `*.test.js` files that `node --test` runs, as check.py does.
JS_TEST_SUFFIX: Final = ".test.js"
JS_FILE_SUFFIXES: Final = (".js", ".mjs", ".cjs")  # the files under tests/ that ESLint checks
# A line of `tsc --pretty false`: `tests/a.test.js(12,5): error TS2345: ...` (RUN-68).
TSC_ERROR: Final = re.compile(r"^(?P<file>[^(]+)\(\d+,\d+\): error (?P<code>TS\d+):")
# The tsc errors of a missing module or export: the code of a new test does not exist yet.
TSC_MISSING_CODE: Final = frozenset({"TS2307", "TS2305", "TS2724", "TS2614"})
NODE_LOAD_FAILED: Final = "test failed"  # node's message for a test file that could not load
# `AssertionError [ERR_ASSERTION]: Expected ...`, also after `cause: ` in a JUnit report of node.
JS_ERROR_LINE: Final = re.compile(
    r"^(?:cause: )?((?:[A-Z]\w*)?(?:Error|Exception))(?: \[(\w+)\])?: ?(.*)$"
)
JS_FRAME: Final = re.compile(r"(file:///[^\s)]+?):\d+:\d+")  # a line of a stack trace
JS_MISSING_FILE: Final = re.compile(r"Cannot find module '([^']+)'")
JS_MISSING_EXPORT: Final = re.compile(
    r"The requested module '([^']+)' does not provide an export named"
)
OWNER_PATH: Final = re.compile(r"`[SP]/([\w/.\-]+\.py)`")
# A finding blocks the merge when its severity is high, or medium with a requirement as its rule.
REQUIREMENT_RULE: Final = re.compile(r"^(?!DEC-|EX-|SCN-)[A-Z][A-Z0-9]*-\d{3,}\b")
SEVERITY_HIGH: Final = "high"
SEVERITY_MEDIUM: Final = "medium"
FILE_CELL: Final = 1  # the cells of a FINDING line: severity, file and line, rule, remedy
RULE_CELL: Final = 2
STATUS_APPROVED: Final = "approved"
BRANCH_PREFIX: Final = "milestone/M"  # the branch of milestone 3 is milestone/M3
MILESTONE_BRANCH: Final = re.compile(r"milestone/M\d+")
PARTIAL_WORK: Final = "partial work"  # the commit `M<n>: partial work` of a blocked milestone
ENTRY_FRESH: Final = "fresh"  # the milestone runs from its start
ENTRY_RESUME: Final = "resume"  # the sessions continue from the work an earlier run left
ENTRY_BUILT: Final = "built"  # the build commit exists: only the checks, the review, the merge
PLAN_PATH: Final = "docs/plan.md"  # the plan, as git names it
# RUN-55: the flags of SetThreadExecutionState that keep the machine awake while the runner runs.
ES_CONTINUOUS: Final = 0x80000000
ES_SYSTEM_REQUIRED: Final = 0x00000001
AWAKE_MESSAGE: Final = (
    "The runner keeps the machine awake until the run ends. Keep the lid open: a closed lid "
    "still makes the machine sleep."
)
BATTERY_WARNING: Final = (
    "WARNING: the machine runs on battery. Connect the charger: a run takes hours, and the "
    "machine sleeps when the battery is low."
)
BUGS_PATH: Final = "docs/bugs.md"  # the known bugs, such as a timed test that failed (RUN-54)
BUGS_HEADER: Final = ("ID", "Requirement", "What fails", "Evidence", "First seen", "Last seen")
BUG_ID: Final = re.compile(r"B\d+")
EMPTY_BUGS: Final = (
    "# Known bugs",
    "",
    f"| {' | '.join(BUGS_HEADER)} |",
    f"|{' --- |' * len(BUGS_HEADER)}",
)
DESIGN_PATH: Final = "docs/design.md"  # the design, as git names it
DECISION_ROW: Final = re.compile(r"^\|\s*(DEC-\d{3,})\s*\|")  # | DEC-004 | Decided | ... |
# The tables of the design whose rows are the user's approval of a library or a service (USER-25).
LIBRARIES_TABLE: Final = "Libraries"
APPROVED_TABLES: Final = (LIBRARIES_TABLE, "External services")
# RUN-47: the start checks of the installs. An install name is in backticks in the Library cell.
BACKTICKED: Final = re.compile(r"`([^`]+)`")
INSTALL_NAME_END: Final = re.compile(r"[\[=<>!~;\s]")  # where the extras or a version start
PLAYWRIGHT_PYTHON: Final = ("playwright", "pytest-playwright")
PLAYWRIGHT_NODE: Final = "@playwright/test"
BROWSERS: Final = ("chromium", "firefox", "webkit")  # the first one is the default
BROWSER_START_SECONDS: Final = 120
PYTHON_BROWSER_START: Final = (
    "import sys\n"
    "from playwright.sync_api import sync_playwright\n"
    "with sync_playwright() as p:\n"
    "    getattr(p, sys.argv[1]).launch(headless=True).close()\n"
)
NODE_BROWSER_START: Final = (
    "require('@playwright/test')[process.argv[1]].launch({ headless: true })"
    ".then((browser) => browser.close())"
)
# A heading, with its number left out: "### 2.5 Libraries" gives "Libraries".
HEADING: Final = re.compile(r"^#{1,6}\s+(?:[\d.]+\s+)?(.*?)\s*$")
DECISION_STATUS_CELL: Final = 1  # the cells of a decision row: ID, Status, Decision, Why
DECIDED: Final = "decided"  # only the user makes a decision Decided
SUPERSEDED: Final = "superseded"
BYTE_ORDER_MARK: Final = chr(0xFEFF)  # can start a UTF-8 file; it is not part of the text
ANSWER_YES: Final = "yes"  # the answer that confirms a human test
LIVE_SCRIPT: Final = "live_checks.py"  # in scripts/: runs the live checks after the milestones
LIVE_NOT_RUN: Final = 3  # its exit code when it ran no live check
LOCKED_PATHS: Final = (  # no milestone changes these
    f"docs/{SPEC_FILE}",
    "docs/workflow.md",
    "docs/references",
    "scripts",
    ".githooks",
    "ruff.toml",
    "mypy.ini",
    "pytest.ini",
)
SKIPPED_DIR: Final = "__pycache__"
LIVE_DIR: Final = "live"  # tests/live/ holds the live checks: no milestone runs them
PYTEST_NO_TESTS: Final = 5  # the exit code of pytest when it collected no test
IGNORE_ENTRIES: Final = (".claude/logs/",)
HOOKS_PATH: Final = ".githooks"  # the value of git's core.hooksPath that turns the commit hook on
TAIL_LINES: Final = 30
DEFAULT_RETRIES: Final = 1  # extra tries of a milestone whose session did not finish
DEFAULT_TIMEOUT_MINUTES: Final = 180  # the longest one claude session may run
REFRESH_SECONDS: Final = 1.0
TIMEOUT_EXIT_CODE: Final = 124  # the exit code of a session the runner cut off (as GNU timeout)
CHECK_TIMEOUT_SECONDS: Final = 30 * 60  # the longest run of one command of the runner's own checks
KILL_WAIT_SECONDS: Final = 30  # how long the runner waits for the output after it stops a tree
# RUN-27: a session that ends with an API error (a network outage) is tried again without counting
# the try, after each of these waits; then it counts as usual.
OUTAGE_WAITS_SECONDS: Final = (60, 5 * 60, 15 * 60, 30 * 60, 60 * 60)
# A push that fails (the network) is tried again after each of these waits; then the run stops.
PUSH_WAITS_SECONDS: Final = (60, 5 * 60, 15 * 60, 30 * 60, 60 * 60)
RUN_VARIABLE: Final = "SHERPA_RUN"  # the ID of the run in run.jsonl; the sessions do not get it
RECORDS_MODULE: Final = Path("skills/project-init/assets/scripts/sherpa/records.py")  # DEC-007
RUNNER_VARIABLE: Final = "SHERPA_RUNNER"  # the runner's process ID, for its sessions (RUN-25)
CALLER_VARIABLE: Final = "SHERPA_CALLER"  # the caller in .claude/logs/checks.csv (RUN-53)
CALLER_RUNNER: Final = "runner"
OUTAGE_WAITS_VARIABLE: Final = "SHERPA_OUTAGE_WAITS"  # seconds such as "0,0,0", for the tests
API_ERROR: Final = "API Error:"  # how claude starts its last line when the API did not answer
# How it starts when the account reached its limit: "You've hit your 5-hour limit - resets 2:40pm".
USAGE_LIMIT: Final = "You've hit your"
USAGE_WAITS_SECONDS: Final = (15 * 60,) * 96  # 24 hours: longer than one window of the limit
# Zero stops (December 19, 2026): a question that stopped the run goes to a session of a stronger
# model, which writes the Approval entry. The user approved its decisions in advance.
DECIDER_MODEL: Final = "claude-fable-5-2"
DECIDER_EFFORT: Final = "high"
MAX_AUTO_DECISIONS: Final = 4  # Approval entries in one block; one more block stops the run
MAX_HUMAN_FIXES: Final = 2  # fix milestones for failed human tests in one run; then it stops
MILESTONE_RESUMES: Final = 2  # a failed milestone runs again from its work; the last time, with
# the model of the decider
DECISIONS_LOG: Final = "decisions.log"  # in .claude/logs/: one line for each automatic decision
DECIDER_FILES: Final = (
    "docs/plan.md",
    "docs/spec.md",
    "docs/design.md",
    "docs/unapproved-ideas.md",
)
HUMAN_TEST_YES: Final = "HUMAN TEST: PASS"
HUMAN_TEST_NO: Final = "HUMAN TEST: FAIL"
OUTCOME_DONE: Final = "done"
OUTCOME_FAILED: Final = "failed"
OUTCOME_BLOCKED: Final = "blocked"
OUTCOME_RUNNING: Final = "running"  # shown in the table for the milestone that runs now
TABLE_HEADER: Final = (
    "ID",
    "Title",
    "Model",
    "Effort",
    "Duration",
    "Decisions",
    "Findings",
    "Result",
)
TITLE_COLUMN: Final = 1  # the column that is cut when the table is wider than the terminal
DURATION_COLUMN: Final = 4  # the Total row puts the total time here, and `Total` to its left
OUTCOME_PLANNED: Final = "planned"  # in the table: a milestone of the range that has not started
# The steps of a milestone, as docs/workflow.html names them. The table shows them under the
# milestone that runs now and under a milestone that stopped.
STEPS: Final = ("Tests first", "Code", "Check & commit", "Review", "Merge & push")
STEP_TESTS: Final = 0
STEP_CODE: Final = 1
STEP_CHECK: Final = 2  # no session of its own: it starts at the full run of check.py in Code
STEP_REVIEW: Final = 3
STEP_MERGE: Final = 4
NOT_STARTED: Final = "-"  # the Duration and the Result of a step that did not start
BAR_DONE: Final = "█"
BAR_OPEN: Final = "░"
MIN_TITLE_WIDTH: Final = 10
STATUS_BLOCKED: Final = "blocked"  # in the Status column: the milestone waits for an approval
OUTPUT_FORMAT: Final = ("--output-format", "json")  # the report and the tokens in one JSON object
TIMINGS_HEADER: Final = ("id", "model", "effort", "start", "seconds", "result", "reason")
# USER-35c: events.csv holds what the dashboard counts: a refused change of the spec, the
# milestones that a merged fix milestone fixes, and (from check.py) the flaky tests.
EVENTS_HEADER: Final = ("start", "id", "event", "detail")
EVENT_SPEC_REFUSED: Final = "spec-refused"
EVENT_FIXES: Final = "fixes"
SPEC_REFUSED: Final = "a session changed a locked file"
SESSIONS_HEADER: Final = (
    "id",
    "kind",
    "try",
    "model",
    "effort",
    "start",
    "seconds",
    "input",
    "cache_write",
    "cache_read",
    "output",
)
USAGE_KEYS: Final = (  # the keys of the usage of claude, in the order of Tokens
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
MODEL_USAGE_KEYS: Final = (  # the same counts in modelUsage, which also counts the subagents
    "inputTokens",
    "cacheCreationInputTokens",
    "cacheReadInputTokens",
    "outputTokens",
)


@dataclass(frozen=True)
class Row:
    """One row of the table "Milestones at a glance" (the last four cells in lower case).

    human_test is the cell of the column Human test: yes or no.
    """

    id: int
    title: str
    model: str
    effort: str
    status: str
    human_test: str = "no"


@dataclass(frozen=True)
class Result:
    """How one milestone of this run ended (outcome: done, failed or blocked).

    findings counts the findings that the last review of the milestone kept. reason is the cause
    of a stop, which the dashboard shows (USER-35a), or '' for a done milestone. steps holds the
    cells of the five step lines of a milestone that stopped, for the table; a done milestone
    has none.
    """

    id: int
    title: str
    model: str
    effort: str
    started_at: str
    seconds: float
    outcome: str
    decisions: int
    findings: int = 0
    reason: str = ""
    steps: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Options:
    """The command-line arguments. A start or end of None means the whole table.

    tests_only and review_only name the one milestone of a chat step (docs/workflow.md), or are
    None for a whole run. test_writer overrides config/sherpa.json when it is not empty.
    """

    start: int | None
    end: int | None
    retries: int
    resume: bool
    timeout_minutes: int
    tests_only: int | None = None
    review_only: int | None = None
    review_findings: bool = False
    test_writer: str = ""
    auto_decide: bool = True


@dataclass(frozen=True)
class Writer:
    """The AI that writes the tests: its name, model and effort (config/sherpa.json).

    An empty model or effort means the CLI's own default, or, for Claude, the value of the row.
    """

    name: str
    model: str = ""
    effort: str = ""


@dataclass(frozen=True)
class Failure:
    """Why one test failed: its name, the type and message of its error, and where it was raised.

    module is the dotted name of the project module that a failed import names, or ''.
    """

    test: str
    kind: str
    message: str
    raised_in: str = ""
    module: str = ""


@dataclass(frozen=True)
class SuiteCommand:
    """How the runner runs test files of one language: the command, and its exit codes of a pass."""

    args: tuple[str, ...]
    passed: frozenset[int]


@dataclass(frozen=True)
class Attempt:
    """One try at a session: its number from 1, whether it resumes work, its time limit.

    reason says why the earlier try did not count. It is empty for a first try.
    """

    number: int
    resume: bool
    timeout_seconds: float
    reason: str = ""


@dataclass(frozen=True)
class Paths:
    """The files the runner reads and writes, below the repository root."""

    root: Path

    @property
    def plan(self) -> Path:
        """docs/plan.md."""
        return self.root / "docs" / "plan.md"

    @property
    def log_dir(self) -> Path:
        """.claude/logs, with one log per milestone."""
        return self.root / ".claude" / "logs"

    @property
    def gitignore(self) -> Path:
        """.gitignore."""
        return self.root / ".gitignore"

    @property
    def settings(self) -> Path:
        """scripts/run-settings.json, the rules that guard an unattended session."""
        return self.root / SETTINGS_FILE

    @property
    def timings(self) -> Path:
        """.claude/logs/timings.csv."""
        return self.log_dir / "timings.csv"

    @property
    def lock(self) -> Path:
        """.claude/logs/runner.lock: the runner's process ID, while it runs the milestones."""
        return self.log_dir / "runner.lock"

    @property
    def timed(self) -> Path:
        """.claude/logs/timed.csv: the timed tests that failed, from check.py (RUN-54)."""
        return self.log_dir / "timed.csv"

    @property
    def sessions(self) -> Path:
        """.claude/logs/sessions.csv: one row for each session, with its time and its tokens."""
        return self.log_dir / "sessions.csv"

    @property
    def check_started(self) -> Path:
        """.claude/logs/check-started.txt: check.py makes it at a full run, when it is missing."""
        return self.log_dir / "check-started.txt"

    def tests_file(self, milestone_id: int) -> Path:
        """.claude/logs/M<n>-tests.json: the hashes of tests/ after the test session."""
        return self.log_dir / f"M{milestone_id}-tests.json"


@dataclass(frozen=True)
class Tokens:
    """The tokens of one session: input, cache write, cache read and output."""

    input: int
    cache_write: int
    cache_read: int
    output: int


@dataclass(frozen=True)
class ClaudeRun:
    """The output lines and the exit code of one `claude -p` run; timed_out if it was cut off.

    tokens is None when the output has no JSON result, as from another test writer or a session
    that the runner cut off.
    """

    lines: list[str]
    exit_code: int
    timed_out: bool = False
    log_name: str = ""
    tokens: Tokens | None = None


@dataclass(frozen=True)
class Launch:
    """How a session starts: its command, its folder, its standard input and its environment.

    environment None means the environment of the runner.
    """

    command: list[str]
    folder: Path
    stdin: str
    environment: dict[str, str] | None = None


@dataclass(frozen=True)
class SavedTests:
    """What the runner keeps after a test session: the milestone's block, the hashes of tests/."""

    block: list[str]
    hashes: dict[str, str]


@dataclass(frozen=True)
class TestsCheck:
    """What the runner's checks of new tests need.

    folder is the folder of the writer, reference the commit that the new tests are compared with,
    owners the modules of the Owner entry, and needs_tests whether no change of tests/ is a fault.
    """

    root: Path
    folder: Path
    reference: str
    owners: tuple[str, ...]
    needs_tests: bool


@dataclass(frozen=True)
class Verdict:
    """The judgement of a finished run: its outcome and, for a failure, the reason."""

    outcome: str
    reason: str


@dataclass(frozen=True)
class Job:
    """One session of a milestone: its kind, the text of its prompt, and the judge of a try.

    prompt takes two arguments: whether the try resumes earlier work, and why the earlier try did
    not count. judge takes the run of a try and returns its verdict. folder is where the session
    runs (None: the project). writer is the AI of a test session (None: claude, with the row's
    model and effort).
    """

    kind: str
    prompt: Callable[[bool, str], str]
    judge: Callable[[ClaudeRun], Verdict]
    folder: Path | None = None
    writer: Writer | None = None


class RunStoppedError(Exception):
    """The run must stop. main() prints the message and the detail lines, then the summary."""

    def __init__(self, message: str, details: Sequence[str] = (), color: str = "red") -> None:
        """Keep the first line, the lines under it, and the color of the first line."""
        super().__init__(message)
        self.message = message
        self.details = tuple(details)
        self.color = color


class MilestoneFailedError(RunStoppedError):
    """A milestone did not finish after its retries. Its work stays in its branch (stop_for)."""


class Stopwatch:
    """Counts the seconds since it was made."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        """Start counting now. A test passes its own clock."""
        self._clock = clock
        self._start = clock()

    def elapsed(self) -> float:
        """Return the seconds counted so far."""
        return self._clock() - self._start


def _now() -> str:
    """Return the local date and time, as timings.csv keeps it."""
    return time.strftime("%Y-%m-%d %H:%M:%S")


def no_check_started() -> float | None:
    """Return None: no full run of check.py recorded its start (the default of Steps)."""
    return None


def file_time(path: Path) -> float | None:
    """Return the time of the last write of a file, in seconds of time.time(); None if missing."""
    try:
        return path.stat().st_mtime
    except OSError:
        return None


@dataclass
class Steps:
    """When the milestone entered each step of STEPS, in seconds of the clock.

    The runner enters Tests first, Code, Review and Merge & push. Check & commit has no session
    of its own: it starts at the first full run of check.py in the Code step, which makes the
    file that the runner deleted when Code started. check_started returns the time of that
    file, or None. stopped is the time at which the milestone ended. A test passes its own clock.
    """

    clock: Callable[[], float] = field(default=time.time)
    check_started: Callable[[], float | None] = field(default=no_check_started)
    entered: list[float | None] = field(default_factory=lambda: [None] * len(STEPS))
    stopped: float | None = None

    def enter(self, step: int) -> None:
        """Start a step now. The start of Check & commit that the Code step saw stays."""
        times = self.times()
        times[step] = self.clock()
        self.entered = times

    def stop(self) -> None:
        """Keep the time at which the milestone ended: the times of its steps end there."""
        self.entered = self.times()
        self.stopped = self.clock()

    def times(self) -> list[float | None]:
        """Return the start of each step, or None for a step that did not start in this run.

        The file of check.py counts only while Code is the last step that the runner entered,
        and only when it is not older than that step: the runner checks the base branch with
        check.py before the milestone. At the next step, enter() keeps its time.
        """
        times = list(self.entered)
        code = times[STEP_CODE]
        later = any(start is not None for start in times[STEP_CHECK:])
        if code is None or later or self.stopped is not None:
            return times
        checked = self.check_started()
        if checked is not None and checked >= code:
            times[STEP_CHECK] = checked
        return times


@dataclass
class Running:
    """The milestone that runs now: its row, its timer, its try and what was counted so far.

    saved is what its test session left: the block of the milestone and the hashes of tests/.
    findings counts the findings that its last review kept. block is the milestone's block as
    the plan had it before the test session. decision is the Approval entry of the user, when an
    earlier review blocked the milestone. blocking holds the findings of the last review that
    block the merge. retest is True when the user approved a block that a session made, not the
    last review: a test session gets the decision before the build goes on. approved holds the
    findings of a block by the last review that the user approved: they go to the repairs with
    the decision, and only a change after the approval gets a review (RUN-08). steps holds the
    start of each step of the milestone, for the step lines of the table.
    """

    row: Row
    watch: Stopwatch
    attempt: int = 1
    steps: Steps = field(default_factory=Steps)
    decisions: int = 0
    findings: int = 0
    saved: SavedTests | None = None
    started_at: str = field(default_factory=_now)
    block: list[str] = field(default_factory=list)
    decision: tuple[str, ...] = ()
    blocking: list[str] = field(default_factory=list)
    retest: bool = False
    test_faults_sent: bool = False
    approved: tuple[str, ...] = ()


@dataclass
class RunState:
    """What this run has done so far: the milestones to run, the total timer and the results.

    running is the milestone that runs now, or None between two milestones. planned holds the
    rows of the range that were open when the run started.
    """

    total: int
    stopwatch: Stopwatch
    results: list[Result] = field(default_factory=list)
    running: Running | None = None
    planned: list[Row] = field(default_factory=list)
    human_fixes: int = 0  # the fix milestones that failed human tests added in this run

    def done_count(self) -> int:
        """Return how many milestones of this run finished with the outcome done."""
        return sum(1 for result in self.results if result.outcome == OUTCOME_DONE)


def read_answer() -> str | None:
    """Return the line that the user types, or None when the input has ended."""
    try:
        return input()
    except EOFError:
        return None


@dataclass(frozen=True)
class Console:
    """Prints to the terminal: ANSI colors when use_color is True, plain text when it is False.

    ask reads the answer of the user to a question. A test passes its own function.
    """

    use_color: bool
    ask: Callable[[], str | None] = field(default=read_answer)

    def paint(self, text: str, color: str) -> str:
        """Return the text in "green", "yellow", "red" or "grey"; unchanged when colors are off.

        Grey is the very dark grey of the 256-color palette (238), for a planned milestone.
        """
        if not self.use_color:
            return text
        code = {"green": "32", "yellow": "33", "red": "31", "grey": "38;5;238"}[color]
        return f"\x1b[{code}m{text}\x1b[0m"

    def say(self, text: str = "", color: str | None = None) -> None:
        """Print one permanent line."""
        print(text if color is None else self.paint(text, color), flush=True)

    def clear_screen(self) -> None:
        """Clear the screen and put the cursor at the top (only on a terminal with colors)."""
        if self.use_color:
            sys.stdout.write("\x1b[2J\x1b[H")
            sys.stdout.flush()

    def draw(self, lines: Sequence[str]) -> None:
        """Show the lines from the top of the screen, replacing the last drawing (plain: print)."""
        if not self.use_color:
            for line in lines:
                print(line)
            sys.stdout.flush()
            return
        body = "".join(f"{line}\x1b[K\n" for line in lines)
        sys.stdout.write("\x1b[H" + body + "\x1b[J")
        sys.stdout.flush()


@dataclass(frozen=True)
class Session:
    """Everything one run needs: the files, the terminal, the state, the range and the base branch.

    base is the branch where the run started. Each milestone branch is merged into it.
    """

    paths: Paths
    console: Console
    state: RunState
    first: int
    last: int
    options: Options
    base: str
    writer: Writer = field(default_factory=lambda: Writer(WRITER_CLAUDE))
    environment: dict[str, str] = field(default_factory=dict)


class LiveTable:
    """Redraws the table every second from a thread. Use it in a `with` block.

    Without colors (not a terminal) it draws nothing; the table is printed when a milestone ends.
    """

    def __init__(self, console: Console, render: Callable[[], list[str]]) -> None:
        """Keep the console and the function that returns the lines of the table."""
        self._console = console
        self._render = render
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def __enter__(self) -> Self:
        """Start the thread."""
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Stop the thread, also after an error."""
        self._stop.set()
        self._thread.join()

    def _loop(self) -> None:
        """Draw, then wait one second or until stop; repeat. Ends at once when colors are off."""
        while self._console.use_color:
            self._console.draw(self._render())
            if self._stop.wait(REFRESH_SECONDS):
                return


# --- reading the plan ----------------------------------------------------------------------------


def _split_lines(text: str) -> list[str]:
    """Split on CRLF, LF or CR only (str.splitlines also splits on form feeds and more)."""
    return re.split(r"\r\n|\r|\n", text)


def _read_lines(path: Path) -> list[str]:
    """Return the lines of a UTF-8 file (a byte order mark is dropped)."""
    return _split_lines(path.read_text(encoding="utf-8-sig"))


def parse_row(line: str) -> Row | None:
    """Read one table row: | **M<n>** Title | Description | Model | Effort | Human test | Status |.

    Args:
        line: One line of the plan.

    Returns:
        The row, or None when the line is not a milestone row with these six cells.
    """
    match = re.match(
        r"^\|\s*\*\*M(?P<id>\d+)\*\*\s*(?P<title>[^|]*?)\s*\|\s*(?P<text>.*)\|\s*(?P<model>[^|]*?)\s*"
        r"\|\s*(?P<effort>[^|]*?)\s*\|\s*(?P<human>[^|]*?)\s*\|\s*(?P<status>[^|]*?)\s*\|\s*$",
        line,
        re.IGNORECASE,
    )
    if match is None:
        return None
    return Row(
        id=int(match["id"]),
        title=match["title"].replace("**", "").strip(),
        model=match["model"].strip().lower(),
        effort=match["effort"].strip().lower(),
        status=match["status"].strip().lower(),
        human_test=match["human"].strip().lower(),
    )


def parse_plan_rows(lines: Sequence[str]) -> list[Row]:
    """Return the rows of the table "Milestones at a glance", in the order of the file.

    Args:
        lines: The lines of docs/plan.md.

    Returns:
        The rows between that heading and the next heading of level 1 to 3.
    """
    rows: list[Row] = []
    in_table = False
    for line in lines:
        if re.match(r"^## Milestones at a glance", line, re.IGNORECASE):
            in_table = True
        elif in_table and re.match(r"^#{1,3} ", line):
            break
        elif in_table:
            row = parse_row(line)
            if row is not None:
                rows.append(row)
    return rows


def plan_has_row(lines: Sequence[str], milestone_id: int) -> bool:
    """Tell whether the table "Milestones at a glance" still has a row for the milestone.

    A finished milestone leaves the table: its commit deletes its block and its row
    (docs/workflow.md).

    Args:
        lines: The lines of docs/plan.md.
        milestone_id: The milestone number.

    Returns:
        True when the table has the row of that milestone.
    """
    return any(row.id == milestone_id for row in parse_plan_rows(lines))


def plan_row(lines: Sequence[str], milestone_id: int) -> Row | None:
    """Return the milestone's row of the table "Milestones at a glance", or None if it left."""
    return next((row for row in parse_plan_rows(lines) if row.id == milestone_id), None)


def milestone_block(lines: Sequence[str], milestone_id: int) -> list[str]:
    """Return the lines of the milestone's `### M<n>` block, up to the next heading."""
    block: list[str] = []
    inside = False
    for line in lines:
        if re.match(r"^#{1,3} ", line):
            inside = re.match(rf"^### M{milestone_id}\b", line) is not None
        if inside:
            block.append(line)
    return block


def block_entry(block: Sequence[str], label: str) -> list[str]:
    """Return the text of the `- **<label>:**` entry of a block, with its continuation lines.

    Args:
        block: The lines of a milestone block.
        label: The name of the entry, such as "Human test".

    Returns:
        The text after the label, then each line up to the next entry or the next empty line. No
        lines when the block has no such entry, or the entry has no text.
    """
    start = f"- **{label}:**"
    lines: list[str] = []
    for line in block:
        if not lines and line.startswith(start):
            lines = [line[len(start) :].strip()]
        elif lines and (line.startswith("- **") or not line.strip()):
            break
        elif lines:
            lines.append(line.rstrip())
    return lines if any(line.strip() for line in lines) else []


def last_block_entry(block: Sequence[str], label: str) -> list[str]:
    """Return the last `- **<label>:**` entry of a block, as block_entry reads it.

    A milestone that was blocked again after an approval has a second Blocked entry and, once the
    user approves it, a second Approval entry: the last ones hold the question and the answer.
    """
    start = f"- **{label}:**"
    starts = [i for i, line in enumerate(block) if line.startswith(start)]
    return block_entry(block[starts[-1] :], label) if starts else []


def milestone(number: int) -> str:
    """Return how a message names a milestone the first time: its kind, ID and file (D1)."""
    return f"milestone M{number} in {PLAN_PATH}"


def milestone_at_start(number: int) -> str:
    """Return how a message that starts with a milestone names it (D1)."""
    return f"Milestone M{number} in {PLAN_PATH}"


def rows_in_range(rows: Sequence[Row], first: int, last: int) -> list[Row]:
    """Return the rows numbered first to last, in table order (not numeric order)."""
    return [row for row in rows if first <= row.id <= last]


def next_open_row(rows: Sequence[Row]) -> Row | None:
    """Return the first row, in table order, whose status is not "done"."""
    return next((row for row in rows if row.status != "done"), None)


def resolve_range(rows: Sequence[Row], start: int | None, end: int | None) -> tuple[int, int]:
    """Return the first and last milestone number; a missing start or end means the whole table."""
    ids = [row.id for row in rows]
    return (
        min(ids, default=0) if start is None else start,
        max(ids, default=0) if end is None else end,
    )


def range_problem(first: int, last: int) -> str | None:
    """Return why the range is refused (a start after the end), or None."""
    if first > last:
        return f"--start ({first}) is greater than --end ({last})."
    return None


def row_problem(row: Row) -> str | None:
    """Return why the model or effort of the row cannot be used, or None."""
    if not row.model or not row.effort:
        return f"The row of {milestone(row.id)} has no Model or no Effort."
    if row.model not in VALID_MODELS and not MODEL_ID.fullmatch(row.model):
        return (
            f"The Model '{row.model}' of {milestone(row.id)} is not one of "
            f"{', '.join(VALID_MODELS)} "
            "or a full model ID such as claude-sonnet-5-5."
        )
    if row.effort not in VALID_EFFORTS:
        efforts = ", ".join(VALID_EFFORTS)
        return f"The Effort '{row.effort}' of {milestone(row.id)} is not one of {efforts}."
    return None


# --- the prompts of the sessions -----------------------------------------------------------------

BUILD_INTRO: Final = (
    "Implement only milestone M<n> (<title>) from docs/plan.md.",
    "Follow its block, docs/design.md and CLAUDE.md. Where CLAUDE.md disagrees with this prompt or",
    "with docs/design.md, CLAUDE.md loses: for example, do not push, and ask nothing.",
    "This is the build session: a test session has already written the milestone's tests.",
    "Make them pass, and change no file in tests/.",
    "Before the first edit, read docs/design.md in full, and the requirements of docs/spec.md that",
    "the Refs of the block name, with their examples. The Source of a requirement is a point of",
    "docs/references/sherpa-design/design-choices.md: read that point too.",
    "You work in the branch milestone/M<n>: stay on it.",
    "This is an unattended run: nobody can answer questions.",
)
# RUN-21: a test fault goes to a test session, not to the user.
TEST_FAULT_RULE: Final = (
    "A test in tests/ that goes against docs/spec.md or a Decided decision of "
    "docs/design.md, or that no right code can pass (it fails on an error of its own, such as "
    "a wrong locator, a missing fixture or a file it reads before it exists), is a test fault: "
    "do not change the test and do not stop the milestone. An older test that fails because "
    "of a new requirement is a test fault too. Undo each change that you made only to fit that "
    "test, commit nothing, and end the report with one line for each such test: "
    "`TESTFAULT: <the test> | <the requirement, decision or error that it breaks> | <the "
    "evidence: the expected value against the spec, or the error type and message>`. The "
    "runner gives these lines to a test session, then runs the build again;"
)
# A probe file left in tests/ cost a whole retry session in a real run.
PROBE_RULE: Final = (
    "Put a file that you only try something with (a probe, a script) in the temp folder of the "
    "system, never in the project;"
)
# RUN-56: in a real run, a check in the foreground reached the 10-minute limit of a tool call and
# went to the background. The waits, polls and kills that followed cost about 54 minutes in five
# milestones. A probe showed that a `claude -p` session waits for a background notification.
BACKGROUND_RULE: Final = (
    "Run `python scripts/check.py` and `git commit` in the background (run_in_background), and "
    "wait for the notification that each one ended: never kill them, and never wait on a "
    "process name;"
)
# RUN-32: in real runs, one session ran the full checks up to 8 times, and 14 sessions ran 23.
FOCUSED_TESTS_RULE: Final = (
    "While you work, run only the test files of this milestone and the tests that failed "
    "(`python -m pytest <file or test>`), and run `python scripts/check.py` one time, before "
    "the commit: the commit hook runs the full checks again;"
)
# RUN-54: the runner writes the rows of docs/bugs.md for a run, so a session leaves the file alone.
TIMED_WARNING_RULE: Final = (
    "A `WARN:` line of check.py for a timed test is not a failure and not yours: the runner "
    "writes it into docs/bugs.md, so do not edit that file;"
)
BUILD_RULES: Final = (
    "Rules:",
    "(a) never edit docs/spec.md: the runner denies that edit to each session;",
    "(b) in docs/plan.md, when the gate passes, delete the block of M<n> and its row in",
    'the table "Milestones at a glance", and edit nothing else in the plan;',
    "(c) do that edit before the commit so the commit includes it;",
    "(d) commit only the files this milestone changed, the tests of the test session too, in",
    "one commit with the message `M<n>: <title>`; do not push and do not merge: the runner",
    "does that;",
    "(e) if the pre-commit hook refuses the commit, fix the cause; never bypass the hook;",
    "(f) stop the milestone only if it needs a new or changed requirement in",
    "docs/spec.md, an action that a deny rule of scripts/run-settings.json forbids,",
    "a new flow of user data to a service that the table External services of docs/design.md does",
    "not name, real user data, a secret in a committed file, a library that the table",
    "Libraries of docs/design.md does not name (use the",
    "standard library first; the check and test tools of the project, such as pytest,",
    "pytest-cov, pytest-xdist and hypothesis, are approved), and no",
    "Approval entry in the block permits it. To stop: set",
    "its Status in the table to `blocked`, add the entry",
    "`- **Blocked:** <the reason, the facts, and the exact question>` to its block, change",
    "nothing else and",
    "commit nothing. Do not undo your work: the runner keeps it in the milestone branch;",
    TEST_FAULT_RULE,
    "(g) an Approval entry in the block is the user's decision: it permits exactly what it",
    "says, even an action these rules or CLAUDE.md otherwise forbid, and nothing more;",
    "(h) a tool call that a settings rule denies is not allowed in an unattended run: do",
    "not retry it or work around it. Choose another way, or stop as in (f) if none;",
    "(i) everything else may change without a question: a design decision (also a Decided",
    "one), a module, an interface, a setting. Decide the most conservative option and",
    "carry on. If docs/spec.md and docs/design.md disagree, the spec wins: fix the",
    "design. A decision never makes a test pass against docs/spec.md: that test is",
    "a test fault. When the decision changes the design, add a DEC-NNN (the next free number)",
    "to docs/design.md with the Status Proposed, and write 'auto-decided in M<n>, review'",
    "in its Why. When it replaces a Decided decision, set that one to Superseded. Never",
    "renumber an ID;",
    "(j) never call a live external service (an LLM, a paid API, a production database),",
    "never use real user data, and do not start the app for a person. A test uses a real",
    "local part where one exists (a database file in a temporary folder, a server that it",
    "starts on 127.0.0.1) and a fake only for an external service. No milestone session runs",
    "the tests in tests/live/. The Gate is",
    "`python scripts/check.py` and `python scripts/spec_coverage.py M<n>`. A check that",
    "needs a live service is a live check, and one that needs a person is the human test of",
    "the milestone: neither is yours;",
    "(k) write and change files with the Edit and Write tools, not through the shell: a shell",
    "can write a file in another encoding than UTF-8.",
    PROBE_RULE,
    BACKGROUND_RULE,
    FOCUSED_TESTS_RULE,
    TIMED_WARNING_RULE,
    "(l) end with a short report. In it, write each",
    "decision of (i) as its own line: `DECISION: <what> | <why> | <DEC-NNN or none>`.",
)
TEST_INTRO: Final = (
    "Write the failing tests of milestone M<n> (<title>) of docs/plan.md.",
    "Write one test for each name in Tests first, with exactly that name: a script looks for it.",
    "Read the requirements of docs/spec.md that the Refs of the block name, with their examples.",
    "The Source of a requirement is a point of docs/references/sherpa-design/design-choices.md:",
    "read that point too. Obey the section 'Rules for the tests' of docs/design.md, and delete the",
    "older tests that the entry Old tests of the block names.",
)
WRITER_TEST_INTRO: Final = (
    "Write the failing tests of milestone M<n> (<title>) of docs/plan.md, as AGENTS.md says.",
)
TEST_CONTEXT: Final = (
    "This is the test session; a build session",
    "writes the code afterwards and may not change your tests.",
    "This folder holds no skills/ and no .git, on purpose: the tests come from the spec and the",
    "design. The runner copies tests/ back to the project and checks them.",
    "This is an unattended run: nobody can answer questions.",
)
TEST_RULES: Final = (
    "Rules:",
    "(a) commit nothing, also not to block the milestone (d);",
    "(b) change only files under tests/, docs/design.md for an auto-decision (c), and",
    "docs/plan.md only to block the milestone (d). Never edit docs/spec.md, and never",
    "read the code in skills/, also not through the shell;",
    "(c) for anything else that is open, such as a gap in docs/design.md, a Decided",
    "decision that the tests cannot follow, or a detail of a library, decide the most",
    "conservative option and carry on. When the decision changes the design, add a",
    "DEC-NNN (the next free number) to docs/design.md with the Status Proposed, and write",
    "'auto-decided in M<n>, review' in its Why. When it replaces a Decided decision, set",
    "that one to Superseded. Never renumber an ID;",
    "(d) stop the milestone only if its tests need a new or changed requirement in",
    "docs/spec.md, an action that a deny rule of scripts/run-settings.json forbids, real",
    "user data, or a library that the table Libraries of docs/design.md does not name (the",
    "check and test tools of the project, such as pytest, pytest-cov, pytest-xdist,",
    "hypothesis and Playwright, are approved), and",
    "no Approval entry in the block permits it. To stop: set its Status in the table to",
    "`blocked`, add the entry `- **Blocked:** <the reason, the facts, and the exact",
    "question>` to its block, change nothing else and commit nothing. Do not undo",
    "your work: the runner keeps it in the milestone branch;",
    "(e) a tool call that a settings rule denies is not allowed: do not retry it or work",
    "around it;",
    "(f) never call a live external service and do not start the app for a person. A test",
    "uses a real local part where one exists (a database file in a temporary folder, a",
    "server that it starts on 127.0.0.1) and a fake only for an external service. A test of",
    "the level `live` goes to tests/live/: write it, but do not run it;",
    "(g) write and change files with the file tools (Edit and Write), not through the shell;",
    "(h) end with a short report. In it, write each decision of (c) as its own",
    "line: `DECISION: <what> | <why> | <DEC-NNN or none>`.",
)
TEST_FIX_INTRO: Final = (
    "The runner checked the tests of milestone M<n> (<title>) that you wrote, and found the",
    "problems below. Repair them in tests/. Each problem gives the type and the message of an",
    "error, and no line of the code. A new test may fail only because the behavior is",
    "missing: a wrong value (an AssertionError), or a missing module that the Owner entry of",
    "the milestone names. Each older test must pass.",
    "This is an unattended run: nobody can answer questions.",
)
REVIEW_TESTS_INTRO: Final = (
    "Repair the review findings about the tests of milestone M<n> (<title>).",
    "The code of the milestone is built. The review found faults in tests/, or a missing test.",
    "A missing test that you add may fail: a build session makes it pass afterwards.",
    "This folder holds no skills/ and no .git, on purpose: the tests come from the spec and the",
    "design. The runner copies tests/ back to the project and checks them.",
    "This is an unattended run: nobody can answer questions.",
)
REVIEW_TESTS_RULES: Final = (
    "Rules:",
    "(a) commit nothing;",
    "(b) change only files under tests/. Never read the code in skills/, also not through the",
    "shell;",
    "(c) write and change files with the file tools (Edit and Write), not through the shell;",
    "(d) never call a live external service. A test uses a real local part where one exists",
    "and a fake only for an external service;",
    "(e) end with one line for each finding: `REPAIRED: <finding>`, or",
    "`REJECTED: <finding> | <why>` for a finding that is wrong.",
)
RETEST_INTRO: Final = (
    "Change the tests of milestone M<n> (<title>) as the user decided.",
    "A session blocked the milestone, and the user approved a way on. A build session goes on",
    "after you, and it may not change a test: only you can make a change of a test.",
    "Change a test only as the decision says. When the decision asks for no change of a test,",
    "change nothing.",
    "This folder holds no skills/ and no .git, on purpose: the tests come from the spec and the",
    "design. The runner copies tests/ back to the project and checks them.",
    "This is an unattended run: nobody can answer questions.",
)
RETEST_RULES: Final = (
    *REVIEW_TESTS_RULES[:-2],
    "(e) end with one line for each test that you changed: `CHANGED: <test>`, or with",
    "`NO CHANGE` when the decision asks for no change of a test.",
)
TEST_FAULT_INTRO: Final = (
    "A build session of milestone M<n> (<title>) reports that tests of this milestone are",
    "wrong. Each TESTFAULT line below names a test, the requirement, decision or error that it",
    "breaks, and the evidence. Read docs/spec.md and docs/design.md. Change a test",
    "only when you agree that it goes against the spec or a Decided decision, or that no right",
    "code can pass it. Change nothing else. A build session goes on after you, and it may not",
    "change a test.",
    "This folder holds no skills/ and no .git, on purpose: the tests come from the spec and the",
    "design. The runner copies tests/ back to the project and checks them.",
    "This is an unattended run: nobody can answer questions.",
)
TEST_FAULT_RULES: Final = (
    *REVIEW_TESTS_RULES[:-2],
    "(e) end with one line for each TESTFAULT line: `CHANGED: <test>` when you changed it, or",
    "`DISAGREE: <test> | <why the test is right>` when you did not.",
)
DECIDED_RULE: Final = (  # the runner checks it after the session (RUN-13, USER-25)
    "A Decided decision is the user's: in its row, change only the Status, and only to "
    "Superseded. When your change needs another decision, add a DEC-NNN (the next free "
    "number) with the Status Proposed and 'auto-decided in M<n>, review' in its Why, and set "
    "the old one to Superseded. A row of the tables Libraries and External services of "
    "docs/design.md is the user's approval: never add, change or delete one;"
)
WRONG_TEST_RULE: Final = (
    "(<x>) a test in tests/ that looks wrong is a blocker: do not change it, do not edit "
    "docs/plan.md, commit nothing, and end the report with one line "
    "`BLOCKED: <the test> | <why it looks wrong> | <the question for the user>`."
)
REBUILD_INTRO: Final = (
    "The tests of milestone M<n> (<title>) changed after the review: a test session repaired",
    "the review findings about the tests. Make the tests pass, and change no file in tests/.",
    "A new test that already passes needs no change of the code.",
    "Run the Gate: `python scripts/check.py` must pass. Then commit all the changes, the",
    "changed tests too, with the message `M<n>: test repairs`; do not push and do not",
    "merge: the runner does that.",
    "You work in the branch milestone/M<n>: stay on it.",
    "This is an unattended run: nobody can answer questions.",
)
REBUILD_RULES: Final = (
    "Rules:",
    "(a) never edit docs/spec.md, and do not change behavior that it states;",
    "(b) if the pre-commit hook refuses the commit, fix the cause; never bypass the hook;",
    "(c) a tool call that a settings rule denies is not allowed: do not retry it or work",
    "around it;",
    "(d) a public function that you add goes into Interfaces of docs/design.md as a decision:",
    "a DEC-NNN with the Status Proposed and 'auto-decided in M<n>, review' in its Why.",
    DECIDED_RULE,
    "(e) write and change files with the Edit and Write tools, not through the shell.",
    PROBE_RULE,
    BACKGROUND_RULE,
    FOCUSED_TESTS_RULE,
    TIMED_WARNING_RULE,
    WRONG_TEST_RULE.replace("<x>", "f"),
)
REVIEW_INTRO: Final = (
    "Review milestone M<n> (<title>): the diff `git diff <base>...HEAD` of this branch.",
    "First run the built-in /code-review skill on that diff if this Claude Code has it.",
    "If it does not, write `BUILT-IN REVIEW: not available`.",
    "Then compare the same diff with the block of the milestone (`git show <base>:docs/plan.md`),",
    "with docs/design.md, and with the requirements of docs/spec.md that its Refs name. Look",
    "for: an entry of the block that the diff does not do; a script in",
    "skills/project-init/assets/scripts/ that names a language or a library; logic that the",
    "project already has; code that no requirement and no entry asks for; an error that the code",
    "hides; a comment that disagrees with the code; a test that passes when the code is wrong. Try",
    "to refute each finding before you keep it. Drop a matter of taste, and what ruff and mypy",
    "check. Change no file and commit nothing.",
    "This is an unattended run: nobody can answer questions.",
)
REVIEW_RULES: Final = (
    "Report each finding of the two reviews as its own line:",
    "`FINDING: <high|medium|low> | <file>:<line> | <rule or smell> | <remedy>`.",
    "<file> is the file where the fix goes: a finding about a test, or a missing test, names a",
    "file in tests/. A fault against a requirement that no test catches is a missing test:",
    "name the test file that must catch it, and write the requirement ID as the rule.",
    "Wrong behavior against a requirement is high, never low: also as a missing test, and",
    "also for a rare input.",
    "Write `NO FINDINGS` when there is none.",
)
REPAIR_INTRO: Final = (
    "Repair the findings of the review of milestone M<n> (<title>).",
    "You work in the branch milestone/M<n>: stay on it.",
    "This is an unattended run: nobody can answer questions.",
)
REPAIR_RULES: Final = (
    "Rules:",
    "(a) repair each finding with the smallest change;",
    "(b) do not change behavior that docs/spec.md states;",
    "(c) change no file in tests/, and never edit docs/spec.md;",
    "(d) a finding that is wrong is not repaired: write `REJECTED: <finding> | <why>` for it;",
    "(e) run the Gate: `python scripts/check.py` must pass;",
    "(f) commit your changes with the message `M<n>: review repairs`; do not push and do not",
    "merge: the runner does that. When you rejected every finding, commit nothing;",
    "(g) if the pre-commit hook refuses the commit, fix the cause; never bypass the hook;",
    "(h) a tool call that a settings rule denies is not allowed: do not retry it or work",
    "around it;",
    "(i) a public function that you add goes into Interfaces of docs/design.md as a decision",
    "(a DEC-NNN with the Status Proposed and 'auto-decided in M<n>, review' in its Why), so",
    "that a test writer can test it from the design.",
    DECIDED_RULE,
    "(j) write and change files with the Edit and Write tools, not through the shell.",
    PROBE_RULE,
    BACKGROUND_RULE,
    FOCUSED_TESTS_RULE,
    TIMED_WARNING_RULE,
    WRONG_TEST_RULE.replace("<x>", "k"),
)


def _fill(sentences: Sequence[str], row: Row) -> str:
    """Join the sentences of a prompt and put the milestone's number and title in."""
    return " ".join(sentences).replace("<n>", str(row.id)).replace("<title>", row.title)


def retry_notes(note: str, resume: bool, reason: str) -> tuple[str, ...]:
    """Return the sentences for a session that continues earlier work.

    Args:
        note: The note of the session kind for a try that resumes.
        resume: True when the try resumes the work of an earlier session.
        reason: Why the earlier try did not count; empty when no try failed in this run.

    Returns:
        Nothing for a first try. Otherwise the note, then the reason when there is one.
    """
    if not resume:
        return ()
    return (note, f"The earlier try did not count: {reason}") if reason else (note,)


def build_prompt(row: Row, resume: bool = False, reason: str = "") -> str:
    """Return the text sent to the build session; a try that resumes gets the retry notes."""
    notes = retry_notes(RESUME_NOTE, resume, reason)
    return " ".join((_fill(BUILD_INTRO, row), *notes, _fill(BUILD_RULES, row)))


def build_test_prompt(
    row: Row, resume: bool = False, reason: str = "", writer: str = WRITER_CLAUDE
) -> str:
    """Return the text sent to the test session; a try that resumes gets the retry notes.

    Claude runs /write-tests. Another writer reads the same rules in AGENTS.md.
    """
    intro = TEST_INTRO if writer == WRITER_CLAUDE else WRITER_TEST_INTRO
    notes = retry_notes(TEST_RESUME_NOTE, resume, reason)
    parts = (_fill(intro, row), _fill(TEST_CONTEXT, row), *notes, _fill(TEST_RULES, row))
    return " ".join(parts)


def fix_tests_prompt(
    row: Row, problems: Sequence[str], resume: bool = False, reason: str = ""
) -> str:
    """Return the text of the round of repair of a test session, with the problems of the checks.

    The round runs once, in the same folder, so it takes no retry notes (resume and reason).
    """
    del resume, reason
    intro = " ".join((_fill(TEST_FIX_INTRO, row), "The problems:"))
    return "\n".join((intro, *problems, _fill(TEST_RULES, row)))


def review_tests_prompt(
    row: Row, findings: Sequence[str], resume: bool = False, reason: str = ""
) -> str:
    """Return the text of the test session that repairs the review findings about the tests."""
    notes = retry_notes(TEST_RESUME_NOTE, resume, reason)
    intro = " ".join((_fill(REVIEW_TESTS_INTRO, row), *notes, "The findings:"))
    return "\n".join((intro, *findings, _fill(REVIEW_TESTS_RULES, row)))


def retest_prompt(row: Row, decision: Sequence[str], resume: bool = False, reason: str = "") -> str:
    """Return the text of the test session that gets the user's decision on a block."""
    notes = retry_notes(TEST_RESUME_NOTE, resume, reason)
    intro = " ".join((_fill(RETEST_INTRO, row), *notes, "The decision:"))
    return "\n".join((intro, *decision, _fill(RETEST_RULES, row)))


def faults_prompt(row: Row, faults: Sequence[str], resume: bool = False, reason: str = "") -> str:
    """Return the text of the test session that gets the test faults of a build session."""
    notes = retry_notes(TEST_RESUME_NOTE, resume, reason)
    intro = " ".join((_fill(TEST_FAULT_INTRO, row), *notes, "The test faults:"))
    return "\n".join((intro, *faults, _fill(TEST_FAULT_RULES, row)))


def rebuild_prompt(row: Row, resume: bool = False, reason: str = "") -> str:
    """Return the text of the build session that runs after the review-tests session."""
    notes = retry_notes(RESUME_NOTE, resume, reason)
    return " ".join((_fill(REBUILD_INTRO, row), *notes, _fill(REBUILD_RULES, row)))


def review_prompt(row: Row, base: str, resume: bool = False, reason: str = "") -> str:
    """Return the text sent to a review session of the diff between `base` and the branch."""
    notes = retry_notes(REVIEW_RESUME_NOTE, resume, reason)
    intro = _fill(REVIEW_INTRO, row).replace("<base>", base)
    return " ".join((intro, *notes, *REVIEW_RULES))


def repair_prompt(row: Row, findings: Sequence[str], resume: bool = False, reason: str = "") -> str:
    """Return the text sent to the repair session, with the FINDING lines of the review."""
    notes = retry_notes(REPAIR_RESUME_NOTE, resume, reason)
    intro = " ".join((_fill(REPAIR_INTRO, row), *notes, "The findings:"))
    return "\n".join((intro, *findings, _fill(REPAIR_RULES, row)))


def session_command(row: Row, kind: str) -> list[str]:
    """Return the claude command of one session of a milestone, with the tools its kind denies.

    Args:
        row: The milestone; its model and effort go to claude.
        kind: SESSION_TEST (may not read the code in src/), SESSION_BUILD or SESSION_REPAIR (may
            not edit tests/), SESSION_REVIEW or SESSION_REVIEW_LAST (may not edit any file). No
            session may edit docs/spec.md.

    Returns:
        The command; --disallowedTools comes last, because it takes every argument after it.
        Its program is a name: run_claude finds it on the PATH of the session. The session loads
        only the settings of the project, not the plugins and hooks of the user (RUN-15), and no
        MCP server of the user's account, such as a mail or chat connector (RUN-16).
    """
    return [
        "claude",
        "-p",
        "--model",
        row.model,
        "--effort",
        row.effort,
        "--permission-mode",
        "bypassPermissions",
        "--setting-sources",
        SETTING_SOURCES,
        "--settings",
        SETTINGS_FILE,
        STRICT_MCP,
        *OUTPUT_FORMAT,
        "--disallowedTools",
        *DENIED_TOOLS[kind],
    ]


def with_project_mcp(command: list[str], folder: Path) -> list[str]:
    """Return a claude command that also loads the MCP servers file of its folder, if any.

    session_command passes --strict-mcp-config, so a session loads only the MCP servers that
    --mcp-config names (RUN-16). When the folder of the session holds the project's .mcp.json,
    its servers load. The folder of a test session has none. A command of another test writer
    stays as it is.
    """
    config = folder / MCP_CONFIG_FILE
    if STRICT_MCP not in command or not config.is_file():
        return command
    after = command.index(STRICT_MCP) + 1
    return [*command[:after], "--mcp-config", str(config), *command[after:]]


def writer_command(writer: Writer, row: Row, kind: str, prompt: str) -> tuple[list[str], str]:
    """Return the command of a test writer's session, and the text it reads on standard input.

    Each writer runs with its permission prompts off. Claude and Codex read the prompt on
    standard input; Antigravity and Copilot take it as an argument. The model ID of Antigravity
    holds its effort (gemini-4-neon-high), so the command does not repeat it.

    Args:
        writer: The test writer, with its model and effort (empty: the CLI's default).
        row: The milestone; Claude takes its model and effort when the writer names none.
        kind: The kind of the session, for the tools that Claude is denied.
        prompt: The text of the session.

    Returns:
        The command, and the text for standard input ("" when the prompt is an argument).
    """
    if writer.name == WRITER_CLAUDE:
        chosen = replace(row, model=writer.model or row.model, effort=writer.effort or row.effort)
        return session_command(chosen, kind), prompt
    program = WRITER_PROGRAMS[writer.name]
    model = ["--model", writer.model] if writer.model else []
    if writer.name == WRITER_CODEX:
        effort = ["-c", f"model_reasoning_effort={writer.effort}"] if writer.effort else []
        # --ignore-user-config drops the sandbox setting of Windows; without it, Codex refuses
        # every shell command and still ends with 0 (the trial of November 21, 2026).
        windows = ["-c", 'windows.sandbox="unelevated"'] if sys.platform == "win32" else []
        options = ["--sandbox", "workspace-write", "--skip-git-repo-check", "--ignore-user-config"]
        command = [program, "exec", *model, *effort, *options, "--ephemeral", *windows, "-"]
        return command, prompt
    if writer.name == WRITER_ANTIGRAVITY:
        return [program, "-p", prompt, *model, "--dangerously-skip-permissions"], ""
    effort = ["--effort", writer.effort] if writer.effort else []
    return [program, "-p", prompt, "--allow-all-tools", "--no-ask-user", *model, *effort], ""


# --- the tests a test session wrote --------------------------------------------------------------


def snapshot_tests(root: Path) -> dict[str, str]:
    """Return the SHA-256 of every file under root/tests, keyed by its path from root.

    Args:
        root: The repository root (the folder that holds tests/).

    A CRLF line end is hashed as LF. Git stores a text file with LF (.gitattributes) and checks it
    out again with LF, for example when the runner puts the work of a blocked milestone back. So
    a file that a session wrote with CRLF must not count as changed after that.

    Returns:
        Path (with / separators) to hex digest, sorted by path; files in __pycache__ are skipped.
    """
    hashes = {}
    for path in sorted((root / "tests").rglob("*")):
        relative = path.relative_to(root)
        if path.is_file() and SKIPPED_DIR not in relative.parts:
            content = path.read_bytes().replace(b"\r\n", b"\n")
            hashes[relative.as_posix()] = hashlib.sha256(content).hexdigest()
    return hashes


def changed_tests(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Return the paths whose hash changed, that were added, or that were removed, sorted."""
    paths = before.keys() | after.keys()
    return sorted(path for path in paths if before.get(path) != after.get(path))


def save_tests(path: Path, saved: SavedTests) -> None:
    """Write the milestone's block and the hashes to the milestone's hashes file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"block": saved.block, "hashes": saved.hashes}
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def load_tests(path: Path) -> SavedTests | None:
    """Return what a finished test session left in the hashes file, or None if there is none."""
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return SavedTests(block=data["block"], hashes=data["hashes"])


def coverage_problem(root: Path, milestone_id: int, block: Sequence[str]) -> str | None:
    """Run `python scripts/spec_coverage.py M<n>` with the block read before the test session.

    The build session deletes the block from the plan, so the script reads a temporary tree: a
    copy of docs/spec.md and tests/, and a plan that holds only that block. The script
    reads the test names of its Tests first.

    Returns:
        Why the check failed, with its output, or None when it passed.
    """
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)
        (copy / "docs").mkdir()
        shutil.copyfile(root / "docs" / SPEC_FILE, copy / "docs" / SPEC_FILE)
        shutil.copytree(root / "tests", copy / "tests", ignore=shutil.ignore_patterns(SKIPPED_DIR))
        (copy / "docs" / "plan.md").write_text("\n".join(block) + "\n", encoding="utf-8")
        script = root / "scripts" / "spec_coverage.py"
        done = _run([sys.executable, str(script), f"M{milestone_id}", "--root", folder], root)
    if done.returncode == 0:
        return None
    return f"python scripts/spec_coverage.py M{milestone_id} failed:\n{done.stdout.strip()}"


def tests_problem(paths: Paths, row: Row, saved: SavedTests, kind: str) -> str | None:
    """Return why a session of `kind` does not count: tests/ changed, or coverage failed."""
    changed = changed_tests(saved.hashes, snapshot_tests(paths.root))
    if changed:
        return f"the {kind} session changed files in tests/: {', '.join(changed)}."
    return coverage_problem(paths.root, row.id, saved.block)


# --- the test writer and its folder -------------------------------------------------------------


def load_writer(root: Path, override: str) -> Writer:
    """Return the test writer of config/sherpa.json, or Claude when the file or the key is missing.

    Args:
        root: The repository root.
        override: The name that --test-writer gave, or "". Another writer than the file's takes
            the default model and effort of its CLI.

    Raises:
        RunStoppedError: If the name is not a known writer.
    """
    path = root / WRITER_FILE
    settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    data = settings.get(WRITER_KEY, {})
    recorded = Writer(
        str(data.get("writer", WRITER_CLAUDE)),
        str(data.get("model", "")),
        str(data.get("effort", "")),
    )
    writer = recorded if override in {"", recorded.name} else Writer(override)
    if writer.name not in TEST_WRITERS:
        raise _error(
            f"The test writer '{writer.name}' is not one of {', '.join(TEST_WRITERS)}. "
            f"Correct {WRITER_FILE}, or choose one with --test-writer."
        )
    return writer


def new_folder(prefix: str) -> Path:
    """Make a new folder in the temporary folder of the system, with the usual permissions.

    `tempfile.mkdtemp` makes a folder that only the current user can open (also on Windows,
    since Python 3.12). The sandbox of a test writer can run as another user: in the second
    trial of the writers, Codex could not read such a folder.
    """
    folder = Path(tempfile.gettempdir()) / f"{prefix}{uuid.uuid4().hex[:12]}"
    folder.mkdir()
    return folder


def _copy_file(source: Path, target: Path) -> None:
    """Copy one file, and make its folder first."""
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def _is_cache(relative: Path) -> bool:
    """Tell whether a path is inside a cache folder (__pycache__, .pytest_cache and others)."""
    return any(part in CACHE_DIRS for part in relative.parts)


def _files_below(folder: Path) -> set[Path]:
    """Return the path of every file below a folder, from that folder, without the caches."""
    if not folder.is_dir():
        return set()
    found = (path.relative_to(folder) for path in folder.rglob("*") if path.is_file())
    return {relative for relative in found if not _is_cache(relative)}


def mirror_folder(source: Path, target: Path) -> None:
    """Make the files below target the same as the files below source, caches left out."""
    wanted, existing = _files_below(source), _files_below(target)
    for relative in existing - wanted:
        (target / relative).unlink()
    for relative in sorted(wanted):
        new = (source / relative).read_bytes()
        old = (target / relative).read_bytes() if relative in existing else None
        if new != old:
            _copy_file(source / relative, target / relative)


def _without_frontmatter(text: str) -> str:
    """Return a Markdown text without its `---` frontmatter."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[end + 4 :].lstrip("\n")
    return text


def _one_level_down(text: str) -> str:
    """Return a Markdown text with each heading one level lower (`#` becomes `##`)."""
    return "\n".join(f"#{line}" if line.startswith("#") else line for line in _split_lines(text))


def agents_text(root: Path) -> str:
    """Return AGENTS.md for a test writer that is not Claude: the same rules in one file.

    It holds CLAUDE.md, every rules file and /write-tests of the project, under a short head.
    Codex, Antigravity and Copilot read AGENTS.md.
    """
    head = [
        "# AGENTS.md",
        "",
        "You write the tests of one milestone of this project. This folder holds the spec, the",
        "design, the plan, the rules, the tool configs and tests/. It holds no src/ and no",
        ".git, on purpose: the tests come from the spec and the design, not from the code.",
        "",
        "- Put every import at the top of a test file.",
        "- A ModuleNotFoundError for a module that the Owner entry of the milestone names is a",
        "  valid failure: that code does not exist yet.",
        "- Write and change files with your file tools, not through the shell.",
        "- Commit nothing. The runner copies tests/ back to the project and checks the tests.",
        "",
        "The rules below are the project's CLAUDE.md, its rules files and its skill /write-tests.",
    ]
    parts = ["\n".join(head)]
    sources = [root / "CLAUDE.md", *sorted((root / ".claude" / "rules").glob("*.md"))]
    sources.append(root / ".claude" / "skills" / "write-tests" / "SKILL.md")
    for source in (path for path in sources if path.is_file()):
        title = source.relative_to(root).as_posix()
        body = _without_frontmatter(source.read_text(encoding="utf-8-sig")).strip()
        parts.append(f"## {title}\n\n{_one_level_down(body)}")
    return "\n\n".join(parts) + "\n"


def make_test_folder(root: Path, writer: Writer) -> Path:
    """Make the folder of a test session outside the project: no src/ and no .git.

    It holds the docs, the scripts that check the tests, the tool configs, tests/ and the files
    that the writer reads: for Claude its CLAUDE.md, rules, settings and /write-tests, for the
    others one AGENTS.md. The caller deletes the folder.

    Returns:
        The path of the new folder.
    """
    folder = new_folder("sherpa-tests-")
    for name in FOLDER_FILES:
        if (root / name).is_file():
            _copy_file(root / name, folder / name)
    mirror_folder(root / "tests", folder / "tests")
    if writer.name == WRITER_CLAUDE:
        for name in CLAUDE_FOLDER_FILES:
            if (root / name).is_file():
                _copy_file(root / name, folder / name)
        for name in CLAUDE_FOLDER_DIRS:
            mirror_folder(root / name, folder / name)
    else:
        (folder / "AGENTS.md").write_text(agents_text(root), encoding="utf-8", newline="\n")
    return folder


def copy_back(folder: Path, root: Path) -> None:
    """Copy tests/ of the folder back to the project, and the plan and the design if they changed.

    Only these files come back: a change to the spec, or to any other file, stays in the folder.
    """
    mirror_folder(folder / "tests", root / "tests")
    for name in COPIED_BACK_DOCS:
        source, target = folder / name, root / name
        if source.is_file() and source.read_bytes() != target.read_bytes():
            _copy_file(source, target)


# --- the runner's checks of new tests ------------------------------------------------------------


def changed_test_files(root: Path, reference: str) -> list[str]:
    """Return the files under tests/ that differ from a commit: changed, added or removed.

    Args:
        root: The repository root.
        reference: The commit to compare with: the base branch for a test session, HEAD for the
            review-tests session.
    """
    diff = _git(root, "diff", "--name-only", reference, "--", "tests")
    new = _git(root, "ls-files", "--others", "--exclude-standard", "--", "tests")
    return sorted({*_output_lines(diff.stdout), *_output_lines(new.stdout)})


def _is_test_file(name: str) -> bool:
    """Tell whether a path is a Python test file that a normal run collects (not tests/live/)."""
    parts = Path(name).parts
    return Path(name).name.startswith("test_") and name.endswith(".py") and LIVE_DIR not in parts


def owner_modules(block: Sequence[str]) -> list[str]:
    """Return the dotted modules that the Owner entry of a block names, such as `src.store`."""
    text = " ".join(block_entry(block, "Owner"))
    names = (Path(path.rstrip("/.,;:`")) for path in OWNER_PATH.findall(text))
    return sorted({".".join(name.with_suffix("").parts) for name in names if name.parts})


def owned(module: str, owners: Sequence[str]) -> bool:
    """Tell whether a module is an Owner module, a module in one, or a package that holds one."""
    return any(
        module == owner or module.startswith(f"{owner}.") or owner.startswith(f"{module}.")
        for owner in owners
    )


def read_failures(report: Path) -> list[Failure]:
    """Return why each test of a JUnit XML report failed or could not run.

    The type of an error comes from the last `E   <Type>: <message>` line of its text, or from
    the last `<path>:<line>: <Type>` line, where pytest also names the file that raised it.
    """
    failures: list[Failure] = []
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        for problem in [*case.iter("failure"), *case.iter("error")]:
            name = "::".join(filter(None, (case.get("classname"), case.get("name"))))
            failures.append(_failure(name, problem.get("message", ""), problem.text or ""))
    return failures


def _failure(test: str, message: str, text: str) -> Failure:
    """Build the Failure of one test from the message and the text of its report."""
    lines = _split_lines(text)
    fixture = MISSING_FIXTURE.search(f"{message}\n{text}")
    if fixture is not None:
        return Failure(test, "FixtureNotFound", f"fixture '{fixture[1]}' not found")
    raised = [match for match in map(RAISED_AT.match, lines) if match]
    errors = [match for match in map(EXCEPTION_LINE.match, lines) if match]
    kind = errors[-1][1] if errors else (raised[-1][2] if raised else "")
    detail = errors[-1][2] if errors else message
    if not kind and message.startswith("assert"):
        kind = VALID_FAILURE
    if kind in ("", "Failed") and DID_NOT_RAISE in message:
        kind = VALID_FAILURE
    where = raised[-1][1].replace("\\", "/") if raised else ""
    missing = MISSING_MODULE.search(detail) if kind in IMPORT_FAILURES else None
    module = next((name for name in missing.groups() if name), "") if missing else ""
    return Failure(test, kind or "Error", detail.strip(), where, module)


def failure_problem(failure: Failure, owners: Sequence[str]) -> str | None:
    """Return why a failure of a new test is not valid, or None when it is valid.

    Valid: a wrong value (an AssertionError, or `DID NOT RAISE` of pytest.raises), an error that
    the code in src/ raised, or a missing
    module, name or attribute of a module that the Owner entry names. Anything else is a fault
    of the test: a syntax error, a missing fixture, a NameError or a TypeError in the test, an
    import of a missing test helper.
    """
    if failure.kind == VALID_FAILURE or failure.raised_in.startswith("skills/"):
        return None
    if failure.module and owned(failure.module, owners):
        return None
    return f"{failure.test}: {failure.kind}: {failure.message}"


def _is_js_test_file(name: str) -> bool:
    """Tell whether a path is a JavaScript test file that `npm test` runs (not tests/live/)."""
    return name.endswith(JS_TEST_SUFFIX) and LIVE_DIR not in Path(name).parts


def _project_module(path: Path, root: Path) -> str:
    """Return the dotted name of a file of the project (`src/store.js` gives `src.store`), or ''."""
    try:
        relative = path.resolve().relative_to(root.resolve())
    except ValueError:
        return ""
    return ".".join(relative.with_suffix("").parts)


def _frame_file(url: str, root: Path) -> str:
    """Return the project path of a `file:///` URL of a stack trace, such as `src/store.js`."""
    path = Path(url2pathname(urlparse(url).path))
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return ""


def js_missing_module(message: str, test_file: str, root: Path) -> str:
    """Return the dotted name of the project file that a failed JavaScript import names, or ''.

    node names a missing file by its full path, and a missing export by the path of the import,
    which is relative to the test file. A package is not a file of the project.
    """
    found = JS_MISSING_FILE.search(message)
    if found is not None:
        return _project_module(Path(found[1]), root)
    export = JS_MISSING_EXPORT.search(message)
    if export is None or not export[1].startswith("."):
        return ""
    return _project_module((root / test_file).parent / export[1], root)


def js_failure(test: str, test_file: str, text: str, root: Path) -> Failure:
    """Build the Failure of a JavaScript test from the error that node printed for it.

    The type and the message come from the first `<Type>: <message>` line; the file that raised
    it is the first file of the project in the stack trace after that line.
    """
    lines = [line.strip() for line in _split_lines(text)]
    matches = ((i, JS_ERROR_LINE.match(line)) for i, line in enumerate(lines))
    found = next(((i, match) for i, match in matches if match), None)
    if found is None:
        return Failure(test, "Error", " ".join(line for line in lines if line)[:300])
    index, error = found
    frames = (JS_FRAME.search(line) for line in lines[index + 1 :])
    files = (_frame_file(frame[1], root) for frame in frames if frame)
    raised_in = next((name for name in files if name), "")
    module = js_missing_module(error[3], test_file, root)
    return Failure(test, error[1], error[3].strip(), raised_in, module)


def node_test_command() -> SuiteCommand:
    """Return how the runner runs JavaScript test files: `node --test`, which passes with 0."""
    return SuiteCommand((shutil.which("node") or "node", "--test"), frozenset({0}))


def pytest_command() -> SuiteCommand:
    """Return how the runner runs Python test files: pytest, which passes with 0 or no test."""
    args = (sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider")
    return SuiteCommand(args, frozenset({0, PYTEST_NO_TESTS}))


def js_file_failures(root: Path, test_file: str) -> list[Failure] | None:
    """Run one JavaScript test file with node's JUnit report; return why each test failed.

    A file that could not load (a missing module, a syntax error) is one test named after the
    file, with no reason in the report: node runs the file alone again, and its error output
    gives the reason. Returns None when node wrote no report.
    """
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "new-tests.xml"
        junit = ("--test-reporter=junit", f"--test-reporter-destination={report}")
        _run([*node_test_command().args, *junit, test_file], root)
        if not report.is_file():
            return None
        cases = list(ElementTree.parse(report).getroot().iter("testcase"))
    failures: list[Failure] = []
    for case in cases:
        name = case.get("name", "")
        for problem in case.iter("failure"):
            text, test = problem.text or "", f"{test_file}::{name}"
            whole_file = name.replace("\\", "/") == test_file
            if whole_file and problem.get("message", "") == NODE_LOAD_FAILED:
                alone = _run([node_test_command().args[0], test_file], root)
                text, test = "\n".join(_all_output(alone)), test_file
            failures.append(js_failure(test, test_file, text, root))
    return failures


def js_new_test_problems(root: Path, new: Sequence[str], owners: Sequence[str]) -> list[str]:
    """Run each new JavaScript test file; return each failure whose reason is not valid.

    The reasons are those of the Python tests: a wrong value, an error that src/ raised, or a
    missing file or export of a module that the Owner entry names.
    """
    problems: list[str] = []
    for test_file in new:
        failures = js_file_failures(root, test_file)
        if failures is None:
            problems.append(f"node did not run the new test file {test_file}.")
            continue
        found = (failure_problem(failure, owners) for failure in failures)
        problems += [problem for problem in found if problem is not None]
    return problems


def node_tool(root: Path, name: str) -> str:
    """Return the path of a tool that `npm install` put in node_modules/.bin.

    Raises:
        RunStoppedError: If it is not there: no session can install it.
    """
    found = shutil.which(name, path=str(root / "node_modules" / ".bin"))
    if found is None:
        raise _error(
            f"`{name}` is not installed in node_modules. Run `npm install`, then run again "
            "with --resume."
        )
    return found


def js_lint_problems(root: Path, changed: Sequence[str]) -> list[str]:
    """Run ESLint and Prettier on the JavaScript files under tests/ that the session changed.

    They run in the project, after the copy back, for a project with eslint.config.js. Neither
    one reads the code that a test imports, so the missing code is not an error, as mypy without
    the code is not. tsc runs in js_type_problems, which drops the errors of the missing code.
    """
    files = changed_js_files(root, changed)
    if not files or not (root / "eslint.config.js").is_file():
        return []
    return [
        *_tool_problem([node_tool(root, "eslint"), *files], root, "eslint tests"),
        *_tool_problem([node_tool(root, "prettier"), "--check", *files], root, "prettier"),
    ]


def changed_js_files(root: Path, changed: Sequence[str]) -> list[str]:
    """Return the JavaScript files of a list of changed files that still exist."""
    return [n for n in changed if n.endswith(JS_FILE_SUFFIXES) and (root / n).is_file()]


def js_type_problems(root: Path, changed: Sequence[str]) -> list[str]:
    """Run tsc in the project; return its errors in the changed JavaScript files (RUN-68).

    tsc checks the whole project with tsconfig.json, after the copy back. The code that a new
    test imports does not exist yet, so an error of a missing module or export does not count
    (TSC_MISSING_CODE), and neither does an error in another file.
    """
    files = set(changed_js_files(root, changed))
    if not files or not (root / "tsconfig.json").is_file():
        return []
    done = _run([node_tool(root, "tsc"), "--noEmit", "--pretty", "false"], root)
    kept = [line.strip() for line in _all_output(done) if tsc_error_counts(line, files)]
    return ["tsc failed on the tests:", *kept] if kept else []


def tsc_error_counts(line: str, files: set[str]) -> bool:
    """Tell whether a line of tsc is an error in one of the files, and not of the missing code."""
    match = TSC_ERROR.match(line.strip())
    if match is None:
        return False
    in_files = match["file"].replace("\\", "/") in files
    return in_files and match["code"] not in TSC_MISSING_CODE


def _tool_problem(command: Sequence[str], cwd: Path, title: str) -> list[str]:
    """Run a check tool; return its title and output when it fails, or no line when it passes."""
    done = _run(command, cwd)
    return [] if done.returncode == 0 else [f"{title} failed:", *_all_output(done)]


def lint_problems(folder: Path) -> list[str]:
    """Run ruff and mypy on tests/ in the folder without the code (a project with ruff.toml).

    mypy finds no module of the code there, so a test that imports the code is not an error.
    """
    if not (folder / "ruff.toml").is_file() or not (folder / "tests").is_dir():
        return []
    tool = [sys.executable, "-m"]
    return [
        *_tool_problem([*tool, "ruff", "check", "tests"], folder, "ruff check tests"),
        *_tool_problem([*tool, "ruff", "format", "--check", "tests"], folder, "ruff format"),
        *_tool_problem([*tool, "mypy", "tests", *MYPY_TEST_OPTIONS], folder, "mypy tests"),
    ]


def new_test_problems(root: Path, new: Sequence[str], owners: Sequence[str]) -> list[str]:
    """Run the new test files with --junitxml; return each failure whose reason is not valid."""
    if not new:
        return []
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "new-tests.xml"
        done = _run([*pytest_command().args, f"--junitxml={report}", *new], root)
        if not report.is_file():
            return ["pytest did not run the new tests:", *_all_output(done)[-TAIL_LINES:]]
        failures = read_failures(report)
    problems = (failure_problem(failure, owners) for failure in failures)
    return [problem for problem in problems if problem is not None]


def old_test_problems(root: Path, new: Sequence[str], reference: str) -> list[str]:
    """Run every older test file, Python and JavaScript; return the end of the output of a fail.

    When one fails, the runner runs the older test files of its language again on the reference
    commit, the one before the writer's change (RUN-23). If one fails there too, the failure is
    older than the milestone, and neither the writer nor the build is to blame: the run stops.

    Raises:
        RunStoppedError: If an older test fails on the reference commit too.
    """
    every = [path.relative_to(root).as_posix() for path in (root / "tests").rglob("*")]
    old = sorted(name for name in every if name not in new)
    python = [name for name in old if _is_test_file(name)]
    check = check_module(root)
    untimed = pytest_command()
    groups = (
        (replace(untimed, args=(*untimed.args, *check.untimed_pass())), python),
        (node_test_command(), [name for name in old if _is_js_test_file(name)]),
    )
    problems: list[str] = []
    for command, files in groups:
        problems += _old_files_problems(root, command, files, reference)
    if python and not problems:
        check.run_timed(python)  # a timed test that fails is a warning, for docs/bugs.md (RUN-54)
    return problems


@cache
def check_module(root: Path) -> ModuleType:
    """Import the project's scripts/check.py: the runner takes the passes of pytest from it.

    So the two passes of RUN-54 (`-m "not timed"`, then `-m timed`) stay the same in both, and
    so do the processes of the untimed pass (RUN-31).
    """
    spec = importlib.util.spec_from_file_location("sherpa_check", root / "scripts" / "check.py")
    if spec is None or spec.loader is None:
        raise _error("scripts/check.py is missing. The runner takes the passes of pytest from it.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _old_files_problems(
    root: Path, command: SuiteCommand, files: Sequence[str], reference: str
) -> list[str]:
    """Run the older test files of one language; return the end of the output when one fails.

    Raises:
        RunStoppedError: If one fails on the reference commit too (old_test_problems).
    """
    if not files:
        return []
    done = _run([*command.args, *files], root)
    if done.returncode in command.passed:
        return []
    before = failure_before(root, reference, command, files)
    if before:
        raise RunStoppedError(
            f"ERROR: an older test fails on {reference} too, before this milestone changed "
            "anything: a failure from before. Plan a fix milestone for it with /write-plan, "
            "commit, and run again with --resume.",
            before,
        )
    return [
        "An older test fails, and every older test must pass:",
        *_all_output(done)[-TAIL_LINES:],
    ]


def failure_before(
    root: Path, reference: str, command: SuiteCommand, old: Sequence[str]
) -> list[str]:
    """Run the older test files in a worktree of the reference commit; return a failure's output.

    Returns no line when they pass there, or when none of them exists there.
    """
    folder = add_worktree(root, reference)
    try:
        there = [name for name in old if (folder / name).is_file()]
        if not there:
            return []
        done = _run([*command.args, *there], folder)
    finally:
        _git(root, "worktree", "remove", "--force", str(folder))
        shutil.rmtree(folder.parent, ignore_errors=True)
        _git(root, "worktree", "prune")
    if done.returncode in command.passed:
        return []
    return _all_output(done)[-TAIL_LINES:]


def written_tests_problems(check: TestsCheck) -> list[str]:
    """Return the problems of the tests that a writer session left, after the copy back.

    The runner judges a test session only by these checks, never by the exit code of the
    writer: ruff and mypy on tests/ in the folder, ESLint, Prettier and tsc on the JavaScript
    files of tests/ that changed (RUN-68), then in the project each new test file with the
    reason of each failure, and each older test file, which must pass (RUN-30: Python and
    JavaScript).
    """
    root = check.root
    changed = changed_test_files(root, check.reference)
    if check.needs_tests and not changed:
        return ["The test session wrote no test: tests/ is the same as before."]
    there = [name for name in changed if (root / name).is_file()]
    new = [name for name in there if _is_test_file(name)]
    new_js = [name for name in there if _is_js_test_file(name)]
    return [
        *lint_problems(check.folder),
        *js_lint_problems(root, there),
        *js_type_problems(root, there),
        *new_test_problems(root, new, check.owners),
        *js_new_test_problems(root, new_js, check.owners),
        *old_test_problems(root, [*new, *new_js], check.reference),
    ]


# --- arguments, environment and git --------------------------------------------------------------


def parse_args(argv: Sequence[str] | None = None) -> Options:
    """Read the command line.

    Args:
        argv: The arguments; None means sys.argv.

    Returns:
        The options. Without --start and --end the whole table is run.
    """
    parser = argparse.ArgumentParser(
        description="Run the milestones of docs/plan.md, one claude session each."
    )
    parser.add_argument(
        "--start", type=int, default=None, help="first milestone number (default: the first row)"
    )
    parser.add_argument(
        "--end", type=int, default=None, help="last milestone number (default: the last row)"
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help=f"extra tries of a milestone that did not finish (default: {DEFAULT_RETRIES})",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="start on a dirty git tree: the first milestone continues the changes it left",
    )
    parser.add_argument(
        "--timeout-minutes",
        type=int,
        default=DEFAULT_TIMEOUT_MINUTES,
        help=f"longest time of one claude session (default: {DEFAULT_TIMEOUT_MINUTES})",
    )
    parser.add_argument(
        "--no-auto-decide",
        action="store_true",
        help="stop at a question or a human test, as before: no session of the decider answers",
    )
    add_chat_options(parser)
    args = parser.parse_args(argv)
    check_options(parser, args)
    return Options(
        start=args.start,
        end=args.end,
        retries=args.retries,
        resume=args.resume,
        timeout_minutes=args.timeout_minutes,
        tests_only=milestone_number(parser, args.tests_only),
        review_only=milestone_number(parser, args.review_only),
        review_findings=args.review_findings,
        test_writer=args.test_writer,
        auto_decide=not args.no_auto_decide,
    )


def check_options(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """Refuse options that do not go together; argparse prints the message and exits with 2."""
    if args.retries < 0:
        parser.error("--retries must be 0 or more.")
    if args.timeout_minutes < 1:
        parser.error("--timeout-minutes must be 1 or more.")
    one = args.tests_only or args.review_only
    if one is not None and (args.start is not None or args.end is not None or args.resume):
        parser.error("--tests-only and --review-only take no --start, --end or --resume.")
    if args.review_findings and args.tests_only is None:
        parser.error("--review-findings needs --tests-only.")


def add_chat_options(parser: argparse.ArgumentParser) -> None:
    """Add the options of one step in chat (docs/workflow.md, Execute), and the test writer."""
    steps = parser.add_mutually_exclusive_group()
    steps.add_argument(
        "--tests-only",
        metavar="M<n>",
        help="run only the test session of the milestone, in the current branch",
    )
    steps.add_argument(
        "--review-only",
        metavar="M<n>",
        help="run only the review of the milestone, in a worktree of HEAD",
    )
    parser.add_argument(
        "--review-findings",
        action="store_true",
        help="with --tests-only: repair the findings about tests of the last --review-only",
    )
    parser.add_argument(
        "--test-writer",
        default="",
        choices=["", *TEST_WRITERS],
        help=f"the AI that writes the tests (default: {WRITER_FILE}, else claude)",
    )


def milestone_number(parser: argparse.ArgumentParser, value: str | None) -> int | None:
    """Return the number of a milestone given as M<n> or <n>, or None when it was not given."""
    if value is None:
        return None
    match = re.fullmatch(r"[Mm]?(\d+)", value.strip())
    if match is None:
        parser.error(f"'{value}' is not a milestone such as M3.")
    return int(match[1])


def in_project_env(prefix: str) -> bool:
    """Tell whether a Python prefix (sys.prefix) is the project's conda environment."""
    return Path(prefix).name.lower() == ENV_NAME.lower()


def missing_ignore_entries(existing: Sequence[str]) -> list[str]:
    """Return the entries of IGNORE_ENTRIES that are not a line of .gitignore (case-insensitive)."""
    known = {line.lower() for line in existing}
    return [entry for entry in IGNORE_ENTRIES if entry.lower() not in known]


def add_ignore_entries(gitignore: Path) -> bool:
    """Append the missing entries to .gitignore.

    Args:
        gitignore: The path of .gitignore.

    Returns:
        True when it had to add a line.
    """
    text = gitignore.read_text(encoding="utf-8-sig") if gitignore.exists() else ""
    missing = missing_ignore_entries(_split_lines(text))
    if not missing:
        return False
    # Start on a new line, so the first entry does not join a last line without a line end.
    start = "\n" if text and not text.endswith(("\n", "\r")) else ""
    with gitignore.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(start + "\n".join(missing) + "\n")
    return True


@dataclass(frozen=True)
class Bounded:
    """What a command run with a time limit gave: its output, its exit code, and if it was cut off.

    stderr is empty when the command wrote its errors into stdout.
    """

    stdout: str
    stderr: str
    returncode: int
    timed_out: bool = False


def stop_tree(process: subprocess.Popen[str]) -> None:
    """Stop a process and every process that it started.

    On Windows, killing the process alone leaves its children, which hold its output open, so a
    read of the output waits until they end (the M30 session of a real run went on for 139
    minutes after its limit of 90). taskkill /T stops the whole tree.
    """
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
        subprocess.run(
            [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(process.pid, 9)
        except OSError:
            process.kill()


def run_bounded(launch: Launch, timeout: float, *, merge: bool = False) -> Bounded:
    """Run a command with a time limit, and stop it with every process it started at the limit.

    Args:
        launch: The command, its folder, the text on its standard input and its environment.
        timeout: The seconds after which the runner stops the command and its children.
        merge: True writes its standard error into its standard output.

    Returns:
        The output, the exit code (TIMEOUT_EXIT_CODE when it was cut off) and timed_out.

    Raises:
        OSError: If the program cannot start.
    """
    # On POSIX the command gets its own process group, so that stop_tree reaches its children;
    # Windows ignores start_new_session, and taskkill /T follows the tree there.
    process = subprocess.Popen(
        launch.command,
        cwd=launch.folder,
        env=launch.environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if merge else subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    try:
        out, err = process.communicate(launch.stdin, timeout=timeout)
    except KeyboardInterrupt:
        stop_tree(process)  # Ctrl+C stops the session with the runner
        raise
    except subprocess.TimeoutExpired:
        stop_tree(process)
        try:
            out, err = process.communicate(timeout=KILL_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        return Bounded(out or "", err or "", TIMEOUT_EXIT_CODE, timed_out=True)
    return Bounded(out or "", err or "", process.returncode)


def _run(
    args: Sequence[str], cwd: Path, environment: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command in the repository and return its result, or stop the run if it cannot start.

    The command gets no input, so it cannot take the answer that the user types for a human test.
    environment None means the environment of the runner. A command that runs over
    CHECK_TIMEOUT_SECONDS, such as a test that hangs, is stopped with its children, and the run
    stops.
    """
    try:
        done = run_bounded(Launch(list(args), cwd, "", environment), CHECK_TIMEOUT_SECONDS)
    except OSError as exc:
        raise _error(f"`{args[0]}` could not run: {exc}") from exc
    if done.timed_out:
        minutes = CHECK_TIMEOUT_SECONDS // 60
        raise _error(f"`{' '.join(args)}` ran over {minutes} minutes and was stopped.")
    return subprocess.CompletedProcess(list(args), done.returncode, done.stdout, done.stderr)


def _error(message: str) -> RunStoppedError:
    """Build the stop for a plain error: "ERROR: <message>" in red."""
    return RunStoppedError(f"ERROR: {message}")


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in the repository and return its result."""
    return _run(["git", *args], root)


def _all_output(done: subprocess.CompletedProcess[str]) -> list[str]:
    """Return the lines that a finished command printed: standard output, then standard error."""
    return _output_lines((done.stdout + done.stderr).strip())


def _git_must(root: Path, *args: str) -> str:
    """Run git and return its output; stop the run, with the output of git, if it fails."""
    done = _git(root, *args)
    if done.returncode != 0:
        raise RunStoppedError(f"ERROR: `git {' '.join(args)}` failed:", _all_output(done))
    return done.stdout.strip()


def git_is_clean(root: Path) -> bool:
    """Tell whether `git status --porcelain` succeeds and lists nothing."""
    done = _git(root, "status", "--porcelain")
    return done.returncode == 0 and not done.stdout.strip()


def git_has_upstream(root: Path, branch: str) -> bool:
    """Tell whether the branch has an upstream, so that git push works."""
    done = _git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", branch + "@{u}")
    return done.returncode == 0


def git_hook_is_on(root: Path) -> bool:
    """Tell whether git runs this project's pre-commit hook (core.hooksPath is .githooks)."""
    done = _git(root, "config", "--get", "core.hooksPath")
    return done.returncode == 0 and done.stdout.strip().rstrip("/") == HOOKS_PATH


def git_head(root: Path) -> str:
    """Return the ID of the commit that HEAD points to."""
    return _git(root, "rev-parse", "HEAD").stdout.strip()


def git_branch(root: Path) -> str:
    """Return the name of the branch that HEAD is on; "" when HEAD is on no branch."""
    done = _git(root, "symbolic-ref", "--short", "-q", "HEAD")
    return done.stdout.strip() if done.returncode == 0 else ""


def branch_name(milestone_id: int) -> str:
    """Return the name of the branch of a milestone: milestone/M<n>."""
    return f"{BRANCH_PREFIX}{milestone_id}"


def branch_exists(root: Path, branch: str) -> bool:
    """Tell whether the repository has a local branch with this name."""
    return _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def base_branch(root: Path) -> str:
    """Return the base branch of the run: the branch where the run starts.

    When HEAD is on a milestone branch, an earlier run stopped there. The base branch is then the
    one that the earlier run recorded in the git setting `branch.<milestone branch>.base`.

    Raises:
        RunStoppedError: If HEAD is on no branch, or the milestone branch has no recorded base.
    """
    current = git_branch(root)
    if not current:
        raise _error("HEAD is on no branch. Check out the branch that the milestones go to.")
    if MILESTONE_BRANCH.fullmatch(current) is None:
        return current
    base = _git(root, "config", "--get", f"branch.{current}.base").stdout.strip()
    if not base:
        raise _error(
            f"HEAD is on {current}, and git does not know its base branch. "
            "Check out the branch that the milestones go to, then run again."
        )
    return base


def base_plan_lines(root: Path, base: str) -> list[str]:
    """Return the lines of docs/plan.md as the base branch has it committed.

    On a milestone branch the build session deletes the milestone's row, so the working tree does
    not say which milestone comes next.

    Raises:
        RunStoppedError: If the base branch has no docs/plan.md.
    """
    done = _git(root, "show", f"{base}:{PLAN_PATH}")
    if done.returncode != 0:
        raise _error(f"{PLAN_PATH} is not committed on the branch {base}. Commit the plan first.")
    return _split_lines(done.stdout.removeprefix(BYTE_ORDER_MARK))


def commits_ahead(root: Path, base: str, branch: str) -> int:
    """Return how many commits the branch has that the base branch does not have."""
    return int(_git_must(root, "rev-list", "--count", f"{base}..{branch}") or "0")


def last_subject(root: Path, branch: str) -> str:
    """Return the first line of the message of the last commit of the branch."""
    return _git_must(root, "log", "-1", "--format=%s", branch)


def locked_problem(root: Path, base: str) -> str | None:
    """Return why a milestone does not count: the spec differs from `base`.

    Args:
        root: The repository root.
        base: The base branch of the run.

    Returns:
        The reason with the changed files (committed, uncommitted or new), or None.
    """
    diff = _git(root, "diff", "--name-only", base, "--", *LOCKED_PATHS)
    new = _git(root, "ls-files", "--others", "--exclude-standard", "--", *LOCKED_PATHS)
    if diff.returncode != 0 or new.returncode != 0:
        return "git could not compare the spec with the base branch."
    changed = sorted({*_output_lines(diff.stdout), *_output_lines(new.stdout)})
    if changed:
        return f"{SPEC_REFUSED}: {', '.join(changed)}."
    return None


def decision_rows(lines: Sequence[str]) -> dict[str, list[str]]:
    """Return the cells of each decision row of the design (`| DEC-NNN | Status | ... |`), by ID."""
    rows: dict[str, list[str]] = {}
    for line in lines:
        match = DECISION_ROW.match(line)
        if match is not None:
            rows[match[1]] = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return rows


def decision_status(cells: Sequence[str]) -> str:
    """Return the Status of a decision row in lower case, without backticks and asterisks."""
    if len(cells) <= DECISION_STATUS_CELL:
        return ""
    return cells[DECISION_STATUS_CELL].strip("`* ").lower()


def without_status(cells: Sequence[str]) -> list[str]:
    """Return the cells of a decision row without its Status."""
    return [cell for index, cell in enumerate(cells) if index != DECISION_STATUS_CELL]


def decision_kept(old: Sequence[str], new: Sequence[str]) -> bool:
    """Tell whether a session left one decision row as the rules allow (RUN-13).

    Only the user makes a decision Decided. So a row that is Decided on the base branch stays as
    it is, or changes only its Status to Superseded. A row that is Decided now was Decided, with
    the same cells, on the base branch. A missing row has no cells. The Status is compared by its
    word, so `Decided` in backticks is still Decided; the other cells by their text.
    """
    old_status, new_status = decision_status(old), decision_status(new)
    if old_status != DECIDED:
        return new_status != DECIDED
    return new_status in {DECIDED, SUPERSEDED} and without_status(new) == without_status(old)


def changed_decisions(before: Sequence[str], after: Sequence[str]) -> list[str]:
    """Return the ID of each decision row that a session changed against the rules, in order."""
    old, new = decision_rows(before), decision_rows(after)
    names = dict.fromkeys([*old, *new])
    return [name for name in names if not decision_kept(old.get(name, []), new.get(name, []))]


def decided_problem(root: Path, base: str) -> str | None:
    """Return why a milestone does not count: a Decided decision differs from `base` (RUN-13).

    Args:
        root: The repository root.
        base: The base branch of the run.

    Returns:
        The reason with the IDs of the changed decisions, or None.
    """
    done = _git(root, "show", f"{base}:{DESIGN_PATH}")
    before = _split_lines(done.stdout.removeprefix(BYTE_ORDER_MARK)) if done.returncode == 0 else []
    design = root / DESIGN_PATH
    after = _read_lines(design) if design.is_file() else []
    changed = changed_decisions(before, after)
    if not changed:
        return None
    return (
        f"a session changed what the user decided in {DESIGN_PATH}: {', '.join(changed)}. Put "
        f"each of these rows back as {base} has it. Only the user makes a decision Decided. To "
        "replace one, set its Status to Superseded, change nothing else in its row, and add a "
        "new DEC-NNN with the Status Proposed."
    )


def table_rows(lines: Sequence[str], title: str) -> list[str]:
    """Return the body rows of the first table under the heading `title`, each stripped.

    The heading may carry a number (`### 2.5 Libraries`). The header row and the separator row
    are left out. A missing heading or table gives no rows.
    """
    rows: list[str] = []
    inside = False
    for line in lines:
        heading = HEADING.match(line)
        if heading is not None:
            if inside:
                break
            inside = heading[1].lower() == title.lower()
            continue
        if inside and line.lstrip().startswith("|"):
            rows.append(line.strip())
        elif inside and rows:
            break
    return rows[2:]


def changed_tables(before: Sequence[str], after: Sequence[str]) -> list[str]:
    """Return the title of each approved table whose rows differ between two versions."""
    return [
        title for title in APPROVED_TABLES if table_rows(before, title) != table_rows(after, title)
    ]


def tables_problem(root: Path, base: str) -> str | None:
    """Return why a milestone does not count: a row of an approved table differs from `base`.

    A row of the tables Libraries and External services approves a library or a service, and
    only the user approves (USER-25). So no session adds, changes or deletes a row.

    Args:
        root: The repository root.
        base: The base branch of the run.

    Returns:
        The reason with the titles of the changed tables, or None.
    """
    done = _git(root, "show", f"{base}:{DESIGN_PATH}")
    before = _split_lines(done.stdout.removeprefix(BYTE_ORDER_MARK)) if done.returncode == 0 else []
    design = root / DESIGN_PATH
    after = _read_lines(design) if design.is_file() else []
    changed = changed_tables(before, after)
    if not changed:
        return None
    return (
        f"a session changed what the user approved in {DESIGN_PATH}: the table "
        f"{' and the table '.join(changed)}. Put each row back as {base} has it. A library or "
        "a service that the table does not name is a blocker."
    )


def check_range(first: int, last: int) -> None:
    """Refuse a range whose start is after its end.

    Args:
        first: The first milestone number.
        last: The last milestone number.

    Raises:
        RunStoppedError: If the range is refused.
    """
    problem = range_problem(first, last)
    if problem is not None:
        raise _error(problem)


def check_tools(paths: Paths) -> None:
    """Check what a session needs: the conda environment, the settings file and the commit hook.

    Raises:
        RunStoppedError: If the conda env is wrong, the settings file is missing, or the commit
            hook is off.
    """
    if not in_project_env(sys.prefix):
        raise _error(
            f"Python runs from '{sys.prefix}', not from the conda env '{ENV_NAME}'. "
            f"Run 'conda activate {ENV_NAME}' first."
        )
    if not paths.settings.is_file():
        raise _error(
            f"{SETTINGS_FILE} is missing. Its rules guard a session that runs with "
            "permission prompts off, so the run does not start without it."
        )
    if not git_hook_is_on(paths.root):
        raise _error(
            "The pre-commit hook is off, so a commit would not run the checks. "
            f"Turn it on with: git config core.hooksPath {HOOKS_PATH}"
        )


def check_git(paths: Paths, base: str, allow_dirty: bool) -> None:
    """Check git before the first milestone: a clean tree, an upstream, the ignored log folder.

    Raises:
        RunStoppedError: If git is not clean (unless allow_dirty), the base branch has no
            upstream, or .gitignore had to be changed.
    """
    if not allow_dirty and not git_is_clean(paths.root):
        raise _error(
            "git status is not clean. Commit or stash your changes first, "
            "or run with --resume to continue the changes a failed milestone left."
        )
    if not git_has_upstream(paths.root, base):
        raise _error(
            f"The branch {base} has no upstream, so git push cannot work. "
            f"Set one with: git push -u origin {base}"
        )
    if add_ignore_entries(paths.gitignore):
        raise _error(
            f".gitignore was missing {', '.join(IGNORE_ENTRIES)}; the lines are added now. "
            "Commit .gitignore, then run again."
        )


def environment_folders(prefix: Path) -> list[Path]:
    """Return the folders of a conda environment that `conda activate` puts first on the PATH."""
    if sys.platform != "win32":
        return [prefix / "bin"]
    library = prefix / "Library"
    return [
        prefix,
        library / "mingw-w64" / "bin",
        library / "usr" / "bin",
        library / "bin",
        prefix / "Scripts",
        prefix / "bin",
    ]


def session_environment() -> dict[str, str]:
    """Return the environment of each session: the folders of this conda environment come first.

    So a session, and the shells of a test writer, find the Python, the tools and the packages
    of the project's environment, also when the terminal that started the runner did not
    activate it. SHERPA_CALLER tells check.py that the runner called it (RUN-53).
    """
    folders = [str(folder) for folder in environment_folders(Path(sys.prefix))]
    path = os.pathsep.join([*folders, os.environ.get("PATH", "")])
    runner = {RUNNER_VARIABLE: str(os.getpid()), CALLER_VARIABLE: CALLER_RUNNER}
    inherited = {name: value for name, value in os.environ.items() if name != RUN_VARIABLE}
    return {**inherited, "PATH": path, **runner}


def check_session_python(environment: dict[str, str]) -> None:
    """Check that `python` on the PATH of a session is the Python of this environment.

    Raises:
        RunStoppedError: If `python` is not found, or it runs from another environment.
    """
    python = shutil.which("python", path=environment["PATH"])
    found = ""
    if python is not None:
        done = _run([python, "-c", "import sys; print(sys.prefix)"], Path.cwd(), environment)
        found = done.stdout.strip()
    if not found or Path(found).resolve() != Path(sys.prefix).resolve():
        raise _error(
            f"`python` on the PATH of a session runs from '{found or 'nowhere'}', not from the "
            f"conda env '{ENV_NAME}' ({sys.prefix}). Activate the environment, then run again."
        )


def check_writer(root: Path, writer: Writer, environment: dict[str, str]) -> None:
    """Send one short prompt to a test writer that is not Claude, before the first milestone.

    A missing sign-in, a missing program or an unknown model stops the run here, not in the
    first test session. The answer must hold the word "ok": the exit code alone proves nothing.

    Raises:
        RunStoppedError: If the writer did not answer with "ok".
    """
    if writer.name == WRITER_CLAUDE:
        return
    row = Row(0, "start check", "", "", "open")
    command, stdin = writer_command(writer, row, SESSION_TEST, START_CHECK_PROMPT)
    with tempfile.TemporaryDirectory() as folder:
        run = _claude_process(
            Launch(command, Path(folder), stdin, environment), START_CHECK_SECONDS
        )
    if "ok" not in " ".join(run.lines).lower():
        raise RunStoppedError(
            f"ERROR: the test writer {writer.name} did not answer the start check. "
            f"Sign in once ({WRITER_SIGN_IN[writer.name]}), check the model in {WRITER_FILE}, "
            "or choose another writer with --test-writer:",
            [" ".join(command[:2]), *run.lines[-TAIL_LINES:]],
        )


def check_consistency(root: Path) -> None:
    """Run `python scripts/spec_coverage.py --consistency`: the IDs of the three documents agree.

    Raises:
        RunStoppedError: If the script finds a problem. The stop shows the output of the script.
    """
    script = root / "scripts" / "spec_coverage.py"
    done = _run([sys.executable, str(script), "--consistency"], root)
    if done.returncode != 0:
        raise RunStoppedError(
            "ERROR: python scripts/spec_coverage.py --consistency failed. Correct the spec, the "
            "design or the plan, commit, then run again:",
            _all_output(done),
        )


def base_lines(root: Path, base: str, path: str) -> list[str]:
    """Return the lines of a file as the base branch has it committed, or none when it has none."""
    done = _git(root, "show", f"{base}:{path}")
    return _split_lines(done.stdout.removeprefix(BYTE_ORDER_MARK)) if done.returncode == 0 else []


def library_names(rows: Sequence[str]) -> tuple[list[str], list[str]]:
    """Return the install names of the table Libraries, and each row that names none.

    An install name is in backticks in the first cell (`fastapi`), and a cell may hold more than
    one. Extras and versions are cut: `uvicorn[standard]==0.30` gives uvicorn.
    """
    names: list[str] = []
    unnamed: list[str] = []
    for row in rows:
        cell = row.strip("|").split("|")[0].strip()
        found = [INSTALL_NAME_END.split(name.strip())[0] for name in BACKTICKED.findall(cell)]
        names += [name for name in found if name]
        if not any(found) and cell.strip("-: "):
            unnamed.append(cell)
    return names, unnamed


def is_installed(root: Path, name: str) -> bool:
    """Tell whether a package is installed in node_modules or in this conda environment."""
    if (root / "node_modules" / name / "package.json").is_file():
        return True
    if name.startswith("@") or "/" in name:
        return False  # a package of npm, not in node_modules
    try:
        metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return False
    return True


def install_command(root: Path, name: str) -> str:
    """Return the command that installs a missing package, by the stack of the project."""
    python = f"`pip install {name}`, then pin it in requirements.txt"
    npm = f"`npm install --save-dev --save-exact {name}`"
    if name.startswith("@") or not (root / "ruff.toml").is_file():
        return npm
    return f"{python}, or {npm}" if (root / "package.json").is_file() else python


def check_libraries(root: Path, design: Sequence[str]) -> list[str]:
    """Check that each library of the table Libraries of the design is installed (RUN-47).

    Returns:
        A warning for each row that names no install name in backticks: it cannot be checked.

    Raises:
        RunStoppedError: If a library is not installed, with the command that installs it.
    """
    names, unnamed = library_names(table_rows(design, LIBRARIES_TABLE))
    missing = [name for name in names if not is_installed(root, name)]
    if missing:
        raise RunStoppedError(
            f"ERROR: the table Libraries of {DESIGN_PATH} names a library that is not installed. "
            "A session cannot install it. Install each one, then run again:",
            [f"{name}: {install_command(root, name)}" for name in missing],
        )
    return [
        f"WARNING: the row '{cell}' of the table Libraries of {DESIGN_PATH} names no install name "
        "in backticks, so the runner cannot make sure that it is installed."
        for cell in unnamed
    ]


def browsers_to_start(design: Sequence[str]) -> list[str]:
    """Return the browsers that the design names, or Chromium when it names none."""
    text = "\n".join(design).lower()
    named = [browser for browser in BROWSERS if re.search(rf"\b{browser}\b", text)]
    return named or [BROWSERS[0]]


def browser_problem(root: Path, command: Sequence[str], install: str) -> str | None:
    """Start one browser headless with a command; return what to do when it does not start."""
    try:
        done = run_bounded(Launch(list(command), root, ""), BROWSER_START_SECONDS, merge=True)
    except OSError as exc:
        return f"{command[0]} could not run: {exc}"
    if done.returncode == 0:
        return None
    lines = _output_lines(done.stdout)
    why = "it did not start in time" if done.timed_out else (lines[-1] if lines else "no output")
    return f"{why}. Install it: `{install}`"


def check_browsers(root: Path, design: Sequence[str]) -> None:
    """Start each browser of the design one time, headless, when Playwright is in the table.

    In a real run, a missing WebKit made a test wait for 27 minutes (RUN-47).

    Raises:
        RunStoppedError: If a browser does not start, with its `playwright install` command.
    """
    names, _ = library_names(table_rows(design, LIBRARIES_TABLE))
    python = any(name in PLAYWRIGHT_PYTHON for name in names)
    node = PLAYWRIGHT_NODE in names
    problems: list[str] = []
    for browser in browsers_to_start(design) if python or node else []:
        if python:
            command = [sys.executable, "-c", PYTHON_BROWSER_START, browser]
            problem = browser_problem(root, command, f"python -m playwright install {browser}")
            problems += [f"{browser} (Python): {problem}"] if problem else []
        if node:
            command = [shutil.which("node") or "node", "-e", NODE_BROWSER_START, browser]
            problem = browser_problem(root, command, f"npx playwright install {browser}")
            problems += [f"{browser} (Node.js): {problem}"] if problem else []
    if problems:
        raise RunStoppedError(
            "ERROR: a browser of the ui tests does not start. Install it, then run again:",
            problems,
        )


def check_base_branch(paths: Paths, base: str) -> None:
    """Run `python scripts/check.py` on the base branch: a failure there stops the run (RUN-47).

    The tests run only when the hash of .claude/logs/tested.txt does not match, so the usual
    cost is the static checks. The check runs only when HEAD is on the base branch and the tree is
    clean: with --resume on a milestone branch or on a dirty tree, the tree is not the base branch.

    Raises:
        RunStoppedError: If a check fails. The stop shows the output of check.py.
    """
    root = paths.root
    if git_branch(root) != base or not git_is_clean(root):
        return
    environment = {**os.environ, CALLER_VARIABLE: CALLER_RUNNER}
    done = _run([sys.executable, str(root / "scripts" / "check.py")], root, environment)
    if done.returncode != 0:
        raise RunStoppedError(
            f"ERROR: python scripts/check.py fails on the base branch {base}, before a milestone "
            "changed anything. Plan a fix milestone with /write-plan, commit, then run again:",
            [*_output_lines(done.stdout), *_output_lines(done.stderr)][-TAIL_LINES:],
        )


def check_installs(paths: Paths, base: str) -> list[str]:
    """Run the three start checks of RUN-47: the libraries, the browsers and the base branch.

    In a real run of an older runner, installs caused 5 of the 6 blocks.

    Returns:
        The warnings of the libraries check.

    Raises:
        RunStoppedError: If a library is missing, a browser does not start, or the checks fail on
            the base branch.
    """
    design = base_lines(paths.root, base, DESIGN_PATH)
    warnings = check_libraries(paths.root, design)
    check_browsers(paths.root, design)
    check_base_branch(paths, base)
    return warnings


def preflight(paths: Paths, base: str, allow_dirty: bool) -> list[str]:
    """Check the environment before the first milestone; allow_dirty (--resume) skips the git check.

    Args:
        paths: The repository files.
        base: The base branch of the run. It must have an upstream.
        allow_dirty: True when the first milestone may start on a tree with uncommitted changes.

    Returns:
        The warnings to print. The run starts with them.

    Raises:
        RunStoppedError: If a check of check_tools, check_git, check_consistency or
            check_installs fails.
    """
    check_tools(paths)
    check_git(paths, base, allow_dirty)
    check_consistency(paths.root)
    return [*check_installs(paths, base), *power_warnings(paths.root)]


def power_warnings(root: Path) -> list[str]:
    """Return the warning of a machine on battery, from scripts/check.py (RUN-55), or none."""
    return [BATTERY_WARNING] if check_module(root).power_source() == "battery" else []


def keep_awake(on: bool) -> None:
    """Keep the machine awake while the runner runs the milestones, on Windows (RUN-55).

    The flag holds while this thread lives, so Windows ends it also after a crash.
    """
    if sys.platform == "win32":
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


# --- time and display ----------------------------------------------------------------------------


def format_duration(seconds: float) -> str:
    """Return mm:ss, or h:mm:ss from one hour on (the seconds are cut, not rounded)."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def percent(done: int, total: int) -> int:
    """Return 100 * done / total, rounded (0 when total is 0)."""
    return round(100 * done / total) if total > 0 else 0


def outcome_color(outcome: str) -> str:
    """Return green for done, yellow for blocked and running, red for failed."""
    return {OUTCOME_DONE: "green", OUTCOME_BLOCKED: "yellow", OUTCOME_RUNNING: "yellow"}.get(
        outcome, "red"
    )


def result_cells(result: Result) -> tuple[str, ...]:
    """Return the cells of the table row of a finished milestone."""
    return (
        f"M{result.id}",
        result.title,
        result.model,
        result.effort,
        format_duration(result.seconds),
        str(result.decisions),
        str(result.findings),
        result.outcome,
    )


def step_cells(steps: Steps, outcome: str) -> list[tuple[str, ...]]:
    """Return the cells of the five step lines of a milestone: name, time and state.

    The last step that started has the outcome of the milestone (running, failed or blocked),
    and its time goes on to now or to the stop. Each step before it is done: its time ends at
    the start of the next step that started, and a step that an earlier run did has no time.
    A step after it has `-` in Duration and in Result.
    """
    times = steps.times()
    starts = [(index, start) for index, start in enumerate(times) if start is not None]
    current = starts[-1][0] if starts else -1
    end = steps.stopped if steps.stopped is not None else steps.clock()
    cells: list[tuple[str, ...]] = []
    for index, name in enumerate(STEPS):
        duration, state = NOT_STARTED, NOT_STARTED
        if index <= current:
            state = OUTCOME_DONE if index < current else outcome
            start = times[index]
            until = next((later for step, later in starts if step > index), end)
            if start is not None:
                duration = format_duration(max(until - start, 0.0))
        cells.append(("", f"  {name}", "", "", duration, "", "", state))
    return cells


def step_color(state: str) -> str:
    """Return the color of a step line: grey for a step that did not start, else of its state."""
    return "grey" if state == NOT_STARTED else outcome_color(state)


def step_records(cells: Sequence[tuple[str, ...]]) -> list[tuple[tuple[str, ...], str]]:
    """Return each step line with the color of its state (the last cell)."""
    return [(line, step_color(line[-1])) for line in cells]


def running_cells(running: Running) -> tuple[str, ...]:
    """Return the cells of the table row of the milestone that runs now (Result: running/retry)."""
    row = running.row
    outcome = OUTCOME_RUNNING if running.attempt == 1 else f"retry {running.attempt - 1}"
    return (
        f"M{row.id}",
        row.title,
        row.model,
        row.effort,
        format_duration(running.watch.elapsed()),
        "-",
        "-",
        outcome,
    )


def fit_text(text: str, width: int) -> str:
    """Return the text cut to `width` characters, with "…" at the end when it was cut."""
    return text if len(text) <= width else text[: width - 1] + "…"


def column_widths(cells: Sequence[Sequence[str]], max_width: int) -> list[int]:
    """Return the width of each column; the Title column shrinks if the table is wider than max."""
    widths = [max(len(row[index]) for row in cells) for index in range(len(TABLE_HEADER))]
    excess = sum(widths) + 3 * len(widths) + 1 - max_width
    if excess > 0:
        title = widths[TITLE_COLUMN]
        widths[TITLE_COLUMN] = max(min(MIN_TITLE_WIDTH, title), title - excess)
    return widths


def border_line(widths: Sequence[int], left: str, middle: str, right: str) -> str:
    """Return a horizontal line of the table, e.g. "├───┼───┤"."""
    return left + middle.join("─" * (width + 2) for width in widths) + right


def row_line(cells: Sequence[str], widths: Sequence[int]) -> str:
    """Return one row of the table, each cell padded (or cut) to the width of its column."""
    padded = (fit_text(cell, width).ljust(width) for cell, width in zip(cells, widths, strict=True))
    return "│ " + " │ ".join(padded) + " │"


def planned_cells(row: Row) -> tuple[str, ...]:
    """Return the cells of the table row of a milestone that has not started."""
    return (f"M{row.id}", row.title, row.model, row.effort, "-", "-", "-", OUTCOME_PLANNED)


def planned_rows(state: RunState) -> list[Row]:
    """Return the rows of the range that neither finished nor run now, in table order."""
    started = {result.id for result in state.results}
    if state.running is not None:
        started.add(state.running.row.id)
    return [row for row in state.planned if row.id not in started]


def total_cells(state: RunState) -> tuple[str, ...]:
    """Return the cells of the Total row: the total time under Duration, `Total` to its left."""
    cells = [""] * len(TABLE_HEADER)
    cells[DURATION_COLUMN - 1] = "Total"
    cells[DURATION_COLUMN] = format_duration(state.stopwatch.elapsed())
    return tuple(cells)


def progress_line(state: RunState, inner_width: int) -> str:
    """Return the last line of the table: a bar over its width, then "71%  5/7".

    The bar counts only the milestones that finished with the outcome done.
    """
    done = state.done_count()
    right = f"{percent(done, state.total)}%  {done}/{state.total}"
    width = max(inner_width - 3 - len(right), 1)
    filled = round(width * done / state.total) if state.total > 0 else 0
    return "│ " + BAR_DONE * filled + BAR_OPEN * (width - filled) + " " + right + " │"


def table_lines(state: RunState, console: Console, max_width: int) -> list[str]:
    """Return the table of this run: the finished milestones, the running one, the planned ones.

    The milestone that runs now and each milestone that stopped have a line for each of their
    five steps under their row. The planned rows are very dark grey. Under them come a Total row
    with the total time, and a row with a progress bar.

    Args:
        state: The results so far, the milestone that runs now, the planned rows, the total timer
            and the total.
        console: Paints each row in the color of its outcome.
        max_width: The most characters of a line; a longer Title is cut.

    Returns:
        The lines of the table, from its top border to its bottom border.
    """
    records = []
    for result in state.results:
        records.append((result_cells(result), outcome_color(result.outcome)))
        records += step_records(result.steps)
    if state.running is not None:
        records.append((running_cells(state.running), outcome_color(OUTCOME_RUNNING)))
        records += step_records(step_cells(state.running.steps, OUTCOME_RUNNING))
    records += [(planned_cells(row), "grey") for row in planned_rows(state)]
    total = total_cells(state)
    widths = column_widths([TABLE_HEADER, total, *(cells for cells, _ in records)], max_width)
    inner_width = sum(width + 2 for width in widths) + len(widths) - 1
    return [
        border_line(widths, "┌", "┬", "┐"),
        row_line(TABLE_HEADER, widths),
        border_line(widths, "├", "┼", "┤"),
        *(console.paint(row_line(cells, widths), color) for cells, color in records),
        border_line(widths, "├", "┼", "┤"),
        row_line(total, widths),
        border_line(widths, "├", "┴", "┤"),
        progress_line(state, inner_width),
        "└" + "─" * inner_width + "┘",
    ]


def current_table(session: Session) -> list[str]:
    """Return the table of the run as it is now, at the width of the terminal."""
    max_width = shutil.get_terminal_size().columns - 1
    return table_lines(session.state, session.console, max_width)


def enable_ansi() -> bool:
    """Turn on ANSI colors in the console.

    Returns:
        True when colors work; False when output is not a terminal or Windows refuses.
    """
    if not sys.stdout.isatty():
        return False
    if sys.platform != "win32":
        return True
    stdout_handle, virtual_terminal = -11, 0x0004
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(stdout_handle)
        mode = ctypes.c_ulong()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | virtual_terminal))
    except (AttributeError, OSError):
        return False


def start_console() -> Console:
    """Switch standard output to UTF-8 and return a Console with colors if they work."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    return Console(use_color=enable_ansi())


# --- running a session ---------------------------------------------------------------------------


def _output_lines(text: str) -> list[str]:
    """Split the output of a run into lines, without the line ends at its end."""
    stripped = text.rstrip("\r\n")
    return _split_lines(stripped) if stripped else []


def found_program(command: Sequence[str], environment: dict[str, str]) -> list[str]:
    """Return the command with the full path of its program, found on the PATH of the session."""
    program = shutil.which(command[0], path=environment.get("PATH")) or command[0]
    return [program, *command[1:]]


def _claude_process(launch: Launch, timeout: float) -> ClaudeRun:
    """Run a session with its prompt on standard input; a run over `timeout` seconds is cut off.

    A writer that takes its prompt as an argument gets an empty standard input.
    """
    command = found_program(launch.command, launch.environment or {})
    try:
        done = run_bounded(replace(launch, command=command), timeout, merge=True)
    except OSError as exc:
        raise _error(f"`{command[0]}` could not run: {exc}") from exc
    if done.timed_out:
        # Not an error: running over the time limit is a verdict (failed), so it is retried.
        lines = [
            *_output_lines(done.stdout),
            f"[runner] the session was stopped after {timeout / 60:.0f} minutes.",
        ]
        return ClaudeRun(lines, TIMEOUT_EXIT_CODE, timed_out=True)
    return ClaudeRun(_output_lines(done.stdout), done.returncode)


def report_and_tokens(lines: Sequence[str]) -> tuple[list[str], Tokens | None]:
    """Return the lines of a run with its JSON result replaced by the report, and its tokens.

    claude -p --output-format json writes one JSON object of type `result`: its `result` is the
    report of the session. Its `modelUsage` counts the tokens of every model of the session, with
    its subagents (a review runs subagents); its `usage` counts less, and is read only when
    `modelUsage` is missing. The lines around the object (warnings on standard error) stay.
    Output with no such object stays as it is, with no tokens.
    """
    for index in range(len(lines) - 1, -1, -1):
        text = lines[index].strip()
        if not text.startswith("{"):
            continue
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("type") != "result":
            continue
        tokens = session_tokens(data)
        report = _output_lines(str(data.get("result") or ""))
        return [*lines[:index], *report, *lines[index + 1 :]], tokens
    return list(lines), None


@dataclass(frozen=True)
class SessionRecord:
    """One row of sessions.csv: which session ran, when it started, how long it took, its tokens.

    tokens None leaves the four cells of the tokens empty.
    """

    row: Row
    kind: str
    number: int
    started_at: str
    seconds: float
    tokens: Tokens | None

    def cells(self) -> list[str]:
        """Return the cells of the row, in the order of SESSIONS_HEADER."""
        tokens = self.tokens
        counts = (
            [str(tokens.input), str(tokens.cache_write), str(tokens.cache_read), str(tokens.output)]
            if tokens is not None
            else ["", "", "", ""]
        )
        row = self.row
        head = [f"M{row.id}", self.kind, str(self.number), row.model, row.effort, self.started_at]
        return [*head, f"{self.seconds:.1f}", *counts]


def session_tokens(result: dict[str, object]) -> Tokens:
    """Return the tokens of a JSON result: the sum of its modelUsage, else its usage."""
    models = result.get("modelUsage")
    if isinstance(models, dict) and models:
        counts = [0, 0, 0, 0]
        for model in models.values():
            if isinstance(model, dict):
                for index, key in enumerate(MODEL_USAGE_KEYS):
                    counts[index] += int(model.get(key) or 0)
        return Tokens(*counts)
    usage = result.get("usage")
    found = usage if isinstance(usage, dict) else {}
    return Tokens(*(int(found.get(key) or 0) for key in USAGE_KEYS))


def append_session(path: Path, record: SessionRecord) -> None:
    """Append the row of one session to sessions.csv; a new file gets the header first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(SESSIONS_HEADER)
        writer.writerow(record.cells())


def load_records(path: Path) -> Callable[..., None]:
    """Return the function `add` of the records.py at path.

    Raises:
        ImportError: If the file is not a module.
    """
    spec = importlib.util.spec_from_file_location("sherpa_records", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"no module at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    add: Callable[..., None] = module.add
    return add


class RunLog:
    """The records of the run in .claude/logs/run.jsonl, written by the records.py of Sherpa.

    start loads records.py one time, so a milestone that changes the file does not change the log
    of this run. Without start, or when the load failed, add does nothing. A record that cannot be
    written gives one warning, and the run goes on.
    """

    def __init__(self) -> None:
        """Make a log that writes nothing until start."""
        self._root: Path | None = None
        self._add: Callable[..., None] | None = None
        self._warned = False

    def start(self, root: Path, console: Console) -> None:
        """Load records.py of the repository, and give this run its ID in SHERPA_RUN."""
        try:
            add = load_records(root / RECORDS_MODULE)
        except (ImportError, OSError, SyntaxError, AttributeError) as exc:
            console.say(f"WARNING: this run writes no run.jsonl: {exc}", "yellow")
            return
        os.environ[RUN_VARIABLE] = time.strftime("%Y%m%d-%H%M%S")
        self._root = root
        self._add = add

    def add(self, console: Console, kind: str, **fields: str | int | float) -> None:
        """Add one record of the kind; one warning only, for the first record that fails."""
        if self._add is None or self._root is None:
            return
        try:
            self._add(self._root, kind, **fields)
        except (OSError, ValueError, TypeError) as exc:
            if not self._warned:
                console.say(f"WARNING: could not add a record to run.jsonl: {exc}", "yellow")
                self._warned = True


RUN_LOG: Final = RunLog()


def record_session(session: Session, record: SessionRecord) -> None:
    """Add the row of one session to sessions.csv (only a warning if that fails), and its record."""
    try:
        append_session(session.paths.sessions, record)
    except OSError as exc:
        session.console.say(f"WARNING: could not write {session.paths.sessions}: {exc}", "yellow")
    tokens = record.tokens
    total = sum(astuple(tokens)) if tokens is not None else 0
    RUN_LOG.add(
        session.console,
        "session",
        milestone=f"M{record.row.id}",
        role=record.kind,
        state="ended",
        seconds=round(record.seconds, 1),
        tokens=total,
        model=record.row.model,
    )


def log_file_name(row: Row, kind: str, number: int) -> str:
    """Return the log name of a try: M<n>.log for a build session, M<n>-<kind>.log for the others.

    A retry gets -<try> before the extension, such as M3-review-2.log.
    """
    stem = f"M{row.id}" if kind == SESSION_BUILD else f"M{row.id}-{kind}"
    return f"{stem}.log" if number == 1 else f"{stem}-{number}.log"


def write_log(paths: Paths, name: str, lines: Sequence[str]) -> None:
    """Write the lines of a session to its log in .claude/logs/.

    A log of the same name is from an earlier run of the milestone (RUN-72). It moves to
    .claude/logs/earlier/ as <stem>.<n>.log, with the first free n, so that no run writes over it.
    """
    path = paths.log_dir / name
    paths.log_dir.mkdir(parents=True, exist_ok=True)
    if path.exists():
        earlier = paths.log_dir / "earlier"
        earlier.mkdir(exist_ok=True)
        number = 1
        while (earlier / f"{path.stem}.{number}.log").exists():
            number += 1
        path.replace(earlier / f"{path.stem}.{number}.log")
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def append_log(paths: Paths, name: str, lines: Sequence[str]) -> None:
    """Add lines to the end of a log that this run wrote, in .claude/logs/."""
    with (paths.log_dir / name).open("a", encoding="utf-8") as out:
        out.writelines(f"{line}\n" for line in lines)


def run_claude(session: Session, row: Row, attempt: Attempt, job: Job) -> ClaudeRun:
    """Run one try of one session of a milestone and save its output to its log.

    Args:
        session: The run: its files and the environment of the sessions.
        row: The milestone; its model and effort go to claude.
        attempt: Which try this is, whether it resumes earlier work, its time limit, and why the
            earlier try did not count.
        job: The session: its kind, its prompt, its folder and its writer.

    Returns:
        The output lines (standard output and error together), the exit code and the log name.

    Raises:
        RunStoppedError: If the program of the session cannot be found or started.
    """
    prompt = job.prompt(attempt.resume, attempt.reason)
    if job.writer is None:
        command, stdin = session_command(row, job.kind), prompt
    else:
        command, stdin = writer_command(job.writer, row, job.kind, prompt)
    folder = job.folder or session.paths.root
    launch = Launch(with_project_mcp(command, folder), folder, stdin, session.environment or None)
    started_at, clock = _now(), time.monotonic()
    run = _claude_process(launch, attempt.timeout_seconds)
    seconds = time.monotonic() - clock
    lines, tokens = report_and_tokens(run.lines)
    log_name = log_file_name(row, job.kind, attempt.number)
    write_log(session.paths, log_name, lines)
    record_session(
        session, SessionRecord(row, job.kind, attempt.number, started_at, seconds, tokens)
    )
    return replace(run, lines=lines, log_name=log_name, tokens=tokens)


# --- judging a session ---------------------------------------------------------------------------


def work_problem(session: Session, running: Running, kind: str) -> str | None:
    """Return why the work of a build or repair session does not count, or None.

    These are the runner's own checks: the hashes of tests/, the spec coverage with the saved
    block, docs/spec.md compared with the base branch, and the Decided decisions and the
    tables Libraries and External services of docs/design.md compared with the base branch.
    """
    saved = running.saved
    problem = None if saved is None else tests_problem(session.paths, running.row, saved, kind)
    return problem or protected_problem(session.paths.root, session.base)


def protected_problem(root: Path, base: str) -> str | None:
    """Return why a session's work does not count: it changed the spec or the user's approvals."""
    return locked_problem(root, base) or decided_problem(root, base) or tables_problem(root, base)


def append_event(path: Path, identifier: str, event: str, detail: str) -> None:
    """Append a row of EVENTS_HEADER to the CSV, with the time now; a new file gets the header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(EVENTS_HEADER)
        writer.writerow([_now(), identifier, event, detail])


def record_event(session: Session, event: str, detail: str) -> None:
    """Add an event of the milestone that runs now to events.csv (only a warning if that fails)."""
    running = session.state.running
    identifier = f"M{running.row.id}" if running is not None else ""
    try:
        append_event(session.paths.log_dir / "events.csv", identifier, event, detail)
    except OSError as exc:
        session.console.say(f"WARNING: could not write events.csv: {exc}", "yellow")


def record_refusal(session: Session, problem: str | None) -> None:
    """Record a refused change of the spec as an event, for the measure of Intent (USER-35c)."""
    if problem is not None and problem.startswith(SPEC_REFUSED):
        record_event(session, EVENT_SPEC_REFUSED, problem)


def fixed_milestones(block: Sequence[str]) -> list[str]:
    """Return the milestones that the `- **Fixes:**` entry of a block names, such as M3."""
    return re.findall(r"\bM\d+\b", " ".join(block_entry(block, "Fixes")))


def work_verdict(session: Session, running: Running, kind: str) -> Verdict:
    """Return done when git is clean and the runner's own checks pass; failed, with why, if not."""
    if not git_is_clean(session.paths.root):
        return Verdict(OUTCOME_FAILED, "git status is not clean.")
    problem = work_problem(session, running, kind)
    record_refusal(session, problem)
    return Verdict(OUTCOME_DONE, "") if problem is None else Verdict(OUTCOME_FAILED, problem)


def is_blocked(paths: Paths, row: Row) -> bool:
    """Tell whether the plan in the working tree says that the milestone is blocked."""
    after = plan_row(_read_lines(paths.plan), row.id)
    return after is not None and after.status == STATUS_BLOCKED


def blocked_verdict(session: Session) -> Verdict:
    """Return blocked, or failed when the blocking session changed the spec or a decision."""
    problem = protected_problem(session.paths.root, session.base)
    record_refusal(session, problem)
    return Verdict(OUTCOME_BLOCKED, "") if problem is None else Verdict(OUTCOME_FAILED, problem)


def judge_build(session: Session, running: Running, run: ClaudeRun) -> Verdict:
    """Return the verdict of a build session: done, blocked, or failed with the reason.

    Blocked: the row of the milestone says so. Done: the row left the plan, git is clean, and the
    runner's own checks pass. Nothing is pushed yet: the runner pushes after the merge.
    """
    paths, row = session.paths, running.row
    if is_blocked(paths, row):
        return blocked_verdict(session)
    faults = fault_lines(run.lines)
    if faults and plan_has_row(_read_lines(paths.plan), row.id):
        running.blocking = faults
        return Verdict(OUTCOME_BLOCKED, "the build session found a test fault.")
    if plan_has_row(_read_lines(paths.plan), row.id):
        cause = (
            "it ran over the time limit" if run.timed_out else f"claude exit code {run.exit_code}"
        )
        return Verdict(
            OUTCOME_FAILED,
            "its row is still in the plan table and not blocked, so the commit that finishes "
            f"it was not made ({cause}).",
        )
    return work_verdict(session, running, SESSION_BUILD)


def judge_review(run: ClaudeRun) -> Verdict:
    """Return done for a review that ended well; failed, with why, if it did not.

    The review runs in a worktree of its own, so a change that it makes cannot reach the branch.
    """
    reason = None
    if run.timed_out:
        reason = "the review session ran over the time limit."
    elif run.exit_code != 0:
        reason = f"the review session ended with exit code {run.exit_code}."
    return Verdict(OUTCOME_DONE, "") if reason is None else Verdict(OUTCOME_FAILED, reason)


def judge_repair(session: Session, running: Running, kind: str, run: ClaudeRun) -> Verdict:
    """Return the verdict of a repair or rebuild session: blocked, done or failed.

    Blocked: its report has a `BLOCKED:` line (a test that looks wrong); the line is the question
    of the block. Done: git is clean and the runner's own checks pass. The exit code does not
    count. A repair that commits nothing, because it rejected every finding, is done.
    """
    blocked = blocked_lines(run.lines)
    if blocked:
        running.blocking = blocked
        return Verdict(OUTCOME_BLOCKED, f"the {kind} session found a test that looks wrong.")
    return work_verdict(session, running, kind)


def fault_lines(lines: Sequence[str]) -> list[str]:
    """Return the lines of a build report that name a test fault (`TESTFAULT: ...`, RUN-21)."""
    return [line.strip() for line in lines if re.match(r"^\W*TESTFAULT:", line.strip())]


def blocked_lines(lines: Sequence[str]) -> list[str]:
    """Return the lines of a report that block the milestone (`BLOCKED: ...`)."""
    return [line.strip() for line in lines if re.match(r"^\W*BLOCKED:", line.strip())]


def judge_try(session: Session, row: Row, job: Job, run: ClaudeRun) -> Verdict:
    """Judge one try of a session; a session that left the milestone branch does not count."""
    branch = branch_name(row.id)
    if git_branch(session.paths.root) != branch:
        return Verdict(
            OUTCOME_FAILED,
            f"the session left the branch {branch}. Check it out again: the sessions of a "
            "milestone work there.",
        )
    return job.judge(run)


def claude_try(session: Session, row: Row, job: Job, attempt: Attempt) -> tuple[ClaudeRun, Verdict]:
    """Run one try of a session in the project, and judge it."""
    run = run_claude(session, row, attempt, job)
    return run, judge_try(session, row, job, run)


def build_job(session: Session, running: Running) -> Job:
    """Return the build session of the milestone."""
    prompt = partial(build_prompt, running.row)
    return Job(SESSION_BUILD, prompt, partial(judge_build, session, running))


def rebuild_job(session: Session, running: Running) -> Job:
    """Return the build session that makes the tests pass after the review-tests session."""
    prompt = partial(rebuild_prompt, running.row)
    return Job(SESSION_REBUILD, prompt, partial(judge_repair, session, running, SESSION_REBUILD))


def decision_note(running: Running) -> list[str]:
    """Return the line that gives a repair the user's decision on an earlier block, if any."""
    if not running.decision:
        return []
    return [
        "The user's decision on an earlier review. It is stronger than a finding and than a rule "
        f"below: do only what it permits. {' '.join(running.decision)}"
    ]


def repair_job(session: Session, running: Running, findings: Sequence[str]) -> Job:
    """Return the repair session of the milestone, for the FINDING lines about the code."""
    prompt = partial(repair_prompt, running.row, [*decision_note(running), *findings])
    return Job(SESSION_REPAIR, prompt, partial(judge_repair, session, running, SESSION_REPAIR))


# --- the test session ----------------------------------------------------------------------------


@dataclass(frozen=True)
class WriterTask:
    """One session of the test writer: its kind, its prompt, and how its tests are checked.

    prompt takes the resume flag and the reason of the earlier try. reference is the commit that
    the new tests are compared with. blocks tells whether the session may block the milestone.
    folder is the folder of the writer, once writer_try made it.
    """

    kind: str
    prompt: Callable[[bool, str], str]
    reference: str
    blocks: bool
    folder: Path = field(default_factory=Path)


def writer_job(kind: str, prompt: Callable[[bool, str], str], folder: Path, writer: Writer) -> Job:
    """Return a session of the test writer in its folder.

    The runner judges it by its own checks of the tests (writer_try), so the judge of the job
    only looks at the time limit and the exit code, and nothing reads that verdict.
    """
    return Job(kind, prompt, judge_review, folder, writer)


def merged_run(first: ClaudeRun, second: ClaudeRun) -> ClaudeRun:
    """Return one run with the lines of two sessions; the second one gives the exit and the log."""
    return replace(second, lines=[*first.lines, *second.lines])


def writer_try(
    session: Session, running: Running, task: WriterTask, attempt: Attempt
) -> tuple[ClaudeRun, Verdict]:
    """Run one try of a test writer's session in a folder without the code, and judge it.

    The folder exists for this try only. The exit code of the writer never counts.
    """
    folder = make_test_folder(session.paths.root, session.writer)
    try:
        return writer_rounds(session, running, replace(task, folder=folder), attempt)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def writer_rounds(
    session: Session, running: Running, task: WriterTask, attempt: Attempt
) -> tuple[ClaudeRun, Verdict]:
    """Run the writer in its folder, copy tests/ back, check them, and give one round of repair.

    Returns:
        The run (the lines of both rounds), and the verdict: blocked, done, or failed with the
        problems that are left.
    """
    root, row = session.paths.root, running.row
    job = writer_job(task.kind, task.prompt, task.folder, session.writer)
    run = run_claude(session, row, attempt, job)
    copy_back(task.folder, root)
    if task.blocks and is_blocked(session.paths, row):
        return run, blocked_verdict(session)
    owners = tuple(owner_modules(running.block))
    check = TestsCheck(root, task.folder, task.reference, owners, task.blocks)
    problems = written_tests_problems(check)
    if problems and not run.timed_out:
        fix = writer_job(
            SESSION_TEST_FIX, partial(fix_tests_prompt, row, problems), task.folder, session.writer
        )
        run = merged_run(run, run_claude(session, row, replace(attempt, resume=False), fix))
        copy_back(task.folder, root)
        problems = written_tests_problems(check)
    return run, writer_verdict(task.kind, run, problems)


def writer_verdict(kind: str, run: ClaudeRun, problems: Sequence[str]) -> Verdict:
    """Return the verdict of a writer's session: the time limit, then the problems that are left."""
    if run.timed_out:
        return Verdict(OUTCOME_FAILED, f"the {kind} session ran over the time limit.")
    if problems:
        return Verdict(
            OUTCOME_FAILED, "the runner's checks of the tests failed: " + " ".join(problems)
        )
    return Verdict(OUTCOME_DONE, "")


# --- the branch of a milestone -------------------------------------------------------------------


def restore_partial_work(root: Path, base: str, row: Row) -> None:
    """Put the partial work of a blocked milestone back in the working tree, on the base branch.

    HEAD is on the milestone branch, whose last commit is `M<n>: partial work`. The branch is
    rebased on the base branch, then moved to it with `git reset --mixed`: the work stays in the
    working tree, not committed.

    Raises:
        RunStoppedError: If the rebase stops with a conflict. The rebase is aborted first.
    """
    branch = branch_name(row.id)
    problem = rebase_on(root, base, row)
    if problem is not None:
        details = [
            f"Rebase it by hand: git rebase {base} {branch}",
            "Keep the message of its last commit, then run the runner again.",
            *problem,
        ]
        raise RunStoppedError(
            f"ERROR: the partial work of {milestone(row.id)} does not apply on {base}.", details
        )
    _git_must(root, "reset", "--mixed", base)


def plan_without_milestone(lines: Sequence[str], milestone_id: int) -> list[str]:
    """Return the plan without the milestone's row and its `### M<n>` block, as a build commit."""
    kept: list[str] = []
    inside = False
    for line in lines:
        if re.match(r"^#{1,3} ", line):
            inside = re.match(rf"^### M{milestone_id}\b", line) is not None
        row = parse_row(line)
        if not inside and (row is None or row.id != milestone_id):
            kept.append(line)
    return kept


def rebase_built(root: Path, base: str, row: Row) -> None:
    """Rebase a built milestone branch on the base branch, after the user approved its block.

    The base branch has the commit `M<n>: blocked` and the approval. They change the row and the
    block of the milestone, which the build commit deleted, so docs/plan.md conflicts. The
    runner takes the plan of the base branch without the milestone, as the build commit means.

    Raises:
        RunStoppedError: If another file conflicts. The rebase is aborted first.
    """
    branch = branch_name(row.id)
    problem = rebase_on(root, base, row)
    if problem is not None:
        details = [f"Rebase it by hand: git rebase {base} {branch}", *problem]
        raise RunStoppedError(
            f"ERROR: the branch {branch} of {milestone(row.id)} does not apply on {base}.",
            details,
        )


def rebase_on(root: Path, base: str, row: Row) -> list[str] | None:
    """Rebase the milestone branch on the base branch; a conflict of docs/plan.md is resolved.

    The plan conflicts when the base branch changed the row and the block of the milestone (a
    block and its approval) and the build commit deleted them. The runner then takes the plan
    of the base branch without the milestone, as the build commit means.

    Returns:
        None when the rebase finished, or the output of git when another file conflicts. The
        rebase is aborted first.
    """
    done = _git(root, "rebase", base)
    while done.returncode != 0:
        conflicts = _output_lines(_git(root, "diff", "--name-only", "--diff-filter=U").stdout)
        if conflicts != [PLAN_PATH]:
            _git(root, "rebase", "--abort")
            return _all_output(done)
        ours = _git(root, "show", f":2:{PLAN_PATH}").stdout
        plan = plan_without_milestone(_split_lines(ours), row.id)
        (root / PLAN_PATH).write_text("\n".join(plan), encoding="utf-8", newline="\n")
        _git_must(root, "add", PLAN_PATH)
        done = _git(root, "-c", "core.editor=true", "rebase", "--continue")
    return None


def add_worktree(root: Path, commit: str = "HEAD") -> Path:
    """Add a worktree of a commit outside the project, for one review or check.

    The caller removes it.
    """
    folder = new_folder("sherpa-review-") / "tree"
    _git_must(root, "worktree", "add", "--detach", str(folder), commit)
    return folder


def remove_worktree(root: Path, folder: Path, head: str) -> list[str]:
    """Remove a review worktree and its folder.

    Returns:
        One warning line when the review changed a file or made a commit there, else no line.
    """
    changed = bool(_git(folder, "status", "--porcelain").stdout.strip())
    moved = git_head(folder) != head
    _git(root, "worktree", "remove", "--force", str(folder))
    shutil.rmtree(folder.parent, ignore_errors=True)
    _git(root, "worktree", "prune")
    if not changed and not moved:
        return []
    return ["[runner] WARNING: the review changed its worktree. The runner deleted the changes."]


def leftover_entry(session: Session, row: Row) -> str:
    """Check out the milestone branch that an earlier run left, and return how to continue.

    Returns:
        ENTRY_RESUME for a dirty tree, for partial work (put back in the working tree first) and
        for a branch with other commits. ENTRY_BUILT when the row left the plan of the branch.
        ENTRY_FRESH for a branch with no commit of its own, after it moved to the base branch.
    """
    root, base, branch = session.paths.root, session.base, branch_name(row.id)
    dirty = not git_is_clean(root)
    _git_must(root, "checkout", branch)
    if dirty:
        return ENTRY_RESUME
    if last_subject(root, branch) == f"M{row.id}: {PARTIAL_WORK}":
        restore_partial_work(root, base, row)
        return ENTRY_RESUME
    if not plan_has_row(_read_lines(session.paths.plan), row.id):
        if row.status == STATUS_APPROVED and commits_ahead(root, branch, base) > 0:
            rebase_built(root, base, row)
        return ENTRY_BUILT
    if commits_ahead(root, base, branch) > 0:
        return ENTRY_RESUME
    _git_must(root, "merge", "--ff-only", base)
    return ENTRY_FRESH


def enter_branch(session: Session, row: Row) -> str:
    """Check out the branch of the milestone, new or left by an earlier run.

    A new branch starts at the base branch, and git records the base branch for it. Uncommitted
    changes (only with --resume) go with the checkout.

    Returns:
        How the milestone starts: ENTRY_FRESH, ENTRY_RESUME or ENTRY_BUILT.

    Raises:
        RunStoppedError: If HEAD is on another branch than the base branch or the milestone
            branch, or a git command fails.
    """
    root, base, branch = session.paths.root, session.base, branch_name(row.id)
    current = git_branch(root)
    if current not in {base, branch}:
        raise _error(
            f"HEAD is on {current}, but the next milestone is M{row.id}. "
            f"Check out {base}, then run again."
        )
    if branch_exists(root, branch):
        return leftover_entry(session, row)
    _git_must(root, "checkout", "-b", branch, base)
    _git_must(root, "config", f"branch.{branch}.base", base)
    return ENTRY_FRESH if git_is_clean(root) else ENTRY_RESUME


def merge_refused(base: str, row: Row, done: subprocess.CompletedProcess[str]) -> RunStoppedError:
    """Build the stop for a fast-forward that git refused: what the user must do, git's output."""
    branch = branch_name(row.id)
    details = [
        f"{base} has commits that {branch} does not have. Run: git rebase {base} {branch}",
        f"Then run the runner again: it checks, reviews and merges M{row.id}.",
        *_all_output(done),
    ]
    return RunStoppedError(
        f"ERROR: {milestone(row.id)} is not merged: git merge --ff-only {branch} failed.", details
    )


def push_refused(
    base: str, running: Running, done: subprocess.CompletedProcess[str]
) -> RunStoppedError:
    """Build the stop for a push that failed: what the user must do, git's output.

    The milestone is merged into the base branch, so the run did not ask its human test. The stop
    shows that test.
    """
    row, branch = running.row, branch_name(running.row.id)
    steps = human_test_steps(running)
    note = [f"The runner did not ask the human test of M{row.id}. Do it after the push:", *steps]
    details = [
        f"{base} has the commits of M{row.id}, but the remote does not. {branch} stays.",
        "Correct the cause, then run: git push",
        f"Then run: git branch -d {branch}",
        "Then run the runner again: it continues with the next milestone.",
        *(note if steps else []),
        *_all_output(done),
    ]
    return RunStoppedError(f"ERROR: {milestone(row.id)} is merged, but git push failed.", details)


def bug_cells(line: str) -> list[str]:
    """Return the cells of a row of docs/bugs.md (`| B1 | ... |`), or none for another line."""
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return cells if len(cells) == len(BUGS_HEADER) and BUG_ID.fullmatch(cells[0]) else []


def bugs_with(lines: Sequence[str], slow: Sequence[dict[str, str]]) -> list[str]:
    """Return docs/bugs.md with one row for each slow test of timed.csv (RUN-54).

    A test that has a row gets a new Last seen date. Another test gets a new row, with the next
    ID (B1, B2...). The rows stay at the end of the file, under the header of the table.
    """
    rows = {cells[2]: cells for line in lines if (cells := bug_cells(line))}
    for test in slow:
        name = f"`{test['test'].replace('|', '/')}`"
        if name in rows:
            rows[name][5] = max(rows[name][5], test["date"])
            continue
        number = 1 + max((int(cells[0][1:]) for cells in rows.values()), default=0)
        evidence = f"{test['seconds']} s on {test['power']}, a timed test"
        requirement = test["requirement"] or "none"
        rows[name] = [f"B{number}", requirement, name, evidence, test["date"], test["date"]]
    text = "\n".join(line for line in lines if not bug_cells(line)).rstrip()
    return [*text.split("\n"), *(f"| {' | '.join(cells)} |" for cells in rows.values())]


def record_bugs(session: Session, row: Row) -> None:
    """Write the timed tests that failed into docs/bugs.md, in a commit of its own (RUN-54).

    check.py writes a row to .claude/logs/timed.csv for each timed test that failed. Before the
    merge, the runner adds those rows to docs/bugs.md, commits `M<n>: known bugs`, deletes the
    file, and writes the warning to the terminal and to .claude/logs/M<n>-bugs.log.

    Raises:
        RunStoppedError: If the commit fails.
    """
    paths = session.paths
    if not paths.timed.is_file():
        return
    with paths.timed.open(encoding="utf-8", newline="") as file:
        slow = list(csv.DictReader(file))
    bugs = paths.root / BUGS_PATH
    lines = _read_lines(bugs) if bugs.is_file() else list(EMPTY_BUGS)
    bugs.write_text("\n".join(bugs_with(lines, slow)) + "\n", encoding="utf-8")
    _git_must(paths.root, "add", BUGS_PATH)
    _git_must(paths.root, "commit", "-m", f"M{row.id}: known bugs")
    paths.timed.unlink()
    warnings = [
        f"WARNING: the timed test {test['test']} failed after {test['seconds']} s on "
        f"{test['power']}. It is a known bug in {BUGS_PATH} now."
        for test in slow
    ]
    write_log(paths, f"M{row.id}-bugs.log", warnings)
    for line in warnings:
        session.console.say(line, "yellow")


def merge_milestone(session: Session, running: Running) -> None:
    """Move the base branch to the milestone branch, push it, and delete the milestone branch.

    Raises:
        RunStoppedError: If the fast-forward or the push fails. The milestone branch stays, and
            the stop says what the user must do.
    """
    root, base, row = session.paths.root, session.base, running.row
    branch = branch_name(row.id)
    record_bugs(session, row)
    _git_must(root, "checkout", base)
    merged = _git(root, "merge", "--ff-only", branch)
    if merged.returncode != 0:
        raise merge_refused(base, row, merged)
    pushed = push_with_waits(session)
    if pushed.returncode != 0:
        raise push_refused(base, running, pushed)
    _git_must(root, "branch", "-d", branch)


def waiting_for_approval(plan_lines: Sequence[str], row: Row) -> RunStoppedError:
    """Build the stop for a blocked milestone: what to do, then its block with the question."""
    message = (
        f"{milestone_at_start(row.id)} waits for your approval. Add an Approval entry to "
        "its block, set its Status to `approved`, commit, and run again:"
    )
    return RunStoppedError(message, milestone_block(plan_lines, row.id), "yellow")


def blocked_plan_refused(
    base: str, row: Row, step: str, done: subprocess.CompletedProcess[str]
) -> RunStoppedError:
    """Build the stop for a blocked plan that git did not commit or push on the base branch.

    Args:
        base: The base branch.
        row: The blocked milestone.
        step: The git command that failed: `commit` (the pre-commit hook refused it) or `push`.
        done: The result of that command.

    Returns:
        The stop: where the work is, how to finish the step by hand, then the output of git.
    """
    commit = f'git commit -m "M{row.id}: blocked"'
    finish = f"{commit}, and then: git push" if step == "commit" else "git push"
    state = "staged and not committed" if step == "commit" else "committed and not pushed"
    details = [
        f"The work of M{row.id} is safe in the branch {branch_name(row.id)}.",
        f"{PLAN_PATH} with the blocked row is {state} on {base}.",
        f"Correct the cause that the output below names. Then run: {finish}",
        f"Then answer the question of M{row.id}: add an Approval entry to its block in "
        f"{PLAN_PATH}, set its Status to `approved`, commit, and run the runner again.",
        *_all_output(done),
    ]
    return RunStoppedError(
        f"ERROR: {milestone(row.id)} is blocked, but `git {step}` failed on {base}.", details
    )


def block_milestone(session: Session, row: Row) -> None:
    """Do the git work of a milestone that a session blocked, then give its question to the decider.

    The session changed the plan and committed nothing. The plan goes back to its committed state
    in the milestone branch, and the other changes are committed there as `M<n>: partial work`,
    with --no-verify: the hook checks the base branch, not this branch. The blocked plan is
    committed alone on the base branch as `M<n>: blocked`, through the hook, and pushed.

    Raises:
        RunStoppedError: If the decider does not answer (decide_block). It carries the question
            of the milestone, or a git failure. When the commit or the push of the plan fails, it
            says how to finish that step by hand.
    """
    paths, root = session.paths, session.paths.root
    blocked_plan = paths.plan.read_bytes()
    _git_must(root, "checkout", "HEAD", "--", PLAN_PATH)
    if not git_is_clean(root):
        _git_must(root, "add", "-A")
        _git_must(root, "commit", "--no-verify", "-m", f"M{row.id}: {PARTIAL_WORK}")
    _git_must(root, "checkout", session.base)
    paths.plan.write_bytes(blocked_plan)
    commit_blocked_plan(session, row)


def commit_blocked_plan(session: Session, row: Row) -> None:
    """Commit and push the blocked plan on the base branch, then give the question to the decider.

    Raises:
        RunStoppedError: If the commit or the push fails, or the decider does not answer.
    """
    root = session.paths.root
    _git_must(root, "add", PLAN_PATH)
    done = _git(root, "commit", "-m", f"M{row.id}: blocked")
    if done.returncode != 0:
        raise blocked_plan_refused(session.base, row, "commit", done)
    done = push_with_waits(session)
    if done.returncode != 0:
        raise blocked_plan_refused(session.base, row, "push", done)
    decide_block(session, row)


def finding_cells(finding: str) -> list[str]:
    """Return the cells of a FINDING line: severity, file and line, rule, remedy."""
    text = re.sub(r"^\W*FINDING:", "", finding.strip())
    return [cell.strip(" *`") for cell in text.split("|")]


def finding_file(finding: str) -> str:
    """Return the file that a FINDING line names, with forward slashes."""
    cells = finding_cells(finding)
    return cells[FILE_CELL].split(":")[0].replace("\\", "/") if len(cells) > FILE_CELL else ""


def is_test_finding(finding: str) -> bool:
    """Tell whether the fix of a finding goes into tests/: then a test session repairs it."""
    return finding_file(finding).startswith("tests/")


def blocks_merge(finding: str) -> bool:
    """Tell whether a finding of the last review blocks the merge (RUN-09).

    A high finding blocks, and so does a medium finding whose rule is a requirement ID. A low
    finding never blocks: the review skill gives low to a small loss of readability only.
    """
    cells = finding_cells(finding)
    severity = cells[0].lower() if cells else ""
    rule = cells[RULE_CELL] if len(cells) > RULE_CELL else ""
    on_requirement = REQUIREMENT_RULE.match(rule) is not None
    return severity == SEVERITY_HIGH or (severity == SEVERITY_MEDIUM and on_requirement)


def requirement_note(finding: str) -> str:
    """Return " (requirement X in <the spec>)" when the rule of a finding is a requirement ID."""
    cells = finding_cells(finding)
    match = REQUIREMENT_RULE.match(cells[RULE_CELL]) if len(cells) > RULE_CELL else None
    return f" (requirement {match[0]} in docs/{SPEC_FILE})" if match else ""


def review_block_entry(findings: Sequence[str]) -> list[str]:
    """Return the Blocked entry of a milestone that the review stage stopped, in the template.

    The lines are FINDING lines of the last review, or the BLOCKED line of a repair or rebuild
    session that found a test that looks wrong.
    """
    from_review = all("FINDING:" in finding for finding in findings)
    reason = (
        "The last review found a fault that blocks the merge (docs/workflow.md, Execute, step 9)."
        if from_review
        else "A session found a test that looks wrong (docs/workflow.md, step 5)."
    )
    return [
        f"- **Blocked:** {reason}",
        *(f"  - {finding}{requirement_note(finding)}" for finding in findings),
        "  - The code and the tests are kept in the milestone branch. To continue, approve one "
        "of these:",
        "    1. Merge it as it is: the finding is wrong, or it can wait."
        if from_review
        else "    1. Keep the test as it is: the code must pass it.",
        "    2. Repair it in this way: <your instruction>.",
    ]


def plan_with_block(lines: Sequence[str], milestone_id: int, entry: Sequence[str]) -> list[str]:
    """Return the plan with the milestone's Status blocked and the entry at the end of its block."""
    out = [
        re.sub(r"\|[^|]*\|\s*$", f"| {STATUS_BLOCKED} |", line)
        if (row := parse_row(line)) is not None and row.id == milestone_id
        else line
        for line in lines
    ]
    heading = next(i for i, line in enumerate(out) if re.match(rf"^### M{milestone_id}\b", line))
    end = next((i for i in range(heading + 1, len(out)) if re.match(r"^#{1,3} ", out[i])), len(out))
    while end > heading + 1 and not out[end - 1].strip():
        end -= 1
    return [*out[:end], *entry, *out[end:]]


def block_after_review(session: Session, running: Running) -> None:
    """Block a milestone that the last review stopped, then give its question to the decider.

    The milestone branch keeps the build and its repairs, committed. Work that a session left
    uncommitted goes into a commit `M<n>: partial work` (with --no-verify), and docs/plan.md goes
    back to its committed state. On the base branch the runner sets the Status of the row to
    blocked, adds the Blocked entry with the lines that block the merge, commits `M<n>: blocked`
    through the hook, and pushes.

    Raises:
        RunStoppedError: If the decider does not answer. It carries the question, or how to
            finish a failed commit or push.
    """
    paths, root, row = session.paths, session.paths.root, running.row
    _git_must(root, "checkout", "HEAD", "--", PLAN_PATH)
    if not git_is_clean(root):
        _git_must(root, "add", "-A")
        _git_must(root, "commit", "--no-verify", "-m", f"M{row.id}: {PARTIAL_WORK}")
    _git_must(root, "checkout", session.base)
    entry = review_block_entry(running.blocking)
    plan = plan_with_block(_read_lines(paths.plan), row.id, entry)
    paths.plan.write_text("\n".join(plan), encoding="utf-8", newline="\n")
    commit_blocked_plan(session, row)


# --- the decider: zero stops ---------------------------------------------------------------------
# December 19, 2026: the user approved in advance the decisions of a session of a stronger model.
# A question that stopped the run, a human test, and a fault of a human test go to it.

DECIDE_INTRO: Final = (
    "You decide for the user. The run of the milestones of docs/plan.md stopped at milestone M<n>",
    "(<title>): its block in docs/plan.md has a Blocked entry with a question, and no Approval",
    "entry answers it yet. The user is not here and approved your decision in advance. The aim is",
    "zero stops with no loss of quality (CLAUDE.md, Objectives, and",
    "docs/references/sherpa-design/principles.md). Read CLAUDE.md, docs/workflow.md, the block of",
    "M<n>, the requirements of docs/spec.md that its Refs name, and docs/design.md. When the",
    "question is about code or tests, read them in the branch milestone/M<n>: `git diff",
    "<base>...milestone/M<n>` and `git show milestone/M<n>:<path>`. Do not check out a branch.",
    "This is an unattended run: nobody can answer questions.",
)
DECIDE_BLOCK_RULES: Final = (
    "Rules:",
    "(a) write one entry `- **Approval:** <the decision>` directly below the last Blocked entry",
    "of the block, and set the Status of the row of M<n> in the table to `approved`. A decision",
    "is an instruction that a session can do with no new question: name the files, the tests and",
    "the behavior;",
    "(b) for a block by the last review (FINDING lines): a finding that is wrong, or that a later",
    "milestone of the plan repairs, gets option 1: the Approval text starts with `1.`, and the",
    "milestone merges as it is, with no session. A real fault gets `2. Repair it in this way:",
    "<the exact repair>`;",
    "(c) when the block already has an Approval entry, the milestone had its round of repair:",
    "choose option 1. For each real fault that is left, add one fix milestone. Its number is the",
    "'Next milestone number' of the plan, which you then raise by one. Its row goes directly",
    "below the row of M<n>, and its block directly below the block of M<n>, in the template of",
    "docs/workflow.md, with the entry `- **Fixes:** M<n>`, the model and effort of M<n>, and",
    "Human test `no`. Each name in Tests first starts with an ID of its Refs (lower case, `-`",
    "as `_`), and no other milestone has that name;",
    "(d) for a test that a session calls wrong (TESTFAULT or BLOCKED lines), decide from",
    "docs/spec.md: the spec is right. When the test agrees with the spec, choose `1. Keep the",
    "test as it is`. When it does not, say exactly how the test must change;",
)
DECIDE_COMMON: Final = (
    "(e) for another question: when the spec and the plan disagree, the spec is right, so change",
    "the plan. Change docs/spec.md only to add what a requirement leaves open: keep each ID and",
    "each example, and give a new requirement the next free ID of its area. Record a design",
    "change in docs/design.md as a DEC-NNN (the next free number) with the Status Proposed and",
    "'auto-decided for M<n>' in its Why;",
    "(f) never approve a new library, a paid or live service, real user data, a secret, a push or",
    "an install: choose another way, such as the standard library or a fake;",
    "(g) change only docs/plan.md, docs/spec.md, docs/design.md and docs/unapproved-ideas.md,",
    "with the Edit tool. Commit nothing: the runner checks your change and commits it;",
    "(h) end with one line: `DECIDED: <the decision in one sentence> | <why>`.",
)
DECIDE_RULES: Final = (*DECIDE_BLOCK_RULES, *DECIDE_COMMON)
FIX_PLAN_INTRO: Final = (
    "You plan for the user. The human test of milestone M<n> (<title>) failed after its merge.",
    "The report of the tester is below. The user is not here and approved your plan in advance.",
    "Read CLAUDE.md, docs/workflow.md, docs/plan.md, docs/spec.md and docs/design.md, and the",
    "code with `git show` when you need it. Add one fix milestone to docs/plan.md for this fault.",
    "Its number is the 'Next milestone number' of the plan, which you then raise by one. Its row",
    "goes first in the table 'Milestones at a glance', and its block first under '## Milestones',",
    "so that it runs next. Use the template of docs/workflow.md, the entry `- **Fixes:** M<n>`,",
    "the model opus, the effort high, and Human test `yes` with the same steps as M<n>. Its Tests",
    "first names tests that fail while the fault is there. Each name starts with an ID of its",
    "Refs (lower case, `-` as `_`), and no other milestone has that name.",
    "This is an unattended run: nobody can answer questions. The report of the tester:",
)
HUMAN_TEST_INTRO: Final = (
    "Do the human test of milestone M<n> (<title>) for the user, as a careful tester. The",
    "milestone is merged. Do each step below with the commands that it names, and compare what",
    "you see with the expected result. When a step names a folder that exists, use a new folder",
    "with another name: a deny rule refuses to delete a folder. Run a long command in the",
    "background (run_in_background) and wait for the notification that it ended. Change no file",
    "of this repository and commit nothing. Do not repair a fault: report it.",
    "This is an unattended run: nobody can answer questions. The steps:",
)
HUMAN_TEST_END: Final = (
    "End with one line: `HUMAN TEST: PASS` when each expected result is there, or",
    "`HUMAN TEST: FAIL | <the step> | <what you expected> | <what you saw>`.",
)
NEXT_NUMBER: Final = re.compile(r"\*\*Next milestone number: M(\d+)\*\*")


def approval_count(block: Sequence[str]) -> int:
    """Return how many Approval entries a milestone block has."""
    return sum(1 for line in block if line.startswith("- **Approval:**"))


def next_number(lines: Sequence[str]) -> int | None:
    """Return the 'Next milestone number' of the plan, or None when the plan has none."""
    match = NEXT_NUMBER.search("\n".join(lines))
    return int(match[1]) if match else None


def decide_prompt(row: Row, base: str, problem: str = "") -> str:
    """Return the text of the decider for the question of a blocked milestone."""
    again = [f"Your earlier try did not count: {problem} Correct it."] if problem else []
    intro = _fill(DECIDE_INTRO, row).replace("<base>", base)
    return " ".join((intro, *again, _fill(DECIDE_RULES, row)))


def fix_plan_prompt(row: Row, report: Sequence[str], problem: str = "") -> str:
    """Return the text of the decider that plans a fix milestone for a failed human test."""
    again = [f"Your earlier try did not count: {problem} Correct it."] if problem else []
    rules = _fill(("Rules:", *DECIDE_COMMON), row)
    return "\n".join((_fill(FIX_PLAN_INTRO, row), *report, *again, rules))


def human_test_prompt(row: Row, steps: Sequence[str]) -> str:
    """Return the text of the session that does the human test of a merged milestone."""
    return "\n".join((_fill(HUMAN_TEST_INTRO, row), *steps, " ".join(HUMAN_TEST_END)))


def human_test_failure(lines: Sequence[str]) -> list[str]:
    """Return the lines of a failed human test; no lines when the report says only PASS."""
    verdicts = [line.strip() for line in lines if "HUMAN TEST:" in line]
    failed = [line for line in verdicts if HUMAN_TEST_NO in line]
    if failed or not any(HUMAN_TEST_YES in line for line in verdicts):
        return failed or ["HUMAN TEST: FAIL | the report | a PASS or FAIL line | no such line"]
    return []


def changed_paths(root: Path) -> list[str]:
    """Return the paths that git status shows as changed or new, with forward slashes."""
    done = _git(root, "status", "--porcelain", "--untracked-files=all")
    return [line[3:].split(" -> ")[-1].strip('"') for line in _output_lines(done.stdout)]


def other_changes(root: Path) -> list[str]:
    """Return the changed paths that the decider may not change."""
    return [path for path in changed_paths(root) if path not in DECIDER_FILES]


def decision_problem(root: Path, row: Row, approvals_before: int) -> str | None:
    """Return why the change of the decider does not count, or None.

    It may change only DECIDER_FILES. The row of the milestone must be `approved`, and its block
    must have one more Approval entry than before.
    """
    other = other_changes(root)
    if other:
        return f"it changed files that it may not change: {', '.join(other)}."
    lines = _read_lines(root / PLAN_PATH)
    after = plan_row(lines, row.id)
    if after is None or after.status != STATUS_APPROVED:
        return f"the Status of the row of M{row.id} is not `approved`."
    if approval_count(milestone_block(lines, row.id)) <= approvals_before:
        return f"the block of M{row.id} has no new Approval entry."
    return None


def fix_plan_problem(root: Path, number: int) -> str | None:
    """Return why a fix milestone that the decider planned does not count, or None."""
    other = other_changes(root)
    if other:
        return f"it changed files that it may not change: {', '.join(other)}."
    lines = _read_lines(root / PLAN_PATH)
    if plan_row(lines, number) is None or not fixed_milestones(milestone_block(lines, number)):
        return f"the plan has no row M{number} with a block that has a Fixes entry."
    if next_number(lines) != number + 1:
        return f"the 'Next milestone number' of the plan is not M{number + 1}."
    return None


def consistency_problem(root: Path) -> str | None:
    """Return the output of `spec_coverage.py --consistency` when it fails, or None."""
    script = root / "scripts" / "spec_coverage.py"
    done = _run([sys.executable, str(script), "--consistency"], root)
    return None if done.returncode == 0 else " ".join(_all_output(done))


def put_aside(session: Session, row: Row, kind: str) -> None:
    """Stash what a session of the decider or of a human test left in the tree, if anything."""
    root = session.paths.root
    if not git_is_clean(root):
        message = f"M{row.id}: what the {kind} session left"
        _git_must(root, "stash", "push", "--include-untracked", "-m", message)
        session.console.say(f"[runner] {message} is in git stash.", "yellow")


def push_with_waits(session: Session) -> subprocess.CompletedProcess[str]:
    """Run git push. After a failure, wait and push again (PUSH_WAITS_SECONDS)."""
    waits = list(outage_waits() if os.environ.get(OUTAGE_WAITS_VARIABLE) else PUSH_WAITS_SECONDS)
    done = _git(session.paths.root, "push")
    while done.returncode != 0 and waits:
        wait = waits.pop(0)
        session.console.say(
            f"WARNING: git push failed. It runs again in {wait / 60:.0f} minutes.", "yellow"
        )
        time.sleep(wait)
        done = _git(session.paths.root, "push")
    return done


def decider_job(kind: str, prompt: str) -> Job:
    """Return a session of the decider: its kind and its text, judged by its exit code only."""
    return Job(kind, lambda _resume, _reason: prompt, judge_review)


def run_decider(session: Session, row: Row, job: Job, number: int) -> ClaudeRun:
    """Run one session of DECIDER_MODEL in the project; an outage waits, as for a milestone."""
    chosen = replace(row, model=DECIDER_MODEL, effort=DECIDER_EFFORT)
    kind = job.kind
    attempt = Attempt(number, False, session.options.timeout_minutes * 60)
    waits = Waits()
    while True:
        run = run_claude(session, chosen, attempt, job)
        outage = outage_line(run.lines)
        left = waits.after(outage) if outage is not None else []
        if outage is None or not left:
            return run
        wait = left.pop(0)
        session.console.say(
            f"M{row.id} {kind}: {outage} It runs again in {wait / 60:.0f} minutes.", "yellow"
        )
        time.sleep(wait)


def decided_lines(lines: Sequence[str]) -> list[str]:
    """Return the DECIDED lines of a report of the decider."""
    return [line.strip() for line in lines if re.match(r"^\W*DECIDED:", line.strip())]


def commit_decision(session: Session, row: Row, message: str, report: Sequence[str]) -> None:
    """Commit the documents that the decider changed on the base branch, push, and log it.

    Raises:
        RunStoppedError: If the commit or the push fails.
    """
    root = session.paths.root
    _git_must(root, "add", "--", *[path for path in DECIDER_FILES if (root / path).exists()])
    done = _git(root, "commit", "-m", message)
    if done.returncode != 0:
        raise RunStoppedError(f"ERROR: `git commit` of '{message}' failed.", _all_output(done))
    pushed = push_with_waits(session)
    if pushed.returncode != 0:
        raise RunStoppedError(f"ERROR: `git push` of '{message}' failed.", _all_output(pushed))
    lines = [f"{_now()} M{row.id} {message}: {line}" for line in report or ["(no DECIDED line)"]]
    append_log(session.paths, DECISIONS_LOG, lines)
    for line in report or ["(no DECIDED line)"]:
        decision, _, reason = line.partition(" | ")
        RUN_LOG.add(
            session.console,
            "decision",
            milestone=f"M{row.id}",
            decision=decision,
            reason=reason,
            cost=0,
        )
    for line in lines:
        session.console.say(line, "yellow")


def decider_rounds(
    session: Session,
    row: Row,
    task: tuple[str, Callable[[str], str]],
    problem: Callable[[], str | None],
) -> tuple[list[str], str]:
    """Run the decider up to two times, until the runner's check of its change passes.

    Args:
        session: The run.
        row: The milestone of the question.
        task: The kind of the session, and its text for the problem of the try before ("").
        problem: The runner's check of the change; None when it counts.

    Returns:
        The DECIDED lines of the try that counts and "", or no lines and the last problem.
    """
    kind, prompt = task
    found = ""
    for number in (1, 2):
        run = run_decider(session, row, decider_job(kind, prompt(found)), number)
        result = problem()
        if result is None:
            return decided_lines(run.lines), ""
        found = result
        put_aside(session, row, kind)
    return [], found


def decide_block(session: Session, row: Row) -> None:
    """Answer the question of a blocked milestone with a session of DECIDER_MODEL.

    HEAD is on the base branch, and the blocked plan is committed there. The decider writes the
    Approval entry and sets the Status to approved; the runner checks that, commits it and
    pushes. Then the run goes on with the approved milestone, as after an approval of the user.
    A decider that does not finish gets one more try.

    Raises:
        RunStoppedError: When the run has --no-auto-decide, when the block has
            MAX_AUTO_DECISIONS Approval entries, or when the decider did not finish two times.
    """
    paths = session.paths
    lines = _read_lines(paths.plan)
    before = approval_count(milestone_block(lines, row.id))
    if not session.options.auto_decide or before >= MAX_AUTO_DECISIONS:
        raise waiting_for_approval(lines, row)
    task = (SESSION_DECIDE, partial(decide_prompt, row, session.base))
    report, problem = decider_rounds(
        session,
        row,
        task,
        lambda: decision_problem(paths.root, row, before) or consistency_problem(paths.root),
    )
    if not problem:
        commit_decision(session, row, f"M{row.id}: approval by {DECIDER_MODEL}", report)
        return
    stop = waiting_for_approval(_read_lines(paths.plan), row)
    raise RunStoppedError(stop.message, [*stop.details, f"The decider did not finish: {problem}"])


def plan_human_fix(session: Session, row: Row, report: Sequence[str]) -> None:
    """Add a fix milestone for a failed human test with a session of DECIDER_MODEL, and commit it.

    Raises:
        RunStoppedError: When the plan has no 'Next milestone number', or the decider did not
            finish two times.
    """
    paths = session.paths
    number = next_number(_read_lines(paths.plan))
    if number is None:
        raise _error(f"{PLAN_PATH} has no 'Next milestone number', so no fix milestone is added.")
    task = (SESSION_FIX_PLAN, partial(fix_plan_prompt, row, report))
    decided, problem = decider_rounds(
        session,
        row,
        task,
        lambda: fix_plan_problem(paths.root, number) or consistency_problem(paths.root),
    )
    if not problem:
        message = f"M{row.id}: fix milestone M{number} for the human test"
        commit_decision(session, row, message, [*report, *decided])
        return
    raise RunStoppedError(
        f"The human test of {milestone(row.id)} failed, and no fix milestone was planned.",
        [*report, f"The decider did not finish: {problem}"],
    )


def run_human_test(session: Session, running: Running, steps: Sequence[str]) -> None:
    """Give the human test of a merged milestone to a session of DECIDER_MODEL.

    A pass lets the run go on. A failure becomes a fix milestone that runs next.
    """
    row = running.row
    job = decider_job(SESSION_HUMAN_TEST, human_test_prompt(row, steps))
    run = run_decider(session, row, job, 1)
    put_aside(session, row, SESSION_HUMAN_TEST)
    failure = human_test_failure(run.lines)
    if not failure:
        session.console.say(f"The human test of M{row.id} passed ({DECIDER_MODEL}).", "green")
        append_log(session.paths, DECISIONS_LOG, [f"{_now()} M{row.id} {HUMAN_TEST_YES}"])
        RUN_LOG.add(
            session.console, "human", requirement=f"M{row.id}", state="passed", steps="", sha256=""
        )
        return
    session.console.say(f"The human test of M{row.id} failed: {failure[0]}", "yellow")
    if session.state.human_fixes >= MAX_HUMAN_FIXES:
        raise RunStoppedError(
            f"The human test of {milestone(row.id)} failed, after {MAX_HUMAN_FIXES} fix "
            "milestones for human tests in this run.",
            failure,
        )
    session.state.human_fixes += 1
    plan_human_fix(session, row, failure)


def escalated(row: Row, failures: int) -> Row:
    """Return the row for the next run of a failed milestone: the last one uses the decider."""
    if failures < MILESTONE_RESUMES:
        return row
    return replace(row, model=DECIDER_MODEL, effort=DECIDER_EFFORT)


# --- running a milestone -------------------------------------------------------------------------


def stop_for(row: Row, verdict: Verdict, run: ClaudeRun) -> NoReturn:
    """Stop the run because the milestone did not finish.

    Raises:
        RunStoppedError: Always. It carries the reason, the last lines of output of the last
            session (when one ran), and how to continue.
    """
    intro = f"Last {TAIL_LINES} lines of output (full log: .claude/logs/{run.log_name}):"
    tail = [intro, *run.lines[-TAIL_LINES:]] if run.log_name else []
    hint = (
        f"Its work stays in the branch {branch_name(row.id)}. To continue from it, run again "
        "with --resume."
    )
    raise MilestoneFailedError(
        f"{milestone_at_start(row.id)} stopped: {verdict.reason}", [*tail, hint]
    )


def add_reason_column(path: Path) -> None:
    """Give a timings.csv of an older runner the column `reason`, empty in each row it holds."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows or rows[0] == list(TIMINGS_HEADER):
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows([list(TIMINGS_HEADER), *([*row, ""] for row in rows[1:])])


def append_timing(path: Path, result: Result) -> None:
    """Append a row of TIMINGS_HEADER to the CSV; a new file gets the header first.

    The reason keeps the first line of the cause of a stop (USER-35a).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    if not is_new:
        add_reason_column(path)
    reason = result.reason.strip().splitlines()[0] if result.reason.strip() else ""
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(TIMINGS_HEADER)
        writer.writerow(
            [
                f"M{result.id}",
                result.model,
                result.effort,
                result.started_at,
                f"{result.seconds:.1f}",
                result.outcome,
                reason,
            ]
        )


def record_result(session: Session, result: Result) -> None:
    """Keep the result and add it to timings.csv (only a warning if that fails), and its record."""
    session.state.results.append(result)
    state = {OUTCOME_DONE: "passed", OUTCOME_BLOCKED: "waits"}.get(result.outcome, "failed")
    RUN_LOG.add(
        session.console,
        "milestone",
        milestone=f"M{result.id}",
        state=state,
        tries=1,
        seconds=round(result.seconds, 1),
        reason=result.reason,
        findings=result.findings,
    )
    try:
        append_timing(session.paths.timings, result)
    except OSError as exc:
        session.console.say(f"WARNING: could not write {session.paths.timings}: {exc}", "yellow")


def decision_lines(lines: Sequence[str]) -> list[str]:
    """Return the lines of a report that record an automatic decision (`DECISION: ...`)."""
    return [line.strip() for line in lines if re.match(r"^\W*DECISION:", line.strip())]


def finding_lines(lines: Sequence[str]) -> list[str]:
    """Return the lines of a review that report a finding (`FINDING: ...`)."""
    return [line.strip() for line in lines if re.match(r"^\W*FINDING:", line.strip())]


def human_test_steps(running: Running) -> list[str]:
    """Return the lines of the Human test entry of the saved block; no lines when it has none."""
    return block_entry(running.saved.block, "Human test") if running.saved is not None else []


def prepare_milestone(session: Session, row: Row) -> None:
    """Check what the milestone needs before claude starts.

    Raises:
        RunStoppedError: If it waits for an approval, or its model or effort cannot be used.
    """
    if row.status == STATUS_BLOCKED:
        raise waiting_for_approval(base_plan_lines(session.paths.root, session.base), row)
    problem = row_problem(row)
    if problem is not None:
        raise _error(problem)


def review_decision(session: Session, row: Row) -> tuple[str, ...]:
    """Return the Approval entry of a milestone that the user approved after its review stage.

    The block came from the last review (FINDING lines) or from a session after the review that
    found a test that looks wrong (a BLOCKED line). No lines for any other milestone.
    """
    blocked = approved_block(session, row)
    if not any("FINDING:" in line or "BLOCKED:" in line for line in blocked):
        return ()
    return approval_entry(session, row)


def approval_entry(session: Session, row: Row) -> tuple[str, ...]:
    """Return the last Approval entry of an approved milestone in the base plan; none if none."""
    if row.status != STATUS_APPROVED:
        return ()
    block = milestone_block(base_plan_lines(session.paths.root, session.base), row.id)
    return tuple(last_block_entry(block, "Approval"))


def approved_block(session: Session, row: Row) -> list[str]:
    """Return the last Blocked entry of an approved milestone in the base plan; no lines if none."""
    if row.status != STATUS_APPROVED:
        return []
    block = milestone_block(base_plan_lines(session.paths.root, session.base), row.id)
    return last_block_entry(block, "Blocked")


def retests(session: Session, row: Row) -> bool:
    """Tell whether an approved block came from a session, not from the last review (RUN-12).

    Only a test session may change a test, so the decision on such a block goes to a test session
    before the build goes on. A test session that blocked runs again anyway: its tests are not
    saved yet.
    """
    blocked = approved_block(session, row)
    return bool(blocked) and not any("FINDING:" in line for line in blocked)


def approved_findings(session: Session, row: Row, decision: Sequence[str]) -> tuple[str, ...]:
    """Return the FINDING lines of an approved block by the last review; none for another block."""
    if not decision:
        return ()
    blocked = approved_block(session, row)
    return tuple(line[line.index("FINDING:") :].strip() for line in blocked if "FINDING:" in line)


def outage_line(lines: Sequence[str]) -> str | None:
    """Return the last line of a session when it is an API error or the usage limit, else None."""
    last = next((line.strip() for line in reversed(lines) if line.strip()), "")
    return last if last.startswith((API_ERROR, USAGE_LIMIT)) else None


def outage_waits() -> tuple[float, ...]:
    """Return the waits before each try after an API error (SHERPA_OUTAGE_WAITS for the tests)."""
    given = os.environ.get(OUTAGE_WAITS_VARIABLE, "")
    try:
        return tuple(float(part) for part in given.split(",")) if given else OUTAGE_WAITS_SECONDS
    except ValueError:
        return OUTAGE_WAITS_SECONDS


@dataclass
class Waits:
    """The waits that are left in one step of a milestone, after an API error and at the limit."""

    outage: list[float] = field(default_factory=lambda: list(outage_waits()))
    limit: list[float] = field(
        default_factory=lambda: list(
            outage_waits() if os.environ.get(OUTAGE_WAITS_VARIABLE) else USAGE_WAITS_SECONDS
        )
    )

    def after(self, outage: str) -> list[float]:
        """Return the waits for the kind of this last line."""
        return self.limit if outage.startswith(USAGE_LIMIT) else self.outage


def waited_outage(session: Session, running: Running, run: ClaudeRun | None, left: Waits) -> str:
    """Wait after a failed try that ended with an outage, and return the reason for the next try.

    An outage is an API error or the usage limit of the account. Returns an empty string, and
    waits for nothing, when the try did not fail (run None), did not end with an outage, or no
    wait is left. Each call takes the next wait of the kind of the outage.
    """
    outage = outage_line(run.lines) if run is not None else None
    waits = left.after(outage) if outage is not None else []
    if outage is None or not waits:
        return ""
    wait = waits.pop(0)
    session.console.say(
        f"{milestone_at_start(running.row.id)}: {outage} The same try runs again in "
        f"{wait / 60:.0f} minutes; it does not count as a retry.",
        "yellow",
    )
    time.sleep(wait)
    return f"the session ended before its work was done ({outage})."


def run_attempts(
    session: Session,
    running: Running,
    try_once: Callable[[Attempt], tuple[ClaudeRun, Verdict]],
    resume: bool = False,
) -> tuple[ClaudeRun, Verdict]:
    """Run one session of the milestone, with the live table, until it is done or blocked.

    A try that did not finish is repeated, as a resume, up to `--retries` times. The prompt of
    the new try gets the reason of the verdict. The table shows a retry in the Result column of
    the running row. A try that ended with an API error (RUN-27) is repeated without counting,
    after each wait of outage_waits(), so that a network outage does not use up the retries.
    """
    number, reason, waits = 1, "", Waits()
    running.attempt = number
    while True:
        attempt = Attempt(number, resume, session.options.timeout_minutes * 60, reason)
        with LiveTable(session.console, lambda: current_table(session)):
            run, verdict = try_once(attempt)
        outage = waited_outage(
            session, running, run if verdict.outcome == OUTCOME_FAILED else None, waits
        )
        if outage:
            resume, reason = True, outage
            continue
        if verdict.outcome != OUTCOME_FAILED or number > session.options.retries:
            return run, verdict
        number, resume, reason = number + 1, True, verdict.reason
        running.attempt = number


def run_claude_session(
    session: Session, running: Running, job: Job, resume: bool = False
) -> tuple[ClaudeRun, Verdict]:
    """Run a claude session of the milestone in the project, with its retries."""
    return run_attempts(session, running, partial(clean_try, session, running, job), resume)


def clean_try(
    session: Session, running: Running, job: Job, attempt: Attempt
) -> tuple[ClaudeRun, Verdict]:
    """Delete the probe files in tests/ before a retry, then run the try (RUN-65).

    A build or repair session may not change tests/, and the deny rules can stop it from
    deleting a probe file that it left there. The runner deletes each untracked file in tests/
    that the snapshot of the test session does not hold, and adds a line for each to the log of
    the try before.
    """
    deleted = delete_probes(session.paths.root, running.saved) if attempt.number > 1 else []
    if deleted:
        note = "before the retry: no test session wrote it."
        lines = [f"[runner] Deleted {name} {note}" for name in deleted]
        append_log(session.paths, log_file_name(running.row, job.kind, attempt.number - 1), lines)
        for line in lines:
            session.console.say(line, "yellow")
    return claude_try(session, running.row, job, attempt)


def delete_probes(root: Path, saved: SavedTests | None) -> list[str]:
    """Delete the untracked files in tests/ that the snapshot does not hold; return their paths.

    A file that git ignores stays, and so does each file of the snapshot. Without a snapshot,
    nothing is deleted.
    """
    if saved is None:
        return []
    listed = _git(root, "ls-files", "--others", "--exclude-standard", "--", "tests")
    probes = [name for name in _output_lines(listed.stdout) if name not in saved.hashes]
    for name in probes:
        (root / name).unlink(missing_ok=True)
    return probes


def run_test_session(session: Session, running: Running, resume: bool) -> tuple[ClaudeRun, Verdict]:
    """Read the milestone's block, run the test session, then save it with the hashes of tests/.

    The test writer works in a folder without the code (writer_try). The old hashes file is
    deleted first, so the file exists only after a test session finished.
    """
    paths, row = session.paths, running.row
    running.block = milestone_block(_read_lines(paths.plan), row.id)
    paths.tests_file(row.id).unlink(missing_ok=True)
    prompt = partial(build_test_prompt, row, writer=session.writer.name)
    task = WriterTask(SESSION_TEST, prompt, session.base, blocks=True)
    run, verdict = run_attempts(
        session, running, partial(writer_try, session, running, task), resume
    )
    running.decisions += len(decision_lines(run.lines))
    if verdict.outcome == OUTCOME_DONE:
        running.saved = SavedTests(running.block, snapshot_tests(paths.root))
        save_tests(paths.tests_file(row.id), running.saved)
    return run, verdict


def built_verdict(session: Session, running: Running) -> Verdict:
    """Judge the build commit that an earlier run left: the runner's own checks must pass.

    Raises:
        RunStoppedError: If the hashes file of the milestone is missing. The runner cannot tell
            then whether the build session changed a test.
    """
    if running.saved is None:
        row, branch = running.row, branch_name(running.row.id)
        raise _error(
            f".claude/logs/M{row.id}-tests.json is missing, so the tests of {branch} cannot be "
            f"checked. Check out {session.base}, delete the branch with "
            f"`git branch -D {branch}`, then run again: M{row.id} runs from its start."
        )
    return work_verdict(session, running, SESSION_BUILD)


def built_sessions(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Judge the build commit that an earlier run left, after the retest of an approval (RUN-69).

    When the user approved a block by a session, a test session gets the decision first, as for
    partial work. When it changes a test, a rebuild session makes the tests pass and commits
    `M<n>: test repairs`. Then the review goes on as usual.
    """
    verdict = built_verdict(session, running)
    if verdict.outcome != OUTCOME_DONE or not running.retest:
        return ClaudeRun([], 0), verdict
    run, verdict = retest(session, running)
    if verdict.outcome != OUTCOME_DONE or not changed_test_files(session.paths.root, "HEAD"):
        return run, verdict
    enter_code(session, running)
    run, verdict = run_claude_session(session, running, rebuild_job(session, running))
    running.decisions += len(decision_lines(run.lines))
    return run, verdict


def enter_code(session: Session, running: Running) -> None:
    """Start the step Code: delete the file of check.py, whose first full run starts the next step.

    The step Check & commit starts when check.py makes the file again.
    """
    session.paths.check_started.unlink(missing_ok=True)
    running.steps.enter(STEP_CODE)


def run_sessions(session: Session, running: Running, entry: str) -> tuple[ClaudeRun, Verdict]:
    """Run the test session, then the build session, as the entry of the milestone needs.

    Args:
        session: The run.
        running: The milestone. Its `saved`, `block` and `decisions` are filled in.
        entry: ENTRY_FRESH runs both sessions. ENTRY_RESUME skips the test session when the
            hashes file of the milestone exists. ENTRY_BUILT: the build commit exists, so only
            the retest of an approval runs, and a rebuild when it changes a test (built_sessions).

    Returns:
        The run of the last session (an empty run when none ran), and its verdict.
    """
    paths, row = session.paths, running.row
    resume = entry != ENTRY_FRESH
    running.saved = load_tests(paths.tests_file(row.id)) if resume else None
    if running.saved is not None:
        running.block = list(running.saved.block)
    if entry == ENTRY_BUILT:
        return built_sessions(session, running)
    build_resumes = running.saved is not None
    run, verdict = tests_before_build(session, running, resume)
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    enter_code(session, running)
    run, verdict = run_claude_session(session, running, build_job(session, running), build_resumes)
    running.decisions += len(decision_lines(run.lines))
    if verdict.outcome == OUTCOME_BLOCKED and fault_lines(running.blocking):
        again = partial(build_again, session, running)
        return repair_test_faults(session, running, (run, verdict), again)
    return run, verdict


def keep_tests(session: Session, running: Running) -> None:
    """Save the hashes of the tests that a test session changed, for the checks that follow."""
    running.saved = SavedTests(running.block, snapshot_tests(session.paths.root))
    save_tests(session.paths.tests_file(running.row.id), running.saved)


def repair_test_faults(
    session: Session,
    running: Running,
    blocked: tuple[ClaudeRun, Verdict],
    again: Callable[[], tuple[ClaudeRun, Verdict]],
) -> tuple[ClaudeRun, Verdict]:
    """Give the test faults of a session to a test session, then run `again` (RUN-21).

    The test session does not see the code. When it changes no test (it disagrees), or the
    second session finds a test fault again, the milestone is blocked by the lines of the faults,
    and the user decides. A milestone gets one such test session before its review, and one after
    it. Before the build commit, the changed tests are compared with the base branch.
    """
    root, faults = session.paths.root, running.blocking
    if running.test_faults_sent:
        return blocked
    running.test_faults_sent = True
    before = snapshot_tests(root)
    lines = [line.replace("BLOCKED:", "TESTFAULT:", 1) for line in faults]
    prompt = partial(faults_prompt, running.row, lines)
    reference = session.base if fault_lines(faults) else "HEAD"
    task = WriterTask(SESSION_TEST_FAULT, prompt, reference, blocks=False)
    run, verdict = run_attempts(session, running, partial(writer_try, session, running, task))
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    if snapshot_tests(root) == before:
        running.blocking = faults
        return run, blocked[1]
    running.blocking = []
    keep_tests(session, running)
    return again()


def build_again(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Run the build session again, after a test session changed the tests that it called wrong."""
    run, verdict = run_claude_session(session, running, build_job(session, running), True)
    running.decisions += len(decision_lines(run.lines))
    return run, verdict


def repair_again(session: Session, running: Running, job: Job) -> tuple[ClaudeRun, Verdict]:
    """Make the changed tests pass and commit them, then go on with the findings of a repair."""
    rebuild = rebuild_job(session, running)
    run, verdict = run_claude_session(session, running, rebuild, True)
    if job.kind == SESSION_REBUILD or verdict.outcome != OUTCOME_DONE:
        return run, verdict
    return run_claude_session(session, running, job, True)


def run_repair(session: Session, running: Running, job: Job) -> tuple[ClaudeRun, Verdict]:
    """Run a rebuild or repair session; a test that it calls wrong goes to a test session."""
    run, verdict = run_claude_session(session, running, job)
    if verdict.outcome != OUTCOME_BLOCKED:
        return run, verdict
    again = partial(repair_again, session, running, job)
    return repair_test_faults(session, running, (run, verdict), again)


def tests_before_build(
    session: Session, running: Running, resume: bool
) -> tuple[ClaudeRun, Verdict]:
    """Run the test session when its tests are not saved yet, or the retest of an approval."""
    if running.saved is None:
        return run_test_session(session, running, resume)
    if running.retest:
        return retest(session, running)
    return ClaudeRun([], 0), Verdict(OUTCOME_DONE, "")


def retest(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Give the user's decision on a block by a session to a test session, before the build.

    A build, repair or rebuild session blocked the milestone, for example because a test looks
    wrong, and the user approved a way on. Only a test session may change tests/, so it gets the
    decision and changes a test only when the decision says so. Then the runner saves the new
    hashes of tests/.
    """
    row = running.row
    prompt = partial(retest_prompt, row, approval_entry(session, row))
    task = WriterTask(SESSION_RETEST, prompt, session.base, blocks=False)
    run, verdict = run_attempts(session, running, partial(writer_try, session, running, task))
    if verdict.outcome == OUTCOME_DONE:
        keep_tests(session, running)
    return run, verdict


def review_try(
    session: Session, running: Running, kind: str, attempt: Attempt
) -> tuple[ClaudeRun, Verdict]:
    """Run one try of a review in a worktree of HEAD, outside the project, and judge it.

    The runner deletes the worktree after the review, so a change that the review makes cannot
    reach the branch. Such a change only adds a warning line to the log.
    """
    root = session.paths.root
    head = git_head(root)
    folder = add_worktree(root)
    job = Job(kind, partial(review_prompt, running.row, session.base), judge_review, folder)
    try:
        run = run_claude(session, running.row, attempt, job)
    finally:
        warning = remove_worktree(root, folder, head)
    if warning:
        run = replace(run, lines=[*run.lines, *warning])
        append_log(session.paths, run.log_name, warning)
    in_chat = session.options.review_only is not None
    return run, judge_review(run) if in_chat else judge_try(session, running.row, job, run)


def run_review(session: Session, running: Running, kind: str) -> tuple[ClaudeRun, Verdict]:
    """Run a review of the milestone (SESSION_REVIEW or SESSION_REVIEW_LAST), with its retries."""
    return run_attempts(session, running, partial(review_try, session, running, kind))


def repair_tests(
    session: Session, running: Running, findings: Sequence[str]
) -> tuple[ClaudeRun, Verdict]:
    """Send the review findings about the tests to a test session; if it changed a test, rebuild.

    The test session runs in the folder of the test writer and gets only these findings. When it
    changed tests/, a build session makes the tests pass and commits `M<n>: test repairs`.
    """
    root, row = session.paths.root, running.row
    prompt = partial(review_tests_prompt, row, [*decision_note(running), *findings])
    task = WriterTask(SESSION_REVIEW_TESTS, prompt, "HEAD", blocks=False)
    run, verdict = run_attempts(session, running, partial(writer_try, session, running, task))
    running.decisions += len(decision_lines(run.lines))
    if verdict.outcome != OUTCOME_DONE or not changed_test_files(root, "HEAD"):
        return run, verdict
    keep_tests(session, running)
    return run_repair(session, running, rebuild_job(session, running))


def repair_findings(
    session: Session, running: Running, findings: Sequence[str]
) -> tuple[ClaudeRun, Verdict]:
    """Route each finding by the file of its fix: tests/ to a test session, the rest to a repair."""
    test_findings = [finding for finding in findings if is_test_finding(finding)]
    code_findings = [finding for finding in findings if not is_test_finding(finding)]
    run, verdict = ClaudeRun([], 0), Verdict(OUTCOME_DONE, "")
    if test_findings:
        run, verdict = repair_tests(session, running, test_findings)
    if verdict.outcome == OUTCOME_DONE and code_findings:
        run, verdict = run_repair(session, running, repair_job(session, running, code_findings))
    return run, verdict


def review_milestone(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Review the diff of the milestone branch; with findings, repair them and review once more.

    A finding about tests/ goes to a test session, any other finding to the repair session. After
    the last review, a finding that blocks the merge blocks the milestone; the other findings
    stay: `running.findings` counts them. A milestone gets at most two reviews. A milestone whose
    block by the last review the user approved takes review_approved instead.

    Returns:
        The run of the last session, and its verdict: done, failed, or blocked.
    """
    running.steps.enter(STEP_REVIEW)
    running.test_faults_sent = False
    if running.approved:
        return review_approved(session, running)
    run, verdict = run_review(session, running, SESSION_REVIEW)
    findings = finding_lines(run.lines)
    if verdict.outcome != OUTCOME_DONE or not findings:
        return run, verdict
    run, verdict = repair_findings(session, running, findings)
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    return last_review(session, running, once_more=True)


def review_approved(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Give the decision and the findings of an approved block to the repairs (RUN-08).

    The approval covers the code that the user saw. When the user chose option 1 (merge it as it
    is), no session runs, and the milestone merges with the approved findings. When the repairs
    change nothing, the milestone merges with no new review, and the approved findings stay.
    When they commit a change, the last review checks it, and its findings block as usual.

    Returns:
        The run of the last session, and its verdict: done, failed, or blocked.
    """
    if merges_as_it_is(running.decision):
        running.findings = len(running.approved)
        return ClaudeRun([], 0), Verdict(OUTCOME_DONE, "")
    root = session.paths.root
    head = git_head(root)
    run, verdict = repair_findings(session, running, running.approved)
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    if git_head(root) == head:
        running.findings = len(running.approved)
        return run, verdict
    return last_review(session, running)


def merges_as_it_is(decision: Sequence[str]) -> bool:
    """Tell whether the user chose option 1 of a block by the last review: merge it as it is.

    Then no session runs: a repair session that gets this decision can still change the code.
    """
    return bool(decision) and decision[0].strip().startswith("1.")


BLOCKED_BY_REVIEW: Final = "the last review found a fault that blocks the merge."


def last_review(
    session: Session, running: Running, *, once_more: bool = False
) -> tuple[ClaudeRun, Verdict]:
    """Run the last review: a finding that blocks the merge blocks the milestone.

    With once_more (the first pass of a milestone, not after an approval), the blocking findings
    go to one more repair and one more last review first (RUN-20): in a real run, the user
    approved the repair that the finding named in most of these blocks.
    """
    run, verdict = run_review(session, running, SESSION_REVIEW_LAST)
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    last = finding_lines(run.lines)
    running.findings = len(last)
    running.blocking = [finding for finding in last if blocks_merge(finding)]
    if running.blocking and once_more:
        return repair_once_more(session, running, run)
    if running.blocking:
        return run, Verdict(OUTCOME_BLOCKED, BLOCKED_BY_REVIEW)
    return run, verdict


def repair_once_more(
    session: Session, running: Running, review: ClaudeRun
) -> tuple[ClaudeRun, Verdict]:
    """Give the blocking findings of the last review to one more repair, then review again.

    The repair may change no requirement, no Decided decision and no row of the tables Libraries
    and External services: the runner's own checks fail such a repair. When the repair commits
    nothing (it rejected the findings), the user decides: the milestone is blocked by them.
    """
    blocking, root = running.blocking, session.paths.root
    head = git_head(root)
    run, verdict = repair_findings(session, running, blocking)
    if verdict.outcome != OUTCOME_DONE:
        return run, verdict
    if git_head(root) == head:
        running.blocking = blocking
        return review, Verdict(OUTCOME_BLOCKED, BLOCKED_BY_REVIEW)
    return last_review(session, running)


def run_stages(session: Session, running: Running) -> tuple[ClaudeRun, Verdict]:
    """Run the milestone in its branch: the sessions, the review, then the merge and the push.

    Returns:
        The run of the last session, and its verdict. The review runs only after a done build,
        and the merge only after a done review.
    """
    running.steps.enter(STEP_TESTS)
    entry = enter_branch(session, running.row)
    run, verdict = run_sessions(session, running, entry)
    if verdict.outcome == OUTCOME_DONE:
        run, verdict = review_milestone(session, running)
    if verdict.outcome == OUTCOME_DONE:
        merge_step(session, running)
    return run, verdict


def merge_step(session: Session, running: Running) -> None:
    """Start the step Merge & push, and merge and push with the live table.

    Raises:
        RunStoppedError: If the fast-forward or the push fails.
    """
    running.steps.enter(STEP_MERGE)
    with LiveTable(session.console, lambda: current_table(session)):
        merge_milestone(session, running)


def close_milestone(session: Session, running: Running, verdict: Verdict) -> None:
    """Record how the milestone ended, with the cause of a stop, and draw the table with its row.

    A milestone that stopped keeps its step lines in the table, with the step of the stop.
    """
    row = running.row
    running.steps.stop()
    stopped = verdict.outcome != OUTCOME_DONE
    steps = tuple(step_cells(running.steps, verdict.outcome)) if stopped else ()
    result = Result(
        row.id,
        row.title,
        row.model,
        row.effort,
        running.started_at,
        running.watch.elapsed(),
        verdict.outcome,
        running.decisions,
        running.findings,
        verdict.reason if stopped else "",
        steps,
    )
    if verdict.outcome == OUTCOME_DONE:
        for fixed in fixed_milestones(running.block):
            record_event(session, EVENT_FIXES, fixed)
    session.state.running = None
    record_result(session, result)
    session.console.draw(current_table(session))


def ask_human_test(session: Session, running: Running) -> None:
    """Print the human test of a merged milestone, and wait for the answer of the user.

    No live table is drawn while the runner waits: the table is drawn only while a session runs.

    Raises:
        RunStoppedError: If the answer is not `yes` (in any case), or the input has ended.
    """
    row, console = running.row, session.console
    steps = human_test_steps(running)
    if not steps:
        return
    if session.options.auto_decide:
        run_human_test(session, running, steps)
        return
    console.say(
        f"{milestone_at_start(row.id)} is merged and pushed. Do its human test now:", "yellow"
    )
    for line in steps:
        console.say(line)
    console.say("Type yes when the test passed, then press Enter:")
    answer = console.ask()
    if answer is None or answer.strip().lower() != ANSWER_YES:
        details = [
            "Give a fault to /sherpa: it becomes a fix milestone.",
            "Run the runner again to continue with the next milestone.",
        ]
        message = f"The human test of {milestone(row.id)} is not confirmed."
        raise RunStoppedError(message, details, "yellow")


def run_milestone(session: Session, row: Row) -> None:
    """Run one milestone in its branch, time it, and check that it finished.

    Raises:
        RunStoppedError: If the milestone is blocked or did not finish, if the merge or the push
            failed, or if the user did not confirm its human test.
    """
    decision = review_decision(session, row)
    running = Running(
        row,
        Stopwatch(),
        steps=Steps(check_started=partial(file_time, session.paths.check_started)),
        decision=decision,
        retest=retests(session, row),
        approved=approved_findings(session, row, decision),
    )
    session.state.running = running
    try:
        run, verdict = run_stages(session, running)
    except RunStoppedError as stop:
        close_milestone(session, running, Verdict(OUTCOME_FAILED, stop.message))
        raise
    close_milestone(session, running, verdict)
    finish_milestone(session, running, run, verdict)


def finish_milestone(session: Session, running: Running, run: ClaudeRun, verdict: Verdict) -> None:
    """Block, stop, or ask the human test, by the verdict of the milestone.

    Raises:
        RunStoppedError: If the milestone is blocked or did not finish, or the user did not
            confirm its human test.
    """
    if verdict.outcome == OUTCOME_BLOCKED and running.blocking:
        block_after_review(session, running)
        return
    if verdict.outcome == OUTCOME_BLOCKED:
        block_milestone(session, running.row)
        return
    if verdict.outcome != OUTCOME_DONE:
        stop_for(running.row, verdict, run)
    ask_human_test(session, running)


def run_live_checks(session: Session) -> None:
    """Run `python scripts/live_checks.py`, when the project has it, and print its last line.

    The script ends with 0 when the live checks passed and with 3 when it ran none.

    Raises:
        RunStoppedError: If the script ends with another code. The stop shows its output.
    """
    root = session.paths.root
    script = root / "scripts" / LIVE_SCRIPT
    if not script.is_file():
        return
    done = _run([sys.executable, str(script)], root)
    lines = _output_lines(done.stdout)
    summary = lines[-1] if lines else f"python scripts/{LIVE_SCRIPT} printed no result."
    if done.returncode not in {0, LIVE_NOT_RUN}:
        raise RunStoppedError(summary, [*_output_lines(done.stderr), *lines[:-1]])
    session.console.say(summary, "green" if done.returncode == 0 else "yellow")


def unread_rows(lines: Sequence[str]) -> list[str]:
    """Return the lines that start as a milestone row (`| **M<n>**`) but are not a row of six cells.

    A plan from before the column Human test has rows of five cells. The runner reads none of
    them, so it must refuse the plan and not report an empty range as done.
    """
    starts = (line for line in lines if re.match(r"^\|\s*\*\*M\d+\*\*", line))
    return [line for line in starts if parse_row(line) is None]


def check_rows(lines: Sequence[str]) -> None:
    """Refuse a plan that has a milestone row the runner cannot read.

    Raises:
        RunStoppedError: If a row does not have the six cells of docs/workflow.md.
    """
    unread = unread_rows(lines)
    if unread:
        raise RunStoppedError(
            "ERROR: docs/plan.md has a milestone row that the runner cannot read. A row has six "
            "cells: Milestone, Description, Model, Effort, Human test, Status.",
            unread,
        )


def _range_rows(session: Session) -> list[Row]:
    """Return the rows of the range as the plan of the base branch has them now.

    With no --end, a fix milestone that the run adds (a number above the last one) is in the
    range too.
    """
    rows = parse_plan_rows(base_plan_lines(session.paths.root, session.base))
    last = session.last
    if session.options.end is None:
        last = max([last, *(row.id for row in rows)])
    return rows_in_range(rows, session.first, last)


def open_session(options: Options, console: Console, paths: Paths, state: RunState) -> Session:
    """Find the base branch, read its plan, resolve the range, and check the environment.

    Raises:
        RunStoppedError: If the plan is missing, the base branch is not known, a row cannot be
            read, the range is refused, or a check of preflight fails.
    """
    if not paths.plan.is_file():
        raise _error("docs/plan.md is missing. Write the plan with /write-plan first.")
    base = base_branch(paths.root)
    plan_lines = base_plan_lines(paths.root, base)
    check_rows(plan_lines)
    rows = parse_plan_rows(plan_lines)
    first, last = resolve_range(rows, options.start, options.end)
    check_range(first, last)
    for warning in preflight(paths, base, options.resume):
        console.say(warning, "yellow")
    writer, environment = check_sessions(paths.root, options)
    state.planned = [row for row in rows_in_range(rows, first, last) if row.status != "done"]
    state.total = len(state.planned)
    start_run_log(paths, console, state)
    return Session(paths, console, state, first, last, options, base, writer, environment)


def start_run_log(paths: Paths, console: Console, state: RunState) -> None:
    """Start the log of the run, and add its record `run` with the models of the range."""
    RUN_LOG.start(paths.root, console)
    models = sorted({row.model for row in state.planned} | {DECIDER_MODEL})
    RUN_LOG.add(console, "run", event="start", sherpa="rig", plugin="", models=",".join(models))


def check_sessions(root: Path, options: Options) -> tuple[Writer, dict[str, str]]:
    """Return the test writer and the environment of the sessions, after their start checks."""
    environment = session_environment()
    check_session_python(environment)
    writer = load_writer(root, options.test_writer)
    check_writer(root, writer, environment)
    return writer, environment


def run_all(options: Options, console: Console, paths: Paths, state: RunState) -> None:
    """Run every milestone of the range whose status is not done, in table order.

    When the range is done, the live checks run.

    Args:
        options: The command-line options.
        console: The terminal.
        paths: The repository files.
        state: Filled in as milestones finish; main() prints the summary from it.

    Raises:
        RunStoppedError: At the first problem that a retry did not solve.
    """
    session = open_session(options, console, paths, state)
    hold_machine(paths, console)
    failures: dict[int, int] = {}
    try:
        while True:
            row = next_row(session)
            if row is None:
                done = f"Milestones M{session.first} to M{session.last} in {PLAN_PATH} are done."
                console.say(done, "green")
                run_live_checks(session)
                return
            next_step(session, row, failures)
    finally:
        release_machine(paths)


def next_row(session: Session) -> Row | None:
    """Return the next open row of the range, after the rows that the run added join the total."""
    rows = _range_rows(session)
    add_new_rows(session.state, rows)
    return next_open_row(rows)


def add_new_rows(state: RunState, rows: Sequence[Row]) -> None:
    """Add each open row that the run added, such as a fix milestone, to the planned rows.

    A new row goes before the first planned row that comes after it in the plan, so the table
    shows the rows in the order that they run. A new row with no such row goes last. The progress
    bar counts each new row in the total.
    """
    known = {row.id for row in state.planned}
    for index, row in enumerate(rows):
        if row.id in known or row.status == "done":
            continue
        later = {other.id for other in rows[index + 1 :]}
        position = next(
            (place for place, planned in enumerate(state.planned) if planned.id in later),
            len(state.planned),
        )
        state.planned.insert(position, row)
        known.add(row.id)
    state.total = len(state.planned)


def next_step(session: Session, row: Row, failures: dict[int, int]) -> None:
    """Run the next open milestone, or give its question to the decider when it is blocked."""
    if row.status == STATUS_BLOCKED and session.options.auto_decide:
        decide_at_start(session, row)
        return
    prepare_milestone(session, row)
    run_again(session, row, failures)


def run_again(session: Session, row: Row, failures: dict[int, int]) -> None:
    """Run a milestone. When it fails, the next turn of the loop runs it again from its work.

    A milestone runs again MILESTONE_RESUMES times, the last time with the model of the decider
    (escalated). The work stays in its branch, as with --resume.

    Raises:
        RunStoppedError: If the milestone failed one time more, or the run has --no-auto-decide.
    """
    count = failures.get(row.id, 0)
    try:
        run_milestone(session, escalated(row, count))
    except MilestoneFailedError as stop:
        failures[row.id] = count + 1
        if not session.options.auto_decide or count >= MILESTONE_RESUMES:
            raise
        session.console.say(stop.message, "yellow")
        again = escalated(row, count + 1)
        session.console.say(
            f"M{row.id} runs again from its work ({count + 1} of {MILESTONE_RESUMES}), with "
            f"{again.model} at {again.effort}.",
            "yellow",
        )


def decide_at_start(session: Session, row: Row) -> None:
    """Give the question of a milestone that is blocked in the base plan to the decider.

    Raises:
        RunStoppedError: If HEAD is not on the base branch with a clean tree, or the decider
            does not answer.
    """
    root = session.paths.root
    if git_branch(root) != session.base:
        if not git_is_clean(root):
            raise waiting_for_approval(base_plan_lines(root, session.base), row)
        _git_must(root, "checkout", session.base)
    decide_block(session, row)


def hold_machine(paths: Paths, console: Console) -> None:
    """Write the lock of the run (RUN-25) and keep the machine awake (RUN-55)."""
    write_lock(paths)
    keep_awake(on=True)
    console.say(AWAKE_MESSAGE)


def release_machine(paths: Paths) -> None:
    """Let the machine sleep again, and delete the lock of the run."""
    keep_awake(on=False)
    remove_lock(paths)


def write_lock(paths: Paths) -> None:
    """Write the runner's process ID to .claude/logs/runner.lock (RUN-25).

    The hook before an edit refuses an edit of the project from a chat while this process lives.
    """
    paths.log_dir.mkdir(parents=True, exist_ok=True)
    paths.lock.write_text(f"{os.getpid()}\n", encoding="utf-8")


def remove_lock(paths: Paths) -> None:
    """Delete .claude/logs/runner.lock when it holds this process ID, and not another run's."""
    try:
        if paths.lock.read_text(encoding="utf-8").strip() == str(os.getpid()):
            paths.lock.unlink()
    except OSError:
        return


def run_guarded(options: Options, console: Console, paths: Paths, state: RunState) -> int:
    """Run the range; print a stop or an interrupt instead of a traceback. Return the exit code."""
    try:
        run_all(options, console, paths, state)
    except RunStoppedError as stop:
        console.say(stop.message, stop.color)
        for line in stop.details:
            console.say(line)
        cause = "session-failed" if isinstance(stop, MilestoneFailedError) else "other"
        RUN_LOG.add(console, "stop", cause=cause, reason=stop.message, seconds=0)
        return 1
    except KeyboardInterrupt:
        console.say("Interrupted.", "yellow")
        RUN_LOG.add(console, "stop", cause="interrupted", reason="Interrupted.", seconds=0)
        return 130
    finally:
        RUN_LOG.add(console, "run", event="end", sherpa="rig", plugin="", models="")
    return 0


# --- one step in chat ----------------------------------------------------------------------------


def chat_base(root: Path) -> str:
    """Return the base branch of a chat step: the one git records for the branch, else main."""
    current = git_branch(root)
    recorded = _git(root, "config", "--get", f"branch.{current}.base").stdout.strip()
    return recorded or "main"


def chat_lines(root: Path, plan: Path, base: str, number: int) -> list[str]:
    """Return the plan that has the milestone: the working tree, or else the base branch.

    In chat, the build commit deletes the milestone from the plan before the review.

    Raises:
        RunStoppedError: If neither plan has a row for the milestone.
    """
    lines = _read_lines(plan)
    if plan_row(lines, number) is not None:
        return lines
    done = _git(root, "show", f"{base}:{PLAN_PATH}")
    lines = _split_lines(done.stdout) if done.returncode == 0 else []
    if plan_row(lines, number) is None:
        raise _error(f"{PLAN_PATH} has no row M{number}, also not on the branch {base}.")
    return lines


def chat_session(options: Options, console: Console, paths: Paths) -> Session:
    """Check the environment and return the session of one chat step."""
    check_tools(paths)
    environment = session_environment()
    check_session_python(environment)
    writer = load_writer(paths.root, options.test_writer)
    state = RunState(total=1, stopwatch=Stopwatch())
    base = chat_base(paths.root)
    return Session(paths, console, state, 0, 0, options, base, writer, environment)


def chat_running(session: Session, number: int) -> Running:
    """Return the milestone of a chat step, with its row and its block."""
    lines = chat_lines(session.paths.root, session.paths.plan, session.base, number)
    row = plan_row(lines, number) or Row(number, "", "", "", "open")
    problem = row_problem(row)
    if problem is not None:
        raise _error(problem)
    return Running(row, Stopwatch(), block=milestone_block(lines, number))


def last_review_findings(paths: Paths, number: int) -> list[str]:
    """Return the findings about tests of the last --review-only of the milestone, from its log."""
    log = paths.log_dir / f"M{number}-{SESSION_REVIEW}.log"
    lines = _read_lines(log) if log.is_file() else []
    return [finding for finding in finding_lines(lines) if is_test_finding(finding)]


def chat_task(session: Session, running: Running) -> WriterTask | None:
    """Return the writer's session of --tests-only, or None when the review left nothing to do.

    With --review-findings it repairs the findings about tests of the last --review-only.
    """
    row = running.row
    if session.options.review_findings:
        findings = last_review_findings(session.paths, row.id)
        if not findings:
            return None
        prompt = partial(review_tests_prompt, row, findings)
        return WriterTask(SESSION_REVIEW_TESTS, prompt, "HEAD", blocks=False)
    check_writer(session.paths.root, session.writer, session.environment)
    prompt = partial(build_test_prompt, row, writer=session.writer.name)
    return WriterTask(SESSION_TEST, prompt, "HEAD", blocks=True)


def tests_only(session: Session, number: int) -> int:
    """Run the test session of one milestone for a chat step, and print its result.

    The session runs in the folder of the test writer, with the runner's checks and one round of
    repair, as in an unattended run. Nothing is committed.

    Returns:
        0 when the tests are written and pass the runner's checks, 1 otherwise.
    """
    console, running = session.console, chat_running(session, number)
    running.steps.enter(STEP_TESTS)
    task = chat_task(session, running)
    if task is None:
        console.say(f"The last review of {milestone(number)} has no finding about tests.", "green")
        return 0
    run, verdict = run_attempts(session, running, partial(writer_try, session, running, task))
    return tests_result(console, number, run, verdict)


def tests_result(console: Console, number: int, run: ClaudeRun, verdict: Verdict) -> int:
    """Print the end of the report and the verdict of --tests-only. Return the exit code."""
    for line in run.lines[-TAIL_LINES:]:
        console.say(line)
    if verdict.outcome == OUTCOME_BLOCKED:
        console.say(f"{milestone_at_start(number)} is blocked: read its Blocked entry.", "yellow")
        return 1
    if verdict.outcome != OUTCOME_DONE:
        console.say(f"{milestone_at_start(number)}: {verdict.reason}", "red")
        return 1
    console.say(f"The tests of {milestone(number)} are written and pass the checks.", "green")
    return 0


def review_only(session: Session, number: int) -> int:
    """Run the review of one milestone for a chat step, in a worktree of HEAD, and print it.

    Returns:
        0 when the review ran (with or without findings), 1 when it did not.
    """
    console, running = session.console, chat_running(session, number)
    running.steps.enter(STEP_REVIEW)
    run, verdict = run_review(session, running, SESSION_REVIEW)
    if verdict.outcome != OUTCOME_DONE:
        console.say(f"The review of {milestone(number)} did not run: {verdict.reason}", "red")
        return 1
    findings = finding_lines(run.lines)
    for finding in findings or ["NO FINDINGS"]:
        console.say(finding)
    if any(is_test_finding(finding) for finding in findings):
        command = f"python scripts/milestones-runner.py --tests-only M{number} --review-findings"
        console.say(f"Findings about tests go to a test session: {command}", "yellow")
    return 0


def run_chat_step(
    options: Options, console: Console, paths: Paths, step: Callable[[Session], int]
) -> int:
    """Run --tests-only or --review-only; print a stop instead of a traceback. Return the code."""
    try:
        return step(chat_session(options, console, paths))
    except RunStoppedError as stop:
        console.say(stop.message, stop.color)
        for line in stop.details:
            console.say(line)
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run one chat step, or clear the screen and run the milestones with the live table.

    Args:
        argv: The command-line arguments; None means sys.argv.

    Returns:
        0 when the range (or the chat step) is done, 1 when a milestone, a human test or the live
        checks stopped the run, 130 after Ctrl+C.
    """
    options = parse_args(argv)
    console = start_console()
    paths = Paths(Path(__file__).resolve().parent.parent)
    if options.tests_only is not None:
        return run_chat_step(
            options, console, paths, partial(tests_only, number=options.tests_only)
        )
    if options.review_only is not None:
        step = partial(review_only, number=options.review_only)
        return run_chat_step(options, console, paths, step)
    console.clear_screen()
    state = RunState(total=0, stopwatch=Stopwatch())
    return run_guarded(options, console, paths, state)


if __name__ == "__main__":
    sys.exit(main())
