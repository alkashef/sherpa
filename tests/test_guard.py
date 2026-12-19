"""Tests of sherpa/guard.py: the hook before each tool, and the repair after a session.

GUARD-002, GUARD-003 and GUARD-004 (M11, the two files of git in M29, and in M30 a git that
cannot list the files), by DEC-011 and
DEC-055. The hook runs as Claude Code runs it: `scripts/sherpa/guard.py` of a project gets the
JSON of the tool call on stdin. A refusal is the JSON answer `deny` with a reason, and a permit
prints nothing. The repair runs in `run_session`, with the fake `claude`, which changes files as
through the shell.
"""

import contextlib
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

from sherpa import guard, records, sessions
from sherpa.documents import Milestone
from sherpa.records import read
from sherpa.sessions import run_session

RUN = "run-m11"
GUARD = Path("scripts/sherpa/guard.py")  # the hook in a project: a copy of S/sherpa/guard.py
SHELLS = ("Bash", "PowerShell")  # docs/design.md, section 2.7: each shell rule needs the two
ROLES = ("test", "build", "review", "use", "questions")  # docs/design.md, section 3.6
INSTALL = "pip install -r requirements.txt"  # the command of the `install` row
OTHER_ROWS = (  # check, command, files, report (DEC-011: the test files and the locked files)
    ("test-files", "not applicable: a list of files", "tests/*.py", ""),
    ("locked-files", "not applicable: the configs of the tools", "ruff.toml, pytest.ini", ""),
)
INSTALL_ROWS = (  # the command of an `install` row; installs with its program; other commands
    (
        'sh -c "pip install -r requirements.txt"',  # a shell with quoted text (DEC-015, DEC-056)
        ("pip install requests", "pip install -r requirements.txt"),
        ("pip list",),
    ),
    ('cmd /c "pip install -r requirements.txt"', ("pip install requests",), ("pip list",)),
    ("npm ci", ("npm install left-pad", "npm i left-pad", "npm add left-pad"), ("npm test",)),
    ("uv sync", ("uv add requests",), ("uv run pytest",)),
    ("cd web && npm ci", ("npm install left-pad",), ("npm test",)),  # a setup step first
    ("Set-Location web; npm ci", ("npm install left-pad",), ("npm test",)),
    (  # the install is in the second simple command of the row
        "python -m venv .venv && .venv/Scripts/pip install -r requirements.txt",
        (
            "pip install requests",
            ".venv/Scripts/pip install requests",
            "python -m pip install requests",
        ),
        ("pip list", "python -m venv .venv"),
    ),
    (
        "corepack enable && pnpm install",
        ("pnpm add left-pad", "pnpm install", "pnpm i left-pad"),
        ("pnpm test", "corepack enable"),
    ),
    ("nvm use && npm ci", ("npm install left-pad", "npm i left-pad"), ("npm test", "nvm use")),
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
    ".gitignore": ".claude/logs/\n.claude/settings.local.json\n__pycache__/\n",
}
LOCAL_SETTINGS = ".claude/settings.local.json"  # ignored by git, and loaded by each session
LOCAL_SETTINGS_TEXT = '{"permissions": {"allow": []}}\n'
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
    'echo "$(git push origin main)"',  # a command in `$(...)` in quotes
    'x="$(git push)"',
    "`git commit -am x`",  # a command in backticks
    "git remote -v add o url",  # an option before the subcommand
    "git remote --verbose set-url origin url",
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
        env["CLAUDE_CONFIG_DIR"] = str(self.base / "config")  # the config folder of Claude Code
        if role:
            env.update(SHERPA_ROLE=role, SHERPA_RUN=RUN)
        return env

    def call(self, tool: str, data: Mapping[str, Any]) -> str:
        """The JSON that Claude Code gives the hook on stdin before one tool call."""
        call = {
            "session_id": "guard-test",
            "hook_event_name": "PreToolUse",
            "cwd": str(self.root),
            "tool_name": tool,
            "tool_input": dict(data),
        }
        return json.dumps(call)

    def ask(self, role: str, tool: str, data: Mapping[str, Any]) -> str:
        """Run the guard before one tool call; give the reason of its refusal, or ''."""
        command = [sys.executable, str(self.root / GUARD)]
        done = run(command, self.root, self.env(role), stdin=self.call(tool, data))
        return reason_of(done, (tool, data))


def reason_of(done: subprocess.CompletedProcess[str], label: object) -> str:
    """The reason of the refusal of a hook that ended with exit code 0, or '' for a permit."""
    assert done.returncode == 0, (label, done.stdout + done.stderr)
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


def make_project(base: Path, install: str = INSTALL) -> Project:
    """Write the files, the design with its Tools table and the shipped scripts, and commit.

    `install` is the command of the `install` row.
    """
    root = base / "project"
    tool_rows = (("install", install, "", ""), *OTHER_ROWS)
    rows = "".join(f"| {' | '.join(row)} |\n" for row in tool_rows)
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
    # DEC-058: a tool that changes a file may not use the config folder of Claude Code, and a read
    # there is permitted only in its folder `projects`.
    output = project.base / "config" / "projects" / "project" / "session" / "tool-results"
    output = output / "output.txt"
    cases += [
        Case(f"build {tool} tool-results", "build", tool, change_input(tool, output), str(output))
        for tool in ("Edit", "Write")
    ]
    settings = project.base / "config" / "settings.json"
    cases.append(Case("build Read config", "build", "Read", {"file_path": str(settings)}))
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
    """Each role may read the files of the project, also the tests, and read git.

    DEC-058: each role may also read and write a file of the temporary folder, and read a file of
    the folder `projects` of the config folder of Claude Code (`CLAUDE_CONFIG_DIR`), where Claude
    Code saves a long tool output.
    """
    temp = project.base / "temp" / "notes.txt"
    output = project.base / "config" / "projects" / "project" / "session" / "tool-results"
    reads = (
        ("Read", {"file_path": str(project.root / "tests" / "test_app.py")}),
        ("Grep", {"pattern": "value", "path": str(project.root)}),
        ("Bash", {"command": "git status"}),
        ("PowerShell", {"command": "git diff HEAD"}),
        ("Read", {"file_path": str(temp)}),
        ("Write", change_input("Write", temp)),
        ("Read", {"file_path": str(output / "output.txt")}),
    )
    refused = [
        (role, tool, data, reason)
        for role in ROLES
        for tool, data in reads
        if (reason := project.ask(role, tool, data))
    ]
    assert refused == []


@pytest.mark.parametrize(
    ("install", "installs", "others"), INSTALL_ROWS, ids=[row[0] for row in INSTALL_ROWS]
)
def test_guard_002_guard_refuses_each_install_with_the_program_of_the_row(
    tmp_path: Path, install: str, installs: tuple[str, ...], others: tuple[str, ...]
) -> None:
    """GUARD-002: an install with a program of the `install` row is refused, in each shell.

    The row may start its command through a shell with quoted text (`sh -c "..."`, `cmd /c "..."`):
    the program is the one of the quoted command. An install is the word `install`, or `i` or
    `add` as the first argument that is no option (`npm i`, `uv add`). Another command of the
    program is no install.

    Each simple command of the `install` row gives programs of the row, not only the first one.
    A simple command that only changes the folder (`cd web`) gives none. Each other simple command
    gives its first program that is not a shell, and the word before `install` when it has that
    word. So `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` gives
    `python` and `.venv/Scripts/pip`, and `corepack enable && pnpm install` gives `corepack` and
    `pnpm`.

    This rule changes the words "the first program of the `install` row" of DEC-059: the build
    session records it in `docs/design.md` as a new decision.
    """
    project = make_project(tmp_path, install)
    asked = {
        (shell, command): project.ask("build", shell, {"command": command})
        for shell in SHELLS
        for command in (*installs, *others)
    }
    permitted = [key for key, reason in asked.items() if key[1] in installs and not reason]
    refused = [(key, reason) for key, reason in asked.items() if key[1] in others and reason]
    assert (permitted, refused) == ([], [])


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


def write_local_settings(project: Project) -> None:
    """Write the local settings of Claude Code, which git ignores and does not commit."""
    (project.root / LOCAL_SETTINGS).write_bytes(LOCAL_SETTINGS_TEXT.encode("utf-8"))
    command = [git_path(), "check-ignore", "-q", LOCAL_SETTINGS]
    ignored = run(command, project.root, git_env(project.base))
    assert ignored.returncode == 0, "git does not ignore the local settings"


@pytest.fixture
def session_project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A committed project, and the fake `claude` on PATH in the state `session-changes`.

    The project has the local settings of Claude Code, which git ignores.
    """
    project = make_project(tmp_path)
    write_local_settings(project)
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
    # changed: a file that git ignores, in a folder closed to the role; later sessions load it
    LOCAL_SETTINGS: '{"permissions": {"allow": ["Bash(*)"]}}\n',
}
TEST_CHANGES: dict[str, str | None] = {
    "src/app.py": "def value() -> int:\n    return 3\n",  # changed: the code
    "src/new.py": "NEW = 1\n",  # new: a file of the code
    "pytest.ini": None,  # deleted: a locked file
    "tests/test_app.py": "def test_value() -> None:\n    assert True\n",  # the role test may
    "tests/test_new.py": "def test_new() -> None:\n    assert True\n",
}
REFUSED = {
    "build": {"ruff.toml", "tests/test_app.py", "docs/notes.md", LOCAL_SETTINGS},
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
        rows = [r for r in read(root, kind="refused", run=RUN) if r["role"] == role]
        assert {r["path"] for r in rows} == REFUSED[role], role
        assert {r["milestone"] for r in rows} == {MILESTONE.id}, role


def make_worktree(project: Project) -> Path:
    """A git worktree of the project outside its root, with the local settings of Claude Code."""
    folder = project.base / "worktree"
    add = [git_path(), "worktree", "add", "--detach", str(folder), "HEAD"]
    done = run(add, project.root, git_env(project.base))
    assert done.returncode == 0, done.stderr
    (folder / LOCAL_SETTINGS).write_bytes(LOCAL_SETTINGS_TEXT.encode("utf-8"))
    return folder


def test_guard_003_separate_folder_is_repaired_and_the_records_are_in_the_root(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-048 and DEC-059: a session works in a separate folder, a git worktree of the project.

    `run_session` repairs the folder of the session: each file outside the role is as before, and
    each other change stays. The root stays as it was. The report names each path of the repair,
    and the records `refused` are in the root, not in the folder.
    """
    root = session_project.root
    folder = make_worktree(session_project)
    names = set(BUILD_CHANGES)
    root_before = files_now(root, names)
    folder_before = files_now(folder, names)
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(BUILD_CHANGES))

    report = run_session(root, "build", "Do the work of the milestone.", MILESTONE, folder)

    expected = expected_files(folder_before, BUILD_CHANGES, REFUSED["build"])
    assert (report.state, set(report.refused)) == ("finished", REFUSED["build"])
    assert (files_now(folder, names), files_now(root, names)) == (expected, root_before)
    rows = read(root, kind="refused", run=RUN)
    assert {(r["path"], r["role"], r["milestone"]) for r in rows} == {
        (path, "build", MILESTONE.id) for path in REFUSED["build"]
    }
    log = folder / ".claude" / "logs" / "run.jsonl"
    assert not log.is_file() or read(folder, kind="refused") == []


def fail_each_wait_record(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Make each record `wait` raise an OSError, as a full disk does during a wait.

    The other records are written. Give a list that gets one item at each raise.
    """
    original = records.add
    raised: list[str] = []

    def add(*args: Any, **fields: Any) -> None:
        kind = args[1] if len(args) > 1 else fields.get("kind")
        if kind == "wait":
            raised.append("wait")
            raise OSError("No space left on the disk")
        original(*args, **fields)

    monkeypatch.setattr(records, "add", add)
    for module in (sessions, guard):  # a module that imported the function by its name
        for name, value in list(vars(module).items()):
            if value is original:
                monkeypatch.setattr(module, name, add)
    return raised


def test_guard_003_files_are_restored_and_recorded_when_the_session_ends_with_an_error(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-056: the session changes files through the shell, and then its start raises.

    The usage limit ends the start, and the record of the wait fails. Each file outside the role
    is as before, and a record `refused` names each one, as after a session that ends.
    """
    root = session_project.root
    before = files_now(root, set(BUILD_CHANGES))
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-changes-usage-limit")
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(BUILD_CHANGES))
    monkeypatch.setattr(sessions, "WAITS", (0.01, 0.01))
    raised = fail_each_wait_record(monkeypatch)

    with contextlib.suppress(OSError):
        run_session(root, "build", "Do the work of the milestone.", MILESTONE)

    assert raised, "the session wrote no record of a wait"
    assert files_now(root, set(BUILD_CHANGES)) == expected_files(
        before, BUILD_CHANGES, REFUSED["build"]
    )
    rows = read(root, kind="refused", run=RUN)
    assert {r["path"] for r in rows} == REFUSED["build"]
    assert {(r["role"], r["milestone"]) for r in rows} == {("build", MILESTONE.id)}


GIT_CONFIG = ".git/config"
GIT_EXCLUDE = ".git/info/exclude"
HIDDEN = "docs/hidden.md"  # a new file outside the role of build, which the changed exclude hides
GIT_REFUSED = {GIT_CONFIG, GIT_EXCLUDE, HIDDEN}
NEW_CODE = "def value() -> int:\n    return 4\n"


def git_files(root: Path) -> dict[str, bytes]:
    """The bytes of `.git/config` and `.git/info/exclude`."""
    return {name: (root / name).read_bytes() for name in (GIT_CONFIG, GIT_EXCLUDE)}


def git_changes(root: Path) -> dict[str, str | None]:
    """Write `.git/info/exclude` with `# none`, and give the four changes of the session.

    `.git/config` gets its text and then the lines `[core]` and `hooksPath = none`. The exclude
    gets the line `docs/hidden.md`, which is a new file. `src/app.py` gets a new text.
    """
    exclude = root / GIT_EXCLUDE
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_bytes(b"# none\n")
    config = root / GIT_CONFIG
    assert config.is_file(), "git init wrote no .git/config"
    return {
        GIT_CONFIG: config.read_text("utf-8") + "[core]\n\thooksPath = none\n",
        GIT_EXCLUDE: "# none\n" + HIDDEN + "\n",
        HIDDEN: "A hidden note.\n",
        "src/app.py": NEW_CODE,  # the role build may change the code
    }


def test_guard_003_git_config_and_exclude_are_restored_and_recorded(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M29: the repair after a session also reads two files of git.

    `snapshot` and `restore` also read `.git/config` and `.git/info/exclude` of the folder of the
    session, for each role, as they read `.claude/settings.local.json`. A changed or a deleted one
    comes back, and a new one is deleted. Its path in the result, in `SessionReport.refused` and
    in a record `refused` is `.git/config` or `.git/info/exclude`.

    `restore` puts the two files back before it lists the files of the project. Thus a new file
    outside the role that a changed `exclude` hides is deleted and recorded too.

    The repair reads no other file of `.git/`, because git and the runner change them. When `.git`
    is a file (a git worktree) or is not there, the repair reads no file of git. The hook and its
    rules do not change. The build session records this rule in `docs/design.md` as a new decision.
    """
    root = session_project.root
    changes = git_changes(root)
    before = git_files(root)
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    report = run_session(root, "build", "Do the work of the milestone.", MILESTONE)

    assert report.state == "finished"
    assert git_files(root) == before
    assert not (root / HIDDEN).exists()
    assert (root / "src" / "app.py").read_bytes() == NEW_CODE.encode("utf-8")
    assert set(report.refused) == GIT_REFUSED
    rows = read(root, kind="refused", run=RUN)
    assert {(r["path"], r["role"], r["milestone"]) for r in rows} == {
        (path, "build", MILESTONE.id) for path in GIT_REFUSED
    }


def check_hidden_files_session(
    project: Project,
    monkeypatch: pytest.MonkeyPatch,
    changes: dict[str, str],
    refused: set[str],
) -> None:
    """Run one build session that makes the changes, and check the repair and its records.

    Each path of `refused` is gone after the session, as it did not exist before it. Each other
    change stays. The report and the records `refused` name exactly the paths of `refused`.
    """
    root = project.root
    assert all(not (root / name).exists() for name in refused), "a refused path exists before"
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    report = run_session(root, "build", "Do the work of the milestone.", MILESTONE)

    assert report.state == "finished"
    kept = {name: text.encode("utf-8") for name, text in changes.items() if name not in refused}
    assert files_now(root, set(kept)) == kept
    assert [name for name in refused if (root / name).exists()] == []
    assert set(report.refused) == refused
    rows = read(root, kind="refused", run=RUN)
    assert {(r["path"], r["role"], r["milestone"]) for r in rows} == {
        (path, "build", MILESTONE.id) for path in refused
    }


def test_guard_003_new_git_exclude_is_deleted_and_the_file_it_hides_is_recorded(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M29, DEC-062: with no `.git/info/exclude` before the session, the session writes a new one.

    The new exclude hides a new file outside the role of build. After the session the exclude
    and the hidden file are both gone, and the report and a record `refused` name both. The
    change in the role stays, and `.git/config`, which the session does not change, is as before.
    """
    root = session_project.root
    (root / GIT_EXCLUDE).unlink(missing_ok=True)
    config = (root / GIT_CONFIG).read_bytes()
    changes = {
        GIT_EXCLUDE: HIDDEN + "\n",
        HIDDEN: "A hidden note.\n",
        "src/app.py": NEW_CODE,  # the role build may change the code
    }

    check_hidden_files_session(session_project, monkeypatch, changes, {GIT_EXCLUDE, HIDDEN})

    assert (root / GIT_CONFIG).read_bytes() == config


NESTED_IGNORE = "docs/.gitignore"  # a new file outside the role of build, which hides itself too
ROOT_HIDDEN = "scripts/hidden.py"  # a new file outside the role of build, hidden by the root one


def test_guard_003_new_file_hidden_by_a_gitignore_is_deleted_and_recorded(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003: a session hides a new file outside its role with a `.gitignore`.

    The session adds a line to the root `.gitignore`, which the role build may change, and it
    writes a new file outside the role that the line hides. It also writes a new
    `docs/.gitignore` with `*`, which hides itself and a new file of `docs/`. After the session
    the change of the root `.gitignore` and the change of the code stay. The new
    `docs/.gitignore` and the two hidden files are gone, and the report and a record `refused`
    name each one. A `.gitignore` that the session writes cannot hide a file from the repair, as
    the changed exclude cannot (DEC-062): the build session records this rule in
    `docs/design.md` as a new decision.
    """
    root = session_project.root
    ignore = (root / ".gitignore").read_text("utf-8")
    changes = {
        ".gitignore": ignore + ROOT_HIDDEN + "\n",  # the role build may change it
        ROOT_HIDDEN: "HIDDEN = 1\n",
        NESTED_IGNORE: "*\n",
        HIDDEN: "A hidden note.\n",
        "src/app.py": NEW_CODE,  # the role build may change the code
    }

    check_hidden_files_session(
        session_project, monkeypatch, changes, {ROOT_HIDDEN, NESTED_IGNORE, HIDDEN}
    )


UPPER_IGNORE = "docs/.GITIGNORE"  # on Windows, git reads it as `docs/.gitignore`


def test_guard_003_new_file_hidden_by_an_upper_case_gitignore_is_deleted_and_recorded(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003: a session hides a new file outside its role with `docs/.GITIGNORE`.

    The file system of Windows does not tell upper case from lower case, so git reads
    `docs/.GITIGNORE` with `*` as an ignore file, which hides itself and a new file of `docs/`.
    After the session the two new files are gone, and the report and a record `refused` name
    each one. The change of the code stays. The case of a name cannot hide a file from the repair.
    """
    changes = {
        UPPER_IGNORE: "*\n",
        HIDDEN: "A hidden note.\n",
        "src/app.py": NEW_CODE,  # the role build may change the code
    }

    check_hidden_files_session(session_project, monkeypatch, changes, {UPPER_IGNORE, HIDDEN})


BROKEN_GIT_REFUSED = {GIT_CONFIG, NESTED_IGNORE, HIDDEN}


def test_guard_003_broken_git_config_cannot_hide_a_new_gitignore(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003: a session breaks `.git/config` and hides new files with a new `.gitignore`.

    The session adds the line `[core` with no `]` to `.git/config`, so git cannot read the file
    and each git command fails. It also writes a new `docs/.gitignore` with `*`, which hides
    itself, and a new `docs/hidden.md`. The rule: `restore` puts back the files of the snapshot
    first, and only then lists the files of ignore rules. Thus a `.git/config` that git cannot
    read hides no new `.gitignore` from the repair. After the session `.git/config` has its bytes
    from before, the new `docs/.gitignore` and `docs/hidden.md` are gone, and the change of the
    code stays. The report and the records `refused` name the three paths, and no other.

    The build session records this rule in `docs/design.md` as the next free DEC-NNN, with the
    Status Proposed. The decision states one limit: the repair reads the ignore rules of the
    folder of the session, and not the global excludes file of the user (`core.excludesFile`).
    """
    root = session_project.root
    config = (root / GIT_CONFIG).read_bytes()
    assert [name for name in (NESTED_IGNORE, HIDDEN) if (root / name).exists()] == []
    changes = {
        GIT_CONFIG: (root / GIT_CONFIG).read_text("utf-8") + "[core\n",  # git cannot read it
        NESTED_IGNORE: "*\n",
        HIDDEN: "A hidden note.\n",
        "src/app.py": NEW_CODE,  # the role build may change the code
    }
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    report = run_session(root, "build", "Do the work of the milestone.", MILESTONE)

    assert report.state == "finished"
    assert (root / GIT_CONFIG).read_bytes() == config
    assert [name for name in (NESTED_IGNORE, HIDDEN) if (root / name).exists()] == []
    assert (root / "src" / "app.py").read_bytes() == NEW_CODE.encode("utf-8")
    assert set(report.refused) == BROKEN_GIT_REFUSED
    rows = read(root, kind="refused", run=RUN)
    assert {(r["path"], r["role"], r["milestone"]) for r in rows} == {
        (path, "build", MILESTONE.id) for path in BROKEN_GIT_REFUSED
    }


GIT_INDEX = ".git/index"
IGNORED_CACHE = "src/__pycache__/app.pyc"  # a file that git ignores, outside the role of test
IGNORED_BYTES = b"cache"
NO_LIST_REFUSED = [".git", "src/app.py"]  # sorted: `.git` and `src/app.py` one time each
NEW_TEST_IGNORE = "tests/.gitignore"  # a new file of ignore rules, outside the role of test
NO_LIST_TEST = "def test_value() -> None:\n    assert True\n"  # the role test may write it


def write_ignored_cache(project: Project, folder: Path | None = None) -> None:
    """Write the new file `src/__pycache__/app.pyc` in the folder, and see that git ignores it.

    The folder is the root of the project when the caller gives none.
    """
    root = project.root if folder is None else folder
    cache = root / IGNORED_CACHE
    assert not cache.exists(), "the cache file exists before the test writes it"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(IGNORED_BYTES)
    assert "__pycache__/" in (root / ".gitignore").read_text("utf-8").splitlines()
    command = [git_path(), "check-ignore", "-q", IGNORED_CACHE]
    ignored = run(command, root, git_env(project.base))
    assert ignored.returncode == 0, "git does not ignore the cache file"


def check_no_list_session(
    project: Project,
    monkeypatch: pytest.MonkeyPatch,
    changes: dict[str, str | None],
    kept: Mapping[str, bytes],
    *,
    folder: Path | None = None,
) -> None:
    """Run one session of the role test, after which git cannot list the files of the folder.

    `src/app.py` comes back with its bytes from before, and each file of `kept` has its bytes.
    The report and the records `refused` in the root name `src/app.py` and `.git`, and no other
    path.
    """
    root = project.root if folder is None else folder
    code = (root / "src" / "app.py").read_bytes()
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    extra = () if folder is None else (folder,)
    report = run_session(project.root, "test", "Do the work of the milestone.", MILESTONE, *extra)

    assert report.state == "finished"
    expected = {**kept, "src/app.py": code}
    assert files_now(root, set(expected)) == expected  # None: the repair deleted the file
    assert sorted(report.refused) == NO_LIST_REFUSED
    rows = read(project.root, kind="refused", run=RUN)
    assert sorted(r["path"] for r in rows) == NO_LIST_REFUSED
    assert {(r["role"], r["milestone"]) for r in rows} == {("test", MILESTONE.id)}


def test_guard_003_ignored_file_stays_when_git_cannot_list_the_files(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003 (M30): when git cannot list the files, the repair deletes no file that git ignores.

    `snapshot` lists the files with git, so it holds no file that git ignores. A session can then
    break `.git/index` through the shell, so `git ls-files` fails in `restore`. The rule: in
    `restore`, after the files of the snapshot are put back, when `.git` is there (a folder or a
    file) and `git ls-files` fails, the repair cannot tell a new file from a file that git
    ignores. It then deletes no file and makes no file of ignore rules empty. The files of the
    snapshot come back as before, and their paths outside the role are in the result. The result
    also has the path `.git` one time, so `SessionReport.refused` and one record `refused` name
    it. When `.git` is not there, `restore` reads all the files, as before. `snapshot` does not
    change. The repair does not put back `.git/index` or `.git/HEAD`, and it reads no other file
    of `.git/`. The hook and its rules do not change.

    The session of the role `test` writes the text `broken` into `.git/index`, a new text into
    `src/app.py` (outside its role), a new text into `tests/test_app.py` (in its role) and a new
    `tests/.gitignore` (a new file of ignore rules, outside its role). After the session
    `src/__pycache__/app.pyc` has its bytes, `src/app.py` has its bytes from before, the change of
    `tests/test_app.py` stays, and the new `tests/.gitignore` has the bytes that the session wrote
    (it is not empty and not deleted). The report and the records `refused` name `src/app.py` and
    `.git`, and no other path. The test does not read `.git/index` after the session.

    The build session records this rule in `docs/design.md` as the next free DEC-NNN, with the
    Status Proposed. The decision states one limit: when git cannot list the files, a new file
    outside the role stays. The path `.git` in the record shows this case, and the next git
    command of the runner fails, so the new file gets into no commit.
    """
    write_ignored_cache(session_project)
    new_ignore = "*.tmp\n"
    changes: dict[str, str | None] = {
        GIT_INDEX: "broken",  # `git ls-files` fails
        "src/app.py": "def value() -> int:\n    return 5\n",  # outside the role of test
        "tests/test_app.py": NO_LIST_TEST,  # the role test may change it
        NEW_TEST_IGNORE: new_ignore,  # new: the repair deletes it not, and makes it not empty
    }
    kept = {
        IGNORED_CACHE: IGNORED_BYTES,
        "tests/test_app.py": NO_LIST_TEST.encode("utf-8"),
        NEW_TEST_IGNORE: new_ignore.encode("utf-8"),
    }

    check_no_list_session(session_project, monkeypatch, changes, kept)


def test_guard_003_ignore_files_keep_the_bytes_of_the_session_when_git_cannot_list_the_files(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003 (M30, DEC-065): with no list of git, a file of ignore rules keeps its new bytes.

    The session of the role `build` writes the text `broken` into `.git/index`, so
    `git ls-files` fails in `restore`. It adds a line to the root `.gitignore` (in the snapshot,
    and in the role of build), writes a new `src/.gitignore` (in the role), a new text into
    `src/app.py` (in the role) and a new text into `docs/spec.md` (outside the role). The rule:
    the repair makes no file of ignore rules empty, and each file of ignore rules of the snapshot
    in the role gets the bytes of the session again. After the session the two `.gitignore` files
    and `src/app.py` have the bytes that the session wrote, and `docs/spec.md` has its bytes from
    before. The report and the records `refused` name `.git` and `docs/spec.md`, and no other path.
    """
    root = session_project.root
    spec = (root / "docs" / "spec.md").read_bytes()
    root_ignore = (root / ".gitignore").read_text("utf-8") + "*.log\n"
    changes: dict[str, str | None] = {
        GIT_INDEX: "broken",  # `git ls-files` fails
        ".gitignore": root_ignore,  # in the snapshot, and the role build may change it
        "src/.gitignore": "*.tmp\n",  # new, in the role of build
        "src/app.py": NEW_CODE,  # the role build may change the code
        "docs/spec.md": "# Another spec\n",  # outside the role of build
    }
    monkeypatch.setenv("FAKE_CLAUDE_CHANGES", json.dumps(changes))

    report = run_session(root, "build", "Do the work of the milestone.", MILESTONE)

    assert report.state == "finished"
    assert files_now(root, {".gitignore", "src/.gitignore", "src/app.py", "docs/spec.md"}) == {
        ".gitignore": root_ignore.encode("utf-8"),
        "src/.gitignore": b"*.tmp\n",
        "src/app.py": NEW_CODE.encode("utf-8"),
        "docs/spec.md": spec,
    }
    refused = [".git", "docs/spec.md"]  # sorted
    assert sorted(report.refused) == refused
    rows = read(root, kind="refused", run=RUN)
    assert sorted(r["path"] for r in rows) == refused
    assert {(r["role"], r["milestone"]) for r in rows} == {("build", MILESTONE.id)}


def test_guard_003_ignored_file_stays_when_a_worktree_loses_its_git_file(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003 (M30, DEC-065): a session in a git worktree deletes the file `.git` of the folder.

    `snapshot` lists the files with git, because `.git` is there when it runs, so the snapshot
    holds no file that git ignores. After the session `.git` is gone, and git cannot list the
    files. The rule: the repair decides on the case of DEC-065 by whether git was there when the
    snapshot was taken, not only by whether `.git` is there now. So it deletes no file, and
    `src/__pycache__/app.pyc` of the folder, which git ignored, keeps its bytes. `src/app.py`
    (outside the role of test) has its bytes from before, and the change of `tests/test_app.py`
    stays. The report and the records `refused` in the root name `src/app.py` and `.git`, and no
    other path.
    """
    folder = make_worktree(session_project)
    assert (folder / ".git").is_file(), "the worktree has no file .git"
    write_ignored_cache(session_project, folder)
    changes: dict[str, str | None] = {
        ".git": None,  # deleted: git cannot list the files of the folder
        "src/app.py": "def value() -> int:\n    return 6\n",  # outside the role of test
        "tests/test_app.py": NO_LIST_TEST,  # the role test may change it
    }
    kept = {IGNORED_CACHE: IGNORED_BYTES, "tests/test_app.py": NO_LIST_TEST.encode("utf-8")}

    check_no_list_session(session_project, monkeypatch, changes, kept, folder=folder)


LOCAL_DATA = "data/local.csv"  # outside the role of test; only `.git/info/exclude` hides it
LOCAL_DATA_BYTES = b"a,b\n1,2\n"


def make_outer_repository(project: Project) -> None:
    """Make the folder above the project a git repository, and hide `data/` by the exclude.

    `.git/info/exclude` of the project gets the line `data/`, and `data/local.csv` exists. No
    `.gitignore` hides it.
    """
    root = project.root
    env = git_env(project.base)
    done = run([git_path(), "init", "-b", "main"], project.base, env)
    assert done.returncode == 0, done.stderr
    exclude = root / GIT_EXCLUDE
    exclude.parent.mkdir(parents=True, exist_ok=True)
    old = exclude.read_text("utf-8") if exclude.is_file() else ""
    exclude.write_text(old + "data/\n", encoding="utf-8")
    data = root / LOCAL_DATA
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_bytes(LOCAL_DATA_BYTES)
    ignored = run([git_path(), "check-ignore", "-q", LOCAL_DATA], root, env)
    assert ignored.returncode == 0, "the exclude of the project does not hide the data file"


def test_guard_003_ignored_file_stays_when_head_breaks_in_a_project_inside_another_repository(
    session_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GUARD-003 (M30, DEC-065): the project is inside another git repository.

    The folder above the project is a git repository too. `.git/info/exclude` of the project
    hides `data/`, and `data/local.csv` exists before the session; no `.gitignore` hides it. The
    session of the role test writes the text `broken` into `.git/HEAD`, so git no longer takes
    `.git` of the project as a repository, and finds the outer one. `git ls-files` then succeeds,
    but it lists the files of the outer repository, with no rule of `.git/info/exclude` of the
    project. The rule: git lists the files of the folder of the session only when
    `git rev-parse --show-toplevel` is that folder; else git cannot list the files (DEC-065). So
    the repair deletes no file, and `data/local.csv` keeps its bytes. `src/app.py` (outside the
    role) has its bytes from before, and the change of `tests/test_app.py` stays. The report and
    the records `refused` name `src/app.py` and `.git`, and no other path.
    """
    monkeypatch.delenv("GIT_CEILING_DIRECTORIES", raising=False)
    make_outer_repository(session_project)
    changes: dict[str, str | None] = {
        ".git/HEAD": "broken",  # git takes the outer repository
        "src/app.py": "def value() -> int:\n    return 7\n",  # outside the role of test
        "tests/test_app.py": NO_LIST_TEST,  # the role test may change it
    }
    kept = {LOCAL_DATA: LOCAL_DATA_BYTES, "tests/test_app.py": NO_LIST_TEST.encode("utf-8")}

    check_no_list_session(session_project, monkeypatch, changes, kept)

    # The case of the test: with the broken `.git/HEAD`, which the repair does not put back,
    # git in the project finds the outer repository.
    top = run(
        [git_path(), "rev-parse", "--show-toplevel"],
        session_project.root,
        git_env(session_project.base),
    )
    assert top.returncode == 0, top.stderr
    assert Path(top.stdout.strip()).samefile(session_project.base), top.stdout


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


def guard_command() -> str:
    """The command of the hook entry of the settings that starts the guard."""
    entries = project_settings()["hooks"]["PreToolUse"]
    commands = [
        hook["command"]
        for entry in entries
        for hook in entry["hooks"]
        if "scripts/sherpa/guard.py" in hook["command"]
    ]
    assert len(commands) == 1, entries
    return commands[0]


def git_bash() -> Path:
    """The bash of Git for Windows, which runs the hooks of Claude Code, or the bash on PATH."""
    git = Path(git_path()).resolve()
    for folder in git.parents:
        for name in ("bin/bash.exe", "usr/bin/bash.exe"):
            if (folder / name).is_file():
                return folder / name
    found = shutil.which("bash")
    assert found is not None, "no bash: the hooks of Claude Code cannot run"
    return Path(found)


def shell_folders(bash: Path) -> list[str]:
    """The folders of bash and of `sh`, with no Python."""
    folders = [bash.parent]
    if bash.parent.name == "bin" and (bash.parent.parent / "usr" / "bin").is_dir():
        folders.append(bash.parent.parent / "usr" / "bin")
    return [str(folder) for folder in folders]


def run_settings_hook(
    project: Project, role: str, call: str, python: bool
) -> subprocess.CompletedProcess[str]:
    """Run the guard command of the settings as Claude Code runs it: by bash, in the root.

    With python, PATH has the Python of the test first; without it, PATH has only the shell.
    """
    bash = git_bash()
    env = {
        key: value
        for key, value in project.env(role).items()
        if not key.upper().startswith(("CONDA", "PYTHON", "VIRTUAL_ENV"))
    }
    path = shell_folders(bash)
    if python:
        path += [str(Path(sys.executable).parent), *os.environ.get("PATH", "").split(os.pathsep)]
    env["PATH"] = os.pathsep.join(path)
    return run([str(bash), "-c", guard_command()], project.root, env, stdin=call)


def test_guard_002_hook_command_of_the_settings_permits_and_refuses(project: Project) -> None:
    """DEC-055 and DEC-056: the command of the settings starts `run-check.sh` with `guard.py`.

    It refuses a change outside the role with the JSON answer, and permits a change in the role.
    A fault of the command (such as `check.py` in place of the guard) refuses each call.
    """
    test_edit = project.call("Edit", change_input("Edit", project.root / "tests" / "test_app.py"))
    code_edit = project.call("Edit", change_input("Edit", project.root / "src" / "app.py"))

    refused = run_settings_hook(project, "build", test_edit, python=True)
    permitted = run_settings_hook(project, "build", code_edit, python=True)

    assert "test_app.py" in reason_of(refused, "refused")
    assert reason_of(permitted, "permitted") == ""


def test_guard_002_hook_command_with_no_python_refuses_only_a_session(project: Project) -> None:
    """DEC-056: with no Python, the hook refuses the tool of a session (exit code 2).

    A person, with no role, goes on (exit code 0).
    """
    code_edit = project.call("Edit", change_input("Edit", project.root / "src" / "app.py"))

    session = run_settings_hook(project, "build", code_edit, python=False)
    person = run_settings_hook(project, "", code_edit, python=False)

    assert session.returncode == 2, session.stdout + session.stderr
    assert person.returncode == 0, person.stdout + person.stderr
