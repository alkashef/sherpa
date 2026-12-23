"""update_project.py: the release of a project, and the refusal of an update.

SUPD-001 (M47): the update refuses while the plan has an open milestone or a run works, and changes
nothing (DEC-177). It also finds the release that the project has (DEC-176).

Each test makes its own `releases.json` with two small releases (docs/design.md, section 5.1).
"""

import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest
from helpers import SCRIPTS, Sandbox, run
from update_project import project_release, refusals

OLD = "2026.12.03"
NEW = "2026.12.22"
VERSION = "scripts/sherpa/VERSION"
PLAN = "docs/plan.md"

# The files that Sherpa owns in the small release OLD, at their paths in a project.
OLD_FILES = {
    "scripts/check.py": 'print("check of the old release")\n',
    "scripts/milestones-runner.py": 'print("runner of the old release")\n',
    "docs/workflow.md": "# Workflow\n\nThe steps of the old release.\n",
    VERSION: f"{OLD}\n",
}

M3 = "| **M3** Export | Export | sonnet | high | no | open |\n"
M7 = "| **M7** Import | Import | sonnet | high | no | stays |\n"


def plan(rows: str) -> str:
    """Give a plan whose table `Milestones at a glance` has these rows."""
    return f"""# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
{rows}
## Milestones
"""


def text_hash_of(text: str) -> str:
    """Give the SHA-256 of a text with LF line ends, as `releases.json` holds it (DEC-175)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def release_of(files: Mapping[str, str]) -> dict[str, str]:
    """Give the entry of `releases.json` for a release with these files."""
    return {path: text_hash_of(text) for path, text in files.items()}


def write_files(root: Path, files: Mapping[str, str]) -> None:
    """Write each file below root with the line ends of its text."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def write_releases(sandbox: Sandbox) -> Path:
    """Write a `releases.json` with the two small releases next to the project, and give it."""
    new_files = {path: f"{text}# new\n" for path, text in OLD_FILES.items()}
    new_files[VERSION] = f"{NEW}\n"
    releases = sandbox.folder.parent / "releases.json"
    known = {OLD: release_of(OLD_FILES), NEW: release_of(new_files)}
    releases.write_text(json.dumps(known), encoding="utf-8")
    return releases


def commit_project(sandbox: Sandbox, changes: Mapping[str, str]) -> None:
    """Commit a project of the release OLD with these other files, and push it to its remote.

    Its plan has no milestone, unless `changes` gives another plan.
    """
    ignored = ".claude/logs/\n__pycache__/\n"
    write_files(sandbox.folder, {".gitignore": ignored, PLAN: plan(""), **OLD_FILES, **changes})
    sandbox.git("init", "-b", "main")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", "A project with an older Sherpa")
    sandbox.git("remote", "add", "origin", str(sandbox.remote))
    sandbox.git("push", "origin", "main")


def state_of(sandbox: Sandbox) -> tuple[dict[str, bytes], list[str]]:
    """Give each file of the project, and what git and the remote hold."""
    root = sandbox.folder
    files = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }
    held = [
        sandbox.git("status", "--porcelain"),
        sandbox.git("symbolic-ref", "HEAD"),
        sandbox.git("for-each-ref", "--format=%(refname) %(objectname)"),
        sandbox.git("worktree", "list", "--porcelain"),
        sandbox.remote_head(),
    ]
    return files, held


def start_update(sandbox: Sandbox) -> subprocess.CompletedProcess[str]:
    """Run update_project.py of the skill on the project, with the two small releases."""
    script = str(SCRIPTS / "update_project.py")
    releases = str(write_releases(sandbox))
    command = [sys.executable, script, str(sandbox.folder), "--releases", releases]
    return run(command, sandbox.folder, sandbox.env)


def stopped_output(done: subprocess.CompletedProcess[str]) -> str:
    """Check that the update ended with exit code 1 and a `Stopped:` line, and give its output."""
    output = done.stdout + done.stderr
    assert done.returncode == 1, output
    assert any(line.startswith("Stopped:") for line in output.splitlines()), output
    return output


def write_lock(root: Path, pid: int) -> None:
    """Write the lock of the runner with this process ID, as a run does."""
    write_files(root, {".claude/logs/runner.lock": f"{pid}\n"})


@pytest.fixture
def live_pid() -> Iterator[int]:
    """The process ID of a process that works: it stands in for the runner of a run."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    yield child.pid
    child.kill()
    child.wait(timeout=60)


@pytest.fixture
def ended_process() -> subprocess.Popen[bytes]:
    """A process that ended. The object stays, so Windows gives its ID to no other process."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait(timeout=60)
    return child


# --- The refusal ----------------------------------------------------------------------------------


def test_supd_001_ex_090_open_milestone_stops_the_update_and_changes_nothing(
    sandbox: Sandbox,
) -> None:
    commit_project(sandbox, {PLAN: plan(M3)})
    before = state_of(sandbox)

    done = start_update(sandbox)

    output = stopped_output(done)
    assert re.search(r"\bM3\b", output), output
    assert state_of(sandbox) == before


def test_supd_001_refusal_names_each_open_milestone(sandbox: Sandbox) -> None:
    # DEC-177: each row is an open milestone, also one that the run kept (`stays`).
    commit_project(sandbox, {PLAN: plan(M3 + M7)})
    before = state_of(sandbox)

    done = start_update(sandbox)

    output = stopped_output(done)
    assert re.search(r"\bM3\b", output), output
    assert re.search(r"\bM7\b", output), output
    assert state_of(sandbox) == before


def test_supd_001_run_that_works_stops_the_update_and_changes_nothing(
    sandbox: Sandbox, live_pid: int
) -> None:
    commit_project(sandbox, {})
    write_lock(sandbox.folder, live_pid)
    before = state_of(sandbox)

    done = start_update(sandbox)

    output = stopped_output(done)
    assert re.search(rf"\b{live_pid}\b", output), output
    assert state_of(sandbox) == before


@pytest.mark.parametrize(
    "name",
    ["scripts/check.py", "notes.txt"],
    ids=["changed-file", "new-file"],
)
def test_supd_001_tree_with_a_change_stops_the_update(sandbox: Sandbox, name: str) -> None:
    commit_project(sandbox, {})
    assert refusals(sandbox.folder) == []
    write_files(sandbox.folder, {name: "work of the human, with no commit\n"})
    assert refusals(sandbox.folder) != []
    before = state_of(sandbox)

    done = start_update(sandbox)

    stopped_output(done)
    assert state_of(sandbox) == before


def test_supd_001_no_open_milestone_and_no_run_give_no_refusal(sandbox: Sandbox) -> None:
    commit_project(sandbox, {})

    assert refusals(sandbox.folder) == []


def test_supd_001_project_with_no_plan_has_no_open_milestone(sandbox: Sandbox) -> None:
    commit_project(sandbox, {})
    sandbox.git("rm", PLAN)
    sandbox.git("commit", "-m", "No plan")

    assert refusals(sandbox.folder) == []


def test_supd_001_lock_of_an_ended_run_gives_no_refusal(
    sandbox: Sandbox, ended_process: subprocess.Popen[bytes]
) -> None:
    commit_project(sandbox, {})
    write_lock(sandbox.folder, ended_process.pid)

    assert refusals(sandbox.folder) == []


# --- The release of the project (DEC-176) ---------------------------------------------------------


@pytest.mark.parametrize(
    "version",
    [f"{OLD}\n", f"{OLD}\r\n", OLD, f"{OLD}\nsecond line\n"],
    ids=["lf", "crlf", "no-line-end", "two-lines"],
)
def test_supd_001_release_is_the_first_line_of_the_version_file(
    tmp_path: Path, version: str
) -> None:
    # The other files are those of NEW: the file VERSION comes before the hashes.
    files = {"scripts/check.py": "new\n"}
    write_files(tmp_path, {**files, VERSION: version})
    known = {OLD: release_of({"scripts/check.py": "old\n"}), NEW: release_of(files)}

    assert project_release(tmp_path, known) == OLD


def test_supd_001_release_of_the_old_workflow_has_the_most_equal_files(tmp_path: Path) -> None:
    # No file VERSION. Two files are equal to 2026.12.02, and one is equal to the newer release.
    project = {"scripts/a.py": "a\n", "scripts/b.py": "b\n", "scripts/c.py": "c\n"}
    write_files(tmp_path, project)
    known = {
        "2026.12.02": release_of({**project, "scripts/c.py": "other\n"}),
        "2026.12.03": release_of({**project, "scripts/a.py": "other\n", "scripts/b.py": "other\n"}),
    }

    assert project_release(tmp_path, known) == "2026.12.02"


@pytest.mark.parametrize(
    "order",
    [("2026.12.02", "2026.12.03"), ("2026.12.03", "2026.12.02")],
    ids=["older-first", "newer-first"],
)
def test_supd_001_release_of_an_equal_count_is_the_newer_one(
    tmp_path: Path, order: tuple[str, str]
) -> None:
    write_files(tmp_path, {"scripts/a.py": "a\n", "scripts/b.py": "b\n"})
    files = {
        "2026.12.02": {"scripts/a.py": "a\n", "scripts/b.py": "other\n"},
        "2026.12.03": {"scripts/a.py": "other\n", "scripts/b.py": "b\n"},
    }
    known = {release: release_of(files[release]) for release in order}

    assert project_release(tmp_path, known) == "2026.12.03"


def test_supd_001_release_counts_a_file_with_crlf_line_ends_as_equal(tmp_path: Path) -> None:
    # DEC-175: the hash is of the text with LF line ends.
    write_files(tmp_path, {"scripts/a.py": "a\r\n", "scripts/b.py": "b\r\n", "scripts/c.py": "c\n"})
    known = {
        "2026.12.02": release_of({"scripts/a.py": "a\n", "scripts/b.py": "b\n"}),
        "2026.12.03": release_of({"scripts/c.py": "c\n"}),
    }

    assert project_release(tmp_path, known) == "2026.12.02"


@pytest.mark.parametrize("version", ["2025.01.01", "unreleased"])
def test_supd_001_release_that_is_not_known_stops_the_update(
    sandbox: Sandbox, version: str
) -> None:
    commit_project(sandbox, {VERSION: f"{version}\n"})
    assert refusals(sandbox.folder) == []
    before = state_of(sandbox)

    done = start_update(sandbox)

    output = stopped_output(done)
    assert version in output, output
    assert state_of(sandbox) == before


def test_supd_001_project_with_no_equal_file_stops_the_update(sandbox: Sandbox) -> None:
    other = {path: "a text of no release\n" for path in OLD_FILES if path != VERSION}
    commit_project(sandbox, other)
    sandbox.git("rm", VERSION)
    sandbox.git("commit", "-m", "No file VERSION")
    assert refusals(sandbox.folder) == []
    before = state_of(sandbox)

    done = start_update(sandbox)

    stopped_output(done)
    assert state_of(sandbox) == before
