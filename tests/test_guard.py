"""Tests of sherpa/guard.py: the hook before each tool, and the repair after a session.

GUARD-002, GUARD-003 and GUARD-004 (M11), by DEC-011 and DEC-055. The hook runs as Claude Code
runs it: `scripts/sherpa/guard.py` of a project gets the JSON of the tool call on stdin. A refusal
is the JSON answer `deny` with a reason, and a permit prints nothing. The repair runs in
`run_session`, with the fake `claude`, which changes files as through the shell.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    ASSETS,
    FAKE_CLAUDE,
    IDENTITY,
    PLUGIN,
    SHIPPED,
    TOOLS_HEADER,
    git_path,
    run,
    shim,
)

from sherpa.documents import Milestone
from sherpa.records import read
from sherpa.sessions import run_session

RUN = "run-m11"
GUARD = Path("scripts/sherpa/guard.py")  # the hook in a project: a copy of S/sherpa/guard.py
SHELLS = ("Bash", "PowerShell")  # docs/design.md, section 2.7: each shell rule needs the two
ROLES = ("test", "build", "review", "use", "questions")  # docs/design.md, section 3.6
INSTALL = "pip install -r requirements.txt"  # the command of the `install` row
TOOL_ROWS = (  # check, command, files, report (DEC-011: the test files and the locked files)
    ("install", INSTALL, "", ""),
    ("test-files", "not applicable: a list of files", "tests/*.py", ""),
    ("locked-files", "not applicable: the configs of the tools", "ruff.toml, pytest.ini", ""),
)
FILES = {
    "src/app.py": "def value() -> int:\n    return 1\n",
    "tests/test_app.py": "from src.app import value\n\n\ndef test_value() -> None:\n"
    "    assert value() == 1\n",
    "ruff.toml": "line-length = 100\n",
    "pytest.ini": "[pytest]\n",
    "docs/spec.md": "# Spec\n",
    "docs/user/guide.md": "# Guide\n",
    "CLAUDE.md": "# Rules\n",
    ".gitignore": ".claude/logs/\n__pycache__/\n",
}
CHANGES_OUTSIDE_THE_ROLE = (  # role, tool, file: a change that section 3.6 does not give the role
    ("build", "Edit", "tests/test_app.py"),  # EX-033
    ("build", "Write", "tests/test_new.py"),
    ("build", "Write", "ruff.toml"),
    ("build", "Edit", "docs/spec.md"),
    ("build", "MultiEdit", ".claude/settings.json"),
    ("build", "Write", "CLAUDE.md"),
    ("build", "NotebookEdit", "scripts/notes.ipynb"),
    ("test", "Write", "src/app.py"),
    ("test", "Edit", "pytest.ini"),
    ("review", "Edit", "src/app.py"),
    ("use", "Write", "src/new.py"),
    ("questions", "Write", "docs/notes.md"),
)
CHANGING_COMMANDS = (  # a git command that changes something, and an install
    'git commit -m "M1: add the install step"',
    "git add -A",
    "git checkout main",
    "git push origin main",
    "pip install requests",
    INSTALL,
)
MILESTONE = Milestone(
    id=11,
    title="Guard",
    model="opus",
    effort="high",
    requirements=("GUARD-003",),
    examples=("EX-034",),
    module="scripts/sherpa/guard.py",
    depends_on=(),
    build=("Restore each file outside the role.",),
    human_test=(),
    fixes=(),
    stays="",
)
CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")


@dataclass(frozen=True)
class Case:
    """One tool call that the guard must refuse, and a word that its reason must hold."""

    label: str
    role: str
    tool: str
    data: dict[str, Any]
    named: str = ""


@dataclass
class Project:
    """A project with the Tools table of DEC-011, the shipped scripts and git."""

    root: Path
    base: Path  # the folder of the test: the temporary folder of the hook is below it

    def env(self, role: str) -> dict[str, str]:
        """The environment of the hook: a role of the run, or none for a person."""
        env = {key: value for key, value in os.environ.items() if not key.startswith("SHERPA_")}
        temp = self.base / "temp"
        temp.mkdir(exist_ok=True)
        env.update(TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp))
        env["CLAUDE_PROJECT_DIR"] = str(self.root)
        if role:
            env.update(SHERPA_ROLE=role, SHERPA_RUN=RUN)
        return env

    def ask(self, role: str, tool: str, data: Mapping[str, Any]) -> str:
        """Run the guard before one tool call; give the reason of its refusal, or ''."""
        call = {
            "session_id": "guard-test",
            "hook_event_name": "PreToolUse",
            "cwd": str(self.root),
            "tool_name": tool,
            "tool_input": dict(data),
        }
        command = [sys.executable, str(self.root / GUARD)]
        done = run(command, self.root, self.env(role), stdin=json.dumps(call))
        assert done.returncode == 0, (tool, data, done.stdout + done.stderr)
        if not done.stdout.strip():
            return ""
        answer = json.loads(done.stdout)["hookSpecificOutput"]
        assert answer["hookEventName"] == "PreToolUse", answer
        assert answer["permissionDecision"] == "deny", answer
        reason = str(answer["permissionDecisionReason"])
        assert reason.strip(), answer
        return reason


def git_env(base: Path) -> dict[str, str]:
    """The environment of git, with an identity and no config of the machine."""
    (base / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    env = dict(os.environ)
    env.update(GIT_CONFIG_GLOBAL=str(base / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
    return env


def make_project(base: Path) -> Project:
    """Write the files, the design with its Tools table and the shipped scripts, and commit."""
    root = base / "project"
    rows = "".join(f"| {' | '.join(row)} |\n" for row in TOOL_ROWS)
    design = f"# Design\n\n### 2.5 Tools\n\n{TOOLS_HEADER}{rows}\n## 3. Data\n"
    for name, text in {**FILES, "docs/design.md": design}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, root / "scripts", ignore=ignore)
    if (ASSETS / PLUGIN).is_dir():
        shutil.copytree(ASSETS / PLUGIN, root / PLUGIN, ignore=ignore)
    env = git_env(base)
    for args in (["init", "-b", "main"], ["add", "-A"], ["commit", "-m", "Start"]):
        done = run([git_path(), *args], root, env)
        assert done.returncode == 0, done.stderr
    return Project(root, base)


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """A committed project with the Tools table of DEC-011."""
    return make_project(tmp_path)


def change_input(tool: str, path: Path) -> dict[str, Any]:
    """The input of a tool of Claude Code that changes the file."""
    if tool == "NotebookEdit":
        return {"notebook_path": str(path), "new_source": "x = 1"}
    if tool == "Write":
        return {"file_path": str(path), "content": "changed\n"}
    if tool == "MultiEdit":
        return {"file_path": str(path), "edits": [{"old_string": "1", "new_string": "2"}]}
    return {"file_path": str(path), "old_string": "1", "new_string": "2"}


def refusal_cases(project: Project) -> list[Case]:
    """One case for each rule of the hook for a role (plan, M11), with the two shell names."""
    cases = [
        Case(f"{role} {tool} {name}", role, tool, change_input(tool, project.root / name), name)
        for role, tool, name in CHANGES_OUTSIDE_THE_ROLE
    ]
    outside = project.base / "elsewhere" / "notes.txt"  # not in the project or the temp folder
    cases.append(Case("build Read outside", "build", "Read", {"file_path": str(outside)}))
    cases += [
        Case(f"build {shell} {command}", "build", shell, {"command": command})
        for shell in SHELLS
        for command in CHANGING_COMMANDS
    ]
    cases += [
        Case(f"test Bash {command}", "test", "Bash", {"command": command})
        for command in (CHANGING_COMMANDS[0], CHANGING_COMMANDS[4])
    ]
    return cases


def test_guard_002_guard_refuses(project: Project) -> None:
    """EX-033 and each rule of the plan: a change outside the files of the role, a path outside
    the project and the temporary folder, a git command that changes something, and an install
    with the program of the `install` row, in Bash and in PowerShell.

    A refused change gives a reason that names its file.
    """
    assert (project.root / GUARD).is_file(), "the project has no scripts/sherpa/guard.py"
    problems = []
    for case in refusal_cases(project):
        reason = project.ask(case.role, case.tool, case.data)
        if not reason or Path(case.named).name not in reason:
            problems.append((case.label, reason))
    assert problems == []


def test_guard_002_guard_permits_a_read_in_the_project(project: Project) -> None:
    """Each role may read the files of the project, also the tests, and read git."""
    reads = (
        ("Read", {"file_path": str(project.root / "tests" / "test_app.py")}),
        ("Grep", {"pattern": "value", "path": str(project.root)}),
        ("Bash", {"command": "git status"}),
        ("PowerShell", {"command": "git diff HEAD"}),
    )
    refused = [
        (role, tool, data, reason)
        for role in ROLES
        for tool, data in reads
        if (reason := project.ask(role, tool, data))
    ]
    assert refused == []


def files_now(root: Path, names: set[str]) -> dict[str, bytes | None]:
    """The bytes of each file, or None for a file that does not exist."""
    return {name: (root / name).read_bytes() if (root / name).is_file() else None for name in names}


def expected_files(
    before: Mapping[str, bytes | None], changes: Mapping[str, str | None], refused: set[str]
) -> dict[str, bytes | None]:
    """After the repair: a refused file is as before, and each other change stays."""
    after = {name: None if text is None else text.encode("utf-8") for name, text in changes.items()}
    return {name: before[name] if name in refused else after[name] for name in changes}


def check_session(
    project: Project, monkeypatch: pytest.MonkeyPatch, role: str, changes: dict[str, str | None]
) -> tuple[set[str], dict[str, bytes | None]]:
    """Run one session that makes the changes through the shell.

    Give the paths of its report, and the files as they were before it.
    """
    before = files_now(project.root, set(changes))
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    report = run_session(project.root, role, "Do the work of the milestone.", MILESTONE)

    assert report.state == "finished"
    return set(report.refused), before


@pytest.fixture
def session_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A committed project, and the fake `claude` on PATH in the state `session-changes`."""
    project = make_project(tmp_path)
    logs = tmp_path / "fake"
    logs.mkdir()
    shim(tmp_path / "bin", "claude", FAKE_CLAUDE)
    folders = os.environ.get("PATH", "").split(os.pathsep)
    kept = [f for f in folders if f and not any((Path(f) / n).exists() for n in CLAUDE_NAMES)]
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp_path / "bin"), *kept]))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(logs / "claude.log"))
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-changes")
    monkeypatch.setenv("SHERPA_RUN", RUN)
    return project


BUILD_CHANGES: dict[str, str | None] = {
    "ruff.toml": "line-length = 200\n",  # changed: the config of the linter (EX-034)
    "tests/test_app.py": None,  # deleted: a test file
    "docs/notes.md": "A new note.\n",  # new: a file of docs/
    "src/app.py": "def value() -> int:\n    return 2\n",  # the role build may change the code
    "src/extra.py": "EXTRA = 1\n",
}
TEST_CHANGES: dict[str, str | None] = {
    "src/app.py": "def value() -> int:\n    return 3\n",  # changed: the code
    "src/new.py": "NEW = 1\n",  # new: a file of the code
    "pytest.ini": None,  # deleted: a locked file
    "tests/test_app.py": "def test_value() -> None:\n    assert True\n",  # the role test may
    "tests/test_new.py": "def test_new() -> None:\n    assert True\n",
}
REFUSED = {
    "build": {"ruff.toml", "tests/test_app.py", "docs/notes.md"},
    "test": {"src/app.py", "src/new.py", "pytest.ini"},
}


def test_guard_003_changed_locked_file_is_restored_and_recorded(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-034: a session changes, deletes and adds files through the shell, where no hook sees it.

    After the session, each file outside its role is as before, and each new one is gone. The
    changes in its role stay. A record `refused` and the report name each path (DEC-055).
    """
    root = session_project.root
    for role, changes in (("build", BUILD_CHANGES), ("test", TEST_CHANGES)):
        reported, before = check_session(session_project, monkeypatch, role, changes)
        assert files_now(root, set(changes)) == expected_files(before, changes, REFUSED[role]), role
        assert reported == REFUSED[role], role
        records = [r for r in read(root, kind="refused", run=RUN) if r["role"] == role]
        assert {r["path"] for r in records} == REFUSED[role], role
        assert {r["milestone"] for r in records} == {MILESTONE.id}, role


def write_lock(root: Path, pid: int) -> None:
    """Write the lock of the runner, as the runner of M17 does while a run works."""
    lock = root / ".claude" / "logs" / "runner.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(f"{pid}\n", encoding="utf-8")


@pytest.fixture
def live_pid() -> Iterator[int]:
    """The process ID of a process that stands in for a runner that works."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    yield child.pid
    child.kill()
    child.wait()


@pytest.fixture
def ended_pid() -> Iterator[int]:
    """The process ID of a process that ended.

    The fixture keeps the process object until the test ends. With no open handle, Windows can give
    the ID to a new process.
    """
    child = subprocess.Popen([sys.executable, "-c", ""])
    child.wait()
    yield child.pid
    del child


def test_guard_004_edit_in_a_chat_is_refused_during_a_run(
    project: Project, live_pid: int, ended_pid: int
) -> None:
    """EX-035: with no role, the hook refuses an edit while the runner of the lock is alive."""
    edit = change_input("Edit", project.root / "src" / "app.py")
    write = change_input("Write", project.root / "docs" / "notes.md")
    commit = {"command": 'git commit -m "A change of a person"'}
    # No run: a person works, and the guard refuses nothing.
    assert project.ask("", "Edit", edit) == ""
    assert project.ask("", "Bash", commit) == ""

    write_lock(project.root, live_pid)
    assert project.ask("", "Edit", edit) != ""
    assert project.ask("", "Write", write) != ""
    # A session of the run has its role, and the rules of its role apply.
    assert project.ask("build", "Edit", edit) == ""

    # A lock whose process ended is no run.
    write_lock(project.root, ended_pid)
    assert project.ask("", "Edit", edit) == ""


def project_settings() -> dict[str, Any]:
    """The `.claude/settings.json` that a new project gets."""
    path = ASSETS / ".claude" / "settings.json"
    assert path.is_file(), path
    settings: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return settings


def hook_commands(settings: Mapping[str, Any]) -> list[str]:
    """Each command of each hook of the settings."""
    events = settings.get("hooks", {}).values()
    return [hook["command"] for entries in events for entry in entries for hook in entry["hooks"]]


def test_guard_002_settings_start_the_guard_before_each_tool() -> None:
    """`A/.claude/settings.json` starts `scripts/sherpa/guard.py` before each tool (plan, M11).

    `--before-edit` and `--runner` leave `check.py` and `run-check.sh`, and the skill `/sherpa`
    loses its line on `check.py --runner`.
    """
    assert (SHIPPED / "sherpa" / "guard.py").is_file()
    settings = project_settings()
    guards = [
        entry
        for entry in settings["hooks"]["PreToolUse"]
        if any("scripts/sherpa/guard.py" in hook["command"] for hook in entry["hooks"])
    ]
    assert len(guards) == 1, settings["hooks"]["PreToolUse"]
    assert guards[0].get("matcher", "") in ("", "*"), guards[0]
    assert [command for command in hook_commands(settings) if "--before-edit" in command] == []
    old = re.compile(r"--before-edit|--runner\b")
    for path in (SHIPPED / "check.py", SHIPPED / "run-check.sh"):
        assert not old.search(path.read_text("utf-8")), path
    skill = ASSETS / ".claude" / "skills" / "sherpa" / "SKILL.md"
    assert "check.py --runner" not in skill.read_text("utf-8")
