"""Run the checks of the project with the commands of the Tools table of `docs/design.md`.

The script names no language: each command comes from the Tools table (section 3.1 of the design
of Sherpa). The modes:

    python scripts/check.py --fast [--changed COMMIT]  # the gate of a milestone (the default mode)
    python scripts/check.py --full                     # the checks after the last milestone
    python scripts/check.py --edited [FILE]            # repair one edited file and print the rest
    python scripts/check.py --commit                   # the commit hook: it runs no check
    python scripts/check.py --clean                    # the clean machine: install, then random

- **Fast:** the static checks, all `unit` tests, and the `e2e` and `ui` test files that are new or
  changed since COMMIT (HEAD when not given) (CHK-005).
- **Full:** the static checks, the `unit`, `e2e` and `ui` tests and the three security scans
  (CHK-006, DEC-022).
- The static checks and the scans run at the same time. The tests start only if each static check
  passes (CHK-004). A test command must write a JUnit XML report with one test or more, else its
  check fails, also with exit code 0 (CHK-003).
- A check does not run again while its input hash is the same as at its last pass (CHK-001): the
  files of its row and of the row `locked-files` (DEC-024), its command and the output of the
  command `versions`. The passes are in
  `.claude/logs/passed.json`. A whole pass of the fast checks also keeps one hash of all their
  rows, and `--commit` compares the hash of the staged files with it (CHK-002).
- `--edited FILE` runs `fix` and then `lint` on this one file, and prints what `lint` finds
  (CHK-007). With no FILE, it reads the JSON of a Claude Code hook on stdin, and gives the rest back
  as a `block` decision.
- If the Tools table has no row, each mode passes: such a project has no code yet.

The Files cell of a row holds glob patterns below the root (`src/*.py`, `src/**/*.py`), and
`{files}` in a command gets each selected file as one argument (DEC-020). When the command line is
too long for Windows, the command runs more times, each time on a part of the files (DEC-023), and
the report of a test command then holds the cases of each time (DEC-093).
`{folder}` gets the folder of the installed package (`SHERPA_PACKAGE`), or the root of the project.
"""

import argparse
import functools
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Container, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TextIO

from sherpa import commands, reports
from sherpa.documents import Tool, tools

ROOT: Final = Path(__file__).resolve().parent.parent
FAILED: Final = 2
NO_START: Final = -1  # the exit code of a command that did not start
CHECK_SECONDS: Final = 3600.0  # the time limit of one command
COMMAND_CHARACTERS: Final = 8000  # below the 8191 characters of a `cmd /c` command line
LOGS: Final = Path(".claude") / "logs"
PASSED: Final = LOGS / "passed.json"  # the input hashes of the passes, for each check
KEPT_PASSES: Final = 20  # the passes kept for each check, such as for two branches
FAST_KEY: Final = "fast"  # the key in passed.json of a whole pass of the fast checks
STATIC: Final = ("lint", "complexity", "format", "types", "boundaries", "duplicates")
TESTS: Final = ("unit", "e2e", "ui", "live", "random")
SECURITY: Final = ("dependencies", "secrets", "security")
GATES: Final = (*STATIC, "install")  # a failure of one of these stops the tests
CHANGED_ONLY: Final = ("e2e", "ui")  # the fast checks run only their new and changed files
FAST: Final = (*STATIC, "unit", *CHANGED_ONLY)
FULL: Final = (*FAST, *SECURITY)
CLEAN: Final = ("install", "random")
EDITED: Final = ("fix", "lint")
BAD_CASES: Final = ("failed", "error")
FILES: Final = "{files}"
FOLDER: Final = "{folder}"
PACKAGE_VARIABLE: Final = "SHERPA_PACKAGE"
VERSIONS: Final = "versions"
TEST_FILES: Final = "test-files"
LOCKED_FILES: Final = "locked-files"  # its files, such as the configs, are in each row hash
SUBMODULE: Final = "160000"  # the git mode of a submodule, which is not a file
PLUGINS: Final = ".claude/plugins/"  # files that Sherpa copies with no change: no check reads them
GLOB_PART: Final = re.compile(r"\*\*/|\*\*|\*|\?")
GLOB_REGEX: Final = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}


class CheckError(Exception):
    """A fault that stops the checks before a result, such as a failed git command."""


@dataclass(frozen=True)
class CheckResult:
    """The result of one check: passed, failed or skipped (DEC-021)."""

    name: str
    state: str
    detail: str
    seconds: float
    cached: bool  # True when the check did not run, because it passed on the same input


@dataclass(frozen=True)
class State:
    """The project for one call: its tools, its files with their git object IDs, and versions."""

    root: Path
    table: dict[str, Tool]
    files: dict[str, str]
    versions: str
    patterns: tuple[str, ...] = ()  # the patterns that chose the files


@dataclass(frozen=True)
class Job:
    """One command to run for one or more checks that share a row, on the selected files."""

    names: tuple[str, ...]
    tool: Tool
    selection: tuple[str, ...]
    key: str  # the input hash of this run, or "" when the run must not count as a pass
    limited: bool  # True when only some files count, such as the changed ones


# The files of a row.


def pattern_regex(pattern: str) -> str:
    """Return the regular expression of one glob pattern of a Files cell (DEC-020).

    `**/` is any number of folders, `*` is any text in one name, and `?` is one character of a
    name. A pattern that names a folder also selects each file below it.
    """
    text = pattern.strip().replace("\\", "/").removeprefix("./").removeprefix("/").rstrip("/")
    pieces: list[str] = []
    last = 0
    for found in GLOB_PART.finditer(text):
        pieces += [re.escape(text[last : found.start()]), GLOB_REGEX[found.group()]]
        last = found.end()
    return "".join([*pieces, re.escape(text[last:]), "(?:/.*)?"])


@functools.cache
def compiled(patterns: tuple[str, ...]) -> re.Pattern[str] | None:
    """Return one regular expression for the patterns, or None if there is no pattern."""
    if not patterns:
        return None
    return re.compile("|".join(f"(?:{pattern_regex(pattern)})" for pattern in patterns))


def matches(name: str, patterns: tuple[str, ...]) -> bool:
    """Tell if a file, as a path below the root with `/`, matches one of the patterns."""
    regex = compiled(patterns)
    return bool(regex and regex.fullmatch(name))


def git(root: Path, *args: str, stdin: bytes = b"") -> bytes:
    """Run git in the root, and return its output.

    Raises:
        CheckError: If git is not on the PATH or fails.
    """
    return run_git(root, *args, stdin=stdin).stdout


def run_git(
    root: Path, *args: str, stdin: bytes = b"", codes: Container[int] = (0,)
) -> subprocess.CompletedProcess[bytes]:
    """Run git in the root, and return the ended process when its exit code is one of the codes.

    Raises:
        CheckError: If git is not on the PATH, or it ends with another exit code.
    """
    program = shutil.which("git")
    if program is None:
        raise CheckError("git is not on the PATH. The checks need it.")
    done = subprocess.run([program, *args], cwd=root, input=stdin, capture_output=True, check=False)
    if done.returncode not in codes:
        error = done.stderr.decode("utf-8", errors="replace").strip()
        raise CheckError(f"git {' '.join(args)} failed: {error}")
    return done


def names_of(output: bytes) -> list[str]:
    """Return the paths of a git output that a NUL byte separates."""
    return [item.decode("utf-8", errors="surrogateescape") for item in output.split(b"\0") if item]


def listed_files(root: Path) -> set[str]:
    """Return each file of the project that git does not ignore, also when git does not track it.

    The files of the plugins are not in it (DEC-051).
    """
    found = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return {
        name for name in names_of(found) if not name.startswith(PLUGINS) and (root / name).is_file()
    }


def working_files(root: Path, patterns: tuple[str, ...]) -> dict[str, str]:
    """Return each file of the project that matches the patterns, with the git ID of its text.

    git computes the ID as `git add` would, so that it is the ID of the same text when it is staged.
    """
    chosen = sorted(name for name in listed_files(root) if matches(name, patterns))
    if not chosen:
        return {}
    paths = "".join(f"{name}\n" for name in chosen).encode("utf-8", errors="surrogateescape")
    ids = git(root, "hash-object", "--stdin-paths", stdin=paths).decode("ascii").split()
    return dict(zip(chosen, ids, strict=True))


def staged_files(root: Path, patterns: tuple[str, ...]) -> dict[str, str]:
    """Return each staged file that matches the patterns, with the git object ID of its text.

    The files of the plugins are not in it (DEC-051).
    """
    found: dict[str, str] = {}
    for entry in filter(None, git(root, "ls-files", "-z", "--stage").split(b"\0")):
        info, _, path = entry.partition(b"\t")
        mode, object_id, *_ = info.decode("ascii").split()
        name = path.decode("utf-8", errors="surrogateescape")
        if mode != SUBMODULE and not name.startswith(PLUGINS) and matches(name, patterns):
            found[name] = object_id
    return found


def changed_files(root: Path, base: str) -> set[str]:
    """Return the files that are new or changed since the commit `base`, also the untracked ones.

    With no commit yet, each file is new.
    """
    untracked = names_of(git(root, "ls-files", "-z", "--others", "--exclude-standard"))
    try:
        git(root, "rev-parse", "--verify", "--quiet", base + "^{commit}")
    except CheckError:
        if base != "HEAD":
            raise
        return listed_files(root)
    return {*names_of(git(root, "diff", "--name-only", "-z", base, "--")), *untracked}


# The input of a check.


def run_command(root: Path, command: str, seconds: float = CHECK_SECONDS) -> commands.Done:
    """Run one command in the root. A command that cannot start gives the exit code NO_START."""
    try:
        return commands.run(command, root, seconds)
    except OSError as error:
        return commands.Done(NO_START, f"The command did not start: {error}", 0.0, False)


def versions_output(root: Path, table: dict[str, Tool]) -> str:
    """Return the exit code and the output of the command `versions`, or "" with no such command."""
    tool = table.get(VERSIONS)
    if tool is None or not tool.command:
        return ""
    done = run_command(root, tool.command)
    return f"{done.code}\n{done.output}"


def snapshot(root: Path, table: dict[str, Tool], chosen: Iterable[Tool], staged: bool) -> State:
    """Return the state of the project for the chosen tools: the working or the staged files.

    The files also include the locked files, because each row hash covers them (DEC-024).
    """
    rows = [*chosen, *locked_rows(table)]
    patterns = tuple(sorted({pattern for tool in rows for pattern in tool.files}))
    if not patterns:
        files: dict[str, str] = {}
    else:
        files = staged_files(root, patterns) if staged else working_files(root, patterns)
    return State(root, table, files, versions_output(root, table), patterns)


def unchanged(state: State) -> bool:
    """Tell whether the working files are still those of the state, after the checks ran.

    A pass is for the text that the checks read: a file that changed during the run keeps no pass.
    """
    return not state.patterns or working_files(state.root, state.patterns) == state.files


def package_folder(root: Path) -> str:
    """Return the folder that `{folder}` gets: the installed package, or the root of the project."""
    return os.environ.get(PACKAGE_VARIABLE) or str(root)


def digest(data: object) -> str:
    """Return the SHA-256 of a value that JSON can write."""
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8", errors="surrogateescape")).hexdigest()


def locked_rows(table: dict[str, Tool]) -> list[Tool]:
    """Return the row `locked-files` as a list, or an empty list when the table has no such row."""
    tool = table.get(LOCKED_FILES)
    return [] if tool is None else [tool]


def row_hash(state: State, tool: Tool) -> str:
    """Return the input hash of a row: its files, its command and the output of `versions`.

    The files include the locked files, such as the config of a linter, which a command with
    `{files}` cannot get as an argument (DEC-024).
    """
    patterns = (*tool.files, *(item for row in locked_rows(state.table) for item in row.files))
    contents = sorted(item for item in state.files.items() if matches(item[0], patterns))
    command = tool.command.replace(FOLDER, package_folder(state.root))
    data: list[object] = [command, list(tool.files), tool.report, contents, state.versions]
    package = os.environ.get(PACKAGE_VARIABLE)
    if package:  # a pass on the files of the project is not a pass on a package (DEC-107)
        data.append(package)
    return digest(data)


def input_hash(root: Path, tool: Tool, staged: bool = False) -> str:
    """Return the input hash of a check: the files of its row, its command and the packages.

    With `staged`, the hash uses the staged text of each file, as the commit hook sees it.
    """
    table = tools(root)
    return row_hash(snapshot(root, table, [tool], staged), tool)


def fast_hash(state: State, names: Sequence[str]) -> str:
    """Return one hash of the input of all the fast checks of the project."""
    return digest([[name, row_hash(state, state.table[name])] for name in names])


# The passes.


def read_passes(root: Path) -> dict[str, list[str]]:
    """Return the input hashes of the passes of each check, the oldest first."""
    try:
        data = json.loads((root / PASSED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        name: [item for item in hashes if isinstance(item, str)]
        for name, hashes in data.items()
        if isinstance(hashes, list)
    }


def add_pass(passes: dict[str, list[str]], name: str, key: str) -> None:
    """Add one input hash to the passes of a check, and keep only the last ones."""
    kept = [item for item in passes.get(name, []) if item != key]
    passes[name] = [*kept, key][-KEPT_PASSES:]


def save_passes(root: Path, passes: dict[str, list[str]]) -> None:
    """Write the passes to .claude/logs/passed.json."""
    path = root / PASSED
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(passes, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# The jobs.


def whole_selection(state: State, name: str) -> list[str]:
    """Return all the files of the row of a check. A test check gets only the files of the tests.

    The files of the tests are the files of the row `test-files`, when the table has one.
    """
    tool = state.table[name]
    chosen = sorted(item for item in state.files if matches(item, tool.files))
    test_files = state.table.get(TEST_FILES)
    if name in TESTS and test_files is not None and test_files.files:
        chosen = [item for item in chosen if matches(item, test_files.files)]
    return chosen


def job_of(state: State, name: str, only: Sequence[str] | None) -> Job:
    """Return the job of one check. `only` limits its files, such as to the changed ones."""
    tool = state.table[name]
    whole = whole_selection(state, name)
    limit = set(whole if only is None else only)
    selection = [item for item in whole if item in limit]
    row_files = sorted(item for item in state.files if matches(item, tool.files))
    row = row_hash(state, tool) if tool.files else ""
    key = row
    if row and FILES in tool.command and selection != row_files:  # also a `test-files` selection
        key = digest([row, selection])
    return Job((name,), tool, tuple(selection), key, only is not None)


def jobs_of(state: State, wanted: Mapping[str, Sequence[str] | None]) -> list[Job]:
    """Return the jobs of the checks. Two checks of one row with the same files share one job."""
    jobs: dict[tuple[str, tuple[str, ...], str, tuple[str, ...]], Job] = {}
    for name, only in wanted.items():
        job = job_of(state, name, only)
        same = (job.tool.command, job.tool.files, job.tool.report, job.selection)
        if same in jobs and job.tool.command:  # a row that does not apply keeps its own reason
            first = jobs[same]
            job = Job((*first.names, name), first.tool, first.selection, first.key, first.limited)
        jobs[same if job.tool.command else (name, (), "", ())] = job
    return list(jobs.values())


def quoted(items: Sequence[str]) -> str:
    """Return the items as arguments of one command, each of them one argument."""
    if sys.platform == "win32":
        return subprocess.list2cmdline(items)
    else:  # with this form, the type checker finds no unreachable line on each system
        return shlex.join(items)


def expand(command: str, root: Path, files: Sequence[str], folder: Path | None = None) -> str:
    """Return the command with the folder of the package and the selected files in it.

    With `folder`, `{folder}` gets that folder in place of the folder of `package_folder`.
    """
    place = package_folder(root) if folder is None else str(folder)
    return command.replace(FOLDER, quoted([place])).replace(FILES, quoted(files))


def batches(command: str, root: Path, files: Sequence[str]) -> list[str]:
    """Return the commands that give each selected file to `{files}` one time (DEC-023).

    Each command is at most COMMAND_CHARACTERS long, except when one file alone makes it longer.
    A command with no `{files}`, or a short selection, gives one command.
    """
    if FILES not in command:
        return [expand(command, root, files)]
    groups: list[list[str]] = [[]]
    for name in files:
        if groups[-1] and len(expand(command, root, [*groups[-1], name])) > COMMAND_CHARACTERS:
            groups.append([])
        groups[-1].append(name)
    return [expand(command, root, group) for group in groups]


def test_outcome(
    tool: Tool, done: commands.Done, cases: Sequence[reports.CaseResult]
) -> tuple[str, str]:
    """Return the state and the detail of one test command from its exit code and its cases.

    A report that is missing or has no test is a failure, also with exit code 0 (CHK-003): the
    command ran no test. A report in which each test is skipped is a failure too, but the cases of
    all the commands of the check decide that (`_run_batches`, DEC-093).
    """
    if not tool.report:
        return "failed", "The Tools table names no report for this test command."
    if not cases:
        text = f"The command ran no test: {tool.report} is missing or has no test."
        return "failed", f"{done.output}\n{text}"
    bad = [f"{case.state}: {case.name} {case.message}" for case in cases if case.state in BAD_CASES]
    if done.code or bad:
        return "failed", "\n".join([done.output, *bad]).strip()
    return "passed", f"{len(cases)} tests"


def outcome(job: Job, done: commands.Done, cases: Sequence[reports.CaseResult]) -> tuple[str, str]:
    """Return the state and the detail of a command that ended, with the cases of its report."""
    if done.timed_out:
        return "failed", f"{done.output}\nThe command did not end in {CHECK_SECONDS:.0f} seconds."
    if any(name in TESTS for name in job.names):
        return test_outcome(job.tool, done, cases)
    return ("failed", done.output.strip()) if done.code else ("passed", "")


def _report_root(report: Path) -> ET.Element | None:
    """Return the root element of a JUnit XML report, or None when it is missing or not XML."""
    try:
        # The report is the output of a local test command of the project, not data from outside.
        return ET.parse(report).getroot()
    except (OSError, ET.ParseError, LookupError, ValueError):
        return None


def _join_reports(report: Path, roots: Sequence[ET.Element]) -> None:
    """Write the suites of the reports of each command of a check into one report (DEC-093).

    The root is `testsuites`. A report whose root is `testsuites` gives its children. With no
    report to join, the file stays as the last command left it.
    """
    joined = ET.Element("testsuites")
    for root in roots:
        joined.extend(list(root) if reports.local_name(root) == "testsuites" else [root])
    if len(joined):
        ET.ElementTree(joined).write(report, encoding="utf-8", xml_declaration=True)


def skip_reason(job: Job, passes: dict[str, list[str]]) -> tuple[str, str] | None:
    """Return the state and the reason when the job does not run, else None."""
    if not job.tool.command:
        return "skipped", f"not applicable: {job.tool.reason}"
    if (FILES in job.tool.command or job.limited) and not job.selection:
        return "skipped", "no file to check"
    if job.key and job.key in passes.get(job.names[0], []):
        return "passed", "passed before on the same files"
    return None


@dataclass(frozen=True)
class _Batch:
    """The end of one command of a job: its state and detail, its cases, its report, its seconds."""

    end: tuple[str, str]
    cases: list[reports.CaseResult]
    root: ET.Element | None  # the root of its report, when the job joins the reports (DEC-093)
    seconds: float


def _run_batch(state: State, job: Job, command: str, joins: bool) -> _Batch:
    """Run one command of a job. A test check reads its report after it (DEC-023).

    With `joins`, the batch also keeps the root of its report for the joined report (DEC-093).
    """
    tests = bool(job.tool.report) and any(name in TESTS for name in job.names)
    report = state.root / job.tool.report
    if tests:
        report.unlink(missing_ok=True)  # an old report is no result
    done = run_command(state.root, command)
    cases = reports.case_results(report) if tests else []
    root = _report_root(report) if tests and joins else None
    return _Batch(outcome(job, done, cases), cases, root, done.seconds)


def _run_batches(state: State, job: Job) -> tuple[list[tuple[str, str]], float]:
    """Run each batch of a job, and give the state and the detail of each one, and the seconds.

    The cases of all the batches count as one report: when each of them is skipped, the check
    fails. After more batches, the report holds the suites of each one, so a later reader, such as
    the gate of a milestone, finds each case (DEC-093).
    """
    commands_of_job = batches(job.tool.command, state.root, job.selection)
    joins = len(commands_of_job) > 1
    runs = [_run_batch(state, job, command, joins) for command in commands_of_job]
    ends = [run.end for run in runs]
    cases = [case for run in runs for case in run.cases]
    if cases and all(case.state == "skipped" for case in cases):
        text = f"The command ran no test: each test of {job.tool.report} is skipped."
        ends.append(("failed", text))
    roots = [run.root for run in runs if run.root is not None]
    if roots:
        _join_reports(state.root / job.tool.report, roots)
    return ends, sum(run.seconds for run in runs)


def run_job(state: State, job: Job, passes: dict[str, list[str]]) -> list[CheckResult]:
    """Run the command of one job, and return the result of each check of the job.

    A long selection runs in batches (DEC-023, DEC-093). The job fails if one batch fails.
    """
    skip = skip_reason(job, passes)
    if skip is not None:
        cached = skip[0] == "passed"
        return [CheckResult(name, *skip, 0.0, cached) for name in job.names]
    ends, seconds = _run_batches(state, job)
    failed = [detail for found, detail in ends if found == "failed"]
    found = "failed" if failed else "passed"
    detail = "\n".join(failed or [detail for _, detail in ends])
    return [CheckResult(name, found, detail, seconds, False) for name in job.names]


def run_jobs(
    state: State, jobs: Sequence[Job], passes: dict[str, list[str]], together: bool
) -> list[CheckResult]:
    """Run the jobs, at the same time or one after the other, and add the passes."""
    if together and len(jobs) > 1:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            groups = list(pool.map(lambda job: run_job(state, job, passes), jobs))
    else:
        groups = [run_job(state, job, passes) for job in jobs]
    for job, results in zip(jobs, groups, strict=True):
        if job.key and all(item.state == "passed" for item in results):
            for name in job.names:
                add_pass(passes, name, job.key)
    return [result for results in groups for result in results]


def execute(state: State, wanted: Mapping[str, Sequence[str] | None]) -> list[CheckResult]:
    """Run the checks: the static checks and the scans at the same time, then the tests (CHK-004).

    The tests start only if each static check passes. Else each test check is `skipped`.
    """
    passes = read_passes(state.root)
    jobs = jobs_of(state, wanted)
    results = run_jobs(state, [job for job in jobs if job.names[0] not in TESTS], passes, True)
    failed = [item.name for item in results if item.name in GATES and item.state == "failed"]
    tests = [job for job in jobs if job.names[0] in TESTS]
    if failed:
        reason = f"a check failed: {', '.join(failed)}"
        names = [name for job in tests for name in job.names]
        results += [CheckResult(name, "skipped", reason, 0.0, False) for name in names]
    else:
        results += run_jobs(state, tests, passes, False)
    if unchanged(state):
        save_passes(state.root, passes)
    order = list(wanted)
    return sorted(results, key=lambda item: order.index(item.name))


def run_checks(root: Path, names: Sequence[str], files: Sequence[str] = ()) -> list[CheckResult]:
    """Run the named checks of the Tools table, and give one result for each of them.

    A check that the table does not name has no result. With `files`, a command with `{files}`
    gets only these files of its row, as paths below the root with `/`.
    """
    table = tools(root)
    chosen = [name for name in dict.fromkeys(names) if name in table]
    state = snapshot(root, table, [table[name] for name in chosen], staged=False)
    only = list(files) if files else None
    return execute(state, dict.fromkeys(chosen, only))


# The modes.


def present(table: dict[str, Tool], names: Sequence[str]) -> list[str]:
    """Return the names that the table has, in their order."""
    return [name for name in names if name in table]


def checks_of_mode(root: Path, names: Sequence[str], base: str = "") -> list[CheckResult]:
    """Run the checks of a mode. With `base`, the e2e and ui checks get only the changed files.

    A whole pass of the fast checks keeps one hash of all their rows, for the commit hook. A row
    with a command and no Files never counts as a pass (DEC-022), so it keeps no such hash.
    """
    table = tools(root)
    chosen = present(table, names)
    state = snapshot(root, table, [table[name] for name in chosen], staged=False)
    changed = sorted(changed_files(root, base)) if base else None
    wanted = {name: changed if name in CHANGED_ONLY else None for name in chosen}
    results = execute(state, wanted)
    fast = present(table, FAST)
    no_files = any(table[name].command and not table[name].files for name in fast)
    whole = fast and set(fast) <= set(chosen) and not no_files
    if whole and all(item.state != "failed" for item in results) and unchanged(state):
        passes = read_passes(root)
        add_pass(passes, FAST_KEY, fast_hash(state, fast))
        save_passes(root, passes)
    return results


def printable(text: str, stream: TextIO) -> str:
    """Return the text with an escape for each character that the stream cannot encode.

    A Windows console can use a code page such as cp1252, and a tool output can hold any character.
    """
    encoding = stream.encoding or "utf-8"
    return text.encode(encoding, errors="backslashreplace").decode(encoding)


def line_of(result: CheckResult) -> str:
    """Return the line of one check: its state, its name, and the reason of a skip or a cache."""
    reason = f" ({result.detail})" if result.state == "skipped" or result.cached else ""
    return f"{result.state:<9}{result.name}{reason}"


def report(results: Sequence[CheckResult]) -> int:
    """Print the line of each check, then the output of each failure. Return 0 or FAILED."""
    if not results:
        print("No check in the Tools table.")
        return 0
    for result in results:
        print(printable(line_of(result), sys.stdout))
    failures = [item for item in results if item.state == "failed"]
    if failures:
        sys.stdout.flush()
        text = "\n\n".join(f"--- {item.name} ---\n{item.detail}" for item in failures)
        print(printable(text, sys.stderr), file=sys.stderr)
        return FAILED
    print("All checks passed.")
    return 0


def check_commit(root: Path) -> int:
    """Refuse the commit unless the staged files have a pass of the fast checks (CHK-002).

    It runs no check, only the command `versions`.
    """
    table = tools(root)
    fast = present(table, FAST)
    if not fast:
        print("No check in the Tools table.")
        return 0
    state = snapshot(root, table, [table[name] for name in fast], staged=True)
    if fast_hash(state, fast) in read_passes(root).get(FAST_KEY, []):
        print("The staged files passed the fast checks.")
        return 0
    print(printable(refusal(root, table, fast), sys.stderr), file=sys.stderr)
    return FAILED


def unstaged_differences(root: Path, table: dict[str, Tool], names: Sequence[str]) -> list[str]:
    """Return a line for each file of the rows whose working text is not its staged text.

    The fast checks run on the working files, and the hook compares the staged files. An untracked
    file or a deletion that is not staged therefore makes the commit differ from what passed.
    """
    working = snapshot(root, table, [table[name] for name in names], staged=False).files
    staged = snapshot(root, table, [table[name] for name in names], staged=True).files
    lines: list[str] = []
    for name in sorted(working.keys() | staged.keys()):
        if name not in staged:
            lines.append(f"  not staged: {name}")
        elif name not in working:
            lines.append(f"  deleted, and the deletion is not staged: {name}")
        elif working[name] != staged[name]:
            lines.append(f"  changed after `git add`: {name}")
    return lines


def refusal(root: Path, table: dict[str, Tool], fast: Sequence[str]) -> str:
    """Return why the hook refuses the staged files, and what makes the next commit pass."""
    first = "The staged files have no pass of the fast checks."
    no_files = [name for name in fast if table[name].command and not table[name].files]
    if no_files:
        rows = ", ".join(f"`{name}`" for name in no_files)
        return (
            f"{first} The fast row {rows} has a command and no Files, so no run counts as a pass "
            "(DEC-022). Write the files of the row into its Files cell in the Tools table of "
            "docs/design.md, then run `python scripts/check.py --fast`."
        )
    differences = unstaged_differences(root, table, fast)
    if differences:
        return "\n".join(
            [
                f"{first} The fast checks run on the working files, and these differ from the "
                "staged files:",
                *differences,
                "Stage each one (`git add` or `git rm`), or remove the difference and run "
                "`python scripts/check.py --fast` again.",
            ]
        )
    return f"{first} Run `python scripts/check.py --fast`, then stage the files that passed."


# One edited file.


def relative_file(root: Path, name: str) -> str:
    """Return a file of the project as a path below the root with `/`, or "" if it is not one."""
    path = Path(name)
    full = (path if path.is_absolute() else Path.cwd() / path).resolve()
    base = root.resolve()
    if not full.is_file() or not full.is_relative_to(base):
        return ""
    return full.relative_to(base).as_posix()


def edited_problem(check: str, done: commands.Done, is_lint: bool) -> str:
    """Return what one command of --edited leaves, or "" when it leaves nothing.

    A command that did not start or did not end leaves a trace. Else only the output of `lint`
    counts: `fix` can name the faults that it repaired.
    """
    if done.code == NO_START or done.timed_out:
        end = "did not start" if done.code == NO_START else "did not end in time"
        return f"`{check}` {end}. {done.output.strip()}".strip()
    if done.code and is_lint:
        silent = f"`lint` failed with exit code {done.code} and wrote no output."
        return done.output.strip() or silent
    return ""


def edited_problems(root: Path, name: str) -> str:
    """Run `fix`, then `lint`, on one file, and return what is left (CHK-007, DEC-021).

    A command that has no `{files}`, or whose row does not select the file, does not run.
    """
    relative = relative_file(root, name)
    table = tools(root) if relative else {}
    lint = table.get("lint")
    ran: set[str] = set()
    problems: list[str] = []
    for check in present(table, EDITED):
        tool = table[check]
        selects = matches(relative, tool.files)
        if FILES not in tool.command or not selects or tool.command in ran:
            continue
        ran.add(tool.command)
        done = run_command(root, expand(tool.command, root, [relative]))
        is_lint = lint is not None and tool.command == lint.command
        problems.append(edited_problem(check, done, is_lint))
    return "\n".join(problem for problem in problems if problem)


def check_edited(root: Path, name: str) -> int:
    """Repair one file and print what is left. Return FAILED when something is left."""
    problems = edited_problems(root, name)
    if problems:
        print(printable(problems, sys.stdout))
        return FAILED
    return 0


def check_edited_hook(root: Path, hook_input: str) -> int:
    """Repair the file of a Claude Code hook, and give what is left as a `block` decision.

    It always exits 0: PowerShell turns each failing exit code into 1, so only JSON reaches Claude.
    A fault of the hook JSON, of the Tools table or of git is the reason of the decision.
    """
    name = ""
    try:
        data = json.loads(hook_input or "{}")
        tool_input = data.get("tool_input") if isinstance(data, dict) else None
        if isinstance(tool_input, dict):
            name = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        problems = edited_problems(root, name) if name else ""
    except (CheckError, ValueError, OSError) as error:
        problems = f"The checks cannot run: {error}"
    if problems:
        reason = f"Checks failed for {name or 'the edited file'}. Fix these:\n{problems}"
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


# The command line.


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Run the checks of the Tools table.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fast", action="store_true", help="the gate of a milestone (default)")
    group.add_argument("--full", action="store_true", help="all tests and the security scans")
    group.add_argument(
        "--edited", nargs="?", const="", metavar="FILE", help="repair one file (no FILE: hook JSON)"
    )
    group.add_argument("--commit", action="store_true", help="refuse staged files with no pass")
    group.add_argument("--clean", action="store_true", help="install, then the random tests")
    parser.add_argument("--changed", metavar="COMMIT", default="HEAD", help="the base of --fast")
    return parser.parse_args(argv)


def mode_of(options: argparse.Namespace) -> Callable[[], int]:
    """Return the function of the mode that the options select."""
    if options.edited is not None:
        if options.edited:
            return lambda: check_edited(ROOT, options.edited)
        return lambda: check_edited_hook(ROOT, sys.stdin.buffer.read().decode("utf-8", "replace"))
    modes: dict[str, Callable[[], int]] = {
        "commit": lambda: check_commit(ROOT),
        "full": lambda: report(checks_of_mode(ROOT, FULL)),
        "clean": lambda: report(checks_of_mode(ROOT, CLEAN)),
    }
    chosen = [function for name, function in modes.items() if getattr(options, name)]
    return chosen[0] if chosen else lambda: report(checks_of_mode(ROOT, FAST, options.changed))


def main(argv: Sequence[str] | None = None) -> int:
    """Run the mode of the options. A fault of the Tools table, git or a file exits with FAILED."""
    try:
        return mode_of(parse_args(argv))()
    except (CheckError, ValueError, OSError) as error:
        print(printable(f"The checks cannot run: {error}", sys.stderr), file=sys.stderr)
        return FAILED


if __name__ == "__main__":
    raise SystemExit(main())
