"""The package of a project: its build, its install and its start (M18, point 47).

PKG-001 to PKG-003, by DEC-105. The package is what the user gets. The command `build` of the Tools
table writes it, and the Report cell of that row names its file. `build_package` builds it, and
proves that it installs and starts: it runs `install-package` with `{folder}` set to a new
temporary folder outside the project, then `start` with the same `{folder}`. The first command that
fails gives a `Fault` with the name of its row. A start fails when its command ends with an exit
code that is not 0 within `START_WAIT` seconds. A start that still works then, such as a server,
started.

`installed` gives the folder of the installed and started package to the `e2e` and `ui` tests. It
refuses a package that has no proof: a package of another commit, a tracked file of the project
that differs from that commit, or a file that is missing or that changed after the build (PKG-003,
DEC-108). At the end, it stops each process of the start and removes the
folder (CMD-001).

The release checks (M19, point 47, DEC-111). `clean_machine_faults` pushes only the branch of the
version to `origin` (RUN-002), waits for the run of the workflow `clean.yml` of that commit with
`gh run watch`, and reads the JUnit reports of its artifact (CLEAN-001). `update_faults` runs the
command `update` after the first release: it installs the last release, lets it write data and
installs the new package. Then the package starts in that folder, and the `e2e` tests read the
data while it works (UPD-001).

Each test run of these checks also keeps the names of its passed cases, by its source
(`keep_passed`). The runner takes them after the checks for the records `proof` (M42, DEC-158).
"""

import contextlib
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import check

from sherpa import commands, documents, reports
from sherpa.documents import Tool
from sherpa.faults import Fault

START_WAIT = 10.0  # seconds: the wait for a start that fails; read at each call (DEC-105)
BUILD: Final = "build"
INSTALL: Final = "install-package"
START: Final = "start"
UPDATE: Final = "update"
E2E: Final = "e2e"
CLEAN: Final = "clean"  # the source of a fault of the clean machine
KIND: Final = "behavior"  # a package that does not build, install or start is a fault of the code
TOOL_KIND: Final = "tool"  # a check that proves nothing, such as a run with no report (CHK-003)
FOLDER_PREFIX: Final = "sherpa-package-"
REMOVE_TRIES: Final = 10  # Windows can keep a file of an ended process open for a short time
REMOVE_PAUSE: Final = 0.1  # seconds between two tries to remove the folder
VERSION_BRANCH: Final = "version/"  # the branch of a version is version/<name> (section 3.6)
WORKFLOW: Final = "clean.yml"  # the workflow of the clean machine, which the plan step writes
RUN_FIELDS: Final = "databaseId,headSha"
GH_SECONDS: Final = 120.0  # the time limit of a short call of `gh`
RUN_POLL = 10.0  # seconds between two looks for the run of the pushed commit; read at each call
RUN_APPEAR = 900.0  # seconds: the longest wait for that run to appear; read at each call
TAIL: Final = 2000  # the last characters of an output that a fault holds
REAL_SERVICES: Final = "real-services"
PASSED_CASE: Final = "passed"  # the state of a passed case in a JUnit report
# The names of the passed cases of each source since the last `taken_passes` (DEC-158). The threads
# of the checks add to it at the same time, so the lock guards it.
_PASSES: dict[str, list[str]] = {}
_PASSES_LOCK: Final = threading.Lock()


@dataclass(frozen=True)
class Package:
    """A package that built, installed and started: its file, its SHA-256, and its commit.

    `sha256` is the SHA-256 of the bytes of the file as 64 lower-case hexadecimal digits, and
    `commit` is the commit of `HEAD` of the project at the build (DEC-105).
    """

    path: Path
    sha256: str
    commit: str


def file_hash(path: Path) -> str:
    """Return the SHA-256 of the bytes of a file, as 64 lower-case hexadecimal digits."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def head(root: Path) -> str:
    """Return the commit of `HEAD` of the project."""
    return check.git(root, "rev-parse", "HEAD").decode("ascii").strip()


def row(table: dict[str, Tool], name: str) -> Tool:
    """Return the row of a check, or a row with no command when the table has none."""
    return table.get(name) or Tool(name, "", (), "", "the Tools table has no such row")


def real_setting(table: dict[str, Tool]) -> tuple[str, str] | None:
    """Return the name and the value of the setting of the row `real-services`, or None."""
    name, equals, value = row(table, REAL_SERVICES).command.partition("=")
    name = name.strip()
    if not equals or not name.isidentifier():
        return None
    return name, value.strip()


def changed_files(root: Path) -> str:
    """Return the tracked files that differ from `HEAD`, as `git status` gives them, or ""."""
    status = check.git(root, "status", "--porcelain", "--untracked-files=no")
    return status.decode("utf-8", errors="replace").strip()


def setting(root: Path, folder: Path) -> dict[str, str]:
    """Return the variable of the installed package for a command, or none for the root."""
    return {} if folder == root else {check.PACKAGE_VARIABLE: str(folder)}


def fault_of(name: str, output: str, reason: str) -> Fault:
    """Return the fault of the command of a row: its output, and why it failed."""
    return Fault(KIND, f"{output.rstrip()}\nThe command {name} {reason}.".strip(), name)


def run_step(root: Path, name: str, tool: Tool, folder: Path) -> Fault | None:
    """Run the command of a row in the root, with the folder in `{folder}`, and give its fault.

    A row with no command does not apply, and gives no fault.
    """
    if not tool.command:
        return None
    command = check.expand(tool.command, root, [], folder)
    try:
        done = commands.run(command, root, check.CHECK_SECONDS, setting(root, folder))
    except OSError as error:
        return fault_of(name, "", f"did not start: {error}")
    if done.timed_out:
        return fault_of(name, done.output, f"did not end in {check.CHECK_SECONDS:.0f} seconds")
    if done.code:
        return fault_of(name, done.output, f"ended with exit code {done.code}")
    return None


def _start_setting(root: Path, table: dict[str, Tool], folder: Path) -> dict[str, str]:
    """Return the variables of the command `start`: those of `setting`, and no real service.

    The setting of the row `real-services` gets an empty value, also when the runner has it
    (DEC-138). A row with no setting `NAME=value` adds nothing.
    """
    extra = setting(root, folder)
    real = real_setting(table)
    if real is not None:
        extra[real[0]] = ""
    return extra


def start_package(
    root: Path, table: dict[str, Tool], folder: Path
) -> commands.Background | Fault | None:
    """Start the package that is installed in the folder, and give its processes or its fault.

    The command `start` gets the setting of the row `real-services` with an empty value, also when
    the runner has that setting, so the started software uses its fakes (DEC-138). A start that
    ends with an exit code that is not 0 within START_WAIT seconds fails. A start that ends with 0,
    or that still works then, started (DEC-105). A row `start` with no command gives None.
    """
    tool = row(table, START)
    if not tool.command:
        return None
    command = check.expand(tool.command, root, [], folder)
    try:
        started = commands.Background(command, root, _start_setting(root, table, folder))
    except OSError as error:
        return fault_of(START, "", f"did not start: {error}")
    try:
        started.ended(START_WAIT)
    except BaseException:
        started.stop()  # Ctrl+C stops the start with its caller
        raise
    if started.code() in (0, commands.NO_CODE):
        return started
    started.stop()
    reason = f"ended with exit code {started.code()} within {START_WAIT:g} seconds"
    return fault_of(START, started.output(), reason)


def install_and_start(
    root: Path, table: dict[str, Tool], folder: Path
) -> commands.Background | Fault | None:
    """Install the package in the folder and start it. Give its processes, or the first fault."""
    fault = run_step(root, INSTALL, row(table, INSTALL), folder)
    if fault is not None:
        return fault
    return start_package(root, table, folder)


def new_folder(root: Path) -> Path:
    """Make a new temporary folder outside the project, and give it."""
    base = Path(tempfile.gettempdir()).resolve()
    top = Path(root).resolve()
    if base == top or base.is_relative_to(top):
        base = top.parent
    return Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX, dir=base))


def remove(folder: Path) -> None:
    """Remove the folder and its files. Try again for a short time while Windows keeps a file."""
    for _ in range(REMOVE_TRIES):
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(REMOVE_PAUSE)
        else:
            return
    shutil.rmtree(folder, ignore_errors=True)


def changed_fault(root: Path, name: str) -> Fault | None:
    """Give the fault of a command of a row that left a tracked file changed, or None (DEC-108)."""
    changed = changed_files(root)
    if changed:  # the package is not the package of the commit
        return fault_of(name, changed, "ran on tracked files that differ from HEAD")
    return None


def proof_fault(root: Path, table: dict[str, Tool]) -> Fault | None:
    """Install and start the package in a new folder, and give the first fault, or None.

    A row `install-package` with no command, or a command that leaves a tracked file changed,
    gives a fault of its row (DEC-109). Then stop each process of the start, and remove the folder.
    """
    install = row(table, INSTALL)
    if not install.command:  # the `e2e` and `ui` tests would run on an empty folder (PKG-001)
        return fault_of(INSTALL, "", "has no command, so the package installs nowhere")
    folder = new_folder(root)
    try:
        fault = run_step(root, INSTALL, install, folder) or changed_fault(root, INSTALL)
        if fault is not None:
            return fault
        started = start_package(root, table, folder)
        if isinstance(started, Fault):
            return started
        if started is not None:
            started.stop()
        return changed_fault(root, START)
    finally:
        remove(folder)


def build_package(root: Path) -> Package | Fault:
    """Build the package of the project, and prove that it installs and starts (PKG-002).

    The command `build` runs in the root, and the Report cell of its row names the package file.
    The first of the commands `build`, `install-package` and `start` that fails gives a fault with
    the name of its row and the output of the command, and no later command runs (DEC-105). A
    tracked file that differs from HEAD after `build`, `install-package` or `start` gives a fault
    of that row, and a row `install-package` with no command gives a fault of its row (DEC-109).

    Raises:
        ValueError: If the Tools table has no command `build`, or cannot be read.
    """
    root = Path(root)
    table = documents.tools(root)
    tool = row(table, BUILD)
    if not tool.command:
        raise ValueError("The Tools table has no command build, so the project has no package.")
    commit = head(root)
    path = root / tool.report
    if tool.report and path.is_file():
        path.unlink()  # the file of an earlier build is not the package of this commit (DEC-107)
    fault = run_step(root, BUILD, tool, root) or written_fault(root, tool, path)
    if fault is not None:
        return fault
    built = Package(path, file_hash(path), commit)
    return proof_fault(root, table) or built


def written_fault(root: Path, tool: Tool, path: Path) -> Fault | None:
    """Give the fault of a build that wrote no package, or that left a tracked file changed."""
    if not tool.report or not path.is_file():
        named = tool.report or "no file"
        return fault_of(BUILD, "", f"wrote no package: its Report cell names {named}")
    return changed_fault(root, BUILD)


def proof_problem(root: Path, package: Package) -> str:
    """Return why the package has no proof for the project now, or "" (PKG-003)."""
    now = head(root)
    if package.commit != now:
        return f"it is the package of the commit {package.commit}, and HEAD is {now}"
    if changed_files(root):
        return "a tracked file of the project differs from HEAD"
    if not package.path.is_file():
        return f"its file {package.path} is missing"
    if file_hash(package.path) != package.sha256:
        return f"its file {package.path} changed after the build"
    return ""


def started_in(root: Path, folder: Path) -> commands.Background | None:
    """Install the package in the folder and start it, and give the processes of the start.

    Raises:
        RuntimeError: If the package does not install or start.
    """
    started = install_and_start(root, documents.tools(root), folder)
    if not isinstance(started, Fault):
        return started
    raise RuntimeError(f"The package does not install or start: {started.text}")


@contextlib.contextmanager
def installed(root: Path, package: Package) -> Iterator[Path]:
    """Install the package in a new temporary folder, start it, and give the folder.

    The start uses the fakes (DEC-138). At the end of the `with` block, also after an error, each
    process of the start and its child processes stop, and the folder goes away (CMD-001).

    Raises:
        ValueError: Before it runs a command, if the package has no proof: its commit is not HEAD,
            a tracked file differs from HEAD, or its file is missing or has another SHA-256
            (PKG-003, DEC-108).
        RuntimeError: If the package does not install or start.
    """
    root = Path(root)
    problem = proof_problem(root, package)
    if problem:
        raise ValueError(f"The package has no proof: {problem}. Build it again (PKG-003).")
    folder = new_folder(root)
    started: commands.Background | None = None
    try:
        started = started_in(root, folder)
        yield folder
    finally:
        if started is not None:
            started.stop()
        remove(folder)


def runner_folder() -> Path | None:
    """Return the folder of the package that the runner installed, or None (DEC-134, DEC-135).

    The runner sets SHERPA_PACKAGE to that folder while the version checks run. A value that names
    no folder counts as no value.
    """
    value = os.environ.get(check.PACKAGE_VARIABLE, "")
    return Path(value) if value and Path(value).is_dir() else None


@contextlib.contextmanager
def package_setting(folder: Path | None) -> Iterator[None]:
    """Set SHERPA_PACKAGE to the folder of the installed package while the block runs.

    With no folder, the variable is not set, so `{folder}` gets the root (DEC-021). At the end, the
    variable gets its value from before the block again (DEC-140).
    """
    before = os.environ.pop(check.PACKAGE_VARIABLE, None)
    if folder is not None:
        os.environ[check.PACKAGE_VARIABLE] = str(folder)
    try:
        yield
    finally:
        os.environ.pop(check.PACKAGE_VARIABLE, None)
        if before is not None:
            os.environ[check.PACKAGE_VARIABLE] = before


# The tests of a row, run with a folder and settings (M19).


@dataclass(frozen=True)
class CasesRun:
    """The cases of the reports of a test command, its output, and if a command failed."""

    cases: list[reports.CaseResult]
    output: str
    failed: bool  # a command ended with an exit code that is not 0, or did not end


def tail(text: str) -> str:
    """Return the last TAIL characters of an output, with no blank at its ends."""
    return text.strip()[-TAIL:]


def selected_files(root: Path, tool: Tool) -> list[str]:
    """Return the files of the row of a test check, as check.py selects them (DEC-020)."""
    if not tool.files:
        return []
    table = documents.tools(root)
    state = check.State(root, table, check.working_files(root, tool.files), "", tool.files)
    return check.whole_selection(state, tool.check)


def run_batch(root: Path, command: str, report: Path, extra: Mapping[str, str]) -> CasesRun:
    """Run one command of a test row and read its report. A report from before is no result.

    A command that writes no report, or a report with no test, failed, also with exit code 0: it
    ran no test (CHK-003), even when the other commands of the row have cases.
    """
    report.unlink(missing_ok=True)
    try:
        done = commands.run(command, root, check.CHECK_SECONDS, extra)
    except OSError as error:
        return CasesRun([], f"The command did not start: {error}", True)
    cases = reports.case_results(report)
    output = done.output
    if not cases:
        output = f"{output}\nThe command ran no test: {report.name} is missing or has no test.\n"
    failed = done.code != 0 or done.timed_out or not cases
    return CasesRun(cases, output, failed)


def run_cases(
    root: Path, tool: Tool, extra: Mapping[str, str], folder: Path | None = None
) -> CasesRun:
    """Run the command of a test row on its files, with the settings, and read its reports.

    With `folder`, `{folder}` gets that folder. A row with no Report cell, or a command with
    `{files}` and no selected file, runs nothing and gives no case (CHK-003).
    """
    if not tool.report:
        return CasesRun([], f"The row {tool.check} names no report.", True)
    command = tool.command
    if folder is not None:
        command = command.replace(check.FOLDER, check.quoted([str(folder)]))
    files = selected_files(root, tool)
    if check.FILES in command and not files:
        return CasesRun([], f"The row {tool.check} selects no file for {check.FILES}.", True)
    parts = check.batches(command, root, files)
    runs = [run_batch(root, part, root / tool.report, extra) for part in parts]
    cases = [case for ran in runs for case in ran.cases]
    output = "".join(ran.output for ran in runs)
    return CasesRun(cases, output, any(ran.failed for ran in runs))


def case_name(case: reports.CaseResult) -> str:
    """Return the name of a test with its class, as `<class>::<name>`, or its name alone."""
    return f"{case.classname}::{case.name}" if case.classname else case.name


def keep_passed(source: str, cases: Sequence[reports.CaseResult]) -> None:
    """Keep the names of the passed cases of a run of the source, for its proof (DEC-158).

    The names of more runs of one source join. A source with no passed case is kept too, so the
    runner sees that it ran.
    """
    names = [case.name for case in cases if case.state == PASSED_CASE]
    with _PASSES_LOCK:
        _PASSES[source] = list(dict.fromkeys([*_PASSES.get(source, []), *names]))


def taken_passes() -> dict[str, tuple[str, ...]]:
    """Give the names that `keep_passed` kept since the last call, by source, and forget them."""
    with _PASSES_LOCK:
        taken = {source: tuple(names) for source, names in _PASSES.items()}
        _PASSES.clear()
    return taken


def case_faults(ran: CasesRun, source: str, where: str) -> list[Fault]:
    """Return a fault for each test of the run that failed or has an error.

    A run with no test, or with only skipped tests, proves nothing: one fault (CHK-003). So does a
    run that failed with no failed test in its reports. `where` says where the tests ran.
    """
    bad = [case for case in ran.cases if case.state in check.BAD_CASES]
    if bad:
        texts = [f"The test {case_name(case)} failed {where}. {case.message}" for case in bad]
        return [Fault(KIND, text.strip(), source) for text in texts]
    return unproved_faults(ran, source, where)


def unproved_faults(ran: CasesRun, source: str, where: str) -> list[Fault]:
    """Return one fault of the kind `tool` for a run that proves nothing, or [].

    A run proves nothing when it has no case that ran (CHK-003), or when a command failed and its
    reports have no failed test. A failed test is not looked at here: `case_faults` gives it.
    Each run that comes here also keeps the names of its passed cases (`keep_passed`).
    """
    keep_passed(source, ran.cases)
    bad = any(case.state in check.BAD_CASES for case in ran.cases)
    if all(case.state == "skipped" for case in ran.cases):  # also no case at all
        text = f"The tests {where} gave no report with a test that ran (CHK-003)."
    elif ran.failed and not bad:
        text = f"The tests {where} failed, and their reports have no failed test."
    else:
        return []
    return [Fault(TOOL_KIND, f"{text}\n{tail(ran.output)}".strip(), source)]


# The update (UPD-001).


def has_release(root: Path) -> bool:
    """Tell if the project has a release: a row of docs/releases.md, or a tag `v<version>`."""
    rows = documents.table(root, "releases", "Releases")
    if any(any(cell.strip() for cell in found.values()) for found in rows):
        return True
    return bool(check.git(root, "tag", "--list", "v[0-9]*").strip())


def update_faults(root: Path, package: Package) -> list[Fault]:
    """Prove that an update from the last release to the package keeps the data of the user.

    With no release, or with no command `update` (the software keeps no data of the user), it runs
    nothing and gives []. Else the command `update` installs the last release in a new folder
    outside the project, lets it write data, and installs the package. Then the `e2e` tests run on
    that folder. A failed update, or each `e2e` test that fails, gives a fault (DEC-111).

    Raises:
        ValueError: If the package has no proof for the project now (PKG-003).
    """
    root = Path(root)
    table = documents.tools(root)
    tool = row(table, UPDATE)
    if not tool.command or not has_release(root):
        return []
    problem = proof_problem(root, package)
    if problem:
        raise ValueError(f"The package has no proof: {problem}. Build it again (PKG-003).")
    folder = new_folder(root)
    try:
        return updated_faults(root, table, tool, folder)
    finally:
        remove(folder)


def updated_faults(root: Path, table: dict[str, Tool], tool: Tool, folder: Path) -> list[Fault]:
    """Run the command `update` into the folder, then the `e2e` tests on it, and give the faults.

    After the update, the package starts in the folder, as `installed` does, and the `e2e` tests
    run while it works. At the end, each process of the start stops (CMD-001).
    """
    fault = run_step(root, UPDATE, tool, folder) or changed_fault(root, UPDATE)
    if fault is not None:
        return [fault]
    tests = row(table, E2E)
    if not tests.command:
        text = "The row e2e has no command, so no test reads the data after the update."
        return [Fault(TOOL_KIND, text, UPDATE)]
    started = start_package(root, table, folder)
    if isinstance(started, Fault):
        return [started]
    try:
        ran = run_cases(root, tests, setting(root, folder), folder)
    finally:
        if started is not None:
            started.stop()
    return case_faults(ran, UPDATE, "on the updated package")


# The clean machine (RUN-002, CLEAN-001).


def version_branch(root: Path) -> str:
    """Return the branch of the version that the project is on.

    Raises:
        ValueError: If the project is not on a branch `version/<name>`.
    """
    branch = check.git(root, "branch", "--show-current").decode("utf-8").strip()
    if not branch.startswith(VERSION_BRANCH):
        raise ValueError(f"The project is on the branch {branch or '(none)'}, not on a version.")
    return branch


def gh(root: Path, seconds: float, *args: str) -> commands.Done:
    """Run `gh` with the arguments in the root. A `gh` that cannot start gives NO_START."""
    program = shutil.which("gh")
    if program is None:
        return commands.Done(check.NO_START, "The program gh is not on the PATH.", 0.0, False)
    return check.run_command(root, check.quoted([program, *args]), seconds)


def push_version(root: Path, branch: str) -> str:
    """Push only the branch of the version to `origin`: no tag, no other branch (RUN-002).

    Returns:
        "", or why the push failed.
    """
    ref = f"refs/heads/{branch}"
    try:
        check.run_git(root, "push", "--no-follow-tags", "origin", f"{ref}:{ref}")
    except check.CheckError as error:
        return f"The push of {branch} to origin failed: {error}"
    return ""


def json_list(output: str) -> list[Any]:
    """Return the JSON list of an output of `gh`, also when other lines come with it, or []."""
    for text in (output, *output.splitlines()):
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if isinstance(data, list):
            return data
    return []


def run_of(runs: list[Any], commit: str) -> str:
    """Return the ID of the newest run of the commit, or "". An earlier commit does not count."""
    numbers = [
        found.get("databaseId")
        for found in runs
        if isinstance(found, dict) and found.get("headSha") == commit
    ]
    valid = [number for number in numbers if isinstance(number, int)]
    return str(max(valid)) if valid else ""


def find_run(root: Path, branch: str, commit: str) -> tuple[str, str]:
    """Wait for the run of the workflow of the clean machine for the commit.

    A failed `gh run list` can be short-lived, for example just after the first push of the
    workflow, so the wait goes on. Only a `gh` that cannot start ends it at once.

    Returns:
        The ID of the run and "", or "" and the reason why no run is there.
    """
    end = time.monotonic() + RUN_APPEAR
    listing = ("run", "list", "--workflow", WORKFLOW, "--branch", branch, "--json", RUN_FIELDS)
    while True:
        done = gh(root, GH_SECONDS, *listing)
        if done.code != 0 or done.timed_out:
            reason = f"The call gh run list failed:\n{tail(done.output)}"
            if done.code == check.NO_START:
                return "", reason
        else:
            found = run_of(json_list(done.output), commit)
            if found:
                return found, ""
            reason = f"No run of {WORKFLOW} for the commit {commit} came in {RUN_APPEAR:g} s."
        if time.monotonic() >= end:
            return "", reason
        time.sleep(RUN_POLL)


def watched_cases(root: Path, number: str) -> CasesRun:
    """Wait for the end of the run, download its artifacts, and read each JUnit XML report.

    The artifacts go into a new temporary folder outside the project, which goes away at the end.
    """
    watch = gh(root, check.CHECK_SECONDS, "run", "watch", number, "--exit-status")
    failed = watch.code != 0 or watch.timed_out  # exit code 1: the run failed
    folder = new_folder(root)
    try:
        done = gh(root, check.CHECK_SECONDS, "run", "download", number, "--dir", str(folder))
        found = sorted(folder.rglob("*.xml"))
        cases = [case for report in found for case in reports.case_results(report)]
    finally:
        remove(folder)
    return CasesRun(cases, f"{watch.output}\n{done.output}", failed)


def clean_machine_faults(root: Path) -> list[Fault]:
    """Run all tests a second time, in a random order, on the clean machine (CLEAN-001).

    Push only the branch of the version to `origin` (RUN-002), wait for the run of the workflow
    `clean.yml` of the pushed commit, and read the JUnit reports of its artifacts. Each test that
    failed gives a fault that names it. A run with no report or no test gives one fault (DEC-111).

    Raises:
        ValueError: If the project is not on the branch of a version.
    """
    root = Path(root)
    branch = version_branch(root)
    commit = head(root)
    problem = push_version(root, branch)
    number = ""
    if not problem:
        number, problem = find_run(root, branch, commit)
    if problem:
        return [Fault(TOOL_KIND, f"The clean machine gave no result. {problem}", CLEAN)]
    return case_faults(watched_cases(root, number), CLEAN, "on the clean machine")
