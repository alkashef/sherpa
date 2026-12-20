"""Helpers for the tests: running the skill's scripts, git, the fake gh, and a conda that logs."""

import ctypes
import importlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "project-init" / "scripts"
ASSETS = REPO / "skills" / "project-init" / "assets"
SHIPPED = ASSETS / "scripts"  # `S` of docs/design.md
# The shipped files, as paths below ASSETS, that still name a tool of a language (NFR-001). A
# milestone that changes such a file removes it from the set. A path that ends with `/` is a folder:
# it holds each file below it.
NOT_YET = {
    "scripts/release.py",
    "docs/workflow.md",
    "docs/workflow.html",
    ".claude/skills/write-tests/",
    ".claude/skills/code-review-sherpa/",
    # M15: the build of the review of M15 named a tool in these two. The test
    # `test_nfr_001_new_tests_and_reports_name_no_tool_of_a_language` reads them itself.
    "scripts/sherpa/new_tests.py",
    "scripts/sherpa/reports.py",
}
# The plugin of the role `build` (M10, DEC-045), as a path below ASSETS and below a project: skills
# of superpowers, copied with no change. Sherpa does not write their text, so the tests of the
# words skip this folder.
PLUGIN = ".claude/plugins/build/"
SAMPLE_TOOL = Path(__file__).resolve().with_name("sample_tool.py")
SAMPLE_RUNNER = Path(__file__).resolve().with_name("sample_runner.py")
TOOLS_HEADER = "| Check | Command | Files | Report |\n| --- | --- | --- | --- |\n"
FAKE_GH = Path(__file__).resolve().with_name("fake_gh.py")
FAKE_CLAUDE = Path(__file__).resolve().with_name("fake_claude.py")
WINDOWS = os.name == "nt"
REAL_TOOLS = ("gh.exe", "gh.cmd", "gh", "conda.exe", "conda.bat", "conda.cmd")
IDENTITY = "[user]\n\tname = Test User\n\temail = test@example.com\n"


def run(
    command: list[str],
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a command and capture its output. The caller checks the return code."""
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def git_path() -> str:
    """Return the full path of git. The tests cannot run without it."""
    path = shutil.which("git")
    if path is None:
        raise RuntimeError("git is not installed")
    return path


def without_error[T](action: Callable[[], T], what: str) -> T:
    """Return the result of the action. An exception fails the test with an AssertionError.

    Thus a test that expects no exception fails with a wrong result before the build (M34).
    """
    try:
        result = action()
    except Exception as error:
        raise AssertionError(f"{what} raised {type(error).__name__}: {error}") from error
    return result


def path_without_real_tools() -> list[str]:
    """Return the PATH folders, minus any that hold a real gh or conda, so only fakes are found.

    The rest of PATH stays: git needs its own folders (a push to a local remote runs `sh`).
    """
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return [f for f in folders if f and not any((Path(f) / n).exists() for n in REAL_TOOLS)]


def is_not_yet(name: str) -> bool:
    """Return True when a path below ASSETS is in NOT_YET, by itself or by its folder."""
    folders = [entry for entry in NOT_YET if entry.endswith("/")]
    return name in NOT_YET or any(name.startswith(folder) for folder in folders)


def is_plugin(name: str) -> bool:
    """Return True when a POSIX path below ASSETS, or below a project, is a file of the plugin."""
    return name.startswith(PLUGIN)


class Process:
    """A process that the test did not start, held so that its ID cannot go to a new process.

    On Windows, an open handle keeps the ID. Sherpa supports only Windows, so the other systems
    get a simple check by the ID.
    """

    def __init__(self, pid: int) -> None:
        """Open the process, while it still works."""
        self.pid = pid
        self.handle = 0
        if WINDOWS:
            access = 0x00100000 | 0x1000 | 0x0001  # wait, query and terminate
            self.handle = ctypes.windll.kernel32.OpenProcess(access, False, pid)
            assert self.handle, f"the child {pid} ended before the time limit"

    def ended(self, seconds: float) -> bool:
        """Give True if the process ended, or ends within the seconds."""
        if WINDOWS:
            wait = ctypes.windll.kernel32.WaitForSingleObject
            return bool(wait(self.handle, int(seconds * 1000)) == 0)
        end = time.monotonic() + seconds
        while True:
            try:
                os.kill(self.pid, 0)
            except ProcessLookupError:
                return True
            if time.monotonic() >= end:
                return False
            time.sleep(0.02)

    def close(self) -> None:
        """Stop the process if it still works, and free its handle."""
        if WINDOWS:
            ctypes.windll.kernel32.TerminateProcess(self.handle, 1)
            ctypes.windll.kernel32.CloseHandle(self.handle)
        elif not self.ended(0):
            os.kill(self.pid, 9)


@contextmanager
def child_of(pid_file: Path, worker: threading.Thread) -> Iterator[Process]:
    """Wait for the ID of the child while the worker works, and hold the child until the end."""
    while True:
        alive = worker.is_alive()  # before the read: an ended worker wrote all it will write
        text = pid_file.read_text(encoding="utf-8").strip() if pid_file.is_file() else ""
        if text:
            break
        assert alive, "the command ended before it started its child"
        time.sleep(0.01)
    process = Process(int(text))
    try:
        yield process
    finally:
        process.close()


def build(target: Path, *options: str) -> subprocess.CompletedProcess[str]:
    """Run build_instance.py on the target folder."""
    return run([sys.executable, str(SCRIPTS / "build_instance.py"), str(target), *options])


def shim(folder: Path, name: str, script: Path) -> Path:
    """Write a `.cmd` file that runs a fake tool's script, and return its path."""
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.cmd"
    path.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    return path


def conda_shim(folder: Path, log: Path) -> Path:
    """Write a `conda.cmd` that adds the text of each call to the log, fails, and makes nothing.

    It stands for the conda of a machine (EX-002). No installer of a project may call it.
    """
    folder.mkdir(exist_ok=True)
    path = folder / "conda.cmd"
    path.write_text(f'@echo.%*>>"{log}"\n@exit /b 1\n', encoding="utf-8")
    return path


def logged_calls(log: Path) -> list[list[str]]:
    """Return the arguments of every call a fake tool logged, in order."""
    if not log.exists():
        return []
    calls: list[list[str]] = [json.loads(line) for line in log.read_text("utf-8").splitlines()]
    return calls


def text_files(root: Path) -> dict[str, str]:
    """Return every file under root (relative POSIX path to text), outside .git."""
    files = (p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts)
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in files}


@dataclass
class Sandbox:
    """A project folder, a bare repository as its remote, an isolated git, the fake gh, a conda."""

    folder: Path
    remote: Path
    fake_bin: Path
    env: dict[str, str]

    def init(self, *options: str) -> subprocess.CompletedProcess[str]:
        """Run init_project.py in the project folder."""
        script = str(SCRIPTS / "init_project.py")
        return run([sys.executable, script, *options], self.folder, self.env)

    def git(self, *args: str) -> str:
        """Run git in the project folder and return its output. Fail the test if git fails."""
        result = run([git_path(), *args], self.folder, self.env)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def remote_head(self) -> str:
        """Return the commit that `main` points to in the remote, or '' if it has none."""
        result = run([git_path(), "--git-dir", str(self.remote), "rev-parse", "main"], env=self.env)
        return result.stdout.strip() if result.returncode == 0 else ""

    def gh_calls(self) -> list[list[str]]:
        """Return the arguments of every call made to the fake gh, in order."""
        return logged_calls(Path(self.env["FAKE_GH_LOG"]))

    def conda_calls(self) -> list[str]:
        """Return the text of each call made to the conda of the sandbox, in order."""
        log = Path(self.env["CONDA_LOG"])
        return log.read_text("utf-8", errors="replace").splitlines() if log.exists() else []

    def remove_gh(self) -> None:
        """Take the fake gh off PATH, as if gh were not installed."""
        self.env["PATH"] = os.pathsep.join(
            p for p in self.env["PATH"].split(os.pathsep) if Path(p) != self.fake_bin
        )

    def forget_identity(self) -> None:
        """Empty the git config, as if git had no user.name or user.email."""
        Path(self.env["GIT_CONFIG_GLOBAL"]).write_text("", encoding="utf-8")

    def snapshot(self) -> dict[str, tuple[int, int]]:
        """Return every path in the folder (including .git) with its size and change time."""
        return {
            p.relative_to(self.folder).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in self.folder.rglob("*")
        }


def make_sandbox(root: Path) -> Sandbox:
    """Create a sandbox under root: an empty `demo` folder, a bare remote, fake gh and a conda.

    The conda of the sandbox is on PATH and in CONDA_EXE, so that no real conda can be called. It
    logs each call and fails.
    """
    folder, remote, fake_bin = root / "demo", root / "remote.git", root / "bin"
    folder.mkdir()
    shim(fake_bin, "gh", FAKE_GH)
    conda = conda_shim(fake_bin, root / "conda.log")
    (root / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    env = dict(os.environ)
    env.update(
        {
            "PATH": os.pathsep.join([str(fake_bin), *path_without_real_tools()]),
            "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "FAKE_GH_LOG": str(root / "gh.log"),
            "FAKE_GH_REMOTE": str(remote),
            "CONDA_EXE": str(conda),
            "CONDA_LOG": str(root / "conda.log"),
        }
    )
    assert run([git_path(), "init", "--bare", "-b", "main", str(remote)], env=env).returncode == 0
    return Sandbox(folder, remote, fake_bin, env)


@dataclass
class CheckProject:
    """A sample project for check.py: the shipped scripts, the hooks, git, and the sample tool."""

    root: Path
    log: Path  # a folder outside the project: each call of the sample tool writes one file here
    versions: Path  # the text that the `versions` command gives, outside the project
    env: dict[str, str]

    def tool(self, action: str, label: str, *arguments: str) -> str:
        """Return a command of the Tools table that runs the sample tool with no shell."""
        programs = (Path(sys.executable), SAMPLE_TOOL, self.log)
        return " ".join([*(f'"{path.as_posix()}"' for path in programs), action, label, *arguments])

    def write_tools(self, rows: list[tuple[str, str, str, str]]) -> None:
        """Write docs/design.md with a Tools table of these rows: check, command, files, report."""
        lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
        text = f"# Design\n\n### 2.5 Tools\n\n{TOOLS_HEADER}{lines}\n## 3. Data\n"
        self.write("docs/design.md", text)

    def write(self, name: str, text: str) -> Path:
        """Write a text file of the project, and return its path."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git_run(self, *args: str) -> subprocess.CompletedProcess[str]:
        """Run git in the project. The caller checks the return code."""
        return run([git_path(), *args], self.root, self.env)

    def git(self, *args: str) -> str:
        """Run git in the project and return its output. Fail the test if git fails."""
        result = self.git_run(*args)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def commit(self, message: str) -> str:
        """Commit all the files of the project, and return the commit."""
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def check(self, *args: str) -> subprocess.CompletedProcess[str]:
        """Run the scripts/check.py of the project, in the project."""
        script = str(self.root / "scripts" / "check.py")
        return run([sys.executable, script, *args], self.root, self.env)

    def calls(self, label: str) -> list[list[str]]:
        """Return the arguments of each call of the sample tool with this label, in order."""
        if not self.log.is_dir():
            return []
        # A file name starts with the time of the call, so the sorted names give the order.
        entries = sorted(self.log.glob("*.json"), key=lambda path: path.name)
        lines = [json.loads(path.read_text("utf-8")) for path in entries]
        return [line["args"] for line in lines if line["label"] == label]

    def received(self, label: str, skip: int = 0) -> set[Path]:
        """Return each file that the calls with this label got, after the first `skip` arguments."""
        return {(self.root / name).resolve() for args in self.calls(label) for name in args[skip:]}


def make_check_project(root: Path) -> CheckProject:
    """Make a sample project below root with the shipped scripts and hooks, and an empty git."""
    folder = root / "sample"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, folder / "scripts", ignore=ignore)
    if (ASSETS / ".githooks").is_dir():
        shutil.copytree(ASSETS / ".githooks", folder / ".githooks", ignore=ignore)
    (folder / ".gitignore").write_text(".claude/logs/\n.reports/\n", encoding="utf-8")
    (root / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    env = dict(os.environ)
    env.update(
        {
            "PATH": os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")]),
            "GIT_CONFIG_GLOBAL": str(root / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
    )
    versions = root / "versions.txt"
    versions.write_text("sample-tool==1.0\n", encoding="utf-8")
    project = CheckProject(folder, root / "tool.log.d", versions, env)
    project.git("init", "-b", "main")
    return project


# A sample project of the mutants and of the check of new tests (M15, DEC-078). Its test tool is
# tests/sample_runner.py. No docstring and no comment of the code holds a sign of a mutant.
CALC = '''"""The calculator of the sample project."""


def add(a: int, b: int) -> int:
    """Give the sum of the two numbers."""
    return a + b


def same(a: int, b: int) -> bool:
    """Tell if the two numbers are equal."""
    if a == b:
        return True
    return False
'''
SLOW = '''"""A slow part of the sample project."""

import time

DELAY = 0


def wait() -> int:
    """Wait, then give one."""
    time.sleep(DELAY * 30)
    return 1
'''
TEST_CALC = """from calc import add, same


def test_add() -> None:
    assert add(1, 2) == 3


def test_same() -> None:
    assert same(2, 2)
    assert not same(2, 3)
"""
TEST_SLOW = """from slow import wait


def test_wait() -> None:
    assert wait() == 1
"""
# The row `missing-part`: the messages of a part that does not exist yet, as a cell of a table.
MISSING_PART = r"ModuleNotFoundError\|cannot import name"
# The row `wrong-result` (review of M15): a pattern of a failed assertion. A `failed` case is a
# wrong result only when the pattern finds its message or the text of its element. pytest and
# `node --test` give each exception of a test as `failed`, also a `NameError` of the test itself.
WRONG_RESULT = "AssertionError"


def runner_rows(
    project: CheckProject, log: Path, watch: Path | None = None, options: tuple[str, ...] = ()
) -> list[tuple[str, str, str, str]]:
    """Give the rows of a Tools table whose `unit` command runs tests/sample_runner.py.

    The command writes the JUnit XML report of `unit` and the LCOV report that the row `coverage`
    names (DEC-078). Each call writes what it sees into the folder `log`, with the text of the file
    `watch` (by default `src/calc.py` of the project). `options` go to the tool before its arguments
    (`--pytest`, `--lib FOLDER`).
    """
    watched = project.root / "src" / "calc.py" if watch is None else watch
    quoted = [f'"{path.as_posix()}"' for path in (Path(sys.executable), SAMPLE_RUNNER)]
    places = [f'"{path.as_posix()}"' for path in (log, watched)]
    command = " ".join([*quoted, *options, *places])
    versions = project.tool("versions", "versions", project.versions.as_posix())
    unit = f"{command} .reports/unit.xml .reports/unit.lcov {{files}}"
    return [
        ("versions", versions, "", ""),
        ("unit", unit, "src/*.py, tests/test_*.py", ".reports/unit.xml"),
        ("coverage", "not applicable: the unit command writes it", "", ".reports/unit.lcov"),
        ("test-files", "not applicable: a list of files", "tests/test_*.py", ""),
        ("missing-part", MISSING_PART, "", ""),
        ("wrong-result", WRONG_RESULT, "", ""),
    ]


def make_link(link: Path, target: Path) -> None:
    """Make a link to the folder target: a junction on Windows, else a symbolic link."""
    if sys.platform == "win32":
        winapi = importlib.import_module("_winapi")
        winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


@contextmanager
def folder_link(link: Path, target: Path) -> Iterator[Path]:
    """Give a link to the folder target: a junction on Windows, else a symbolic link.

    If a link is at the path already (one that the code made), give it and leave it. Else make
    one, and remove it at the end, but not the folder that it leads to.
    """
    if os.path.lexists(link):
        assert link.is_junction() or link.is_symlink(), f"{link} is not a link"
        yield link
        return
    make_link(link, target)
    try:
        yield link
    finally:
        if link.is_junction():
            link.rmdir()
        else:
            link.unlink()


def make_runner_project(root: Path) -> tuple[CheckProject, Path]:
    """Make a committed sample project below root for the mutants and the check of new tests.

    It has `src/calc.py`, `src/slow.py` and a test file for each one. Give the project and the log
    folder of tests/sample_runner.py, which is outside the project.
    """
    project = make_check_project(root)
    log = root / "runner.log.d"
    project.write_tools(runner_rows(project, log))
    project.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\n")
    texts = {
        "src/calc.py": CALC,
        "src/slow.py": SLOW,
        "tests/test_calc.py": TEST_CALC,
        "tests/test_slow.py": TEST_SLOW,
    }
    for name, text in texts.items():
        project.write(name, text)
    project.commit("Start")
    return project, log


# A sample project of the build lane (M16): the project of make_runner_project, with a spec of the
# version `v1` and a plan of two milestones. CALC-002 is for a milestone that holds two
# requirements, and CALC-004 for one that holds three. The table Acceptance examples names its
# second column `Requirement IDs`, as the spec template of a new project does (review of M16), so a
# code that reads another name fails.
LANE_SPEC = """# Spec of Calc

## 1. Version

- **Name:** v1

## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| CALC-001 | When the user gives two numbers, Calc shall give their total. | Point 1 | EX-001 |
| CALC-002 | When the user gives two numbers, Calc shall give their average. | Point 1 | EX-002 |
| CALC-003 | When the user gives two numbers, Calc shall give their product. | Point 1 | EX-003 |
| CALC-004 | When the user gives two numbers, Calc shall give their difference. | Point 1 | EX-004 |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | CALC-001 | The numbers 1 and 3 | 4 |
| EX-002 | CALC-002 | The numbers 1 and 3 | 2 |
| EX-003 | CALC-003 | The numbers 2 and 3 | 6 |
| EX-004 | CALC-004 | The numbers 3 and 1 | 2 |
"""


def lane_plan(refs: str) -> str:
    """Give the plan of the build lane: M1 (the total) with these refs, and M2 (the product)."""
    return f"""# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Total | Total | sonnet | high | no | open |
| **M2** Product | Product | sonnet | high | no | open |

## Milestones

### M1 — Total

- **Refs:** {refs}
- **Module:** `src/total.py`
- **Depends on:** none
- **Build:** Add the total of two numbers.

### M2 — Product

- **Refs:** CALC-003, EX-003
- **Module:** `src/product.py`
- **Depends on:** none
- **Build:** Add the product of two numbers.
"""


def make_lane_project(root: Path, refs: str = "CALC-001, EX-001", plan: str = "") -> CheckProject:
    """Make a committed sample project of the build lane below root (M16), on the branch `main`.

    It is the project of make_runner_project with LANE_SPEC and the plan `plan`, or with no plan
    given the plan of `lane_plan(refs)`. The row `test-files` selects `tests/*.py`, so a fake in
    `tests/` is a test file too, and the `unit` command still runs only `tests/test_*.py`. It has
    the ignore rules of a new project (A), the plugin of the role `build` and a
    `.claude/settings.json`.
    """
    project, log = make_runner_project(root)
    rows = [
        (name, command, "tests/*.py" if name == "test-files" else files, report)
        for name, command, files, report in runner_rows(project, log)
    ]
    project.write_tools(rows)
    ignored = (ASSETS / ".gitignore").read_text(encoding="utf-8").rstrip()
    project.write(".gitignore", f"{ignored}\n.claude/logs/\n.reports/\n__pycache__/\n")
    project.write("docs/spec.md", LANE_SPEC)
    project.write("docs/plan.md", plan or lane_plan(refs))
    project.write(".claude/settings.json", "{}\n")
    if (ASSETS / PLUGIN).is_dir():
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ASSETS / PLUGIN, project.root / PLUGIN, ignore=ignore)
    project.commit("Plan of v1")
    return project


# A sample project of a whole run (M17): the project of the build lane, with documents that pass
# the start checks (START-001, DEC-072). All the names of the Tools table (docs/design.md, section
# 3.1) have a row, and the ten parts of the launch checklist (section 3.2) have a reason.
TOOL_NAMES = (
    "install",
    "versions",
    "test-files",
    "locked-files",
    "missing-part",
    "real-services",
    "fix",
    "lint",
    "complexity",
    "format",
    "types",
    "boundaries",
    "duplicates",
    "unit",
    "e2e",
    "ui",
    "live",
    "random",
    "coverage",
    "dependencies",
    "secrets",
    "security",
    "build",
    "install-package",
    "start",
    "update",
    "publish",
)
LAUNCH_PARTS = (
    "Capacity and performance",
    "Reliability and failover",
    "Monitoring",
    "Security",
    "External dependencies",
    "Release and rollback",
    "Messages and failures",
    "Input and machine of the user",
    "Operation for years",
    "Data after a crash and an update",
)
RUN_SPEC = """# Spec of Calc

## 1. Version

- **Name:** v1
- **In scope:**
  - The total and the product of two numbers.

## 3. Launch checklist

| Part | Requirements | Reason |
| --- | --- | --- |
{checklist}
## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| CALC-001 | When the user gives two numbers, Calc shall give their total. | Point 1 | EX-001 |
| CALC-003 | When the user gives two numbers, Calc shall give their product. | Point 1 | EX-003 |

## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | CALC-001 | The numbers 1 and 3 | 4 |
| EX-003 | CALC-003 | The numbers 2 and 3 | 6 |

## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| The numbers are whole numbers. | The interview | A fraction needs another type. |

### 8.2 Open questions

None.

## 9. Review and approval

- Not approved.
"""
RUN_DESIGN = """# Design of Calc

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |

## 2. Architecture

### 2.5 Approved parts

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |

### 2.6 Tools

{tools}
## 5. Test design

### 5.1 Test levels

| Requirement | Level | Real part or fake |
| --- | --- | --- |
| CALC-001, CALC-003 | unit | None |

## 6. Open design questions

| ID | Question | Who decides | Blocks what |
| --- | --- | --- | --- |
"""


def run_spec() -> str:
    """Give the spec of a whole run: CALC-001 and CALC-003, and a reason for each launch part."""
    reasons = "".join(
        f"| {part} | not applicable | The sample has no {part.lower()}. |\n"
        for part in LAUNCH_PARTS
    )
    return RUN_SPEC.format(checklist=reasons)


def run_design(project: CheckProject, log: Path) -> str:
    """Give the design of a whole run: the rows of the build lane, and each other name of the table.

    A name with no tool in the sample is `not applicable`, with its reason.
    """
    rows = [
        (name, command, "tests/*.py" if name == "test-files" else files, report)
        for name, command, files, report in runner_rows(project, log)
    ]
    named = {row[0] for row in rows}
    absent = "not applicable: the sample has no such tool"
    rows += [(name, absent, "", "") for name in TOOL_NAMES if name not in named]
    lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    return RUN_DESIGN.format(tools=TOOLS_HEADER + lines)


def make_run_project(root: Path, plan: str = "") -> CheckProject:
    """Make a committed sample project of a whole run below root (M17), on the branch `main`.

    It is the project of make_lane_project, with the plan `plan` (with no plan given, the plan of
    `lane_plan` with CALC-001 in M1 and CALC-003 in M2), the spec of `run_spec` and the design of
    `run_design`. The documents pass the start checks, but they have no approval: the caller
    approves them with the variables of its git.
    """
    project = make_lane_project(root, plan=plan or lane_plan("CALC-001, EX-001"))
    project.write("docs/spec.md", run_spec())
    project.write("docs/design.md", run_design(project, root / "runner.log.d"))
    project.commit("Documents of the run")
    return project
