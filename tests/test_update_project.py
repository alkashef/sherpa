"""update_project.py: the release of a project, and the refusal of an update.

SUPD-001 (M47): the update refuses while the plan has an open milestone or a run works, and changes
nothing (DEC-177). It also finds the release that the project has (DEC-176).
SUPD-002, SUPD-003 and SUPD-004 (M48): the update of the files (DEC-178 to DEC-180).
SUPD-002 (M53): a part of the project in the place of a new part, and the files of the old workflow.

Each test makes its own `releases.json` with two small releases (docs/design.md, section 5.1). One
test reads the `releases.json` of the skill, because the fault is in its rows. It needs no tag.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import project_files
import pytest
from helpers import IDENTITY, SCRIPTS, CheckProject, Sandbox, run, without_error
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


# --- The update of the files (M48: SUPD-002, SUPD-003, SUPD-004) ----------------------------------

# A copy of the skill below tmp_path stands for the installed skill of the release LATEST. The
# project has the release BEFORE, which is not of the old workflow, so its documents stay (DEC-181).
BEFORE = "2026.12.22"
LATEST = "2026.12.23"
CHECK = "scripts/check.py"
RUNNER = "scripts/milestones-runner.py"
WORKFLOW = "docs/workflow.md"
SPEC = "docs/spec.md"
RULES = "CLAUDE.md"
MASTER = "CLAUDE_GOLDEN.md"  # the golden master of CLAUDE.md, in the assets
LEFT = "scripts/part_that_left.py"  # LATEST does not have it
ADDED = "scripts/sherpa/part_that_came.py"  # only LATEST has it
TOOL_CONFIG = "flock.toml"  # a file of BEFORE outside the folders that Sherpa owns
OWNED = (
    "scripts/",
    ".githooks/",
    ".claude/settings.json",
    ".claude/skills/",
    ".claude/plugins/",
    ".github/workflows/",
    "docs/workflow.",
)
BEFORE_FILES = {
    **OLD_FILES,
    VERSION: f"{BEFORE}\n",
    LEFT: 'print("a part of the old release")\n',
    TOOL_CONFIG: "sheep = 100\n",
}
OWN_LINE = 'print("a line of the project")\n'
CHANGED_CHECK = OLD_FILES[CHECK] + OWN_LINE
CHANGED_WORKFLOW = OLD_FILES[WORKFLOW] + "\nA step of the project.\n"

# The golden masters of CLAUDE.md. The section Project has a placeholder, so it stays (DEC-178).
BEFORE_MASTER = """# {{PROJECT_NAME}}

## Project

{{PROJECT_NAME}} has the text of the old release.

## Rules

Obey the rules of the old release.

## Security

Keep the gate closed.

## Part that left

A part of the old release.
"""
LATEST_MASTER = """# {{PROJECT_NAME}}

## Project

{{PROJECT_NAME}} has the text of the new release.

## Rules

Obey the rules of the new release.

## Security

Keep the gate closed.

## Part that came

A part of the new release.
"""
OWN_SECTION = "## Flock\n\nCount each sheep one time.\n"
OWN_RULES = BEFORE_MASTER.replace("{{PROJECT_NAME}}", "demo") + "\n" + OWN_SECTION

OLD_WORKFLOW_SPEC = """# Spec - demo

Status: Approved

## 4. Scenarios

### SCN-001: Count

The user counts the sheep.

## 5. Functional requirements

| ID | Requirement | Scenarios | Source | Example |
| --- | --- | --- | --- | --- |
| RUN-12 | When the user counts, demo shall give the count. | SCN-001 | Interview | EX-001 |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | RUN-12 | 3 sheep | 3 |

## 9. Review and approval

- Approved.
"""


@dataclass
class Update:
    """A project of an older release, and the installed skill of a newer one."""

    sandbox: Sandbox
    skill: Path  # the copy of the skill
    releases: Path  # the `releases.json` with the two releases
    temp: Path  # the temporary folder of the machine
    tools: CheckProject  # the sample tool for the Tools table of the project

    def start(self, *answers: str) -> subprocess.CompletedProcess[str]:
        """Run update_project.py of the installed skill on the project."""
        script = str(self.skill / "scripts" / "update_project.py")
        folder, releases = str(self.sandbox.folder), str(self.releases)
        command = [sys.executable, script, folder, "--releases", releases, *answers]
        return run(command, self.sandbox.folder, self.sandbox.env)

    def updated(self, *answers: str) -> subprocess.CompletedProcess[str]:
        """Run the update, and check that it ends well and leaves no change without a commit."""
        done = self.start(*answers)
        assert done.returncode == 0, done.stdout + done.stderr
        assert self.sandbox.git("status", "--porcelain") == ""
        return done

    def asked(self, *answers: str) -> list[tuple[str, str]]:
        """Run the update, check that it asks and changes nothing, and give its `ASK:` lines."""
        before = state_of(self.sandbox)
        done = self.start(*answers)
        assert done.returncode == 3, done.stdout + done.stderr
        assert state_of(self.sandbox) == before
        lines = [line for line in done.stdout.splitlines() if line.startswith("ASK: ")]
        pairs = [line.removeprefix("ASK: ").rsplit("|", 1) for line in lines]
        return sorted((path.strip(), release.strip()) for path, release in pairs)

    def text(self, name: str) -> str:
        """Give the text of a file of the project, with LF line ends."""
        path = self.sandbox.folder / name
        assert path.is_file(), f"the project has no file {name}"
        return path.read_text(encoding="utf-8")

    def shipped(self, name: str) -> str:
        """Give the text of a file of the new release, with LF line ends."""
        return (self.skill / "assets" / name).read_text(encoding="utf-8")


def hashes_with(assets: Path, version: str, master: str) -> dict[str, str]:
    """Give the hashes of the assets with this version and this golden master of CLAUDE.md."""
    write_files(assets, {VERSION: f"{version}\n", MASTER: master})
    return without_error(lambda: project_files.release_hashes(assets), "release_hashes")


def install_skill(root: Path, before: Mapping[str, str], versions: tuple[str, str]) -> Path:
    """Copy the skill below root as the newer of the two versions, and give its folder.

    `releases.json` below root gets the two releases: the older one has the files `before`.
    """
    skill, assets = root / "skill", root / "skill" / "assets"
    shutil.copytree(SCRIPTS.parent, skill, ignore=shutil.ignore_patterns("__pycache__", ".*_cache"))
    write_files(assets, {ADDED: '"""A part of the new release."""\n'})
    older, newer = versions
    # The hash of a section comes from the function that also makes the rows of a real release.
    old = hashes_with(assets, older, BEFORE_MASTER)
    rules = {path: value for path, value in old.items() if path.startswith(f"{RULES}#")}
    known = {
        older: release_of(before) | rules,
        newer: hashes_with(assets, newer, LATEST_MASTER),
    }
    (root / "releases.json").write_text(json.dumps(known), encoding="utf-8")
    return skill


def prepare(sandbox: Sandbox, before: Mapping[str, str], versions: tuple[str, str]) -> Update:
    """Install the skill of the newer version, and give the project a temporary folder."""
    root = sandbox.folder.parent
    skill = install_skill(root, before, versions)
    temp = root / "temp"
    temp.mkdir()
    sandbox.env.update({name: str(temp) for name in ("TEMP", "TMP", "TMPDIR")})
    (root / "versions.txt").write_text("sample-tool==1.0\n", encoding="utf-8")
    tools = CheckProject(sandbox.folder, root / "tool.log.d", root / "versions.txt", sandbox.env)
    tools.write_tools([])
    return Update(sandbox, skill, root / "releases.json", temp, tools)


@pytest.fixture
def update(sandbox: Sandbox) -> Update:
    """The installed skill of LATEST, and a project folder that has no commit yet."""
    return prepare(sandbox, BEFORE_FILES, (BEFORE, LATEST))


def commit_before(update: Update, changes: Mapping[str, str]) -> None:
    """Commit a project of the release BEFORE with these other files, and push it."""
    documents = {SPEC: "# Spec\n\nCount the sheep.\n"}
    commit_project(update.sandbox, {**BEFORE_FILES, **documents, **changes})


def write_lint(update: Update, action: str, *arguments: str) -> None:
    """Give the project a Tools table whose check `lint` does this action of the sample tool."""
    tools = update.tools
    versions = tools.tool("versions", "versions", tools.versions.as_posix())
    lint = tools.tool(action, "flock", *arguments)
    tools.write_tools([("versions", versions, "", ""), ("lint", lint, "flock/*.txt", "")])
    tools.write("flock/sheep.txt", "one\n")


def sections_in(text: str) -> dict[str, str]:
    """Give each `## ` heading of a Markdown text, in its order, with the text of its section."""
    parts = re.split(r"(?m)^## ", text)[1:]
    return {part.splitlines()[0]: "\n".join(part.splitlines()[1:]).strip() for part in parts}


def rules_key(update: Update) -> str:
    """Give the path that `releases.json` has for the section Rules of CLAUDE.md."""
    known = json.loads(update.releases.read_text(encoding="utf-8"))
    [key] = [path for path in known[BEFORE] if re.fullmatch(r"CLAUDE\.md#.*\bRules", path)]
    return str(key)


def new_section_key(update: Update) -> str:
    """Give the path that `releases.json` has for the section that only LATEST has."""
    known = json.loads(update.releases.read_text(encoding="utf-8"))
    [key] = [path for path in known[LATEST] if re.fullmatch(r"CLAUDE\.md#.*\bPart that came", path)]
    return str(key)


def outside_files(sandbox: Sandbox) -> dict[str, bytes]:
    """Give each file of the project outside the folders that Sherpa owns."""
    files, _ = state_of(sandbox)
    return {path: data for path, data in files.items() if not path.startswith(OWNED)}


def test_supd_002_ex_091_update_asks_about_the_changed_file_alone(update: Update) -> None:
    commit_before(update, {CHECK: CHANGED_CHECK})

    assert update.asked() == [(CHECK, BEFORE)]


def test_supd_002_ex_091_keep_leaves_the_line_in_the_file(update: Update) -> None:
    commit_before(update, {CHECK: CHANGED_CHECK})

    update.updated("--keep", CHECK)

    assert update.text(CHECK) == CHANGED_CHECK
    # The answer is for that file alone: each other file is the one of the new release.
    assert update.text(RUNNER) == update.shipped(RUNNER)
    assert update.text(VERSION) == f"{LATEST}\n"


def test_supd_002_take_gives_the_file_of_the_new_release(update: Update) -> None:
    commit_before(update, {CHECK: CHANGED_CHECK})

    update.updated("--take", CHECK)

    assert update.text(CHECK) == update.shipped(CHECK)


def test_supd_002_each_changed_file_is_a_question(update: Update) -> None:
    commit_before(update, {CHECK: CHANGED_CHECK, WORKFLOW: CHANGED_WORKFLOW})

    assert update.asked() == [(WORKFLOW, BEFORE), (CHECK, BEFORE)]
    # One answer is not sufficient: the update asks about the other file, and changes nothing.
    assert update.asked("--keep", CHECK) == [(WORKFLOW, BEFORE)]
    update.updated("--keep", CHECK, "--take", WORKFLOW)

    assert update.text(CHECK) == CHANGED_CHECK
    assert update.text(WORKFLOW) == update.shipped(WORKFLOW)


def test_supd_002_unchanged_files_become_those_of_the_new_release(update: Update) -> None:
    commit_before(update, {})

    done = update.updated()

    assert "ASK:" not in done.stdout
    for name in (CHECK, RUNNER, WORKFLOW, ADDED):
        assert update.text(name) == update.shipped(name), name
    assert not (update.sandbox.folder / LEFT).exists()


def test_supd_002_files_that_sherpa_does_not_own_stay(update: Update) -> None:
    # DEC-178: a script of the project, and a changed tool config of the old release. The documents
    # of a project that is not of the old workflow stay too (DEC-181).
    own = {"scripts/shear.py": 'print("wool")\n', TOOL_CONFIG: "sheep = 80\n"}
    commit_before(update, own)
    before = outside_files(update.sandbox)
    assert {TOOL_CONFIG, SPEC, PLAN, "docs/design.md"} <= set(before)

    done = update.updated()

    assert "ASK:" not in done.stdout
    assert update.text("scripts/shear.py") == own["scripts/shear.py"]
    after = outside_files(update.sandbox)
    # The project has no CLAUDE.md, and the design does not say if the update makes one.
    assert {path: data for path, data in after.items() if path != RULES} == before


def test_supd_002_crlf_line_ends_are_no_change(update: Update) -> None:
    # Section 8 of the design, case 6.
    files = {**BEFORE_FILES, RULES: OWN_RULES}
    commit_before(update, {path: text.replace("\n", "\r\n") for path, text in files.items()})

    done = update.updated()

    assert "ASK:" not in done.stdout
    assert update.text(CHECK) == update.shipped(CHECK)
    rules = sections_in(update.text(RULES))
    assert rules["Rules"] == sections_in(LATEST_MASTER)["Rules"]


@pytest.mark.parametrize(("answer", "stays"), [("--keep", True), ("--take", False)])
def test_supd_002_changed_file_that_the_new_release_does_not_have(
    update: Update, answer: str, stays: bool
) -> None:
    changed = BEFORE_FILES[LEFT] + OWN_LINE
    commit_before(update, {LEFT: changed})
    assert update.asked() == [(LEFT, BEFORE)]

    update.updated(answer, LEFT)

    path = update.sandbox.folder / LEFT
    assert path.exists() == stays
    assert not stays or path.read_text(encoding="utf-8") == changed


def test_supd_002_unchanged_sections_of_claude_md_get_the_new_text(update: Update) -> None:
    commit_before(update, {RULES: OWN_RULES})

    done = update.updated()

    assert "ASK:" not in done.stdout
    text = update.text(RULES)
    assert text.startswith("# demo\n")
    own, new = sections_in(OWN_RULES), sections_in(LATEST_MASTER)
    expected = {
        "Project": own["Project"],  # its master has a placeholder
        "Rules": new["Rules"],
        "Security": new["Security"],
        "Flock": own["Flock"],  # a section of the project
        "Part that came": new["Part that came"],  # a new section goes at the end
    }
    assert list(sections_in(text).items()) == list(expected.items())


@pytest.mark.parametrize("answer", ["--keep", "--take"])
def test_supd_002_changed_section_of_claude_md_is_a_question(update: Update, answer: str) -> None:
    line = "Obey the rules of the old release."
    changed = OWN_RULES.replace(line, f"{line}\nShear in spring.")
    commit_before(update, {RULES: changed})
    key = rules_key(update)
    assert update.asked() == [(key, BEFORE)]

    update.updated(answer, key)

    source = changed if answer == "--keep" else LATEST_MASTER
    sections = sections_in(update.text(RULES))
    assert sections["Rules"] == sections_in(source)["Rules"]
    assert sections["Part that came"] == sections_in(LATEST_MASTER)["Part that came"]


# --- The faults of the update (M53: SUPD-002) -----------------------------------------------------

OWN_PART = '"""A part of the project, with the name of a new part of Sherpa."""\n'
OWN_CAME = "The project had this section before the new release."

RUN_CHECK = "scripts/run-check.sh"
# The old workflow filled the name of the project in these two files, so the row of an old release
# does not have them (DEC-175).
FILLED_FILES = {
    RUNNER: 'print("runner of demo, of the old workflow")\n',
    RUN_CHECK: "#!/bin/sh\necho 'the checks of demo, of the old workflow'\n",
}
OLD_WORKFLOW_RELEASES = ["2026.12.02", "2026.12.03"]  # DEC-181
# Files that the two releases of the old workflow copied into a project, and that left Sherpa.
LEFT_WITH_THE_OLD_WORKFLOW = {
    ".claude/skills/find-bugs/SKILL.md",
    ".github/workflows/check.yml",
    ".github/workflows/mutation.yml",
    "scripts/cleanup.py",
    "scripts/ste_lint.py",
}


def commit_old_workflow(sandbox: Sandbox, changes: Mapping[str, str]) -> None:
    """Commit a project of the old workflow with these other files. It has no file VERSION."""
    old_plan = f"{plan('')}\n**Next milestone number: M4**\n"
    commit_project(sandbox, {SPEC: OLD_WORKFLOW_SPEC, PLAN: old_plan, **changes})
    sandbox.git("rm", VERSION)
    sandbox.git("commit", "-m", "No file VERSION")


def prepare_old_workflow(sandbox: Sandbox, release: str) -> Update:
    """Install the skill of NEW for a project of the old workflow, whose row has no filled file."""
    row = {path: text for path, text in OLD_FILES.items() if path not in {VERSION, *FILLED_FILES}}
    return prepare(sandbox, row, (release, NEW))


@pytest.mark.parametrize("answer", ["--keep", "--take"])
def test_supd_002_own_file_in_the_place_of_a_new_part_is_a_question(
    update: Update, answer: str
) -> None:
    # The old release did not have the file, so its text is work of the project.
    commit_before(update, {ADDED: OWN_PART})
    assert update.asked() == [(ADDED, BEFORE)]

    update.updated(answer, ADDED)

    assert update.text(ADDED) == (OWN_PART if answer == "--keep" else update.shipped(ADDED))
    assert update.text(VERSION) == f"{LATEST}\n"


@pytest.mark.parametrize("answer", ["--keep", "--take"])
def test_supd_002_own_section_in_the_place_of_a_new_section_is_a_question(
    update: Update, answer: str
) -> None:
    commit_before(update, {RULES: f"{OWN_RULES}\n## Part that came\n\n{OWN_CAME}\n"})
    key = new_section_key(update)
    assert update.asked() == [(key, BEFORE)]

    update.updated(answer, key)

    text = update.text(RULES)
    new = sections_in(LATEST_MASTER)["Part that came"]
    assert sections_in(text)["Part that came"] == (OWN_CAME if answer == "--keep" else new)
    assert text.count("## Part that came") == 1


@pytest.mark.parametrize("release", OLD_WORKFLOW_RELEASES)
def test_supd_002_release_row_has_the_files_that_left_with_the_old_workflow(
    sandbox: Sandbox, release: str
) -> None:
    # The rows of the skill itself. The project changed each file, so each one is a question.
    update = prepare(sandbox, OLD_FILES, (OLD, NEW))
    update.releases = update.skill / "scripts" / "releases.json"
    changed = dict.fromkeys(LEFT_WITH_THE_OLD_WORKFLOW, "A text of the project.\n")
    commit_project(sandbox, {SPEC: OLD_WORKFLOW_SPEC, VERSION: f"{release}\n", **changed})

    asked = update.asked()

    assert sorted({(path, release) for path in changed} - set(asked)) == []


@pytest.mark.parametrize("release", OLD_WORKFLOW_RELEASES)
def test_supd_002_filled_files_of_the_old_workflow_are_no_question(
    sandbox: Sandbox, release: str
) -> None:
    update = prepare_old_workflow(sandbox, release)
    commit_old_workflow(sandbox, FILLED_FILES)

    done = update.updated()

    assert "ASK:" not in done.stdout
    for name in FILLED_FILES:
        assert update.text(name) == update.shipped(name), name


def test_supd_002_own_file_in_a_project_of_the_old_workflow_is_the_only_question(
    sandbox: Sandbox,
) -> None:
    # Only the two filled files get no question: a file of the project still gets one.
    update = prepare_old_workflow(sandbox, OLD)
    commit_old_workflow(sandbox, {**FILLED_FILES, ADDED: OWN_PART})

    assert update.asked() == [(ADDED, OLD)]


def test_supd_003_ex_092_failed_check_leaves_each_file_and_is_named(update: Update) -> None:
    write_lint(update, "exit", "1")
    commit_before(update, {})
    before = state_of(update.sandbox)

    done = update.start()

    output = stopped_output(done)
    assert re.search(r"\blint\b", output[output.index("Stopped:") :]), output
    # The check ran, so the failure came after the copy of the new files.
    assert update.tools.calls("flock") != []
    assert state_of(update.sandbox) == before
    assert list(update.temp.glob("sherpa-update-*")) == []


def test_supd_003_checks_run_on_the_new_files_before_the_update_ends(update: Update) -> None:
    # The check passes only in a folder that has a file of the new release.
    write_lint(update, "exists", ADDED)
    commit_before(update, {})

    update.updated()

    assert update.tools.calls("flock") != []
    assert update.text(ADDED) == update.shipped(ADDED)


def break_step(update: Update, step: str) -> None:
    """Make one step of git fail: the remote is away, or git has no identity for a commit."""
    sandbox = update.sandbox
    if step == "push":
        sandbox.git("remote", "set-url", "origin", str(sandbox.folder.parent / "away.git"))
    else:
        config = Path(sandbox.env["GIT_CONFIG_GLOBAL"])
        config.write_text("[user]\n\tuseConfigOnly = true\n", encoding="utf-8")


def repair_step(update: Update, step: str) -> None:
    """Repair the step that `break_step` broke."""
    sandbox = update.sandbox
    if step == "push":
        sandbox.git("remote", "set-url", "origin", str(sandbox.remote))
    else:
        Path(sandbox.env["GIT_CONFIG_GLOBAL"]).write_text(IDENTITY, encoding="utf-8")


@pytest.mark.parametrize("step", ["push", "commit"])
def test_supd_003_failed_step_changes_nothing_and_the_next_update_works(
    update: Update, step: str
) -> None:
    # Section 8 of the design, case 7.
    commit_before(update, {})
    before = state_of(update.sandbox)
    break_step(update, step)

    output = stopped_output(update.start())

    assert step in output[output.index("Stopped:") :].lower(), output
    assert state_of(update.sandbox) == before
    repair_step(update, step)
    update.updated()
    assert update.text(VERSION) == f"{LATEST}\n"
    assert update.sandbox.remote_head() == update.sandbox.git("rev-parse", "HEAD")


def test_supd_003_update_after_a_stopped_update_removes_only_its_worktree(update: Update) -> None:
    # DEC-179: a machine that stopped in the middle of an update left its worktree.
    commit_before(update, {})
    stopped = update.temp / "sherpa-update-stopped"
    other = update.temp / "work-of-the-human"
    for folder in (stopped, other):
        update.sandbox.git("worktree", "add", "--detach", str(folder))
        write_files(folder, {CHECK: "not finished\n"})

    update.updated()

    assert not stopped.exists()
    assert "sherpa-update-stopped" not in update.sandbox.git("worktree", "list")
    assert (other / CHECK).read_bytes() == b"not finished\n"
    assert "work-of-the-human" in update.sandbox.git("worktree", "list")


def test_supd_004_ex_093_project_has_the_version_of_the_new_sherpa(sandbox: Sandbox) -> None:
    # The old workflow had no file VERSION: the hashes of its files give its release (DEC-176).
    files = {path: text for path, text in OLD_FILES.items() if path != VERSION}
    update = prepare(sandbox, files, (OLD, NEW))
    old_plan = f"{plan('')}\n**Next milestone number: M4**\n"
    commit_project(sandbox, {SPEC: OLD_WORKFLOW_SPEC, PLAN: old_plan})
    sandbox.git("rm", VERSION)
    sandbox.git("commit", "-m", "No file VERSION")

    done = update.updated()

    assert update.text(VERSION).splitlines() == [NEW]
    assert f"Updated Sherpa from {OLD} to {NEW}" in done.stdout.splitlines()


@pytest.mark.parametrize("remote", [True, False], ids=["origin", "no-remote"])
def test_supd_004_one_commit_names_the_two_versions(update: Update, remote: bool) -> None:
    # DEC-179, DEC-180: the commit is on the current branch, and on that branch of the remote.
    commit_before(update, {})
    sandbox = update.sandbox
    sandbox.git("switch", "-c", "trunk")
    if not remote:
        sandbox.git("remote", "remove", "origin")
    first = sandbox.git("rev-parse", "HEAD")

    update.updated()

    assert sandbox.git("symbolic-ref", "--short", "HEAD") == "trunk"
    assert sandbox.git("rev-parse", "HEAD~1") == first
    assert sandbox.git("log", "-1", "--format=%s").startswith(f"Update Sherpa to {LATEST}")
    assert BEFORE in sandbox.git("log", "-1", "--format=%B")
    assert sandbox.git("show", f"HEAD:{VERSION}") == LATEST
    pushed = sandbox.git("ls-remote", str(sandbox.remote), "refs/heads/trunk").split()
    assert pushed == ([sandbox.git("rev-parse", "HEAD"), "refs/heads/trunk"] if remote else [])
