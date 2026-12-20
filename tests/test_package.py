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
"""

import hashlib
import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    RUN_DESIGN,
    TOOL_NAMES,
    TOOLS_HEADER,
    CheckProject,
    Process,
    make_check_project,
    make_run_project,
    runner_rows,
)
from test_runner import PRODUCT_BUILD, TEST_STEPS, TOTAL_BUILD, Run, Step, use_fakes

from sherpa import package
from sherpa.documents import approve
from sherpa.faults import Fault
from sherpa.package import Package, build_package, installed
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
