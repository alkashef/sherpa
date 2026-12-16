"""Run the project's checks and tests, for Python and for the web.

Python: ruff, mypy, one class per file, pytest. Web: ESLint, tsc, Prettier, Stylelint,
`node --test`. Both: module boundaries.

Two hooks run it, and so can you:
    python scripts/check.py            # everything. The git pre-commit hook runs this.
    python scripts/check.py --edited   # one edited file, with a Claude Code hook's JSON on stdin
    python scripts/check.py --before-edit  # before an edit: refused while the runner works
    python scripts/check.py --runner   # tells whether the milestone runner works (exit 2 if so)

The full run prints one line for each check of the project's stack, with its result: `passed`,
`failed` or `skipped`. A skipped line gives the reason, such as `skipped  mypy (no Python in
src/)`. Then the output of each failed check goes to standard error. The last line is
`All checks passed.` when no check failed. A project with no `ruff.toml` and no `package.json`
has no check, and the run prints `No check applied.`

Each check runs once there is something for it to check. Python (with `ruff.toml`): ruff always,
mypy and one class per file once `src/` holds Python, pytest with the 80% branch-coverage
floor once `tests/` holds a `test_*.py`. Web (with `package.json`): ESLint and tsc (with
`eslint.config.js`) once `src/` or `tests/` holds JavaScript, Prettier once they hold
JavaScript, CSS or HTML, Stylelint once `src/` holds CSS, `node --test` once `tests/` holds a
`*.test.js`. Module boundaries, with one line for the two stacks, once the design has rows for
it.

The static checks run first. When ruff check, mypy, ESLint or tsc fails, pytest and `node --test`
do not run, and their lines say `skipped` with the failed check, such as `skipped  pytest (a
static check failed: mypy)` (RUN-34). Code with no test still fails.

Code with no test fails. The pytest check fails when `src/` holds Python code and `tests/` holds
no `test_*.py`. A Python file is code when it holds a statement other than a docstring, so a new
project with an empty package file can still commit. The `node --test` check fails when `src/`
holds a JavaScript file and `tests/` holds no `*.test.js`. A file under `tests/live/` does not
count as a test, because the normal test runs skip that folder. When every staged file is under
`docs/`, the tests are skipped (the other checks still run): a commit of the plan or the spec
alone cannot change a test result.

Tests that passed on the same files are not run again. After a full run in which every check
passed and a test ran, the script saves one hash to `.claude/logs/tested.txt`: the tree of the
files that the tests saw (`git add -A` into a copy of the index, then `git write-tree`), the
Python version, `pip freeze` and, with `package.json`, `npm ls --all`. A later full run skips
pytest and `node --test` when the hash is the same, with the reason `passed on these files and
versions`. A change of a file, or a package installed or removed, gives another hash, and the
tests run. A file that git ignores is not in the hash, and neither is `docs/` (RUN-29): a build
session deletes its milestone from the plan after the checks, and its commit must not run the
suite again. In a meas3 milestone, the whole suite ran four times for one commit, once for 482
seconds. Each Markdown file outside `src/` and `tests/` (`README.md`, `CLAUDE.md`,
`.claude/rules/`) is not in the hash either (RUN-63): in unison, a commit that changed one line of
`CLAUDE.md` ran the full check for 16 minutes.

Timed tests (RUN-54): a test that asserts an elapsed time carries the marker `timed`
(`@pytest.mark.timed`, registered in pytest.ini). Coverage and load make such a test fail at
random, so pytest runs in two passes: `-m "not timed"` with the coverage floor, then `-m timed`
without coverage. A failure of the timed pass is a warning, not a failure: its line says
`warning`, a `WARN:` line names each slow test, and the checks still pass. Each slow test adds
a row to `.claude/logs/timed.csv` (the date, the test, its requirement ID, its seconds, and
`battery` or `mains`), which the runner turns into rows of `docs/bugs.md`. In a chat, the session
adds the row to `docs/bugs.md` in the same commit (CLAUDE.md). The milestone runner takes the two
passes from this script. The check `timed marker` fails a test that reads the clock
(`perf_counter`, `monotonic`, `time.time`, or their `_ns` forms) in its body and has no `timed`
marker on the test, its class or its module (`pytestmark`).

Parallel tests (RUN-31): the untimed pass runs in `test_processes` processes of pytest-xdist
(`-n`), from config/sherpa.json, or 4 when the file or the key is missing. The timed pass runs
in one process, so that the load of the other tests does not change its times.

One class per file: a Python file under `src/` defines at most one class at the top level.

Plain docs: `scripts/ste_lint.py` lints README.md, CLAUDE.md and docs/*.md for Simplified Technical
English. A file of 100 words or more fails over 2.5 marks for each 100 words, and a sentence of 12
words or more fails when two of these files hold it.

UTF-8 text: each staged text file must be valid UTF-8 and must not hold the replacement character
U+FFFD, the mark of a text that was read in a wrong encoding. A shell can write a file in another
encoding (Windows PowerShell 5.1 writes in the ANSI code page). A file with a NUL byte in its first
8000 bytes is binary, as git counts it, and is skipped. The check is skipped when nothing is
staged, and in a project with no check of a stack.

Module boundaries: `docs/design.md` can hold a table under `### 2.4 Module boundaries`, with the
columns `Module` and `May import`. A module is a folder or a file under `src/`, written as a path
(`src/payments`). A Python or JavaScript file of a listed module must not import another listed
module that its row does not permit. An import of something that the table does not list is
always permitted. In Python, the check reads absolute imports from the project root, such as
`import src.payments`. In JavaScript, it reads each `import`, `export ... from` and `require`
that names a file: a path from the file (`./api.js`, `../orders/store.js`) or from the project
root (`/src/api.js`, `src/api.js`). An import of a package names no file.

The full run exits 2 if anything fails, so that git refuses the commit. With --edited, ruff,
ESLint, Stylelint and Prettier fix what they can in that one file (tests do not run). Ruff leaves
an unused import (F401) alone there: a session often adds an import one edit before the line that
uses it. The full run still reports it. The check of one class per file also runs, for an edited
Python file under `src/`. The rest goes back to Claude as a JSON `block` decision on stdout
(exit 0). Claude Code may run hooks in PowerShell,
which turns every failing exit code into 1, so an exit code alone would not reach Claude. A tool
that is not installed fails the full run, but is skipped after an edit.

The runner's lock: while `scripts/milestones-runner.py` runs the milestones, it writes its
process ID to `.claude/logs/runner.lock`. Before each edit, the Claude Code hook runs
--before-edit, which refuses the edit with a JSON `deny` decision while that process lives,
because an edit from a chat goes into the tree of the runner's session. The sessions of the runner
carry its process ID in SHERPA_RUNNER, and may edit. A lock whose process ended counts as no lock.

The time of the checks (RUN-53): at the end of a full run, the script adds one row to
`.claude/logs/checks.csv`: the start time, the total seconds, the result (`passed` or `failed`),
the caller and the seconds of each check that takes time (ruff, mypy, pytest, ESLint, tsc and
`node --test`, empty when the check did not run). The caller comes from SHERPA_CALLER: the git
pre-commit hook sets `hook`, the runner sets `runner` for its sessions and its own checks, and a
run with no such variable is a `session`. --edited, --before-edit and --runner write no row.

The start of the checks: a full run first makes `.claude/logs/check-started.txt`, with its start
time, when the file is missing. The runner deletes the file when a build session starts, and
reads the time of the file: in its table, the build session goes from the step Code to the step
Check & commit at the first full run. The full run of the commit hook comes later, and does not
change the file.
"""

import argparse
import ast
import csv
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable
from functools import cache
from importlib.util import find_spec
from pathlib import Path
from typing import NamedTuple, TextIO
from xml.etree import ElementTree

from sherpa import documents

ROOT = Path(__file__).resolve().parent.parent
FAILED = 2
JS_SUFFIXES = {".js", ".mjs", ".cjs", ".ts"}
WEB_SUFFIXES = JS_SUFFIXES | {".css", ".html"}
DOCS_PREFIX = "docs/"
# RUN-29, RUN-63: the files that leave the hash of the tests: docs/, and each Markdown file
# outside src/ and tests/ (README.md, CLAUDE.md, .claude/rules/). A test can read a Markdown
# file of tests/.
UNTESTED_FILES = (
    DOCS_PREFIX,
    ":(glob)**/*.md",
    ":(exclude,glob)src/**",
    ":(exclude,glob)tests/**",
)
LIVE = "live"  # tests/live/ holds the live checks, and scripts/live_checks.py runs them
PASS, FAIL, SKIP, WARN = "passed", "failed", "skipped", "warning"
NO_PYTHON = "no Python in src/"
NO_WEB = "no JavaScript, CSS or HTML in src/ or tests/"
ONE_CLASS = "one class per file"
UTF8 = "UTF-8 text"
PLAIN_DOCS = "plain docs"
# CLAUDE.md repeats the purpose of README.md on purpose, so the repeated check leaves it out.
STE_OPTIONS = (
    "--fail-over",
    "2.5",
    "--min-words",
    "100",
    "--repeated",
    "12",
    "--repeated-skip",
    "CLAUDE.md",
)
REPLACEMENT_CHARACTER = chr(0xFFFD)  # what a decoder puts in place of a byte it cannot read
BINARY_PROBE = 8000  # git counts a file as binary when a NUL byte is in its first 8000 bytes
BOUNDARIES = "module boundaries"
BOUNDARIES_HEADING = "Module boundaries"
# A file that JavaScript names in an import: after `from`, `import`, `import(` or `require(`.
SCRIPT_IMPORT = re.compile(
    r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)(["'])([^"'\n]+)\1"""
)
COMMENT_STARTS = ("//", "/*", "*")
ROOT_PREFIXES = ("/src/", "src/")  # an import path from the project root
LOGS = Path(".claude") / "logs"  # the folder of the logs, which git ignores
TESTED = LOGS / "tested.txt"  # the hash of the last full pass with tests
TESTED_SKIP = "passed on these files and versions"
TEST_CHECKS = ("pytest", "node --test")
# RUN-34: when one of these fails, the tests of both stacks do not run.
STATIC_CHECKS = ("ruff check", "mypy", "eslint", "tsc")
STATIC_SKIP = "a static check failed: "
# RUN-54: the two passes of pytest. The runner takes them from here, so that the two stay the same.
TIMED_MARKER = "timed"
UNTIMED_PASS = ("-m", f"not {TIMED_MARKER}")
TIMED_PASS = ("-m", TIMED_MARKER)
TIMED_CHECK = "pytest timed"
SHERPA_CONFIG = Path("config") / "sherpa.json"  # the settings of sherpa (RUN-31)
DEFAULT_PROCESSES = 4  # the processes of the untimed pass when the config gives none
MARKER_CHECK = "timed marker"
PYTEST_NO_TESTS = 5  # the exit code of pytest when it collected no test
TIMED_LOG = LOGS / "timed.csv"  # the slow tests, for the runner (RUN-54)
# USER-35c: the events of the dashboard. check.py adds the flaky tests: a full run whose tests
# failed, then a full run whose tests passed on the same hash of the files.
EVENTS_LOG = LOGS / "events.csv"
EVENTS_HEADER = ("start", "id", "event", "detail")
EVENT_TESTS_FAILED, EVENT_FLAKY = "tests-failed", "flaky"
TIMED_HEADER = ("date", "test", "requirement", "seconds", "power")
CLOCK_NAMES = frozenset({"perf_counter", "perf_counter_ns", "monotonic", "monotonic_ns"})
TIME_NAMES = frozenset({"time", "time_ns"})  # time.time() and time.time_ns()
# A requirement ID in a test name: test_nfr_003_search_is_fast names NFR-003.
NAMED_ID = re.compile(r"(?:^|_)([A-Za-z][A-Za-z0-9]*)_(\d{3,})(?=_|$|\[)")
NOT_REQUIREMENTS = frozenset({"EX", "SCN", "DEC", "TEST"})
TIMED_MARK = re.compile(rf"\bmark\.{TIMED_MARKER}\b")  # @pytest.mark.timed, or in pytestmark
AC_LINE_STATUS = {0: "battery", 1: "mains"}  # the field ACLineStatus of SYSTEM_POWER_STATUS
RUNNER_LOCK = LOGS / "runner.lock"  # the runner's process ID, while it runs
RUNNER_VARIABLE = "SHERPA_RUNNER"  # the runner's process ID, in the environment of its sessions
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259  # the exit code of a Windows process that still runs
CHECKS_LOG = LOGS / "checks.csv"  # one row for each full run (RUN-53)
CHECK_STARTED = LOGS / "check-started.txt"  # the first full run after the runner deleted it
# USER-35b: the JUnit report of the untimed pass, and the slowest tests of each full run.
TESTS_REPORT = LOGS / "tests.xml"
SLOWEST_LOG = LOGS / "slowest.csv"
SLOWEST_HEADER = ("start", "seconds", "test")
SLOWEST_COUNT = 10
# USER-35d: the coverage of each full run in which the tests passed.
COVERAGE_REPORT = LOGS / "coverage.json"
COVERAGE_LOG = LOGS / "coverage.csv"
COVERAGE_HEADER = ("start", "branches", "requirements")
REQUIREMENT_SUMMARY = re.compile(r"^(\d+) requirement IDs: (.+)\.$")
COVERED_STATES = ("tested", "manual")  # the states of spec_coverage.py that count as covered
CALLER_VARIABLE = "SHERPA_CALLER"  # who runs the checks: hook, runner, or session when not set
CALLER_SESSION = "session"
# The columns of checks.csv after the caller, with the checks whose seconds each one adds up.
TIMED_COLUMNS = {
    "ruff": ("ruff check", "ruff format"),
    "mypy": ("mypy",),
    "pytest": ("pytest",),
    "pytest_timed": (TIMED_CHECK,),
    "eslint": ("eslint",),
    "tsc": ("tsc",),
    "node_test": ("node --test",),
}
CHECKS_HEADER = ("start", "seconds", "result", "caller", *TIMED_COLUMNS)


class Result(NamedTuple):
    """The result of one check. `detail` is the reason of a skip, or the report of a failure.

    `seconds` is the time of the command of the check, or 0 when no command ran.
    """

    name: str
    state: str
    detail: str = ""
    seconds: float = 0.0


class Slow(NamedTuple):
    """A timed test that failed: its name, the requirement ID that its name holds, its seconds."""

    test: str
    requirement: str
    seconds: float


def run(command: list[str], extra: dict[str, str] | None = None) -> tuple[int, str]:
    """Run a command in the project root. Return its exit code and its output, without colors.

    `extra` holds more environment variables for the command.
    """
    result = subprocess.run(
        command,
        cwd=ROOT,
        env={**os.environ, "NO_COLOR": "1", "FORCE_COLOR": "0", **(extra or {})},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.returncode, (result.stdout + result.stderr).strip()


def python_tool(*args: str) -> list[str]:
    """Return the command that runs a Python tool from this environment."""
    return [sys.executable, "-m", *args]


def has_files(folders: list[str], suffixes: set[str]) -> bool:
    """Return True if any of the folders holds a file with one of the suffixes."""
    return any(p.suffix in suffixes for folder in folders for p in (ROOT / folder).rglob("*"))


def has_tests(pattern: str) -> bool:
    """Return True if `tests/` holds a file whose name matches the pattern.

    A file under `tests/live/` does not count: the normal test runs skip that folder.
    """
    tests = ROOT / "tests"
    return any(path.relative_to(tests).parts[0] != LIVE for path in tests.rglob(pattern))


def staged_files() -> list[str]:
    """Return the paths staged for the next commit; a moved file lists both of its paths."""
    git = shutil.which("git") or "git"
    code, output = run([git, "diff", "--cached", "--name-only", "--no-renames"])
    return output.splitlines() if code == 0 else []


def staged_bytes(path: str) -> bytes | None:
    """Return the staged content of a file, or None when the index has none (a deleted file)."""
    git = shutil.which("git") or "git"
    done = subprocess.run([git, "show", f":{path}"], cwd=ROOT, capture_output=True, check=False)
    return done.stdout if done.returncode == 0 else None


def encoding_problems(paths: list[str]) -> list[str]:
    """Return one message for each staged text file that is not clean UTF-8."""
    problems: list[str] = []
    for path in paths:
        data = staged_bytes(path)
        if data is None or b"\0" in data[:BINARY_PROBE]:
            continue
        if REPLACEMENT_CHARACTER in data.decode("utf-8", errors="replace"):
            problems.append(
                f"{path} is not valid UTF-8, or it holds the character U+FFFD. Write the file "
                "again with the Edit or Write tool, not through the shell."
            )
    return problems


def encoding_result() -> Result:
    """Return the result of the check that each staged text file is UTF-8."""
    staged = staged_files()
    if not staged:
        return Result(UTF8, SKIP, "no staged file")
    return problems_result(UTF8, encoding_problems(staged))


def docs_result() -> Result:
    """Return the result of the lint of the docs that a person reads (scripts/ste_lint.py)."""
    script = ROOT / "scripts" / "ste_lint.py"
    names = [name for name in ("README.md", "CLAUDE.md") if (ROOT / name).is_file()]
    names += sorted(relative(path) for path in (ROOT / "docs").glob("*.md"))
    if not script.is_file() or not names:
        return Result(PLAIN_DOCS, SKIP, "no scripts/ste_lint.py, or no doc to lint")
    code, output = run([sys.executable, str(script), *STE_OPTIONS, *names])
    return (
        failure(PLAIN_DOCS, "python scripts/ste_lint.py", output)
        if code
        else Result(PLAIN_DOCS, PASS)
    )


def only_docs_staged() -> bool:
    """Return True if files are staged and every one of them is under `docs/`."""
    staged = staged_files()
    return bool(staged) and all(path.startswith(DOCS_PREFIX) for path in staged)


def why_not_runnable(command: list[str]) -> str:
    """Return why a check cannot run (its tool is not installed), or '' if it can."""
    if command[1:2] == ["-m"]:
        plugins = {"pytest_cov": "--cov=src" in command, "xdist": "-n" in command}
        modules = [command[2], *(module for module, used in plugins.items() if used)]
        names = {"xdist": "pytest-xdist"}
        missing = [names.get(m, m.replace("_", "-")) for m in modules if find_spec(m) is None]
        if missing:
            return f"`{'`, `'.join(missing)}` not installed in this environment. See the README."
        return ""
    if shutil.which(command[0]) is None:
        return f"`{Path(command[0]).name}` is not installed."
    if not (ROOT / "node_modules").is_dir():
        return "The JavaScript tools are not installed. Run `npm install`."
    return ""


def label(command: list[str]) -> str:
    """Return a short name for a command, such as `ruff check .` or `npm run lint`."""
    words = command[2:] if command[1:2] == ["-m"] else [Path(command[0]).stem, *command[1:]]
    return " ".join(words)


def failure(name: str, title: str, problem: str) -> Result:
    """Return a failed result. Its report starts with the title, then gives the problem."""
    return Result(name, FAIL, f"`{title}` failed:\n{problem}")


def command_result(name: str, command: list[str]) -> Result:
    """Run the command of a check and return its result. A tool that is not installed fails."""
    problem = why_not_runnable(command)
    started = time.monotonic()
    if not problem:
        code, output = run(command)
        problem = output if code else ""
    result = failure(name, label(command), problem) if problem else Result(name, PASS)
    return result._replace(seconds=time.monotonic() - started)


def problems_result(name: str, problems: list[str]) -> Result:
    """Return the result of a check that this script does itself, from the problems it found."""
    return failure(name, name, "\n".join(problems)) if problems else Result(name, PASS)


def tests_result(name: str, command: list[str], pattern: str, code: str) -> Result:
    """Return the result of a test check. Code with no test fails.

    Args:
        name: The name of the check.
        command: The command that runs the tests.
        pattern: The file name pattern of a test, such as `test_*.py`.
        code: The language of the code that `src/` holds, or '' when it holds none.
    """
    if only_docs_staged():
        return Result(name, SKIP, f"only files under {DOCS_PREFIX} are staged")
    if has_tests(pattern):
        if tested_before():
            return Result(name, SKIP, TESTED_SKIP)
        return command_result(name, command)
    if code:
        problem = f"`src/` holds {code} code, and `tests/` holds no `{pattern}` file. Write a test."
        return failure(name, name, problem)
    return Result(name, SKIP, f"no {pattern} in tests/")


def process_count() -> int:
    """Return `test_processes` of config/sherpa.json, or 4 when the file or the key is missing."""
    try:
        settings = json.loads((ROOT / SHERPA_CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFAULT_PROCESSES
    value = settings.get("test_processes") if isinstance(settings, dict) else None
    return value if isinstance(value, int) and value > 0 else DEFAULT_PROCESSES


def untimed_pass() -> tuple[str, ...]:
    """Return the options of the untimed pass: no timed test, in parallel processes (RUN-31)."""
    return (*UNTIMED_PASS, "-n", str(process_count()))


def power_source() -> str:
    """Return `battery` or `mains`, from GetSystemPowerStatus on Windows, else `unknown`."""
    if sys.platform != "win32":
        return "unknown"
    status = (ctypes.c_ubyte * 12)()  # SYSTEM_POWER_STATUS: 4 bytes, then 2 DWORDs
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return "unknown"
    return AC_LINE_STATUS.get(status[0], "unknown")


def requirement_of(test: str) -> str:
    """Return the requirement ID that a test name holds (test_nfr_003_x gives NFR-003), or ''."""
    for found in NAMED_ID.finditer(test):
        if found[1].upper() not in NOT_REQUIREMENTS:
            return f"{found[1].upper()}-{found[2]}"
    return ""


def slow_tests(report: Path) -> list[Slow]:
    """Return each test that failed in a JUnit report of pytest, with its seconds."""
    slow: list[Slow] = []
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            name = case.get("name", "")
            test = f"{case.get('classname', '')}::{name}"
            slow.append(Slow(test, requirement_of(name), float(case.get("time", "0") or 0)))
    return slow


def record_slow(slow: list[Slow]) -> None:
    """Add one row for each slow test to .claude/logs/timed.csv, for the runner (RUN-54)."""
    if not slow:
        return
    path = ROOT / TIMED_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    new, date, power = not path.is_file(), time.strftime("%Y-%m-%d"), power_source()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if new:
            writer.writerow(TIMED_HEADER)
        for test in slow:
            writer.writerow([date, test.test, test.requirement, f"{test.seconds:.2f}", power])


def run_timed(paths: Iterable[str] = ()) -> tuple[int, str, list[Slow]]:
    """Run the timed pass of pytest, without coverage, and record each slow test (RUN-54).

    The milestone runner calls it too, with the older test files, so that its pass is the same.

    Returns:
        The exit code of pytest, its output, and the tests that failed.
    """
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "timed.xml"
        code, output = run(python_tool("pytest", "-q", *TIMED_PASS, f"--junitxml={report}", *paths))
        slow = slow_tests(report) if report.is_file() else []
    record_slow(slow)
    return code, output, slow


def warn_lines(slow: list[Slow], output: str) -> str:
    """Return the WARN line of each slow test, or of the timed pass when it names no test."""
    if not slow:
        return f"WARN: the timed tests failed, and a timed test is not a failure:\n{output}"
    power = power_source()
    return "\n".join(
        f"WARN: the timed test {test.test} ({test.requirement or 'no requirement ID'}) failed "
        f"after {test.seconds:.2f} s on {power}. Add its row to docs/bugs.md in this commit."
        for test in slow
    )


def timed_result(untimed: Result) -> Result:
    """Return the result of the timed pass, which runs after the untimed pass passed (RUN-54).

    A failure is a warning: the checks still pass.
    """
    if untimed.state == SKIP:
        return Result(TIMED_CHECK, SKIP, untimed.detail)
    if untimed.state == FAIL:
        return Result(TIMED_CHECK, SKIP, "the untimed tests failed")
    started = time.monotonic()
    code, output, slow = run_timed()
    seconds = time.monotonic() - started
    if code == PYTEST_NO_TESTS:
        return Result(TIMED_CHECK, SKIP, "no timed test", seconds)
    if code == 0:
        return Result(TIMED_CHECK, PASS, seconds=seconds)
    return Result(TIMED_CHECK, WARN, warn_lines(slow, output), seconds)


def test_files() -> list[Path]:
    """Return the `test_*.py` files of `tests/`, outside `tests/live/`, in a fixed order."""
    tests = ROOT / "tests"
    return sorted(p for p in tests.rglob("test_*.py") if p.relative_to(tests).parts[0] != LIVE)


def is_marked(nodes: Iterable[ast.expr]) -> bool:
    """Tell whether one of these decorators or `pytestmark` values holds the `timed` marker."""
    return any(TIMED_MARK.search(ast.unparse(node)) for node in nodes)


def pytestmark_values(body: list[ast.stmt]) -> list[ast.expr]:
    """Return the values given to `pytestmark` in a module or a class."""
    return [
        node.value
        for node in body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets
        )
    ]


def test_functions(
    tree: ast.Module,
) -> list[tuple[ast.FunctionDef | ast.AsyncFunctionDef, list[ast.expr]]]:
    """Return each test function of a module, with the markers of its module and its class."""
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    module = pytestmark_values(tree.body)
    found: list[tuple[ast.FunctionDef | ast.AsyncFunctionDef, list[ast.expr]]] = []
    for node in tree.body:
        if isinstance(node, functions) and node.name.startswith("test"):
            found.append((node, module))
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            around = [*module, *node.decorator_list, *pytestmark_values(node.body)]
            found += [
                (item, around)
                for item in node.body
                if isinstance(item, functions) and item.name.startswith("test")
            ]
    return found


def clock_read(function: ast.AST) -> str:
    """Return the first read of the clock in a test, such as `time.perf_counter`, or ''."""
    for node in ast.walk(function):
        if isinstance(node, ast.Attribute) and (
            node.attr in CLOCK_NAMES
            or (
                node.attr in TIME_NAMES
                and isinstance(node.value, ast.Name)
                and node.value.id == "time"
            )
        ):
            return ast.unparse(node)
        if isinstance(node, ast.Name) and node.id in CLOCK_NAMES:
            return node.id
    return ""


def clock_problems(path: Path) -> list[str]:
    """Return one message for each test of a file that reads the clock with no `timed` marker."""
    tree = parse(path)
    problems: list[str] = []
    for function, around in test_functions(tree) if tree else []:
        read = clock_read(function)
        if read and not is_marked([*around, *function.decorator_list]):
            problems.append(
                f"{relative(path)}:{function.lineno} {function.name} reads the clock ({read}) "
                "and has no `timed` marker. Mark it with @pytest.mark.timed, or take the clock out."
            )
    return problems


def marker_result() -> Result:
    """Return the result of the check that each test that reads the clock is marked `timed`."""
    files = test_files()
    if not files:
        return Result(MARKER_CHECK, SKIP, "no test_*.py in tests/")
    return problems_result(MARKER_CHECK, [p for path in files for p in clock_problems(path)])


def relative(path: Path) -> str:
    """Return the path of a project file from the project root, with forward slashes."""
    return path.relative_to(ROOT).as_posix()


def source_files() -> list[Path]:
    """Return the Python files under `src/`, in a fixed order."""
    return sorted((ROOT / "src").rglob("*.py"))


def script_files() -> list[Path]:
    """Return the JavaScript files under `src/`, in a fixed order."""
    return sorted(p for p in (ROOT / "src").rglob("*") if p.suffix in JS_SUFFIXES)


def parse(path: Path) -> ast.Module | None:
    """Return the syntax tree of a Python file, or None if it does not parse (ruff reports it)."""
    try:
        return ast.parse(path.read_bytes())
    except (SyntaxError, ValueError):
        return None


def is_code(path: Path) -> bool:
    """Return True if a Python file holds a statement other than a docstring."""
    tree = parse(path)
    if tree is None:
        return False
    has_docstring = ast.get_docstring(tree, clean=False) is not None
    return len(tree.body) > (1 if has_docstring else 0)


def class_problems(paths: list[Path]) -> list[str]:
    """Return one message for each Python file that defines more than one top-level class."""
    problems: list[str] = []
    for path in paths:
        tree = parse(path)
        names = [node.name for node in tree.body if isinstance(node, ast.ClassDef)] if tree else []
        if len(names) > 1:
            found = f"{relative(path)} defines {len(names)} classes: {', '.join(names)}."
            problems.append(f"{found} Keep one class in a file.")
    return problems


def one_class_result() -> Result:
    """Return the result of the check of one class per file, for `src/`."""
    files = source_files()
    if not files:
        return Result(ONE_CLASS, SKIP, NO_PYTHON)
    return problems_result(ONE_CLASS, class_problems(files))


def dotted(path: str) -> str:
    """Return a module path of the design (`src/payments`) as a dotted name (`src.payments`).

    The suffix of a file (`src/clock.py`, `src/api.js`) is not part of the name.
    """
    name = Path(path.strip().strip("`").strip("/"))
    if name.suffix in JS_SUFFIXES | {".py"}:
        name = name.with_suffix("")
    return ".".join(name.parts)


def permitted(cell: str) -> set[str]:
    """Return the dotted names of the modules that a `May import` cell lists."""
    names = {dotted(name) for name in cell.split(",")}
    return names - {"", "none"}


def boundaries() -> dict[str, set[str]] | None:
    """Return each module of the design's table with the modules it may import.

    Returns:
        The rows of the table, with dotted names. None when the design has no such table.
    """
    design = documents.path_of(ROOT, "design")
    text = design.read_text(encoding="utf-8") if design.is_file() else ""
    found = documents.find(text.splitlines(), BOUNDARIES_HEADING)
    if "Module" not in found.header or "May import" not in found.header:
        return None
    module, allowed = found.header.index("Module"), found.header.index("May import")
    table: dict[str, set[str]] = {}
    for _, row in found.rows:
        name = dotted(row[module])
        if name:
            table[name] = permitted(row[allowed])
    return table


def owner(name: str, modules: Iterable[str]) -> str:
    """Return the most specific listed module that holds a dotted name, or '' if none does."""
    holders = [module for module in modules if f"{name}.".startswith(f"{module}.")]
    return max(holders, key=len, default="")


def imported_names(tree: ast.Module) -> list[tuple[int, str]]:
    """Return the line and the dotted name of each absolute import in a syntax tree."""
    names: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [(node.lineno, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names += [(node.lineno, f"{node.module}.{alias.name}") for alias in node.names]
    return names


def script_target(path: Path, specifier: str) -> str:
    """Return the dotted name of the project file that a JavaScript import names, or ''.

    A specifier that starts with `.` is a path from the file. One that starts with `/src/` or
    `src/` is a path from the project root. Each other specifier names a package.
    """
    if specifier.startswith("."):
        target = (path.parent / specifier).resolve()
    elif specifier.startswith(ROOT_PREFIXES):
        target = (ROOT / specifier.lstrip("/")).resolve()
    else:
        return ""
    return dotted(relative(target)) if target.is_relative_to(ROOT) else ""


def script_imports(path: Path) -> list[tuple[int, str]]:
    """Return the line and the dotted name of each project file that a JavaScript file imports.

    The file is read as text, one line at a time. A line that starts a comment is skipped.
    """
    names: list[tuple[int, str]] = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for number, line in enumerate(lines, start=1):
        if line.lstrip().startswith(COMMENT_STARTS):
            continue
        targets = (script_target(path, found.group(2)) for found in SCRIPT_IMPORT.finditer(line))
        names += [(number, target) for target in targets if target]
    return names


def imports_of(path: Path) -> list[tuple[int, str]]:
    """Return the line and the dotted name of each import of a Python or JavaScript file."""
    if path.suffix != ".py":
        return script_imports(path)
    tree = parse(path)
    return imported_names(tree) if tree else []


def file_boundary_problems(path: Path, table: dict[str, set[str]]) -> list[str]:
    """Return one message for each import of one file that its module's row does not permit."""
    home = owner(dotted(relative(path)), table)
    problems: list[str] = []
    for line, name in imports_of(path) if home else []:
        target = owner(name, table)
        if target and target != home and target not in table[home]:
            imports = f"{relative(path)}:{line} imports {target.replace('.', '/')}."
            problems.append(f"{imports} The row of {home.replace('.', '/')} does not permit it.")
    return problems


def boundaries_result() -> Result:
    """Return the result of the check of module boundaries, or a skip if the design has no row."""
    table = boundaries()
    if table is None:
        return Result(BOUNDARIES, SKIP, "docs/design.md has no table of module boundaries")
    if not table:
        return Result(BOUNDARIES, SKIP, "the table of module boundaries has no row")
    files = source_files() + script_files()
    problems = [p for path in files for p in file_boundary_problems(path, table)]
    return problems_result(BOUNDARIES, problems)


def files_tree() -> str:
    """Return the git tree of the files that the tests see, or '' when git cannot tell.

    It adds every file that git does not ignore to a copy of the index, so the real index (what
    the next commit holds) does not change. It then removes `docs/` and each Markdown file outside
    `src/` and `tests/` from that copy: an edit of the docs alone cannot change a test result.
    """
    git = shutil.which("git")
    if git is None:
        return ""
    code, index = run([git, "rev-parse", "--git-path", "index"])
    if code:
        return ""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "index"
        if (ROOT / index).is_file():
            shutil.copyfile(ROOT / index, copy)
        extra = {"GIT_INDEX_FILE": str(copy)}
        if run([git, "add", "-A"], extra)[0]:
            return ""
        docs = [git, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", *UNTESTED_FILES]
        if run(docs, extra)[0]:
            return ""
        code, tree = run([git, "write-tree"], extra)
    return tree if code == 0 else ""


def tested_hash() -> str:
    """Return the hash of the files that the tests see and of the installed versions, or ''."""
    tree = files_tree()
    if not tree:
        return ""
    parts = [tree, sys.version, run(python_tool("pip", "freeze", "--all"))[1]]
    if (ROOT / "package.json").is_file():
        parts.append(run([shutil.which("npm") or "npm", "ls", "--all"])[1])
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


@cache
def hash_before_tests() -> str:
    """Return the hash of tested_hash() as it was before the first test check of this run."""
    return tested_hash()


def tested_before() -> bool:
    """Tell whether the tests passed before on the same files and the same installed versions."""
    try:
        saved = (ROOT / TESTED).read_text(encoding="utf-8").strip()
    except OSError:
        return False
    return saved != "" and saved == hash_before_tests()


def save_tested(results: list[Result]) -> None:
    """Save the hash after a full pass in which a test ran, if no file changed during the run."""
    ran = any(result.name in TEST_CHECKS and result.state == PASS for result in results)
    if not ran or any(result.state == FAIL for result in results):
        return
    before = hash_before_tests()
    if before and tested_hash() == before:
        (ROOT / TESTED).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / TESTED).write_text(before + "\n", encoding="utf-8")


def static_skip(results: list[Result]) -> str:
    """Return why the tests do not run: the static checks that failed, or '' (RUN-34)."""
    failed = [r.name for r in results if r.name in STATIC_CHECKS and r.state == FAIL]
    return STATIC_SKIP + ", ".join(failed) if failed else ""


def python_static_results() -> list[Result]:
    """Return the result of each Python check that runs no test, or none with no `ruff.toml`."""
    if not (ROOT / "ruff.toml").is_file():
        return []
    files = source_files()
    return [
        command_result("ruff check", python_tool("ruff", "check", ".")),
        command_result("ruff format", python_tool("ruff", "format", "--check", ".")),
        command_result("mypy", python_tool("mypy")) if files else Result("mypy", SKIP, NO_PYTHON),
        one_class_result(),
        boundaries_result(),
        marker_result(),
    ]


def python_test_results(skip: str) -> list[Result]:
    """Return the results of the two passes of pytest, or two skips when `skip` gives a reason.

    The skip needs a test to skip: code with no test still fails.
    """
    if not (ROOT / "ruff.toml").is_file():
        return []
    if skip and has_tests("test_*.py"):
        return [Result("pytest", SKIP, skip), Result(TIMED_CHECK, SKIP, skip)]
    coverage = ["--cov=src", "--cov-branch", "--cov-fail-under=80"]
    code = "Python" if any(is_code(path) for path in source_files()) else ""
    reports = [
        f"--junitxml={TESTS_REPORT.as_posix()}",
        "--cov-report=term",
        f"--cov-report=json:{COVERAGE_REPORT.as_posix()}",
    ]
    for old in (TESTS_REPORT, COVERAGE_REPORT):
        (ROOT / old).unlink(missing_ok=True)  # a report of an older run is not this run's
    untimed = python_tool("pytest", "-q", *coverage, *untimed_pass(), *reports)
    tests = tests_result("pytest", untimed, "test_*.py", code)
    return [tests, timed_result(tests)]


def npm_command(script: str) -> list[str]:
    """Return the command that runs a script of package.json."""
    return [shutil.which("npm") or "npm", "run", script]


def npm_result(name: str, script: str, skip: str) -> Result:
    """Run a script of package.json and return its result, or a skip if `skip` gives a reason."""
    return Result(name, SKIP, skip) if skip else command_result(name, npm_command(script))


def lint_skip() -> str:
    """Return why ESLint and tsc have nothing to check, or '' if they have."""
    if not (ROOT / "eslint.config.js").is_file():
        return "no eslint.config.js"
    return "" if has_files(["src", "tests"], JS_SUFFIXES) else "no JavaScript in src/ or tests/"


def web_static_results() -> list[Result]:
    """Return the result of each web check that runs no test, or none with no `package.json`."""
    if not (ROOT / "package.json").is_file():
        return []
    lint = lint_skip()
    web = has_files(["src", "tests"], WEB_SUFFIXES)
    css = has_files(["src"], {".css"})
    # A project with Python already has the line of the module boundaries.
    boundary = [] if (ROOT / "ruff.toml").is_file() else [boundaries_result()]
    return [
        npm_result("eslint", "lint", lint),
        npm_result("tsc", "typecheck", lint),
        npm_result("prettier", "format:check", "" if web else NO_WEB),
        npm_result("stylelint", "lint:css", "" if css else "no CSS in src/"),
        *boundary,
    ]


def web_test_results(skip: str) -> list[Result]:
    """Return the result of `node --test`, or a skip when `skip` gives a reason and a test exists.

    Code with no test still fails.
    """
    if not (ROOT / "package.json").is_file():
        return []
    if skip and has_tests("*.test.js"):
        return [Result("node --test", SKIP, skip)]
    code = "JavaScript" if has_files(["src"], JS_SUFFIXES) else ""
    return [tests_result("node --test", npm_command("test"), "*.test.js", code)]


def stack_results() -> list[Result]:
    """Return the results of both stacks: the static checks first, then the tests (RUN-34).

    The tests of both stacks do not run when ruff, mypy, ESLint or tsc failed: a type error shows
    in about a minute, and the tests can take many more. The skip line names the failed check, so
    that nobody reads it as a pass.
    """
    python, web = python_static_results(), web_static_results()
    skip = static_skip(python + web)
    return [*python, *python_test_results(skip), *web, *web_test_results(skip)]


def inventory_line(result: Result) -> str:
    """Return the line of one check: its result, its name, and the reason of a skip."""
    reason = f" ({result.detail})" if result.state == SKIP else ""
    return f"{result.state:<9}{result.name}{reason}"


def column_seconds(results: list[Result], names: tuple[str, ...]) -> str:
    """Return the seconds of the checks with these names, or '' when none of them ran."""
    ran = [result.seconds for result in results if result.name in names and result.state != SKIP]
    return f"{sum(ran):.1f}" if ran else ""


def slowest_tests(report: Path) -> list[tuple[str, float]]:
    """Return the slowest tests of a JUnit report of pytest, with their seconds, slowest first."""
    try:
        cases = list(ElementTree.parse(report).getroot().iter("testcase"))
    except (OSError, ElementTree.ParseError):
        return []
    times = [
        (f"{case.get('classname', '')}::{case.get('name', '')}", float(case.get("time") or 0))
        for case in cases
    ]
    return sorted(times, key=lambda item: item[1], reverse=True)[:SLOWEST_COUNT]


def log_slowest(started: str) -> None:
    """Add the slowest tests of this full run to .claude/logs/slowest.csv, when pytest ran."""
    slowest = slowest_tests(ROOT / TESTS_REPORT)
    if slowest:
        rows = [[started, f"{seconds:.1f}", test] for test, seconds in slowest]
        append_rows(SLOWEST_LOG, SLOWEST_HEADER, rows)


def append_rows(log: Path, header: Iterable[str], rows: list[list[str]]) -> None:
    """Add rows to a log of .claude/logs/; a new file gets the header first."""
    path = ROOT / log
    new = not path.is_file()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if new:
            writer.writerow(header)
        writer.writerows(rows)


def last_test_event() -> tuple[str, str]:
    """Return the event and the detail of the last row of events.csv about the tests, or ''."""
    try:
        with (ROOT / EVENTS_LOG).open(encoding="utf-8", newline="") as file:
            rows = list(csv.DictReader(file))
    except (OSError, csv.Error):
        return "", ""
    kinds = (EVENT_TESTS_FAILED, EVENT_FLAKY)
    empty: dict[str, str] = {}
    last = next((row for row in reversed(rows) if row.get("event") in kinds), empty)
    return last.get("event") or "", last.get("detail") or ""


def log_flaky(started: str, results: list[Result]) -> None:
    """Add a failed pytest pass to events.csv, and a pass on the hash of that failure as flaky."""
    state = next((result.state for result in results if result.name == "pytest"), SKIP)
    if state not in (PASS, FAIL):
        return
    files = hash_before_tests()
    if state == FAIL:
        event = EVENT_TESTS_FAILED
    elif state == PASS and files and last_test_event() == (EVENT_TESTS_FAILED, files):
        event = EVENT_FLAKY
    else:
        return
    append_rows(EVENTS_LOG, EVENTS_HEADER, [[started, "", event, files]])


def branch_share() -> str:
    """Return the share of the branches of src/ that the tests ran, from the JSON report, or ''."""
    try:
        totals = json.loads((ROOT / COVERAGE_REPORT).read_text(encoding="utf-8"))["totals"]
        return f"{totals['covered_branches'] / totals['num_branches']:.4f}"
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return ""


def requirement_share() -> str:
    """Return the share of the requirements with a test or a human check, or '' with none.

    The count comes from the summary line of `spec_coverage.py`, such as
    "4 requirement IDs: 1 missing, 3 tested.".
    """
    script = ROOT / "scripts" / "spec_coverage.py"
    if not script.is_file():
        return ""
    _, output = run([sys.executable, str(script)])
    for line in output.splitlines():
        match = REQUIREMENT_SUMMARY.match(line.strip())
        if match and int(match[1]):
            counts = (part.split(" ", 1) for part in match[2].split(", "))
            covered = sum(int(n) for n, state in counts if state in COVERED_STATES)
            return f"{covered / int(match[1]):.4f}"
    return ""


def log_coverage(started: str, results: list[Result]) -> None:
    """Add the branch and the requirement coverage of a full pass of pytest to coverage.csv."""
    if next((result.state for result in results if result.name == "pytest"), SKIP) != PASS:
        return
    branches, requirements = branch_share(), requirement_share()
    if branches or requirements:
        append_rows(COVERAGE_LOG, COVERAGE_HEADER, [[started, branches, requirements]])


def log_checks(started: str, seconds: float, results: list[Result]) -> None:
    """Add the row of this full run to .claude/logs/checks.csv; a new file gets the header first."""
    path = ROOT / CHECKS_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    state = FAIL if any(result.state == FAIL for result in results) else PASS
    caller = os.environ.get(CALLER_VARIABLE) or CALLER_SESSION
    columns = [column_seconds(results, names) for names in TIMED_COLUMNS.values()]
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if new:
            writer.writerow(CHECKS_HEADER)
        writer.writerow([started, f"{seconds:.1f}", state, caller, *columns])
    log_slowest(started)
    log_flaky(started, results)
    log_coverage(started, results)


def record_start() -> str:
    """Return the start of this full run, and write it to .claude/logs/check-started.txt.

    The file is written only when it is missing. The runner deletes the file when a build
    session starts, and reads the time of the file: from then on, the build session is in the
    step Check & commit of its table. A later full run, such as the run of the commit hook,
    leaves the file as it is.
    """
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    path = ROOT / CHECK_STARTED
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(f"{started}\n")
    except FileExistsError:
        pass
    return started


def printable(text: str, stream: TextIO) -> str:
    """Return the text with an escape for each character that the stream cannot encode.

    A Windows console can use a code page such as cp1252, and a tool output can hold any character.
    """
    encoding = stream.encoding or "utf-8"
    return text.encode(encoding, errors="backslashreplace").decode(encoding)


def print_lines(results: list[Result]) -> None:
    """Print the line of each check, then the WARN lines of a warning (RUN-54)."""
    for result in results:
        print(printable(inventory_line(result), sys.stdout))
    for result in results:
        if result.state == WARN:
            print(printable(result.detail, sys.stdout))


def print_failures(failures: list[str]) -> None:
    """Print the report of each failure to stderr, after the lines of the checks on stdout."""
    sys.stdout.flush()
    print(printable("\n\n".join(failures), sys.stderr), file=sys.stderr)


def check_all() -> int:
    """Run every check, print the line of each one, then each failure. Return 0 or FAILED.

    A run with at least one check adds its row to .claude/logs/checks.csv (RUN-53).
    """
    started, clock = record_start(), time.monotonic()
    results = stack_results()
    if results:
        results = [encoding_result(), docs_result(), *results]
    print_lines(results)
    failures = [result.detail for result in results if result.state == FAIL]
    if failures:
        print_failures(failures)
        log_checks(started, time.monotonic() - clock, results)
        return FAILED
    save_tested(results)
    if results:
        log_checks(started, time.monotonic() - clock, results)
    print("All checks passed." if results else "No check applied.")
    return 0


def edited_file(hook_input: str) -> Path | None:
    """Return the file a Claude Code hook says was edited, if it is a file in this project."""
    tool_input = json.loads(hook_input or "{}").get("tool_input", {})
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    path = (ROOT / raw).resolve()
    return path if raw and path.is_relative_to(ROOT) and path.is_file() else None


def node_tool(name: str) -> str | None:
    """Return the path of a tool `npm install` put in node_modules, or None."""
    return shutil.which(name, path=str(ROOT / "node_modules" / ".bin"))


def web_fix_commands(path: Path, relative_path: str) -> list[list[str]]:
    """Return the linter's fixes (ESLint or Stylelint), then Prettier's formatting, for one file."""
    linter = (
        "stylelint" if path.suffix == ".css" else "eslint" if path.suffix in JS_SUFFIXES else ""
    )
    commands: list[list[str]] = []
    for tool, option in [(linter, "--fix"), ("prettier", "--write")]:
        executable = node_tool(tool) if tool else None
        if executable:
            commands.append([executable, option, relative_path])
    return commands


def fix_commands(path: Path) -> list[list[str]]:
    """Return the commands that fix one file and report what they cannot fix.

    Python is formatted before the fixes (so line breaks do not count as errors) and after them
    (so a fix leaves no blank line behind). The fixes leave an unused import (F401): the next edit
    can use it, and the full run reports it if no edit does.
    """
    relative_path = str(path.relative_to(ROOT))
    if path.suffix == ".py" and (ROOT / "ruff.toml").is_file():
        formatting = python_tool("ruff", "format", relative_path)
        fixes = python_tool(
            "ruff", "check", "--fix", "--ignore", "F401", "--output-format=concise", relative_path
        )
        return [formatting, fixes, formatting]
    if path.suffix in WEB_SUFFIXES:
        return web_fix_commands(path, relative_path)
    return []


def tool_problems(path: Path) -> list[str]:
    """Fix one file with its tools. Return what they cannot fix, or nothing if one is missing."""
    commands = fix_commands(path)
    if any(why_not_runnable(command) for command in commands):
        return []
    results = [run(command) for command in commands]
    return list(dict.fromkeys(output for code, output in results if code))


def edited_class_problems(path: Path) -> list[str]:
    """Return the problem of one class per file, for a Python file under `src/`."""
    checked = (ROOT / "ruff.toml").is_file() and path.suffix == ".py"
    return class_problems([path]) if checked and path.is_relative_to(ROOT / "src") else []


def check_edited(hook_input: str) -> int:
    """Fix and check the file named in the hook input. Print what is left as a block decision."""
    path = edited_file(hook_input)
    problems = tool_problems(path) + edited_class_problems(path) if path else []
    if problems:
        reason = f"Checks failed for {path}. Fix these:\n" + "\n".join(problems)
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def process_lives(pid: int) -> bool:
    """Tell whether a process with this ID runs. Signal 0 would stop it on Windows."""
    if sys.platform != "win32":
        return posix_process_lives(pid)
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        found = bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code)))
        return found and code.value == STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def posix_process_lives(pid: int) -> bool:
    """Tell whether a process with this ID runs, by signal 0, outside Windows."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def working_runner() -> int | None:
    """Return the process ID of the runner that works in this project, for this process.

    None when there is no lock, when its process ended, or when this process is one of the
    runner's own sessions.
    """
    try:
        text = (ROOT / RUNNER_LOCK).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text.isdigit() or os.environ.get(RUNNER_VARIABLE) == text:
        return None
    return int(text) if process_lives(int(text)) else None


def runner_message(pid: int) -> str:
    """Return what to tell the user while the runner works."""
    return (
        f"The milestone runner works in this project (process {pid}). Do not edit a file of "
        "the project until the run ends: an edit now goes into the tree of its session. Wait "
        "for the run to end, or stop it with Ctrl+C in its terminal. If no run works, delete "
        f"{RUNNER_LOCK.as_posix()}."
    )


def check_before_edit() -> int:
    """Print a JSON `deny` decision for the edit while the runner works. Always exit 0."""
    pid = working_runner()
    if pid is not None:
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": runner_message(pid),
        }
        print(json.dumps({"hookSpecificOutput": decision}))
    return 0


def check_runner() -> int:
    """Tell whether the runner works. Exit 2 while it works, so that a skill stops."""
    pid = working_runner()
    if pid is None:
        print("No milestone runner works in this project.")
        return 0
    print(runner_message(pid))
    return FAILED


def parse_args() -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Run the project's checks.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--edited", action="store_true", help="check one file named by a hook's JSON on stdin"
    )
    group.add_argument(
        "--before-edit", action="store_true", help="refuse an edit while the runner works"
    )
    group.add_argument(
        "--runner", action="store_true", help="tell whether the milestone runner works"
    )
    return parser.parse_args()


def main() -> int:
    """Run the full checks, the checks for one edited file, or a check of the runner's lock."""
    options = parse_args()
    if options.edited:
        return check_edited(sys.stdin.buffer.read().decode("utf-8"))
    if options.before_edit:
        return check_before_edit()
    if options.runner:
        return check_runner()
    return check_all()


if __name__ == "__main__":
    raise SystemExit(main())
