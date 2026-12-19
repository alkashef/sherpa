"""The start checks: `start_problems` and `first_fix` of sherpa/start_checks.py (M13).

START-001 (EX-039), START-002 (EX-040), START-003 (EX-041), DEC-001 and DEC-072. A sample project
is a real git repository with the shipped scripts, a spec, a design and a plan that have no problem,
and an approval of the spec and the design. Its Tools table runs tests/sample_tool.py, and the fakes
of `claude` and `gh` stand first on the PATH. A part of the table Approved parts has a Check that
ends with 0 or 1, as the sample tool says.

DEC-072 gives the form of a problem: one line that holds the name of its subject (a file, a part, a
check, `claude`, `gh`). The tests look for the name, and they never compare a whole line.
"""

import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from helpers import (
    FAKE_CLAUDE,
    FAKE_GH,
    CheckProject,
    git_path,
    logged_calls,
    make_check_project,
    path_without_real_tools,
    shim,
)
from spec_coverage import consistency_problems, spec_problems
from test_spec_coverage import (
    DESIGN,
    NO_QUESTION,
    ONE_QUESTION,
    PLAN,
    TOOL_NAMES,
    TOOLS_HEADER,
    spec_text,
)

from sherpa.documents import approve, milestones
from sherpa.start_checks import first_fix, start_problems

CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
PYTHON_NAMES = (
    "python.exe",
    "python3.exe",
    "py.exe",
    "python.cmd",
    "python3.cmd",
    "py.cmd",
    "python.bat",
    "python3.bat",
    "python",
    "python3",
    "py",
)
PARTS_HEADER = "| Part | Kind | Why | Ceiling | Check |\n| --- | --- | --- | --- | --- |\n"
NOT_APPLICABLE = ("not applicable: the sample has no such tool", "", "")
UNIT_REPORT = ".reports/unit.xml"
IGNORED = ".claude/logs/\n.reports/\n__pycache__/\n*.pyc\n"
# A part of the table Approved parts: its name, its kind, the action of the sample tool that is its
# Check, and the argument of the action. `{marker}` is the file that the `install` row writes.
Part = tuple[str, str, str, str]
LIBRARY: Part = ("SQLite", "library", "exists", "{marker}")
GATEWAY: Part = ("Payment gateway", "service", "exit", "0")
READER: Part = ("Card reader", "device", "exit", "0")
LIBRARY_LABEL = "part-0"  # the label of the first part: the sample tool logs it for each call
FLIPPED = ("shall lower", "shall lowez")


@dataclass(frozen=True)
class Setup:
    """What a sample project has. With no argument, the project is ready for a run."""

    approved: bool = True  # the spec and the design have an approval
    installed: bool = True  # the library of the design is there, so the install has nothing to add
    parts: tuple[Part, ...] = (LIBRARY, GATEWAY, READER)
    # `full`, `none` (a table with no row), `no-program` (a lint whose program is not there),
    # `shared-row` (a row `lint, complexity` whose program is not there) or `failing-install` (an
    # install that ends with 1)
    tools: str = "full"
    plan: str = PLAN
    questions: str = NO_QUESTION
    failing_unit: bool = False
    uncommitted: tuple[str, ...] = ()  # files that change after the commit and the approvals
    claude: str = ""  # the state of the fake `claude`: `logged-out` or nothing
    gh: str = ""  # the state of the fake `gh`: `logged-out` or nothing
    python: str = "real"  # the Python on the PATH: `real`, `old` (only a 3.11) or `none`


@dataclass
class Start:
    """A sample project, and the files that its fakes and its tools write."""

    project: CheckProject
    marker: Path
    logs: Path

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.project.root

    def labels(self) -> list[str]:
        """Return the label of each call of the sample tool, in order."""
        if not self.project.log.is_dir():
            return []
        entries = sorted(self.project.log.glob("*.json"), key=lambda path: path.name)
        return [json.loads(path.read_text("utf-8"))["label"] for path in entries]


def write_lf(project: CheckProject, name: str, text: str) -> None:
    """Write a file with LF line ends, so that Windows adds no CR."""
    path = project.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def naming(problems: list[str], *words: str) -> list[str]:
    """Return the lines that hold each word, with no care for the case."""
    return [line for line in problems if all(word.lower() in line.lower() for word in words)]


def mentions(problems: list[str], word: str) -> list[str]:
    """Return the lines that hold the word as a word of its own, such as `gh`."""
    pattern = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.IGNORECASE)
    return [line for line in problems if pattern.search(line)]


def tool_commands(project: CheckProject, marker: Path, setup: Setup) -> dict[str, tuple[str, ...]]:
    """Return the cells of the four tools that have a command: install, versions, lint, unit."""
    lint = "no-such-program-for-sherpa src/*.txt"
    if setup.tools not in ("no-program", "shared-row"):
        lint = project.tool("lint", "lint", "src/*.txt")
    install = project.tool("make", "install", marker.as_posix())
    if setup.tools == "failing-install":
        install = project.tool("exit", "install", "1")
    versions = project.tool("versions", "versions", project.versions.as_posix())
    unit = project.tool("test", "unit", UNIT_REPORT, "write", "tests/unit/*.txt")
    return {
        "install": (install, "", ""),
        "versions": (versions, "", ""),
        "lint": (lint, "src/*.txt", ""),
        "unit": (unit, "src/*.txt, tests/unit/*.txt", UNIT_REPORT),
    }


def tool_rows(project: CheckProject, marker: Path, setup: Setup) -> str:
    """Return the rows of the Tools table: all the names, and a command for four of them."""
    if setup.tools == "none":
        return ""
    special = tool_commands(project, marker, setup)
    names = list(TOOL_NAMES)
    if setup.tools == "shared-row":
        # Two checks with one command share a row (design, section 3.1).
        names.remove("complexity")
        names[names.index("lint")] = "lint, complexity"
        special["lint, complexity"] = special.pop("lint")
    return "".join(
        f"| {name} | {' | '.join(special.get(name, NOT_APPLICABLE))} |\n" for name in names
    )


def part_rows(project: CheckProject, marker: Path, setup: Setup) -> str:
    """Return the rows of the table Approved parts: the Check of a part is a sample tool call."""
    rows = ""
    for index, (name, kind, action, argument) in enumerate(setup.parts):
        target = argument.replace("{marker}", marker.as_posix())
        check = project.tool(action, f"part-{index}", target)
        rows += f"| {name} | {kind} | The sample needs it. | none | {check} |\n"
    return rows


def path_folders(fake_bin: Path, python: str) -> list[str]:
    """Return the folders of the PATH: the fakes, one Python folder, and the real folders."""
    hidden = CLAUDE_NAMES + (PYTHON_NAMES if python != "real" else ())
    real = [
        folder
        for folder in path_without_real_tools()
        if not any((Path(folder) / name).exists() for name in hidden)
    ]
    python_folder = Path(sys.executable).parent if python == "real" else Path(git_path()).parent
    return [str(fake_bin), str(python_folder), *real]


def use_fakes(
    tmp_path: Path, logs: Path, monkeypatch: pytest.MonkeyPatch, python: str = "real"
) -> None:
    """Put the fakes of `claude` and `gh` first on the PATH, and set the variables of the fakes.

    The start checks run in this process, so the variables are those of the process. No real `gh`,
    `conda` or `claude` stays on the PATH. With `python` set to `old` or `none`, no real Python
    stays on the PATH: `old` adds a Python 3.11 that only says its version, `none` adds nothing.
    """
    fake_bin = tmp_path / "bin"
    shim(fake_bin, "gh", FAKE_GH)
    shim(fake_bin, "claude", FAKE_CLAUDE)
    if python == "old":
        old = tmp_path / "old_python.py"
        old.write_text('print("Python 3.11.9")\n', encoding="utf-8")
        for name in ("python", "python3", "py"):
            shim(fake_bin, name, old)
    monkeypatch.setenv("PATH", os.pathsep.join(path_folders(fake_bin, python)))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(logs / "claude.log"))
    monkeypatch.setenv("FAKE_GH_LOG", str(logs / "gh.log"))
    monkeypatch.setenv("FAKE_GH_REMOTE", str(tmp_path / "remote.git"))


def write_project(project: CheckProject, marker: Path, setup: Setup) -> None:
    """Write the documents, the sources and the tests of a sample project."""
    design = DESIGN.replace(PARTS_HEADER, PARTS_HEADER + part_rows(project, marker, setup), 1)
    design = design.replace(TOOLS_HEADER, TOOLS_HEADER + tool_rows(project, marker, setup), 1)
    files = {
        "docs/spec.md": spec_text(questions=setup.questions),
        "docs/design.md": design,
        "docs/plan.md": setup.plan,
        ".gitignore": IGNORED,
        "src/a.txt": "one\n",
        "tests/unit/t.txt": "one\n",
    }
    if setup.failing_unit:
        files["tests/unit/bad.txt"] = "FAIL\n"
    for name, text in files.items():
        write_lf(project, name, text)


def finish(start: Start, setup: Setup, monkeypatch: pytest.MonkeyPatch) -> None:
    """Commit the project, approve the documents, and make the files and states of the setup."""
    start.project.commit("Start")
    if setup.approved:
        approve(start.root, "spec")
        approve(start.root, "design")
    for name in setup.uncommitted:
        write_lf(start.project, name, "changed\n")
    for variable, state in (("FAKE_CLAUDE_STATE", setup.claude), ("FAKE_GH_STATE", setup.gh)):
        if state:
            monkeypatch.setenv(variable, state)


def make_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, setup: Setup | None = None
) -> Start:
    """Make a sample project below tmp_path: committed, and approved when the setup says so."""
    setup = setup or Setup()
    project = make_check_project(tmp_path)
    logs = tmp_path / "fake"
    logs.mkdir()
    marker = tmp_path / "installed.txt"
    if setup.installed:
        marker.write_text("installed\n", encoding="utf-8")
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        monkeypatch.setenv(name, project.env[name])
    use_fakes(tmp_path, logs, monkeypatch, setup.python)
    monkeypatch.chdir(project.root)
    write_project(project, marker, setup)
    start = Start(project, marker, logs)
    finish(start, setup, monkeypatch)
    return start


def test_start_001_three_problems_show_in_one_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-039: no approval, a service that is not there, and a file with no commit.
    setup = Setup(approved=False, parts=(("Payment gateway", "service", "exit", "1"),))
    start = make_start(tmp_path, monkeypatch, setup)
    write_lf(start.project, "src/new.txt", "new\n")

    problems = start_problems(start.root)

    no_approval = naming(problems, "docs/spec.md", "approval")
    no_service = naming(problems, "Payment gateway")
    no_commit = naming(problems, "src/new.txt")
    assert no_approval, problems
    assert no_service, problems
    assert no_commit, problems
    # One list shows all of them, each on a line of its own (DEC-072): the two documents, the one
    # part and the one file.
    assert len({no_approval[0], no_service[0], no_commit[0]}) == 3, problems
    assert len(problems) == 4, problems
    assert naming(problems, "docs/design.md", "approval"), problems


def approve_in_steps(root: Path) -> None:
    """A project with no approval has a line for each document, until the human approves it."""
    problems = start_problems(root)
    assert naming(problems, "docs/spec.md", "approval"), problems
    assert naming(problems, "docs/design.md", "approval"), problems

    approve(root, "spec")
    problems = start_problems(root)
    assert naming(problems, "docs/spec.md") == [], problems
    assert naming(problems, "docs/design.md", "approval"), problems

    approve(root, "design")
    assert start_problems(root) == []


def test_start_001_spec_with_no_approval_stops_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A run does not start while the list has a line. The spec has no approval, or its text changed
    # after the approval (APPR-001). The design keeps its own approval.
    start = make_start(tmp_path, monkeypatch, Setup(approved=False))
    root = start.root
    approve_in_steps(root)

    # One character of the approved spec changes, and the change has a commit.
    text = (root / "docs" / "spec.md").read_bytes().decode("utf-8")
    assert FLIPPED[0] in text
    write_lf(start.project, "docs/spec.md", text.replace(*FLIPPED, 1))
    start.project.commit("Change the spec")
    problems = start_problems(root)
    assert naming(problems, "docs/spec.md", "approval"), problems
    assert naming(problems, "docs/design.md") == [], problems

    approve(root, "spec")
    assert start_problems(root) == []


def test_start_002_install_runs_before_the_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-040: the library of the design is not installed. The command `install` installs it. The
    # check of the part runs after it, and the start has no problem.
    start = make_start(tmp_path, monkeypatch, Setup(installed=False))
    assert not start.marker.exists()
    assert start.labels() == []

    problems = start_problems(start.root)

    assert problems == []
    assert start.marker.is_file(), "the command install did not run"
    labels = start.labels()
    assert labels[0] == "install", labels
    assert LIBRARY_LABEL in labels[1:], labels


def test_start_003_failed_fast_check_becomes_the_first_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-041: one `unit` test fails before the run. The run starts (the list has no line), and one
    # fix milestone is in the plan.
    start = make_start(tmp_path, monkeypatch, Setup(failing_unit=True))
    root = start.root
    assert start_problems(root) == []
    before = milestones(root)

    fix = first_fix(root)

    assert fix is not None
    after = milestones(root)
    assert fix in after, "the milestone that first_fix gives is not the one in the plan"
    assert [milestone for milestone in after if milestone != fix] == before
    assert fix.id not in {milestone.id for milestone in before}
    assert "unit" in " ".join([fix.title, *fix.build]).lower()


def test_start_003_second_call_gives_the_open_fix_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The same failure, a second call: first_fix gives the open fix milestone and adds no other.
    start = make_start(tmp_path, monkeypatch, Setup(failing_unit=True))
    root = start.root
    before = milestones(root)

    first = first_fix(root)
    second = first_fix(root)

    assert first is not None
    assert second == first
    after = milestones(root)
    assert after.count(first) == 1, "the fix milestone is in the plan more than once"
    assert len(after) == len(before) + 1, "a second call added a milestone"
    assert [milestone for milestone in after if milestone != first] == before


def test_start_003_wrong_tools_table_gives_no_fix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A Tools table with no row has no command for `unit`: first_fix has nothing to run, gives None,
    # and changes no milestone.
    start = make_start(tmp_path, monkeypatch, Setup(tools="none", failing_unit=True))
    root = start.root
    before = milestones(root)

    assert first_fix(root) is None

    assert milestones(root) == before


def test_start_003_passed_fast_checks_do_not_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The fast checks passed on the same files and the same installed packages (CHK-001). The start
    # runs none of them again, and it adds no milestone.
    start = make_start(tmp_path, monkeypatch)
    root = start.root
    done = start.project.check("--fast")
    assert done.returncode == 0, done.stdout + done.stderr
    ran = (len(start.project.calls("unit")), len(start.project.calls("lint")))
    assert ran == (1, 1)
    before = milestones(root)

    assert start_problems(root) == []
    assert first_fix(root) is None
    assert first_fix(root) is None

    assert (len(start.project.calls("unit")), len(start.project.calls("lint"))) == ran
    assert milestones(root) == before


def test_start_001_ready_project_has_no_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A project with approved documents, parts that are there, tools that start, a sign-in of
    # `claude` and `gh`, and a commit for each file has no problem. The check changes no file.
    start = make_start(tmp_path, monkeypatch)

    assert start_problems(start.root) == []
    assert start.project.git("status", "--porcelain") == ""
    assert ["auth", "status"] in logged_calls(start.logs / "claude.log")
    assert ["auth", "status"] in logged_calls(start.logs / "gh.log")


# A case has a setup, the words that the line of its problem holds, the count of the lines (None:
# no count) and if the lines of the checks of the documents are in the list.
def failing(name: str, kind: str) -> Setup:
    """Return a setup with one part of this kind, whose Check ends with 1."""
    return Setup(parts=((name, kind, "exit", "1"),))


CASES: dict[str, tuple[Setup, tuple[str, ...], int | None, bool]] = {
    "part-library": (failing("SQLite", "library"), ("SQLite",), 1, False),
    "part-service": (failing("Payment gateway", "service"), ("Payment gateway",), 1, False),
    "part-permission": (failing("Camera access", "permission"), ("Camera access",), 1, False),
    "part-device": (failing("Card reader", "device"), ("Card reader",), 1, False),
    "tool-does-not-start": (Setup(tools="no-program"), ("lint",), 1, False),
    "no-tools-table": (Setup(tools="none"), ("Tools",), 1, False),
    "changed-file": (Setup(uncommitted=("src/a.txt",)), ("src/a.txt",), 1, False),
    "new-file": (Setup(uncommitted=("src/n.txt",)), ("src/n.txt",), 1, False),
    "open-question": (Setup(approved=False, questions=ONE_QUESTION), (), None, True),
    "documents-disagree": (
        Setup(plan=PLAN.replace("- **Depends on:** PAY-001", "- **Depends on:** PAY-001, PAY-009")),
        ("PAY-009",),
        None,
        True,
    ),
}


@pytest.mark.parametrize("name", list(CASES))
def test_start_001_each_kind_of_problem_has_a_line(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Each kind of problem of point 17 that a sample project can have gives its own line, and a
    # ready project gives none of them (the test above).
    setup, words, count, documents = CASES[name]
    start = make_start(tmp_path, monkeypatch, setup)

    problems = start_problems(start.root)

    if words:
        assert naming(problems, *words), problems
    if count is not None:
        assert len(problems) == count, problems
    lines = [*spec_problems(start.root), *consistency_problems(start.root)]
    assert bool(lines) == documents, lines
    assert set(lines) <= set(problems), problems


@pytest.mark.parametrize("tool", ["claude", "gh"])
def test_start_001_no_sign_in_has_a_line(
    tool: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The state `logged-out` of a fake makes `<tool> auth status` end with 1 (DEC-072).
    setup = Setup(claude="logged-out") if tool == "claude" else Setup(gh="logged-out")
    start = make_start(tmp_path, monkeypatch, setup)

    problems = start_problems(start.root)

    assert len(mentions(problems, tool)) == 1, problems
    assert len(problems) == 1, problems


@pytest.mark.parametrize("python", ["old", "none"])
def test_start_001_no_python_3_12_has_a_line(
    python: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-001 and DEC-072 (9): the PATH has only a Python 3.11, or no Python. The line holds
    # `Python 3.12`, and nothing else is wrong (the ready project has no problem).
    start = make_start(tmp_path, monkeypatch, Setup(python=python))

    problems = start_problems(start.root)

    assert len(naming(problems, "Python 3.12")) == 1, problems
    assert len(problems) == 1, problems


def test_start_002_failed_install_has_a_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-072 (1): the command `install` ends with 1. The library is there, so the install is the
    # only fault, and it has one line that holds the name of the check.
    start = make_start(tmp_path, monkeypatch, Setup(tools="failing-install"))
    assert start.labels() == []

    problems = start_problems(start.root)

    assert start.labels()[0] == "install", start.labels()
    assert len(naming(problems, "install")) == 1, problems
    assert len(problems) == 1, problems


def test_start_001_row_of_two_checks_gives_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-072 (5): the row `lint, complexity` has one command, and its program is not there. One
    # line holds the names of both checks.
    start = make_start(tmp_path, monkeypatch, Setup(tools="shared-row"))

    problems = start_problems(start.root)

    assert len(naming(problems, "lint", "complexity")) == 1, problems
    assert len(problems) == 1, problems


def test_start_001_staged_and_renamed_files_have_one_line_each(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-072 (7): a new file in the index, and a renamed file (`git mv`). Each has one line with
    # its path. The old path of the rename has no line of its own.
    start = make_start(tmp_path, monkeypatch)
    write_lf(start.project, "src/staged.txt", "staged\n")
    start.project.git("add", "src/staged.txt")
    start.project.git("mv", "src/a.txt", "src/renamed.txt")

    problems = start_problems(start.root)

    staged = naming(problems, "src/staged.txt")
    renamed = naming(problems, "src/renamed.txt")
    assert len(staged) == 1, problems
    assert len(renamed) == 1, problems
    assert staged != renamed, problems
    assert len(problems) == 2, problems


def test_start_001_design_that_is_not_utf8_has_a_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # START-001: a document that cannot be read gives a line, and no exception. The start reads the
    # table Approved parts of the design, so a design with bytes that are not UTF-8 must not raise.
    start = make_start(tmp_path, monkeypatch)
    (start.root / "docs" / "design.md").write_bytes(b"# Design\n\n\xff\xfe\x80 not utf-8\n")
    start.project.commit("Break the design")

    try:
        problems = start_problems(start.root)
    except UnicodeDecodeError as error:
        raise AssertionError(f"a design that is not UTF-8 raised an exception: {error}") from error

    assert isinstance(problems, list), problems
    assert problems, "a design that cannot be read gave no line"
    assert all(isinstance(line, str) for line in problems), problems
    assert naming(problems, "docs/design.md"), problems
