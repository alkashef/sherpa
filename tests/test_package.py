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
import time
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
# Each step of the package that fails, with the manifest, the config and the words of its error.
FAILURES = {
    "build": (FULL + "app/missing.txt\n", "ok", "the manifest names a missing file"),
    "install-package": (FULL, "BREAK-INSTALL", "the installer stops"),
    "start": (FULL, "broken", "the app cannot start: the config says broken"),
}


def tool(log: Path, *arguments: str) -> str:
    """Return a command of the Tools table that runs the package tool with no shell."""
    programs = (Path(sys.executable), SAMPLE_PACKAGE, log)
    return " ".join([*(f'"{path.as_posix()}"' for path in programs), *arguments])


def package_rows(log: Path) -> list[tuple[str, str, str, str]]:
    """Return the rows of the package and of its `e2e` and `ui` tests.

    A row is the check, the command, the files and the report.
    """
    e2e = tool(log, "check", "e2e", ".reports/e2e.xml", "{folder}", "{files}")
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


def calls(log: Path, action: str) -> list[dict[str, Any]]:
    """Return each call of the package tool with this action, in order."""
    if not log.is_dir():
        return []
    entries = sorted(log.glob("*.json"), key=lambda path: path.name)
    records = [json.loads(path.read_text("utf-8")) for path in entries]
    return [record for record in records if record["action"] == action]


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


def package_design(project: CheckProject, runner_log: Path, log: Path) -> str:
    """Give the design of a whole run with the rows of the package and of its tests."""
    rows = [
        (name, command, "tests/*.py" if name == "test-files" else files, report)
        for name, command, files, report in runner_rows(project, runner_log)
    ]
    rows += package_rows(log)
    named = {row[0] for row in rows}
    absent = "not applicable: the sample has no such tool"
    rows += [(name, absent, "", "") for name in TOOL_NAMES if name not in named]
    lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    return RUN_DESIGN.format(tools=TOOLS_HEADER + lines)


def make_package_run(
    tmp_path: Path, patch: pytest.MonkeyPatch, app: tuple[str, str], builds: list[Step]
) -> PackageRun:
    """Make a sample project of a whole run with a package (app: the manifest and the config).

    Approve its documents, start its runner until it ends, and give the run. The n-th build
    session of the fake `claude` does the n-th build step.
    """
    project = make_run_project(tmp_path)
    use_fakes(tmp_path, project, patch, {"test": TEST_STEPS, "build": builds})
    log = tmp_path / "package.log.d"
    project.write("docs/design.md", package_design(project, tmp_path / "runner.log.d", log))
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
    # test on a package ran on the repaired package. No second fix milestone runs.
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


def test_pkg_001_processes_of_the_package_stop_after_the_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The start of the package is a server with a child process. They work while the tests run in
    # the folder of `installed`. After the tests, no process of the package works, and the folder
    # is gone. The wait of a start is short (DEC-105).
    monkeypatch.setattr(package, "START_WAIT", 0.3)
    project, log = make_package_project(tmp_path, config="server")
    built = build_package(project.root)
    assert isinstance(built, Package), built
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
