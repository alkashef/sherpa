"""The package of a project: its build, its install, its start, and the full checks on it.

M18: PKG-001 (EX-057), PKG-002 (EX-058) and PKG-003 (EX-059), point 47 and DEC-105. The package
tool of the sample is tests/sample_package.py. Its build copies the files that `app/MANIFEST`
names into the package `dist/app.json`. Its install writes them into `{folder}`, and its start
reads `app/config.txt` of the installed app: `ok` ends at once, `server` works until something
stops it, and another text fails. Each `e2e` and `ui` test file names the file of the app that it
needs, and its test passes when `{folder}` has that file. Thus a test passes on the files of the
project, and fails on a package that lacks the file. Each call of the tool logs its action, its
folder and the value of `SHERPA_PACKAGE` into a folder outside the project.

Two tests start the runner of a sample project of a whole run (`make_run_project`, as in
tests/test_runner.py), with the fakes of `claude` and `gh`: after the last milestone, the runner
builds the package and runs the full checks on the installed package. The other tests call
`build_package` and `installed` of a small committed project.

M19: RUN-002 (EX-056), CLEAN-001 (EX-060) and UPD-001 (EX-061), points 18 and 47, DEC-012 and
DEC-111. The clean machine is the workflow `clean.yml` on GitHub. The fake `gh` (tests/fake_gh.py)
plays it: it has one complete run for the head of each branch of the bare remote `origin`, and the
artifact of the run holds the JUnit XML report that the test gives. For the update, the command
`update` of the sample tool installs the published package of the last release, writes a note as
the old app does, and installs the new package. The `e2e` test of the note reads it. The review of
M19 added two tests: an update of a server project starts the package before its `e2e` tests, and
an `e2e` command of a batch that writes no report is a fault (CHK-003).
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

import check
import pytest
from fake_gh import run_id
from helpers import (
    CALC,
    FAKE_GH,
    LANE_SPEC,
    RUN_DESIGN,
    TEST_CALC,
    TOOL_NAMES,
    TOOLS_HEADER,
    CheckProject,
    Process,
    git_path,
    logged_calls,
    make_check_project,
    make_run_project,
    path_without_real_tools,
    run,
    runner_rows,
    shim,
)
from test_runner import (
    PRODUCT_BUILD,
    TEST_STEPS,
    TOTAL_BUILD,
    VERSION,
    Run,
    Step,
    remote_branches,
    use_fakes,
)

from sherpa import package
from sherpa.documents import approve
from sherpa.faults import Fault
from sherpa.package import Package, build_package, clean_machine_faults, installed, update_faults
from sherpa.records import read

SAMPLE_PACKAGE = Path(__file__).resolve().with_name("sample_package.py")
PACKAGE_FILE = "dist/app.json"  # the Report cell of the row `build` names the package (DEC-105)
FULL = "app/main.txt\napp/config.txt\napp/data/greeting.txt\n"  # a manifest with each file
SHORT = "app/main.txt\napp/config.txt\n"  # a manifest that lacks the data file (EX-057)
APP = {
    "app/main.txt": "Hello from the app\n",
    "app/data/greeting.txt": "Hello\n",
    "tests/e2e_main.py": 'NEEDS = "app/main.txt"\n',
    "tests/e2e_greeting.py": 'NEEDS = "app/data/greeting.txt"\n',
    "tests/ui_main.py": 'NEEDS = "app/main.txt"\n',
}
# The build session of the fix milestone repairs the config, so the package starts (EX-058).
FIX_BUILD: Step = {"changes": {"app/config.txt": "ok\n"}}
# A build session of the fix milestone that changes another file: the package still fails.
NO_REPAIR: Step = {"changes": {"app/notes.txt": "A try that does not repair the config\n"}}
PACKAGE_STEPS = ("build", "install-package", "start")  # the rows of the package (DEC-105)
# Each step of the package that fails, with the manifest, the config and the words of its error.
FAILURES = {
    "build": (FULL + "app/missing.txt\n", "ok", "the manifest names a missing file"),
    "install-package": (FULL, "BREAK-INSTALL", "the installer stops"),
    "start": (FULL, "broken", "the app cannot start: the config says broken"),
}


Row = tuple[str, str, str, str]  # a row of the Tools table: check, command, files, report
NO_INSTALL = "not applicable: the app needs no install"
TRACKED = "app/main.txt"  # a tracked file of the root that an install or a start rewrites


def tool(log: Path, *arguments: str) -> str:
    """Return a command of the Tools table that runs the package tool with no shell."""
    programs = (Path(sys.executable), SAMPLE_PACKAGE, log)
    return " ".join([*(f'"{path.as_posix()}"' for path in programs), *arguments])


def package_rows(log: Path, e2e_folder: str = "{folder}") -> list[tuple[str, str, str, str]]:
    """Return the rows of the package and of its `e2e` and `ui` tests.

    A row is the check, the command, the files and the report. With `e2e_folder` set to `-`, the
    command `e2e` has no `{folder}`: its tests read only `SHERPA_PACKAGE`.
    """
    e2e = tool(log, "check", "e2e", ".reports/e2e.xml", e2e_folder, "{files}")
    ui = tool(log, "check", "ui", ".reports/ui.xml", "{folder}", "{files}")
    return [
        ("build", tool(log, "build", "app/MANIFEST", PACKAGE_FILE), "", PACKAGE_FILE),
        ("install-package", tool(log, "install", PACKAGE_FILE, "{folder}"), "", ""),
        ("start", tool(log, "start", "{folder}"), "", ""),
        ("e2e", e2e, "tests/e2e_*.py", ".reports/e2e.xml"),
        ("ui", ui, "tests/ui_*.py", ".reports/ui.xml"),
    ]


def write_app(project: CheckProject, manifest: str, config: str) -> None:
    """Write the files of the app, its manifest, its config, and its `e2e` and `ui` tests."""
    for name, text in {**APP, "app/MANIFEST": manifest, "app/config.txt": f"{config}\n"}.items():
        project.write(name, text)


def make_package_project(
    root: Path, manifest: str = FULL, config: str = "ok"
) -> tuple[CheckProject, Path]:
    """Make a committed project with the package rows below root, and give it and the log folder."""
    root.mkdir(parents=True, exist_ok=True)
    project = make_check_project(root)
    log = root / "package.log.d"
    project.write_tools(package_rows(log))
    project.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\ndist/\n")
    write_app(project, manifest, config)
    project.commit("Start")
    return project, log


def all_calls(log: Path) -> list[dict[str, Any]]:
    """Return each call of the package tool, in order: a file name starts with the time."""
    if not log.is_dir():
        return []
    entries = sorted(log.glob("*.json"), key=lambda path: path.name)
    return [json.loads(path.read_text("utf-8")) for path in entries]


def calls(log: Path, action: str) -> list[dict[str, Any]]:
    """Return each call of the package tool with this action, in order."""
    return [record for record in all_calls(log) if record["action"] == action]


def below(path: str | Path, root: Path) -> bool:
    """Tell if the path is the root or a path below it."""
    resolved, top = Path(path).resolve(), root.resolve()
    return resolved == top or top in resolved.parents


# --- The runs: the runner builds the package after the last milestone -----------------------------


@dataclass(frozen=True)
class PackageRun:
    """A run of the sample project with a package, and the log folder of the package tool."""

    made: Run
    log: Path
    done: subprocess.CompletedProcess[str]

    def output(self) -> str:
        """Return the output of the runner, for the message of a failed assertion."""
        return self.done.stdout + self.done.stderr


def package_design(
    project: CheckProject,
    runner_log: Path,
    log: Path,
    *,
    e2e_folder: str = "{folder}",
    edit: Callable[[list[Row]], list[Row]] | None = None,
) -> str:
    """Give the design of a whole run with the rows of the package and of its tests.

    `edit` changes the rows of the package and of its tests.
    """
    rows = [
        (name, command, "tests/*.py" if name == "test-files" else files, report)
        for name, command, files, report in runner_rows(project, runner_log)
    ]
    ours = package_rows(log, e2e_folder)
    rows += ours if edit is None else edit(ours)
    named = {row[0] for row in rows}
    absent = "not applicable: the sample has no such tool"
    rows += [(name, absent, "", "") for name in TOOL_NAMES if name not in named]
    lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    return RUN_DESIGN.format(tools=TOOLS_HEADER + lines)


def make_package_run(
    tmp_path: Path,
    patch: pytest.MonkeyPatch,
    app: tuple[str, str],
    builds: list[Step],
    *,
    e2e_folder: str = "{folder}",
    edit: Callable[[list[Row]], list[Row]] | None = None,
) -> PackageRun:
    """Make a sample project of a whole run with a package (app: the manifest and the config).

    Approve its documents, start its runner until it ends, and give the run. The n-th build
    session of the fake `claude` does the n-th build step. `edit` changes the rows of the package.
    """
    project = make_run_project(tmp_path)
    use_fakes(tmp_path, project, patch, {"test": TEST_STEPS, "build": builds})
    log = tmp_path / "package.log.d"
    runner_log = tmp_path / "runner.log.d"
    design = package_design(project, runner_log, log, e2e_folder=e2e_folder, edit=edit)
    project.write("docs/design.md", design)
    ignored = (project.root / ".gitignore").read_text(encoding="utf-8")
    project.write(".gitignore", f"{ignored.rstrip()}\ndist/\n")
    write_app(project, *app)
    project.commit("The package of the app")
    approve(project.root, "spec")
    approve(project.root, "design")
    made = Run(project, tmp_path / "fake")
    return PackageRun(made, log, made.start())


@pytest.fixture(scope="module")
def short_package(tmp_path_factory: pytest.TempPathFactory) -> PackageRun:
    """A run whose package lacks the data file of the app, and starts."""
    tmp_path = tmp_path_factory.mktemp("short-package")
    with pytest.MonkeyPatch.context() as patch:
        return make_package_run(tmp_path, patch, (SHORT, "ok"), [TOTAL_BUILD, PRODUCT_BUILD])


@pytest.fixture(scope="module")
def broken_start(tmp_path_factory: pytest.TempPathFactory) -> PackageRun:
    """A run whose package does not start until the third build session repairs its config."""
    tmp_path = tmp_path_factory.mktemp("broken-start")
    builds = [TOTAL_BUILD, PRODUCT_BUILD, FIX_BUILD]
    with pytest.MonkeyPatch.context() as patch:
        return make_package_run(tmp_path, patch, (FULL, "broken"), builds)


@pytest.fixture(scope="module")
def still_broken(tmp_path_factory: pytest.TempPathFactory) -> PackageRun:
    """A run whose package does not start, and whose fix milestone does not repair the config."""
    tmp_path = tmp_path_factory.mktemp("still-broken")
    builds = [TOTAL_BUILD, PRODUCT_BUILD, NO_REPAIR]
    with pytest.MonkeyPatch.context() as patch:
        return make_package_run(tmp_path, patch, (FULL, "broken"), builds)


@pytest.fixture(scope="module")
def env_package(tmp_path_factory: pytest.TempPathFactory) -> PackageRun:
    """A run whose package lacks the data file, and whose `e2e` command has no `{folder}`."""
    tmp_path = tmp_path_factory.mktemp("env-package")
    builds = [TOTAL_BUILD, PRODUCT_BUILD]
    with pytest.MonkeyPatch.context() as patch:
        return make_package_run(tmp_path, patch, (SHORT, "ok"), builds, e2e_folder="-")


def full_records(ran: PackageRun) -> list[dict[str, Any]]:
    """Return each record `check` and `milestone` of the run, in order."""
    return [record for record in read(ran.made.root) if record["kind"] in ("check", "milestone")]


def last_checks(ran: PackageRun) -> list[dict[str, Any]]:
    """Return each record `check` with the milestone 0: the checks after the last milestone."""
    return [record for record in read(ran.made.root, "check") if int(record["milestone"]) == 0]


def checks_on_package(ran: PackageRun, label: str) -> list[dict[str, Any]]:
    """Return each call of the tests of this label that ran with SHERPA_PACKAGE, in order.

    Each one ran in its folder of the package: a new folder outside the project, where the
    package tool installed the package.
    """
    found = [call for call in calls(ran.log, "check") if call["label"] == label and call["package"]]
    assert found, f"the {label} tests did not run with SHERPA_PACKAGE\n{ran.output()}"
    folders = {Path(call["folder"]).resolve() for call in calls(ran.log, "install")}
    for call in found:
        assert Path(call["folder"]).resolve() == Path(call["package"]).resolve(), call
        assert not below(call["folder"], ran.made.root), call["folder"]
        assert Path(call["folder"]).resolve() in folders, "no install wrote this folder"
    return found


def no_unexpected_stop(ran: PackageRun) -> None:
    """The run has no record `stop` of an error that nobody expects."""
    stops = [stop for stop in read(ran.made.root, "stop") if stop["cause"] == "unexpected-error"]
    assert stops == [], f"{stops}\n{ran.output()}"


def test_pkg_001_tests_run_against_the_installed_package(short_package: PackageRun) -> None:
    # EX-057: a package that lacks one data file. The file is in the project, so its test passes on
    # the files of the project. On the installed package, only the test of this file fails. The
    # runner builds the package one time, and the full check `e2e` has a record that failed.
    ran = short_package
    assert ran.made.ended() == [(1, "passed"), (2, "passed")], ran.output()
    no_unexpected_stop(ran)
    assert len(calls(ran.log, "build")) == 1
    e2e = checks_on_package(ran, "e2e")[-1]["results"]
    assert e2e == {"test_e2e_main": "passed", "test_e2e_greeting": "failed"}
    assert checks_on_package(ran, "ui")[-1]["results"] == {"test_ui_main": "passed"}
    records = read(ran.made.root, "check")
    states = [
        record["state"] for record in records if (record["name"], record["milestone"]) == ("e2e", 0)
    ]
    assert states, "the full checks gave no record `check` of `e2e`"
    assert states[-1] == "failed"


def test_pkg_001_tests_that_read_only_sherpa_package_run_on_the_package(
    env_package: PackageRun,
) -> None:
    # EX-057 and DEC-105(5): the command `e2e` has no `{folder}`, and its tests read only
    # SHERPA_PACKAGE. The gate of each milestone ran them on the files of the project, where they
    # pass. That pass is not a pass on the package: the full check runs them again on the installed
    # package, and the test of the missing data file fails.
    ran = env_package
    e2e_rows = [row for row in package_rows(ran.log, "-") if row[0] == "e2e"]
    assert "{folder}" not in e2e_rows[0][1]
    assert ran.made.ended() == [(1, "passed"), (2, "passed")], ran.output()
    no_unexpected_stop(ran)
    assert len(calls(ran.log, "build")) == 1
    e2e = checks_on_package(ran, "e2e")[-1]["results"]
    assert e2e == {"test_e2e_main": "passed", "test_e2e_greeting": "failed"}
    last = [record for record in last_checks(ran) if record["name"] == "e2e"]
    assert last, "the full checks gave no record `check` of `e2e`"
    assert last[-1]["state"] == "failed", last


def check_faults(tmp_path: Path) -> None:
    """`build_package` gives a fault for each step that fails, with its row and its error.

    A step that fails starts no later step.
    """
    later = {"build": "install", "install-package": "start"}
    for step, (manifest, config, words) in FAILURES.items():
        project, log = make_package_project(tmp_path / step, manifest, config)
        fault = build_package(project.root)
        assert isinstance(fault, Fault), f"{step}: {fault}"
        assert fault.source == step
        assert words in fault.text, fault.text
        assert step not in later or calls(log, later[step]) == []


def test_pkg_002_package_that_does_not_start_comes_first(
    broken_start: PackageRun, tmp_path: Path
) -> None:
    # EX-058: the start command ends with an error. One fix milestone, the third build session,
    # repairs the config before the other checks. Then the package starts, and each `e2e` and `ui`
    # test on a package ran on the repaired package. No second fix milestone runs. In the records,
    # the fault of the start comes before the end of the fix milestone, and each full check after
    # it (DEC-105(5), DEC-106(4)).
    check_faults(tmp_path)
    ran = broken_start
    ended = ran.made.ended()
    assert ended[:2] == [(1, "passed"), (2, "passed")], ran.output()
    assert len(ended) == 3, ended
    assert ended[2][1] == "passed", ended
    no_unexpected_stop(ran)
    assert len(ran.made.sessions("build")) == 3
    starts = [call["config"] for call in calls(ran.log, "start")]
    assert starts[0] == "broken"
    assert starts[-1] == "ok"
    for label in ("e2e", "ui"):
        assert {call["config"] for call in checks_on_package(ran, label)} == {"ok"}
    fault_before_fix(ran, ended[2][0])


def fault_before_fix(ran: PackageRun, fix: int) -> None:
    """The records `check` of milestone 0: the fault of the start comes before the record
    `milestone` of the fix, and each `e2e` and `ui` full check after it."""
    records = full_records(ran)
    ends = [
        index
        for index, record in enumerate(records)
        if record["kind"] == "milestone" and record["milestone"] == fix
    ]
    assert len(ends) == 1, records
    last = [
        (index, record["name"], record["state"])
        for index, record in enumerate(records)
        if record["kind"] == "check" and int(record["milestone"]) == 0
    ]
    before = [(name, state) for index, name, state in last if index < ends[0]]
    after = {name for index, name, _ in last if index > ends[0]}
    assert ("start", "failed") in before, last
    assert {name for name, _ in before} <= set(PACKAGE_STEPS), last
    assert {"e2e", "ui"} <= after, last


def test_pkg_002_package_that_still_fails_after_its_fix_gets_no_second_fix(
    still_broken: PackageRun,
) -> None:
    # EX-058, DEC-105(5) and DEC-106(4): the fix milestone does not repair the config, so the
    # package fails again. No second fix milestone runs, and no full check runs: neither on a
    # package nor on the files of the project. Each record `check` of milestone 0 is a fault of
    # the start.
    ran = still_broken
    ended = ran.made.ended()
    assert ended[:2] == [(1, "passed"), (2, "passed")], ran.output()
    assert len(ended) == 3, ended
    no_unexpected_stop(ran)
    starts = [call["config"] for call in calls(ran.log, "start")]
    assert len(starts) >= 2, starts
    assert set(starts) == {"broken"}, starts
    no_full_check(ran)


def no_full_check(ran: PackageRun) -> None:
    """No test ran on a package, no test ran after the last start, and each record `check` of
    milestone 0 is a fault of a step of the package."""
    assert [call for call in calls(ran.log, "check") if call["package"]] == []
    logged = all_calls(ran.log)
    last_start = max(index for index, call in enumerate(logged) if call["action"] == "start")
    assert [call for call in logged[last_start:] if call["action"] == "check"] == []
    last = [(record["name"], record["state"]) for record in last_checks(ran)]
    assert last.count(("start", "failed")) >= 2, last
    assert {name for name, _ in last} <= set(PACKAGE_STEPS), last
    assert {state for _, state in last} == {"failed"}, last


def with_command(rows: list[Row], name: str, command: str | None, report: str = "-") -> list[Row]:
    """Give the rows with a new command of the row `name`, or with no such row (command None).

    A report other than `-` is the new Report cell of the row.
    """
    if command is None:
        return [row for row in rows if row[0] != name]
    return [
        (check, command, files, report if report != "-" else cell)
        if check == name
        else (check, old, files, cell)
        for check, old, files, cell in rows
    ]


def rewrite_rows(project: CheckProject, log: Path, name: str, command: str | None) -> None:
    """Write the Tools table with a new command of the row `name`, or with no row, and commit."""
    project.write_tools(with_command(package_rows(log), name, command))
    project.commit(f"A new row {name}")


@pytest.mark.parametrize("command", [NO_INSTALL, None], ids=["not-applicable", "no-row"])
def test_pkg_001_build_with_no_install_command_gives_a_fault(
    tmp_path: Path, command: str | None
) -> None:
    # PKG-001 and DEC-109(2): with a command `build`, a row `install-package` with no command
    # (`not applicable`, or no row) gives a fault of that row after the build: an empty folder is
    # no installed package, so no test may run on it. No command runs in the folder.
    project, log = make_package_project(tmp_path)
    rewrite_rows(project, log, "install-package", command)
    fault = build_package(project.root)
    assert isinstance(fault, Fault), fault
    assert fault.source == "install-package"
    assert len(calls(log, "build")) == 1
    assert calls(log, "install") == []
    assert calls(log, "start") == []


def test_pkg_002_install_that_changes_a_tracked_file_gives_a_fault(tmp_path: Path) -> None:
    # PKG-002 and DEC-109(2): the command `install-package` installs the package and writes a new
    # text into a tracked file of the root. That change is no part of the commit that the package
    # proves, so it gives a fault of the row `install-package`, and the start does not run.
    project, log = make_package_project(tmp_path)
    command = tool(log, "install-and-write", PACKAGE_FILE, "{folder}", TRACKED)
    rewrite_rows(project, log, "install-package", command)
    fault = build_package(project.root)
    assert isinstance(fault, Fault), fault
    assert fault.source == "install-package"
    assert len(calls(log, "install")) == 1
    assert project.git("status", "--porcelain", "--untracked-files=no") != ""
    assert calls(log, "start") == []


def test_pkg_002_start_that_changes_a_tracked_file_gives_a_fault(tmp_path: Path) -> None:
    # PKG-002 and DEC-109(2): the command `start` writes a new text into a tracked file of the
    # root and ends with 0. After the stop of the start, that change gives a fault of the row
    # `start`, and not a package that `installed` refuses later.
    project, log = make_package_project(tmp_path)
    rewrite_rows(project, log, "start", tool(log, "start-and-write", "{folder}", TRACKED))
    fault = build_package(project.root)
    assert isinstance(fault, Fault), fault
    assert fault.source == "start"
    assert len(calls(log, "install")) == 1
    assert len(calls(log, "start")) == 1
    assert project.git("status", "--porcelain", "--untracked-files=no") != ""


def no_install_no_report(rows: list[Row]) -> list[Row]:
    """Give the rows with `install-package` not applicable and an empty Report cell of `build`."""
    build = next(row[1] for row in rows if row[0] == "build")
    return with_command(with_command(rows, "install-package", NO_INSTALL), "build", build, "")


def test_pkg_002_design_with_a_build_and_no_install_command_does_not_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # START-001, point 17, and the addition to DEC-072 and DEC-109 (review of M18): a Tools table
    # whose row `build` has a command, with no command `install-package` and an empty Report cell
    # of `build`, is a fault that no build session can repair. The start checks show it while the
    # human is there: the runner ends with 1 and one line for each problem, before a session and
    # before a command of the package.
    ran = make_package_run(tmp_path, monkeypatch, (FULL, "ok"), [], edit=no_install_no_report)
    output = ran.output()
    assert ran.done.returncode == 1, output
    lines = output.splitlines()
    install = [line for line in lines if "build" in line and "install-package" in line]
    report = [line for line in lines if "build" in line and "Report" in line]
    assert len(install) == 1, output
    assert len(report) == 1, output
    assert ran.made.sessions() == []
    assert all_calls(ran.log) == []


def built_package(project: CheckProject) -> Package:
    """Build the package of the project, and check its file, its checksum and its commit.

    The package of the last commit installs.
    """
    built = build_package(project.root)
    assert isinstance(built, Package), built
    assert built.commit == project.git("rev-parse", "HEAD")
    assert built.path.resolve() == (project.root / PACKAGE_FILE).resolve()
    assert built.sha256 == hashlib.sha256(built.path.read_bytes()).hexdigest()
    with installed(project.root, built) as folder:
        assert (folder / "app" / "main.txt").is_file()
    return built


def test_pkg_003_new_commit_ends_the_proof_of_the_package(tmp_path: Path) -> None:
    # EX-059: a new commit after the full checks. The package of the old commit has no proof: it is
    # refused before an install, and a new build gives a new package of the new commit. A package
    # file that changed after its build has no proof either.
    project, log = make_package_project(tmp_path)
    first = built_package(project)
    project.write("app/main.txt", "Hello from the new app\n")
    project.commit("A new text of the app")
    installs = len(calls(log, "install"))
    with pytest.raises(ValueError, match="proof"), installed(project.root, first):
        pass
    assert len(calls(log, "install")) == installs
    second = built_package(project)
    assert second.commit != first.commit
    assert second.sha256 != first.sha256
    second.path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="proof"), installed(project.root, second):
        pass


def test_pkg_003_tracked_file_that_differs_from_head_has_no_proof(tmp_path: Path) -> None:
    # DEC-108(1): a tracked file that differs from HEAD and is not committed. The build gives a
    # fault of the row `build` and no install runs; `installed` refuses a package of the clean
    # commit with ValueError before an install. With the file as in HEAD again, both work.
    project, log = make_package_project(tmp_path)
    first = built_package(project)
    original = (project.root / "app" / "main.txt").read_text(encoding="utf-8")
    project.write("app/main.txt", "A change that is not committed\n")
    assert project.git("status", "--porcelain", "--untracked-files=no") != ""
    refused_while_changed(project, log, first)
    project.write("app/main.txt", original)
    assert project.git("status", "--porcelain", "--untracked-files=no") == ""
    built_package(project)


def refused_while_changed(project: CheckProject, log: Path, clean: Package) -> None:
    """While a tracked file differs from HEAD, `installed` refuses the package of the clean commit
    and the build gives a fault of the row `build`. Neither runs an install."""
    installs = len(calls(log, "install"))
    with pytest.raises(ValueError, match="proof"), installed(project.root, clean):
        pass
    assert len(calls(log, "install")) == installs
    fault = build_package(project.root)
    assert isinstance(fault, Fault), fault
    assert fault.source == "build"
    assert len(calls(log, "install")) == installs


def test_pkg_003_old_package_file_is_not_the_package_of_a_new_build(tmp_path: Path) -> None:
    # DEC-106(2): the package of an earlier build stays in `dist/`, which git ignores. Then the
    # command `build` ends with 0 but writes nothing. The old file is not the package of the new
    # commit: the build gives a fault of the row `build`, and no install or start runs.
    project, log = make_package_project(tmp_path)
    built_package(project)
    assert (project.root / PACKAGE_FILE).is_file()
    rows = [
        (name, tool(log, "nothing") if name == "build" else command, files, report)
        for name, command, files, report in package_rows(log)
    ]
    project.write_tools(rows)
    project.commit("A build that writes nothing")
    installs, starts = len(calls(log, "install")), len(calls(log, "start"))
    fault = build_package(project.root)
    assert len(calls(log, "nothing")) == 1
    assert isinstance(fault, Fault), fault
    assert fault.source == "build"
    assert len(calls(log, "install")) == installs
    assert len(calls(log, "start")) == starts


def hold_server(log: Path, folder: Path, root: Path) -> list[Process]:
    """Wait at most one second for the start in the folder, and hold its process and its child.

    The folder is a new folder outside the project, and the package is installed there.
    """
    end = time.monotonic() + 1.0
    found = [call for call in calls(log, "start") if below(call["folder"], folder)]
    while not found and time.monotonic() < end:
        time.sleep(0.02)
        found = [call for call in calls(log, "start") if below(call["folder"], folder)]
    assert found, "the package did not start in its folder"
    assert not below(folder, root)
    assert (folder / "app" / "main.txt").is_file()
    return [Process(found[-1]["pid"]), Process(found[-1]["child"])]


def hold_proof(log: Path, done: threading.Event, held: list[Process], errors: list[str]) -> None:
    """Hold the process of the first start and its child, while `build_package` proves the package.

    It stops when the build ends. A process that ended before the hold gives an error.
    """
    while not done.is_set():
        found = calls(log, "start")
        if found:
            try:
                held.append(Process(found[0]["pid"]))
                held.append(Process(found[0]["child"]))
            except AssertionError as error:
                errors.append(str(error))
            return
        time.sleep(0.01)


def build_holding_proof(project: CheckProject, log: Path, held: list[Process]) -> Package:
    """Build the package while a thread puts the server of the proof and its child into held."""
    errors: list[str] = []
    done = threading.Event()
    holder = threading.Thread(target=hold_proof, args=(log, done, held, errors), daemon=True)
    holder.start()
    try:
        built = build_package(project.root)
    finally:
        done.set()
        holder.join(5.0)
    assert isinstance(built, Package), built
    assert errors == [], errors
    assert len(held) == 2, "the proof did not start the server and its child"
    return built


def proof_stops_its_processes(project: CheckProject, log: Path) -> Package:
    """Build the package while a thread holds the server of the proof and its child.

    After the build, both have ended and the folder of the proof is gone. Give the package.
    """
    held: list[Process] = []
    try:
        built = build_holding_proof(project, log, held)
        assert all(process.ended(1.0) for process in held), "a process of the proof still works"
        proof = Path(calls(log, "start")[0]["folder"])
        assert not below(proof, project.root)
        assert not proof.exists(), "the folder of the proof is still there"
        return built
    finally:
        for process in held:
            process.close()


def test_pkg_001_processes_of_the_package_stop_after_the_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The start of the package is a server with a child process. The proof of `build_package`
    # starts it: after the build, the server, its child and the folder of the proof are gone
    # (DEC-105(2)). Then they work while the tests run in the folder of `installed`. After the
    # tests, no process of the package works, and the folder is gone. The wait of a start is short
    # (DEC-105): one second for the proof, so the test holds its processes while they work.
    monkeypatch.setattr(package, "START_WAIT", 1.0)
    project, log = make_package_project(tmp_path, config="server")
    built = proof_stops_its_processes(project, log)
    monkeypatch.setattr(package, "START_WAIT", 0.3)
    held: list[Process] = []
    try:
        with installed(project.root, built) as folder:
            held = hold_server(log, folder, project.root)
            assert not any(process.ended(0) for process in held)
        assert all(process.ended(1.0) for process in held), "a process of the package still works"
        assert not folder.exists()
    finally:
        for process in held:
            process.close()


# --- M19: the clean machine (RUN-002, CLEAN-001) -------------------------------------------------


CLEAN_WORKFLOW = ".github/workflows/clean.yml"
# The workflow of the clean machine, as the plan step writes it. The spec names no machine, so it is
# `ubuntu-latest` (DEC-012). The fake `gh` plays its runs.
CLEAN_YML = """name: clean
on:
  push:
    branches: ["version/**"]
jobs:
  clean:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python scripts/check.py --clean
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: clean-reports
          path: .reports/random.xml
"""
RELEASE_TAG = "v2026.12.01"  # a tag of a release: no push of the run may send it
LOCAL_TEST = "test_reads_the_notes_of_the_developer"  # it passes only on the developer's machine
PASSED = {"test_add": "", "test_same": ""}  # each test, with the message of its failure or ""
FAILED = {"test_add": "", LOCAL_TEST: "FileNotFoundError: C:/Users/developer/notes.txt"}
EMPTY_REPORT = '<?xml version="1.0" encoding="utf-8"?>\n<testsuite name="random" tests="0"/>\n'


def junit(cases: dict[str, str]) -> str:
    """Return a JUnit XML report of the clean machine: each test with the message of its failure.

    A test with the message "" passed.
    """
    body = ""
    for name, message in cases.items():
        failure = f"<failure message={quoteattr(message)}/>" if message else ""
        body += f'<testcase classname="tests.test_calc" name={quoteattr(name)}>{failure}</testcase>'
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n'
        f'<testsuite name="random" tests="{len(cases)}">{body}</testsuite>\n'
    )


@dataclass(frozen=True)
class CleanProject:
    """A committed project on the branch of the version, with its remote and the fake `gh`."""

    project: CheckProject
    remote: Path  # the bare repository of `origin`
    gh_log: Path  # each call of the fake `gh`
    report: Path  # the JUnit XML report that the next run of the clean machine gives

    def give(self, text: str) -> None:
        """Let the run of the clean machine give this report."""
        self.report.write_text(text, encoding="utf-8")

    def gh_calls(self) -> list[list[str]]:
        """Return the arguments of each call of the fake `gh`, in order."""
        return logged_calls(self.gh_log)


def clean_rows(project: CheckProject) -> list[Row]:
    """Return the rows of the clean machine: `install`, then `random` (check.py --clean)."""
    random = project.tool("test", "random", ".reports/random.xml", "write", "{files}")
    return [
        ("install", project.tool("make", "install", "lib.txt"), "", ""),
        ("random", random, "tests/test_*.py", ".reports/random.xml"),
        ("test-files", "not applicable: a list of files", "tests/test_*.py", ""),
    ]


def use_gh(tmp_path: Path, project: CheckProject, patch: pytest.MonkeyPatch, remote: Path) -> Path:
    """Put the fake `gh` first on the PATH, with the remote and the report of the clean machine.

    Give the log of the fake.
    """
    shim(tmp_path / "bin", "gh", FAKE_GH)
    folders = [str(tmp_path / "bin"), str(Path(sys.executable).parent), *path_without_real_tools()]
    values = {
        "PATH": os.pathsep.join(folders),
        "GIT_CONFIG_GLOBAL": project.env["GIT_CONFIG_GLOBAL"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "FAKE_GH_LOG": str(tmp_path / "gh.log"),
        "FAKE_GH_REMOTE": str(remote),
        "FAKE_GH_JUNIT": str(tmp_path / "clean.xml"),
    }
    for name, value in values.items():
        patch.setenv(name, value)
    return tmp_path / "gh.log"


def add_origin(project: CheckProject, remote: Path) -> None:
    """Make the bare repository `remote`, make it `origin`, and push `main` to it."""
    done = run([git_path(), "init", "--bare", "-b", "main", str(remote)])
    assert done.returncode == 0, done.stderr
    project.git("remote", "add", "origin", str(remote))
    project.git("push", "origin", "main")


def commit_file(project: CheckProject, name: str, branch: str = "") -> str:
    """Commit a new file, on a new branch when one is given, and return the commit."""
    if branch:
        project.git("switch", "-c", branch)
    project.write(name, f"The file {name}\n")
    return project.commit(f"Add {name}")


def make_clean_project(tmp_path: Path, patch: pytest.MonkeyPatch) -> CleanProject:
    """Make a project with `main` on its remote, a local tag, the branch of the version and a branch
    of a milestone. The root is on the branch of the version, and the fake `gh` is in place."""
    project = make_check_project(tmp_path)
    project.write_tools(clean_rows(project))
    texts = {"docs/spec.md": LANE_SPEC, CLEAN_WORKFLOW: CLEAN_YML, "src/calc.py": CALC}
    for name, text in {**texts, "tests/test_calc.py": TEST_CALC}.items():
        project.write(name, text)
    project.commit("Start")
    remote = tmp_path / "remote.git"
    add_origin(project, remote)
    project.git("tag", RELEASE_TAG)
    commit_file(project, "src/total.py", VERSION)
    commit_file(project, "src/product.py", "milestone/M3")
    project.git("switch", VERSION)
    gh_log = use_gh(tmp_path, project, patch, remote)
    return CleanProject(project, remote, gh_log, tmp_path / "clean.xml")


def remote_tags(remote: Path) -> list[str]:
    """Return each tag of a bare repository."""
    command = [git_path(), "--git-dir", str(remote), "for-each-ref", "--format=%(refname)"]
    done = run([*command, "refs/tags"])
    assert done.returncode == 0, done.stderr
    return done.stdout.split()


def read_the_run(clean: CleanProject) -> None:
    """The code waited with `gh run watch` for the run of the pushed commit of the version, and
    downloaded the report of that run. The root has no new file and no change."""
    number = str(run_id(VERSION, clean.project.git("rev-parse", VERSION)))
    used = [call[:2] for call in clean.gh_calls() if number in call]
    assert ["run", "watch"] in used, clean.gh_calls()
    assert ["run", "download"] in used, clean.gh_calls()
    assert clean.project.git("status", "--porcelain") == ""


def test_run_002_only_the_version_branch_is_pushed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-056 and point 18: the clean machine needs the branch of the version. The code pushes it,
    # and nothing more: `main` stays the same commit, here and on the remote, and the branch of the
    # milestone and the tag stay local. The remote has the version at its local commit.
    clean = make_clean_project(tmp_path, monkeypatch)
    clean.give(junit(PASSED))
    project = clean.project
    main, before = project.git("rev-parse", "main"), remote_branches(clean.remote)
    assert set(before) == {"main"}, before
    assert clean_machine_faults(project.root) == []
    after = remote_branches(clean.remote)
    assert after == {"main": before["main"], VERSION: project.git("rev-parse", VERSION)}, after
    assert remote_tags(clean.remote) == []
    assert project.git("rev-parse", "main") == main
    assert project.git("branch", "--show-current") == VERSION
    read_the_run(clean)


def test_clean_001_failed_test_on_the_clean_machine_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-060: a test that passes only on the machine of the developer fails on the clean machine.
    # The JUnit report of the run gives one fault that names this test. A report with no test is
    # no proof (CHK-003), so it gives a fault too. A report with only passed tests gives none. Each
    # call is on a new commit of the version, so no earlier result counts.
    clean = make_clean_project(tmp_path, monkeypatch)
    clean.give(junit(FAILED))
    faults = clean_machine_faults(clean.project.root)
    assert len(faults) == 1, faults
    assert isinstance(faults[0], Fault)
    assert LOCAL_TEST in faults[0].text, faults[0].text
    read_the_run(clean)
    commit_file(clean.project, "src/notes.txt")
    clean.give(EMPTY_REPORT)
    assert clean_machine_faults(clean.project.root) != []
    commit_file(clean.project, "src/more.txt")
    clean.give(junit(PASSED))
    assert clean_machine_faults(clean.project.root) == []
    read_the_run(clean)


# --- M19: the update (UPD-001) --------------------------------------------------------------------


RELEASES = "# Releases\n\n| Version | Name | Date | Without |\n| --- | --- | --- | --- |\n"
RELEASE_ROW = "| 2026.12.01 | v1 | 2026-12-01 | none |\n"
# The `e2e` test of the data of the user: the note that the app of the last release wrote.
NOTE_TEST = ("tests/e2e_note.py", 'NEEDS = "data/note.txt"\nHOLDS = "Buy milk"\n')
NO_DATA = "not applicable: the app keeps no data of the user"
NEW_APP = {"app/main.txt": "Hello from the new app\n"}
# A new app whose install removes the data of the user: the sample tool knows RESET-DATA.
LOSES_DATA = {
    **NEW_APP,
    "app/MIGRATION.txt": "RESET-DATA\n",
    "app/MANIFEST": FULL + "app/MIGRATION.txt\n",
}
# An `e2e` test that needs the server: the start of a server writes run/server.txt in its folder.
SERVER_TEST = {"tests/e2e_server.py": 'NEEDS = "run/server.txt"\n'}
# An `e2e` test file whose command writes no report and ends with 0 (CHK-003). Its name sorts last.
SILENT_TEST = {"tests/e2e_silent.py": 'NEEDS = "app/main.txt"\nREPORT = "none"\n'}


@dataclass(frozen=True)
class Released:
    """A committed project with a package and the row `update`, and the log of the package tool."""

    project: CheckProject
    log: Path
    published: Path  # the package of the last release, outside the project


def make_released_project(
    root: Path, update: bool = True, config: str = "ok", files: dict[str, str] | None = None
) -> Released:
    """Make a committed project with the rows of the package, the row `update` and no release.

    The command `update` installs the file `published`, the package of the last release. With
    update False, the row is not applicable: the app keeps no data of the user. `config` is the
    config of the app, and `files` are more files of the project.
    """
    root.mkdir(parents=True, exist_ok=True)
    project = make_check_project(root)
    log = root / "package.log.d"
    published = root / "published" / "app-2026.12.01.json"
    command = tool(log, "update", f'"{published.as_posix()}"', PACKAGE_FILE, "{folder}")
    project.write_tools([*package_rows(log), ("update", command if update else NO_DATA, "", "")])
    project.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\ndist/\n")
    write_app(project, FULL, config)
    for name, text in {NOTE_TEST[0]: NOTE_TEST[1], **(files or {})}.items():
        project.write(name, text)
    project.write("docs/releases.md", RELEASES)
    project.commit("Start")
    return Released(project, log, published)


def release(released: Released) -> None:
    """Release the last commit as a release does: publish its package outside the project, add a
    row to docs/releases.md, commit it and tag it."""
    built = build_package(released.project.root)
    assert isinstance(built, Package), built
    released.published.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(built.path, released.published)
    released.project.write("docs/releases.md", RELEASES + RELEASE_ROW)
    released.project.commit("Release 2026.12.01")
    released.project.git("tag", RELEASE_TAG)


def new_package(released: Released, changes: dict[str, str]) -> Package:
    """Commit these changes of the app, and give the new package."""
    for name, text in changes.items():
        released.project.write(name, text)
    released.project.commit("The next version")
    built = build_package(released.project.root)
    assert isinstance(built, Package), built
    return built


def e2e_calls(released: Released) -> list[dict[str, Any]]:
    """Return each call of the `e2e` tests of the package tool, in order."""
    return [call for call in calls(released.log, "check") if call["label"] == "e2e"]


def update_results(released: Released) -> dict[str, str]:
    """Return the results of the `e2e` tests on the updated package.

    The command `update` ran one time, with the published package of the last release, in a new
    folder outside the project. The `e2e` tests ran in that folder, and the folder is gone now.
    """
    found = calls(released.log, "update")
    assert len(found) == 1, found
    assert Path(found[0]["old"]).resolve() == released.published.resolve()
    folder = Path(found[0]["folder"]).resolve()
    assert not below(folder, released.project.root), folder
    assert not folder.exists(), "the folder of the update is still there"
    ran = [call for call in e2e_calls(released) if Path(call["folder"]).resolve() == folder]
    assert ran, "no e2e test ran on the updated package"
    return dict(ran[-1]["results"])


def check_failed_update(root: Path) -> None:
    """A command `update` that fails gives a fault of the row `update`, with its output."""
    broken = make_released_project(root)
    release(broken)
    broken.published.unlink()  # the package of the last release is not there
    faults = update_faults(broken.project.root, new_package(broken, NEW_APP))
    found = [fault for fault in faults if fault.source == "update"]
    assert found, faults
    assert "the last release has no package" in found[0].text, found[0].text


def test_upd_001_first_release_has_no_update_check(tmp_path: Path) -> None:
    # UPD-001 and point 47: the update is proved only after the first release, and only when the
    # software keeps data of the user. A project with no release (no row in docs/releases.md and
    # no tag) gets no update check: no command `update` and no `e2e` test runs. A project with a
    # release whose row `update` is not applicable (no data of the user) gets none either.
    first = make_released_project(tmp_path / "first")
    built = build_package(first.project.root)
    assert isinstance(built, Package), built
    assert update_faults(first.project.root, built) == []
    assert calls(first.log, "update") == []
    assert e2e_calls(first) == []
    no_data = make_released_project(tmp_path / "no-data", update=False)
    release(no_data)
    assert update_faults(no_data.project.root, new_package(no_data, NEW_APP)) == []
    assert calls(no_data.log, "update") == []
    assert e2e_calls(no_data) == []


def test_upd_001_update_keeps_the_data_of_the_last_release(tmp_path: Path) -> None:
    # EX-061: the last release writes a note, and the new package is installed. The `e2e` test of
    # the note passes on the updated package, so the update gives no fault. A new package whose
    # install removes the data gives one fault that names the test of the note. A command `update`
    # that fails gives a fault of its row.
    keeps = make_released_project(tmp_path / "keeps")
    release(keeps)
    assert update_faults(keeps.project.root, new_package(keeps, NEW_APP)) == []
    passed = {"test_e2e_main": "passed", "test_e2e_greeting": "passed", "test_e2e_note": "passed"}
    assert update_results(keeps) == passed
    loses = make_released_project(tmp_path / "loses")
    release(loses)
    faults = update_faults(loses.project.root, new_package(loses, LOSES_DATA))
    assert update_results(loses)["test_e2e_note"] == "failed"
    assert len(faults) == 1, faults
    assert "test_e2e_note" in faults[0].text, faults[0].text
    check_failed_update(tmp_path / "failed")


def update_folder(log: Path) -> Path | None:
    """Return the folder of the first call `update` of the package tool, or None."""
    found = calls(log, "update")
    return Path(found[0]["folder"]).resolve() if found else None


def hold_update(log: Path, done: threading.Event, held: list[Process], errors: list[str]) -> None:
    """Hold the process of the start in the folder of the update and its child, while
    `update_faults` works. It stops when `update_faults` ends. A process that ended before the
    hold gives an error."""
    while not done.is_set():
        folder = update_folder(log)
        found = [
            call
            for call in calls(log, "start")
            if folder is not None and Path(call["folder"]).resolve() == folder
        ]
        if found:
            try:
                held.append(Process(found[0]["pid"]))
                held.append(Process(found[0]["child"]))
            except AssertionError as error:
                errors.append(str(error))
            return
        time.sleep(0.01)


def update_holding_server(released: Released, built: Package, held: list[Process]) -> list[Fault]:
    """Run `update_faults` while a thread puts the server of the update and its child into held."""
    errors: list[str] = []
    done = threading.Event()
    holder = threading.Thread(target=hold_update, args=(released.log, done, held, errors))
    holder.daemon = True
    holder.start()
    try:
        faults = update_faults(released.project.root, built)
    finally:
        done.set()
        holder.join(5.0)
    assert errors == [], errors
    return faults


def test_upd_001_update_starts_the_package_before_its_e2e_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # UPD-001, DEC-105(3) and (4), and DEC-111(2): the start of the app is a server, and an `e2e`
    # test needs the server that works in the folder. After the command `update`, the package
    # starts in the same folder, as `installed` does, and only then the `e2e` tests run: so the
    # test of the server passes, and a correct update gives no fault. After the tests, the server
    # and its child have ended, and the folder is gone. The wait of a start is short (DEC-105).
    monkeypatch.setattr(package, "START_WAIT", 2.0)
    server = make_released_project(tmp_path, config="server", files=SERVER_TEST)
    release(server)
    built = new_package(server, NEW_APP)
    server_update_passes(server, built)
    results = update_results(server)
    assert results["test_e2e_server"] == "passed", results
    assert results["test_e2e_note"] == "passed", results
    start_comes_first(server.log)


def server_update_passes(server: Released, built: Package) -> None:
    """The update of the server gives no fault. Its server and its child worked during the update,
    and they have ended after it."""
    held: list[Process] = []
    try:
        faults = update_holding_server(server, built, held)
        assert faults == [], faults
        assert len(held) == 2, "the package did not start in the folder of the update"
        assert all(process.ended(1.0) for process in held), "a process of the update still works"
    finally:
        for process in held:
            process.close()


def start_comes_first(log: Path) -> None:
    """In the folder of the update, the start of the package comes before each `e2e` test."""
    folder = update_folder(log)
    there = [
        (index, call["action"])
        for index, call in enumerate(all_calls(log))
        if "folder" in call and Path(call["folder"]).resolve() == folder
    ]
    starts = [index for index, action in there if action == "start"]
    tests = [index for index, action in there if action == "check"]
    assert starts, there
    assert tests, there
    assert starts[0] < min(tests), there


def test_chk_003_batch_of_e2e_tests_with_no_report_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CHK-003, DEC-093 and DEC-112(1): the limit of a command is so short that the `e2e` tests of
    # the update run in more commands, one for each file. With each report there, the update gives
    # no fault. Then one more test file, whose name sorts last: its command ends with 0 and writes
    # no report, while the earlier commands had cases and the report of one of them stays. That
    # command proves nothing, so the check fails: one fault of the kind `tool`.
    released = make_released_project(tmp_path)
    release(released)
    monkeypatch.setattr(check, "COMMAND_CHARACTERS", 1)
    first = new_package(released, NEW_APP)
    assert update_faults(released.project.root, first) == []
    assert len(e2e_calls(released)) > 1, "the `e2e` tests ran in one command"
    second = new_package(released, SILENT_TEST)
    runs = len(e2e_calls(released))
    faults = update_faults(released.project.root, second)
    ran = e2e_calls(released)[runs:]
    assert len(ran) > 1, "the `e2e` tests ran in one command"
    assert [call["silent"] for call in ran].count(True) == 1, ran
    assert len(faults) == 1, faults
    assert faults[0].kind == "tool", faults[0]
