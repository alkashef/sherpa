"""The folder of a test session, and the change that it gives: sherpa/new_tests.py (M14).

TEST-001 (EX-042) and TEST-002 (EX-043), by points 20 and 22, DEC-011 and DEC-073. A sample project
is a real git repository with a spec, a design with the rows `test-files` (`tests/*.py`) and
`locked-files` (`pytest.ini`), a plan, code in `src/` and `web/`, tests and the shipped scripts. A
test plays the test session: it changes the files of the folder, as a session does. It plays the
build lane too: it applies the change to the project and commits.

The folder of a session goes below the temporary folder of the system (DEC-073). Each test puts that
folder below `tmp_path`, and it removes each folder that `make_folder` made elsewhere.
"""

import ast
import os
import shutil
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from helpers import IDENTITY, SHIPPED, TOOLS_HEADER, git_path, run

from sherpa.new_tests import ChangedTests, apply_change, make_folder, read_change

CODE_MARK = "code-of-the-project-5d1c"  # in each file of the code, and in no other file
BUILD_MARK = "build-step-of-the-plan-9e47"  # in the plan only: a session never sees a build step
CONFLICT_MARKS = (b"<<<<<<<", b">>>>>>>")
TOOL_ROWS = (  # check, command, files, report (DEC-011: the test files and the locked files)
    ("test-files", "not applicable: a list of files", "tests/*.py", ""),
    ("locked-files", "not applicable: the configs of the tools", "pytest.ini", ""),
)
SPEC = (
    "# Spec\n\n## 5. Requirements\n\n"
    "| ID | Requirement | Source | Examples |\n| --- | --- | --- | --- |\n"
    "| CALC-001 | When the user gives two numbers, the calculator shall give their sum. "
    "| Point 1 | EX-001 |\n"
)
DESIGN = (
    "# Design\n\n### 2.5 Tools\n\n"
    + TOOLS_HEADER
    + "".join(f"| {' | '.join(row)} |\n" for row in TOOL_ROWS)
    + "\n## 3. Data\n"
)
PLAN = (
    "# Plan\n\n## Milestones\n\n### M1 - Sum\n\n- **Refs:** CALC-001, EX-001\n"
    "- **Module:** `src/calc.py`\n- **Depends on:** none\n"
    f"- **Build:** {BUILD_MARK}: change the sum in `src/calc.py`, which exists.\n"
)
CALC_TEST = "from calc import add\n\n\ndef test_add() -> None:\n    assert add(1, 2) == 3\n"
OLD_TEST = "def test_old() -> None:\n    assert True\n"
FAKE = "class FakeService:\n    def answer(self) -> int:\n        return 1\n"
LOCKED = "[pytest]\npythonpath = src\n"
SUM = "def add(a: int, b: int) -> int:\n    return a + b\n"
CODE = f'"""The calculator: {CODE_MARK}."""\n\n\n{SUM}'
FILES = {
    "docs/spec.md": SPEC,
    "docs/design.md": DESIGN,
    "docs/plan.md": PLAN,
    "src/calc.py": CODE,
    "src/lib/util.py": f"# {CODE_MARK}\nVALUE = 1\n",
    "web/index.html": f"<!-- {CODE_MARK} -->\n<p>calc</p>\n",
    "tests/test_calc.py": CALC_TEST,
    "tests/test_old.py": OLD_TEST,
    "tests/fake_service.py": FAKE,  # a fake is a test file too (point 22)
    "pytest.ini": LOCKED,
    ".claude/skills/write-tests/SKILL.md": "# Write tests\n",
    "CLAUDE.md": "# Rules\n",
    ".gitignore": ".claude/logs/\n__pycache__/\n",
}
# The files of the commit that a test session gets: the documents, the tests and the locked file.
SESSION_FILES = (
    "docs/spec.md",
    "docs/design.md",
    "tests/test_calc.py",
    "tests/test_old.py",
    "tests/fake_service.py",
    "pytest.ini",
)
CODE_FOLDERS = ("src/", "web/")


@dataclass
class Project:
    """A sample project with git, and the folders that `make_folder` made for it."""

    root: Path
    env: dict[str, str]
    made: list[Path] = field(default_factory=list)

    def git(self, *args: str) -> str:
        """Run git in the project and return its output. Fail the test if git fails."""
        done = run([git_path(), *args], self.root, self.env)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def write(self, name: str, text: str) -> None:
        """Write a working file of the project, with LF line ends."""
        write(self.root, name, text)

    def commit(self, message: str) -> str:
        """Commit all the files of the project, and return the commit."""
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def folder(self, commit: str, earlier: Sequence[ChangedTests]) -> Path:
        """Make the folder of a test session, and keep it to remove it at the end."""
        folder = Path(make_folder(self.root, commit, earlier))
        self.made.append(folder)
        assert folder.is_dir(), folder
        return folder

    def state(self) -> tuple[dict[str, bytes], str, str, str]:
        """Return the working files, the status, the refs and the worktrees of the project."""
        return (
            files_below(self.root),
            self.git("status", "--porcelain"),
            self.git("for-each-ref"),
            self.git("worktree", "list", "--porcelain"),
        )


def write(folder: Path, name: str, text: str) -> None:
    """Write a file below the folder, with LF line ends."""
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def encoded(texts: dict[str, str]) -> dict[str, bytes]:
    """Return the texts as UTF-8 bytes, by the same names."""
    return {name: text.encode("utf-8") for name, text in texts.items()}


def files_below(folder: Path) -> dict[str, bytes]:
    """Return each file below the folder, with no file of `.git`: its relative POSIX path, bytes."""
    found: dict[str, bytes] = {}
    for path in folder.rglob("*"):
        name = path.relative_to(folder)
        if path.is_file() and ".git" not in name.parts:
            found[name.as_posix()] = path.read_bytes()
    return found


def names_of_tests(text: str) -> list[str]:
    """Return the names of the test functions of a Python text, in their order."""
    body = ast.parse(text).body
    return [node.name for node in body if isinstance(node, ast.FunctionDef)]


def with_test(text: str, name: str, value: int) -> str:
    """Return the text of a test file with one more test at its end."""
    return f"{text}\n\ndef {name}() -> None:\n    assert add({value}, 0) == {value}\n"


def read_test_file(root: Path) -> str:
    """Return the text of `tests/test_calc.py` below root, after a check that it is there."""
    path = root / "tests" / "test_calc.py"
    assert path.is_file(), path
    return path.read_bytes().decode("utf-8")


def use_temp_and_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Put the temporary folder of the system below tmp_path, and give git an identity only."""
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    for name in ("TMP", "TEMP", "TMPDIR"):
        monkeypatch.setenv(name, str(temp))
    (tmp_path / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Project]:
    """A committed sample project. The temporary folder of the system is below tmp_path."""
    use_temp_and_git(tmp_path, monkeypatch)
    root = tmp_path / "project"
    for name, text in FILES.items():
        write(root, name, text)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, root / "scripts", ignore=ignore)
    sample = Project(root, dict(os.environ))
    sample.git("init", "-b", "main")
    sample.commit("Start")
    yield sample
    for folder in sample.made:
        if not folder.resolve().is_relative_to(tmp_path.resolve()):
            shutil.rmtree(folder, ignore_errors=True)


def check_no_link(project: Project, folder: Path) -> None:
    """Fail if the folder is in the project, or a path, a file or git of the folder leads to it."""
    root, inside = project.root.resolve(), folder.resolve()
    assert not inside.is_relative_to(root), folder
    assert not root.is_relative_to(inside), folder
    for path in folder.rglob("*"):
        assert not path.is_symlink(), path
        assert path.resolve().is_relative_to(inside), f"{path} leads out of the folder"
    names = {str(project.root).lower(), str(root).lower(), root.as_posix().lower()}
    for name, data in files_below(folder).items():
        text = data.decode("utf-8", errors="ignore").lower()
        assert not [each for each in names if each in text], f"{name} names the project"
    done = run([git_path(), "rev-parse", "--show-toplevel"], folder, project.env)
    if done.returncode == 0:
        assert Path(done.stdout.strip()).resolve() != root, "git of the folder is the project"


def test_test_001_folder_has_no_code_and_no_plan(project: Project) -> None:
    # EX-042: the milestone changes the code in `src/calc.py`, which exists. The folder of its test
    # session has no file of the code, no plan, no git history and no link to the project.
    commit = project.git("rev-parse", "HEAD")
    before = project.state()

    folder = project.folder(commit, [])

    files = files_below(folder)
    for name in SESSION_FILES:
        assert files.get(name) == FILES[name].encode("utf-8"), name
    assert [name for name in files if name.startswith(CODE_FOLDERS)] == []
    assert [name for name in files if CODE_MARK.encode("utf-8") in files[name]] == []
    assert [name for name in files if Path(name).name.lower() == "plan.md"] == []
    assert [name for name in files if BUILD_MARK.encode("utf-8") in files[name]] == []
    git_parts = [p for p in folder.rglob("*") if ".git" in p.relative_to(folder).parts]
    assert git_parts == [], git_parts
    check_no_link(project, folder)
    assert project.state() == before, "making the folder changed the project"


def newer_work(project: Project) -> None:
    """Add a newer commit and working files that are not committed, both with other tests."""
    project.write("tests/test_calc.py", with_test(CALC_TEST, "test_newer_commit", 7))
    project.commit("A newer commit")
    project.write("tests/test_calc.py", with_test(CALC_TEST, "test_working_file", 8))
    project.write("tests/test_untracked.py", OLD_TEST)


def earlier_sessions(project: Project, old: str) -> tuple[list[ChangedTests], dict[str, str]]:
    """Play the test sessions of M12 and M13 from the old commit, and give their changes.

    M12 changes a test, adds one and deletes one. The folder of M13 has the tests of M12: M13
    changes the new test of M12 and adds one. The texts are the test files that M14 must get.
    """
    first = project.folder(old, [])
    m12_calc = with_test(CALC_TEST, "test_m12", 12)
    write(first, "tests/test_calc.py", m12_calc)
    write(first, "tests/test_m12.py", OLD_TEST)
    (first / "tests" / "test_old.py").unlink()
    m12 = read_change(first, 12, old)
    second = project.folder(old, [m12])
    m13_new = with_test(OLD_TEST, "test_m13_more", 13)
    write(second, "tests/test_m12.py", m13_new)
    write(second, "tests/test_m13.py", FAKE)
    m13 = read_change(second, 13, old)
    texts = {
        "tests/test_calc.py": m12_calc,
        "tests/test_m12.py": m13_new,  # the later change wins
        "tests/test_m13.py": FAKE,
        "tests/fake_service.py": FAKE,
    }
    return [m12, m13], texts


def test_test_001_folder_has_the_tests_of_the_earlier_milestones(project: Project) -> None:
    # The test lane works ahead of the build lane (point 20). The folder of M14 comes from an older
    # commit, and it has the tests of M12 and M13, which are not in a commit yet. A newer commit and
    # the working files of the project are not in the folder: no `test_old.py` (M12 deleted it), no
    # `test_untracked.py`, and the text of `test_calc.py` of M12.
    old = project.git("rev-parse", "HEAD")
    newer_work(project)
    before = project.state()
    earlier, texts = earlier_sessions(project, old)

    folder = project.folder(old, earlier)

    files = files_below(folder)
    tests = {name: data for name, data in files.items() if name.startswith("tests/")}
    assert tests == encoded(texts)
    assert files.get("docs/spec.md") == SPEC.encode("utf-8")
    assert files.get("pytest.ini") == LOCKED.encode("utf-8")
    assert project.state() == before, "a test of an earlier milestone reached the project"


def session_of_m14(folder: Path) -> dict[str, str]:
    """Change one test, add one, delete one, and write files outside the row `test-files`.

    Give the texts of the changed and the new test.
    """
    texts = {
        "tests/test_calc.py": with_test(CALC_TEST, "test_add_zero", 0),
        "tests/test_new.py": "def test_new() -> None:\n    assert 2 + 2 == 4\n",
    }
    for name, text in texts.items():
        write(folder, name, text)
    (folder / "tests" / "test_old.py").unlink()
    write(folder, "src/calc.py", "def add(a: int, b: int) -> int:\n    return 0\n")
    write(folder, "docs/spec.md", "# Another spec\n")
    write(folder, "pytest.ini", "[pytest]\naddopts = -x\n")
    write(folder, "notes.txt", "notes of the session\n")
    return texts


def test_test_002_change_holds_a_changed_a_new_and_a_deleted_file(project: Project) -> None:
    # The change holds the three test files only, and it stays outside the project until the build
    # lane applies it. Then the project has the three changes, and no other file changed.
    commit = project.git("rev-parse", "HEAD")
    before = project.state()
    folder = project.folder(commit, [])
    texts = session_of_m14(folder)

    change = read_change(folder, 14, commit)

    assert isinstance(change, ChangedTests)
    assert (change.milestone, change.base) == (14, commit)
    assert change.files == {**encoded(texts), "tests/test_old.py": None}
    assert project.state() == before, "the change reached the project before the build"
    assert apply_change(project.root, change) == []
    expected = {**before[0], **encoded(texts)}
    del expected["tests/test_old.py"]
    assert files_below(project.root) == expected


def build_first(project: Project, change: ChangedTests) -> None:
    """Play the build lane for the first milestone: apply its tests, change the code, commit."""
    assert apply_change(project.root, change) == []
    project.write("src/calc.py", CODE + "\n\nZERO = 0\n")
    project.commit("M1: the sum")


def session_of_m1(flow: str, folder: Path) -> list[str]:
    """Add the test of M1 to `tests/test_calc.py`, and give the names that the file must have.

    `lane`: at the end. `apart`: at the top, below the import.
    """
    if flow == "lane":
        write(folder, "tests/test_calc.py", with_test(CALC_TEST, "test_one", 1))
        return ["test_add", "test_one", "test_two"]
    top = "from calc import add\n\n\ndef test_one() -> None:\n    assert add(0, 1) == 1\n\n"
    write(folder, "tests/test_calc.py", CALC_TEST.replace("from calc import add\n\n", top, 1))
    return ["test_one", "test_add", "test_two"]


@pytest.mark.parametrize("flow", ["lane", "apart"])
def test_test_002_two_milestones_change_one_test_file(flow: str, project: Project) -> None:
    # EX-043: M1 and M2 each add a test to `tests/test_calc.py`. After the build lane applies the
    # two changes, the file has the test of the commit and the two new tests, each one time.
    # `lane`: the folder of M2 has the test of M1 (LANE-006), and M2 adds its test at the end.
    # `apart`: the two folders come from the same commit; M1 adds a test at the top, M2 at the end.
    commit = project.git("rev-parse", "HEAD")
    first = project.folder(commit, [])
    expected = session_of_m1(flow, first)
    one = read_change(first, 1, commit)
    second = project.folder(commit, [one] if flow == "lane" else [])
    text = read_test_file(second)
    assert ("test_one" in names_of_tests(text)) == (flow == "lane"), text
    write(second, "tests/test_calc.py", with_test(text, "test_two", 2))
    two = read_change(second, 2, commit)
    build_first(project, one)

    assert apply_change(project.root, two) == []

    joined = read_test_file(project.root)
    assert not [mark for mark in CONFLICT_MARKS if mark in joined.encode("utf-8")], joined
    assert names_of_tests(joined) == expected, joined


def session_of_m1_with_changes(folder: Path) -> dict[str, str]:
    """Change a line of a test, change a second test, and add a new test; give the three texts."""
    texts = {
        "tests/test_calc.py": CALC_TEST.replace("add(1, 2) == 3", "add(2, 1) == 3"),
        "tests/test_old.py": with_test(OLD_TEST, "test_old_more", 5),
        "tests/test_new.py": "def test_new() -> None:\n    assert 1 == 1\n",
    }
    for name, text in texts.items():
        write(folder, name, text)
    return texts


def session_of_m2_against_m1(folder: Path) -> None:
    """Change the same line, delete the test that M1 changed, and add two new tests.

    `test_new.py` has another text than in M1, and `test_two.py` is only in M2.
    """
    write(folder, "tests/test_calc.py", CALC_TEST.replace("add(1, 2) == 3", "add(1, 2) == 3.0"))
    (folder / "tests" / "test_old.py").unlink()
    write(folder, "tests/test_new.py", "def test_new() -> None:\n    assert 2 == 2\n")
    write(folder, "tests/test_two.py", "def test_two() -> None:\n    assert 2 == 2\n")


def test_test_002_changes_that_do_not_join_are_named(project: Project) -> None:
    # The two folders come from the same commit, and the change of M1 is in the project when the
    # change of M2 comes. Three files of M2 do not join: apply_change names each one, and the
    # project keeps its text with no conflict marks. `test_two.py` is only in M2, so it joins and it
    # is not named.
    commit = project.git("rev-parse", "HEAD")
    first = project.folder(commit, [])
    m1_texts = session_of_m1_with_changes(first)
    one = read_change(first, 1, commit)
    second = project.folder(commit, [])
    session_of_m2_against_m1(second)
    two = read_change(second, 2, commit)
    build_first(project, one)

    named = apply_change(project.root, two)

    assert sorted(named) == ["tests/test_calc.py", "tests/test_new.py", "tests/test_old.py"]
    files = files_below(project.root)
    assert {name: files.get(name) for name in m1_texts} == encoded(m1_texts)
    marked = [name for name, data in files.items() if any(m in data for m in CONFLICT_MARKS)]
    assert marked == [], marked
