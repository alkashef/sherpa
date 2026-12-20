"""The folder of a test session, the change that it gives, and its check: sherpa/new_tests.py.

TEST-003 (EX-044) and TEST-004 (EX-045), by point 23 and DEC-078 (M15), are at the end of the file,
with a sample project of tests/helpers.py whose test tool is tests/sample_runner.py.

TEST-001 (EX-042) and TEST-002 (EX-043), by points 20 and 22, DEC-011 and DEC-073. A sample project
is a real git repository with a spec, a design with the rows `test-files` (`tests/*.py`) and
`locked-files` (`pytest.ini`), a plan, code in `src/` and `web/`, tests and the shipped scripts. A
test plays the test session: it changes the files of the folder, as a session does. It plays the
build lane too: it applies the change to the project and commits.

The folder of a session goes below the temporary folder of the system (DEC-073). Each test puts that
folder below `tmp_path`, and it removes each folder that `make_folder` made elsewhere.
"""

import ast
import json
import os
import re
import shutil
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import check
import pytest
from helpers import (
    ASSETS,
    IDENTITY,
    SHIPPED,
    TOOLS_HEADER,
    CheckProject,
    git_path,
    make_runner_project,
    run,
    runner_rows,
)

from sherpa import mutants, new_tests
from sherpa.documents import Milestone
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
M2_ONLY = "def test_two() -> None:\n    assert 2 == 2\n"  # `tests/test_two.py`, only in M2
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
    ".claude/settings.json": '{"hooks": {}}\n',
    ".claude/skills/write-tests/SKILL.md": "# Write tests\n",
    ".claude/skills/write-tests/reference.md": "# More on tests\n",
    ".claude/skills/write-scenarios/SKILL.md": "# Write scenarios\n",
    ".claude/skills/code-review-sherpa/SKILL.md": "# Review\n",  # the role `review`
    ".claude/skills/use-software/SKILL.md": "# Use\n",  # the role `use`
    "CLAUDE.md": "# Rules\n",
    ".gitignore": ".claude/logs/\n__pycache__/\n",
}
TEST_SKILLS = {"write-tests", "write-scenarios"}  # the skills of the role `test`, DEC-074
# The files of Sherpa that a test session needs (DEC-074), besides each file of `scripts/`.
SHERPA_FILES = tuple(
    name
    for name in FILES
    if name == ".claude/settings.json"
    or (name.startswith(".claude/skills/") and Path(name).parts[2] in TEST_SKILLS)
)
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
    check_sherpa_files(project, files)


def check_sherpa_files(project: Project, files: dict[str, bytes]) -> None:
    """Fail if the folder lacks the files of Sherpa that a test session needs (DEC-074).

    These are the settings, each file of `scripts/` and each file of the skills of the role
    `test`, from the commit. A skill of another role is not in the folder.
    """
    for name in SHERPA_FILES:
        assert files.get(name) == FILES[name].encode("utf-8"), name
    scripts = project.git("ls-files", "scripts").splitlines()
    assert "scripts/check.py" in scripts, scripts
    for name in scripts:
        assert files.get(name) == (project.root / name).read_bytes(), name
    skills = {Path(name).parts[2] for name in files if name.startswith(".claude/skills/")}
    assert skills == TEST_SKILLS, skills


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
    write(folder, "tests/test_two.py", M2_ONLY)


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
    assert files.get("tests/test_two.py") == M2_ONLY.encode("utf-8"), "the file that joins"
    marked = [name for name, data in files.items() if any(m in data for m in CONFLICT_MARKS)]
    assert marked == [], marked


def test_test_002_read_change_refuses_a_folder_that_make_folder_did_not_make(
    project: Project, tmp_path: Path
) -> None:
    # DEC-074: the runner keeps the folders that it made in its memory. A copy of a made folder,
    # with a changed test, is not one of them.
    commit = project.git("rev-parse", "HEAD")
    made = project.folder(commit, [])
    copy = tmp_path / "copy"
    shutil.copytree(made, copy)
    write(copy, "tests/test_new.py", OLD_TEST)

    with pytest.raises(ValueError, match=r".+"):
        read_change(copy, 14, commit)


@pytest.mark.parametrize("form", ["absolute", "parent", "inner-parent"])
@pytest.mark.parametrize("new", [b"def test_out() -> None:\n    assert True\n", None])
def test_test_002_apply_change_refuses_a_path_out_of_the_root(
    form: str, new: bytes | None, project: Project, tmp_path: Path
) -> None:
    # DEC-074: a path that is absolute or leads out of the root is refused before any file changes:
    # the good file before it in the change is not written, and the file outside keeps its bytes.
    commit = project.git("rev-parse", "HEAD")
    outside = tmp_path / "outside.py"
    outside.write_bytes(OLD_TEST.encode("utf-8"))
    bad = {
        "absolute": outside.as_posix(),
        "parent": "../outside.py",
        "inner-parent": "tests/../../outside.py",
    }[form]
    files: dict[str, bytes | None] = {"tests/test_new.py": OLD_TEST.encode("utf-8"), bad: new}
    change = ChangedTests(milestone=14, base=commit, files=files)
    before = project.state()

    with pytest.raises(ValueError, match=r".+"):
        apply_change(project.root, change)

    assert project.state() == before, "a refused change changed the project"
    assert outside.read_bytes() == OLD_TEST.encode("utf-8")


@pytest.mark.parametrize("files", ["no row", "no files"])
def test_test_002_make_folder_refuses_a_design_with_no_test_files(
    files: str, project: Project
) -> None:
    # DEC-074: with no row `test-files` that has files, a session would have no file to write.
    rows = [row for row in TOOL_ROWS if row[0] != "test-files"]
    if files == "no files":
        rows.append(("test-files", "not applicable: a list of files", "", ""))
    lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    project.write(
        "docs/design.md", f"# Design\n\n### 2.5 Tools\n\n{TOOLS_HEADER}{lines}\n## 3. Data\n"
    )
    commit = project.commit("A design with no test files")

    with pytest.raises(ValueError, match=r".+"):
        make_folder(project.root, commit, [])


def test_test_001_folder_has_no_link_and_no_submodule(project: Project) -> None:
    # DEC-074: a link in `tests/` (to the code) and a submodule in `scripts/` are in the commit.
    # `make_folder` copies neither of them: no file, no link and no folder by their names.
    start = project.git("rev-parse", "HEAD")
    target = project.root / "link-target.txt"
    target.write_bytes(b"../src/calc.py")
    blob = project.git("hash-object", "-w", str(target))
    target.unlink()
    project.git("update-index", "--add", "--cacheinfo", f"120000,{blob},tests/link.py")
    project.git("update-index", "--add", "--cacheinfo", f"160000,{start},scripts/vendor")
    project.git("commit", "-m", "A link and a submodule")
    commit = project.git("rev-parse", "HEAD")
    assert "120000" in project.git("ls-tree", commit, "tests/link.py")
    assert "160000" in project.git("ls-tree", commit, "scripts/vendor")

    folder = project.folder(commit, [])

    for name in ("tests/link.py", "scripts/vendor"):
        assert not os.path.lexists(folder / name), name
    assert files_below(folder).get("tests/test_calc.py") == CALC_TEST.encode("utf-8")
    check_no_link(project, folder)


def test_test_002_a_folder_in_the_root_does_not_join(project: Project) -> None:
    # DEC-074: the root has a folder where the change has a new test file. The path does not join:
    # apply_change names it, and the folder of the root stays as it was.
    commit = project.git("rev-parse", "HEAD")
    write(project.root, "tests/test_new.py/keep.txt", "a folder of the root\n")
    files: dict[str, bytes | None] = {"tests/test_new.py": OLD_TEST.encode("utf-8")}
    change = ChangedTests(milestone=14, base=commit, files=files)

    named = apply_change(project.root, change)

    assert named == ["tests/test_new.py"]
    assert (project.root / "tests" / "test_new.py").is_dir()
    keep = project.root / "tests" / "test_new.py" / "keep.txt"
    assert keep.read_bytes() == b"a folder of the root\n"


def commit_a_cmd_test(project: Project) -> tuple[str, bytes]:
    """Commit the shipped `.gitattributes` and a test file `tests/run.cmd`, which `tests/*` selects.

    Give the commit and the file in the project, as a checkout writes it. Fail if the shipped
    `.gitattributes` does not give the file other line ends in the project than in the commit.
    """
    attributes = ASSETS / ".gitattributes"
    assert attributes.is_file(), attributes
    shutil.copyfile(attributes, project.root / ".gitattributes")
    rows = [("test-files", "not applicable: a list of files", "tests/*", ""), TOOL_ROWS[1]]
    lines = "".join(f"| {' | '.join(row)} |\n" for row in rows)
    project.write(
        "docs/design.md", f"# Design\n\n### 2.5 Tools\n\n{TOOLS_HEADER}{lines}\n## 3. Data\n"
    )
    project.write("tests/run.cmd", "@echo off\r\necho one\r\n")
    commit = project.commit("A test file of cmd")
    (project.root / "tests" / "run.cmd").unlink()
    project.git("checkout", "--", "tests/run.cmd")  # the checkout form of the file
    checkout = (project.root / "tests" / "run.cmd").read_bytes()
    committed = int(project.git("cat-file", "-s", f"{commit}:tests/run.cmd"))
    assert b"\r\n" in checkout, checkout
    assert committed < len(checkout), "the shipped .gitattributes keeps the line ends of a .cmd"
    return commit, checkout


def test_test_002_a_test_file_with_other_line_ends_in_the_project_joins(project: Project) -> None:
    # Under the shipped `.gitattributes`, a `.cmd` file has LF in the commit and CRLF in the
    # project. The folder holds the file as the project has it, so one milestone that changes the
    # file joins: the project gets the new bytes, and apply_change names no file.
    commit, checkout = commit_a_cmd_test(project)

    folder = project.folder(commit, [])

    assert (folder / "tests" / "run.cmd").read_bytes() == checkout
    new = checkout + b"echo two\r\n"
    (folder / "tests" / "run.cmd").write_bytes(new)
    change = read_change(folder, 14, commit)
    assert change.files == {"tests/run.cmd": new}
    assert apply_change(project.root, change) == []
    assert (project.root / "tests" / "run.cmd").read_bytes() == new


# TEST-003 and TEST-004 (M15, DEC-078). The sample project has `src/calc.py` (`add` and `same`),
# its committed tests, and a `unit` command that runs tests/sample_runner.py. The milestone asks for
# CALC-001 and its examples. A new test file names CALC-001 in the name of its test (`calc_001`,
# DEC-004) and the example in a comment. As the build lane does, the test applies the change to the
# project (not committed), and then it checks the change.


@pytest.fixture
def calc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CheckProject:
    """A committed sample project with a calculator, its tests and the test tool of M15."""
    use_temp_and_git(tmp_path, monkeypatch)
    project, _ = make_runner_project(tmp_path)
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "PATH"):
        monkeypatch.setenv(name, project.env[name])
    return project


def calc_milestone(
    requirements: tuple[str, ...] = ("CALC-001",),
    examples: tuple[str, ...] = ("EX-001",),
    human_test: tuple[str, ...] = (),
) -> Milestone:
    """Give the milestone of the sum, with these IDs and this human test."""
    return Milestone(
        id=15,
        title="Sum",
        model="opus",
        effort="high",
        requirements=requirements,
        examples=examples,
        module="src/calc.py",
        depends_on=(),
        build=("Give the sum of two numbers.",),
        human_test=human_test,
        fixes=(),
        stays="",
    )


def calc_state(project: CheckProject) -> tuple[dict[str, bytes], str, str, str]:
    """Give the files that git does not ignore, the status, the refs and the worktrees."""
    names = project.git("ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    return (
        {name: (project.root / name).read_bytes() for name in names},
        project.git("status", "--porcelain", "--untracked-files=all"),
        project.git("for-each-ref"),
        project.git("worktree", "list", "--porcelain"),
    )


def check_change(project: CheckProject, milestone: Milestone, texts: dict[str, str]) -> list[str]:
    """Apply a change with these test files to the project, as the build lane does, and check it.

    Give the problems. Fail if the check changed a file, a branch or a worktree of the project: a
    mutant is never in the project.
    """
    commit = project.git("rev-parse", "HEAD")
    files: dict[str, bytes | None] = {name: text.encode("utf-8") for name, text in texts.items()}
    change = ChangedTests(milestone=milestone.id, base=commit, files=files)
    assert apply_change(project.root, change) == []
    before = calc_state(project)
    problems = new_tests.change_problems(project.root, milestone, change)
    assert calc_state(project) == before, "the check changed the project"
    assert isinstance(problems, list), problems
    return problems


# New tests of `add`, which exists: they pass at once.
PASSING = {
    "weak": "from calc import add\n\n\ndef test_calc_001_weak() -> None:\n"
    "    # EX-001: the sum of 1 and 2.\n    add(1, 2)\n",
    "strong": "from calc import add\n\n\ndef test_calc_001_strong() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n",
}


@pytest.mark.parametrize("strength", list(PASSING))
def test_test_003_passing_test_with_no_killed_mutant_is_a_problem(
    strength: str, calc: CheckProject
) -> None:
    # Point 23: a test of a behavior that exists passes at once, so it counts only if it fails on a
    # mutant of the lines that it runs. `weak` asserts nothing, so it passes on `return a - b`: a
    # problem names it. The older `test_add` of the project kills that mutant, but it is not a new
    # test. `strong` kills the mutant: no problem.
    name = f"test_calc_001_{strength}"

    problems = check_change(calc, calc_milestone(), {f"tests/{name}.py": PASSING[strength]})

    if strength == "strong":
        assert problems == []
    else:
        assert problems != [], "a test that kills no mutant counts"
        assert [problem for problem in problems if name not in problem] == [], problems


# A test file of the project with an older test that asserts nothing: it kills no mutant.
OLDER_WEAK = "from calc import add\n\n\ndef test_older_weak() -> None:\n    add(2, 2)\n"


@pytest.mark.parametrize("strength", list(PASSING))
def test_test_003_older_test_of_a_changed_file_is_not_a_new_test(
    strength: str, calc: CheckProject
) -> None:
    # Point 23: only a new test must kill a mutant. The change adds a test to a file of the project
    # whose older `test_older_weak` kills no mutant and does not change. The session may not change
    # that test, so no problem names it. `weak`: the new test kills no mutant, and a problem names
    # it. `strong`: no problem.
    calc.write("tests/test_older.py", OLDER_WEAK)
    calc.commit("An older weak test")
    name = f"test_calc_001_{strength}"
    new_test = PASSING[strength].split("\n\n\n", 1)[1]
    texts = {"tests/test_older.py": f"{OLDER_WEAK}\n\n{new_test}"}

    problems = check_change(calc, calc_milestone(), texts)

    assert [problem for problem in problems if "test_older_weak" in problem] == [], problems
    if strength == "strong":
        assert problems == []
    else:
        assert problems != [], "a new test that kills no mutant counts"
        assert [problem for problem in problems if name not in problem] == [], problems


# Two new files with a test of the same name: the one of `a` kills the mutant of `return a + b`,
# the one of `b` asserts nothing.
SAME_NAME = {
    "tests/test_calc_001_a.py": "from calc import add\n\n\ndef test_calc_001_sum() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n",
    "tests/test_calc_001_b.py": "from calc import add\n\n\ndef test_calc_001_sum() -> None:\n"
    "    # EX-001: the sum of 1 and 2.\n    add(1, 2)\n",
}


def test_test_003_tests_of_one_name_in_two_files_are_two_tests(calc: CheckProject) -> None:
    # Point 23: a test is its file and its name. The test of `b` kills no mutant, and the test of
    # the same name in `a` does not hide it: a problem names the test of `b`, and none names `a`.
    problems = check_change(calc, calc_milestone(), SAME_NAME)

    assert problems != [], "the test of `b` kills no mutant, and no problem names it"
    assert [p for p in problems if "test_calc_001_b" not in p] == [], problems
    assert [p for p in problems if "test_calc_001_a" in p] == [], problems


def commit_lf(project: CheckProject, name: str, text: str) -> None:
    """Commit a test file with LF line ends, as `check_change` writes the change."""
    project.write(name, "").write_bytes(text.encode("utf-8"))  # `write` gives CRLF on Windows
    project.commit(f"The test file {name}")


# One new file with a test of the same name in two classes: the one of `TestStrong` kills the
# mutant of `return a + b`, the one of `TestWeak` asserts nothing.
TWO_CLASSES = (
    "from calc import add\n\n\n"
    "class TestStrong:\n    def test_calc_001_sum(self) -> None:\n"
    "        # EX-001: the sum of 1 and 2 is 3.\n        assert add(1, 2) == 3\n\n\n"
    "class TestWeak:\n    def test_calc_001_sum(self) -> None:\n"
    "        # EX-001: the sum of 1 and 2.\n        add(1, 2)\n"
)


def test_test_003_tests_of_one_name_in_two_classes_are_two_tests(calc: CheckProject) -> None:
    # Review of M15 (DEC-083, rule 1): a test is its file, the class of its report and its name.
    # The test of `TestWeak` kills no mutant, and the test of the same name in `TestStrong` does not
    # hide it: a problem names `TestWeak`, and none names `TestStrong`.
    texts = {"tests/test_calc_001_classes.py": TWO_CLASSES}

    problems = check_change(calc, calc_milestone(), texts)

    assert problems != [], "the test of `TestWeak` kills no mutant, and no problem names it"
    assert [p for p in problems if "TestWeak" not in p] == [], problems
    assert [p for p in problems if "TestStrong" in p] == [], problems


# A committed file with a test of the same name in two classes, and one more test in the first.
FIRST_AND_SECOND = (
    "from calc import add\n\n\n"
    "class TestFirst:\n    def test_calc_001_sum(self) -> None:\n"
    "        # EX-001: the sum of 1 and 2 is 3.\n        assert add(1, 2) == 3\n\n"
    "    def test_calc_001_more(self) -> None:\n"
    "        # EX-001: the sum of 2 and 2 is 4.\n        assert add(2, 2) == 4\n\n\n"
    "class TestSecond:\n    def test_calc_001_sum(self) -> None:\n"
    "        # EX-001: the sum of 1 and 2 is 3.\n        assert add(1, 2) == 3\n"
)


def test_test_003_changed_test_of_one_name_in_two_classes_is_a_new_test(
    calc: CheckProject,
) -> None:
    # Review of M15 (DEC-083, rule 1): the change makes the test of `TestSecond` assert nothing. Its
    # name is in `TestFirst` too, with lines that did not change, but it is a new test: a problem
    # names `TestSecond`, and none names `TestFirst`.
    commit_lf(calc, "tests/test_calc_001_pairs.py", FIRST_AND_SECOND)
    head, second = FIRST_AND_SECOND.split("class TestSecond:", 1)
    changed = second.replace("assert add(1, 2) == 3", "add(1, 2)")
    assert changed != second
    texts = {"tests/test_calc_001_pairs.py": f"{head}class TestSecond:{changed}"}

    problems = check_change(calc, calc_milestone(), texts)

    assert problems != [], "the changed test of `TestSecond` kills no mutant, and no problem"
    assert [p for p in problems if "TestSecond" not in p] == [], problems
    assert [p for p in problems if "TestFirst" in p] == [], problems


# A committed file with two decorators that give back their argument, an older strong test, and an
# older weak test with a decorator directly above it.
DECORATED = (
    "from calc import add\n\n\n"
    "def keep(test: object) -> object:\n    return test\n\n\n"
    "def also(test: object) -> object:\n    return test\n\n\n"
    "def test_older_strong() -> None:\n    assert add(2, 2) == 4\n\n\n"
    "@keep\ndef test_older_weak() -> None:\n    add(2, 2)\n"
)


def test_test_003_change_of_only_the_decorator_of_a_test_makes_it_a_new_test(
    calc: CheckProject,
) -> None:
    # Review of M15 (DEC-083, rule 2): the lines of a test start after the last blank line above
    # its name, so its decorator is a line of it. The change replaces only `@keep` with `@also`:
    # `test_older_weak` is a new test that kills no mutant, and a problem names it. The test above
    # it did not change: no problem names it. The human test holds the IDs of the milestone.
    commit_lf(calc, "tests/test_decorated.py", DECORATED)
    texts = {"tests/test_decorated.py": DECORATED.replace("@keep\n", "@also\n")}
    assert texts["tests/test_decorated.py"] != DECORATED
    steps = ("Start the calculator, and add 2 and 2 by hand.", "Expected (CALC-001, EX-001): 4.")

    problems = check_change(calc, calc_milestone(human_test=steps), texts)

    assert problems != [], "the test of the changed decorator kills no mutant, and no problem"
    assert [p for p in problems if "test_older_weak" not in p] == [], problems
    assert [p for p in problems if "test_older_strong" in p] == [], problems


# Two new files, each one a command of its own: the first one by its name runs and kills a mutant
# of `add`, the second one of `same`.
TWO_COMMANDS = {
    "tests/test_calc_001_add.py": "from calc import add\n\n\ndef test_calc_001_add() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n",
    "tests/test_calc_001_same.py": "from calc import same\n\n\ndef test_calc_001_same() -> None:\n"
    "    # EX-001: 2 and 2 are equal.\n    assert same(2, 2)\n",
}


def test_test_003_test_files_of_two_commands_get_the_mutants_of_their_lines(
    calc: CheckProject, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review of M15 (DEC-083, rule 3): with a short command, each test file runs in a command of its
    # own, and each command writes the LCOV report again. The lines of each command count: the
    # lines of `add`, which only the first command runs, get their mutant, and each new test kills
    # one. No problem.
    monkeypatch.setattr(check, "COMMAND_CHARACTERS", 1)

    assert check_change(calc, calc_milestone(), TWO_COMMANDS) == []


BROKEN = (
    "from calc import add\n\n\ndef test_calc_001_broken() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == = 3\n"
)


def test_test_003_error_in_the_test_itself_is_a_problem(calc: CheckProject) -> None:
    # EX-044: a new test has a syntax error. The test command writes no report, and its output has
    # a `SyntaxError`, which the pattern of the row `missing-part` does not find. The problem names
    # the test and the error.
    problems = check_change(calc, calc_milestone(), {"tests/test_calc_001_broken.py": BROKEN})

    named = [p for p in problems if "test_calc_001_broken" in p and "SyntaxError" in p]
    assert named != [], problems


# A new test file whose import raises its own error: the sample tool gives an `error` case with the
# message `KeyError: 'two'`, which the pattern of the row `missing-part` does not find.
OWN_ERROR = (
    "from calc import add\n\nTABLE = {'one': 1}\nTWO = TABLE['two']\n\n\n"
    "def test_calc_001_own() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n"
)
# A new test file of a name that does not exist yet: an `error` case, and the pattern finds its
# message.
MISSING_NAME = (
    "from calc import multiply\n\n\ndef test_calc_001_product() -> None:\n"
    "    # EX-001: the product of 2 and 3.\n    assert multiply(2, 3) == 6\n"
)
# A new test file of a module that does not exist yet: the sample tool stops, as a compiler does,
# and its output has `ModuleNotFoundError`, which the pattern finds.
MISSING_MODULE = (
    "from shapes import area\n\n\ndef test_calc_001_area() -> None:\n"
    "    # EX-001: the area of 2 by 3.\n    assert area(2, 3) == 6\n"
)


def test_test_003_error_is_valid_only_by_its_own_message(calc: CheckProject) -> None:
    # Point 23, DEC-078: an `error` is valid when the pattern finds its message. The output of the
    # run has the message of the missing name of the other file, but the error of
    # `test_calc_001_own` is its own: a problem names the file and its error, and none names the
    # file of the missing name.
    texts = {
        "tests/test_calc_001_own.py": OWN_ERROR,
        "tests/test_calc_001_product.py": MISSING_NAME,
    }

    problems = check_change(calc, calc_milestone(), texts)

    named = [p for p in problems if "test_calc_001_own" in p and "KeyError" in p]
    assert named != [], problems
    assert [p for p in problems if "test_calc_001_product" in p] == [], problems


def test_test_003_run_with_no_report_is_valid_only_for_the_file_of_the_missing_part(
    calc: CheckProject,
) -> None:
    # Point 23, DEC-078: one file has a syntax error, and another imports a module that does not
    # exist yet. The run writes no report, and its output has the two errors. The missing module
    # does not make the syntax error valid: a problem names the broken test and `SyntaxError`, and
    # none names the file of the missing module.
    texts = {
        "tests/test_calc_001_broken.py": BROKEN,
        "tests/test_calc_001_area.py": MISSING_MODULE,
    }

    problems = check_change(calc, calc_milestone(), texts)

    named = [p for p in problems if "test_calc_001_broken" in p and "SyntaxError" in p]
    assert named != [], problems
    assert [p for p in problems if "test_calc_001_area" in p] == [], problems


# New tests that fail for a valid reason: a module or a name that does not exist yet (the pattern of
# the row `missing-part` finds the message, or the output of a run with no report), or a wrong
# result.
VALID_FAILURES = {
    "module": MISSING_MODULE,
    "name": MISSING_NAME,
    "wrong result": "from calc import same\n\n\ndef test_calc_001_same() -> None:\n"
    "    # EX-001: 2 and 3 are not equal.\n    assert same(2, 3)\n",
}


@pytest.mark.parametrize("reason", list(VALID_FAILURES))
def test_test_003_message_of_a_missing_part_is_a_valid_failure(
    reason: str, calc: CheckProject
) -> None:
    # Point 23: a new test fails for a valid reason, so it needs no mutant, and no problem names it.
    texts = {"tests/test_calc_001_new.py": VALID_FAILURES[reason]}

    assert check_change(calc, calc_milestone(), texts) == []


def use_tools(project: CheckProject, watch: Path | None, options: tuple[str, ...]) -> Path:
    """Commit a Tools table whose `unit` command gets these options, and give its log folder."""
    log = project.root.parent / "options.log.d"
    project.write_tools(runner_rows(project, log, watch, options))
    project.commit("The unit command with options")
    return log


def test_test_003_collection_error_of_pytest_is_valid_by_the_text_of_its_element(
    calc: CheckProject,
) -> None:
    # Review of M15: pytest gives a test file that does not import as a collection error, with the
    # class `""`, the dotted path of the file as its name (`tests.test_calc_001_area`), and
    # `<error message="collection failure">`. The `ModuleNotFoundError` is only in the text of the
    # element, and the output has no detail. The pattern of `missing-part` finds the text: the file
    # of the missing module is valid. The file whose import raises its own `KeyError` is not: a
    # problem names it and its error.
    use_tools(calc, None, ("--pytest",))
    texts = {
        "tests/test_calc_001_area.py": MISSING_MODULE,
        "tests/test_calc_001_own.py": OWN_ERROR,
    }

    problems = check_change(calc, calc_milestone(), texts)

    named = [p for p in problems if "test_calc_001_own" in p and "KeyError" in p]
    assert named != [], problems
    assert [p for p in problems if "test_calc_001_area" in p] == [], problems


@pytest.mark.parametrize("strength", list(PASSING))
def test_test_003_case_name_that_no_test_file_holds_is_not_a_missing_report(
    strength: str, calc: CheckProject
) -> None:
    # Review of M15 (DEC-083, rule 4): the test tool reports titles: the class `suite`, and the name
    # of a test with spaces (`test calc 001 weak`). No file and no text of a test file has the name
    # of a case, so no test file gets the problem that it wrote no report. `strong` kills the
    # mutant: no problem. `weak` kills no mutant: a problem names its case.
    use_tools(calc, None, ("--titles",))
    name = f"test_calc_001_{strength}"

    problems = check_change(calc, calc_milestone(), {f"tests/{name}.py": PASSING[strength]})

    if strength == "strong":
        assert problems == []
    else:
        case = name.replace("_", " ")
        assert problems != [], "a test that kills no mutant counts"
        assert [problem for problem in problems if case not in problem] == [], problems


# A new test with an error of its own in its body: pytest gives the `NameError` as `failed`.
TYPO = (
    "from calc import add\n\n\ndef test_calc_001_typo() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == totl\n"
)


def test_test_003_failure_that_is_not_an_assertion_is_a_problem(calc: CheckProject) -> None:
    # Review of M15: pytest and `node --test` give each exception of a test as `failed`. A `failed`
    # case is a wrong result only when the pattern of the row `wrong-result` (`AssertionError`)
    # finds its message or the text of its element. pytest writes `assert same(2, 3)` as the
    # message of a failed assert, and `AssertionError` only in the text: a wrong result, valid.
    # The `NameError` of `test_calc_001_typo` is not: a problem names the test and its error.
    use_tools(calc, None, ("--pytest",))
    texts = {
        "tests/test_calc_001_same.py": VALID_FAILURES["wrong result"],
        "tests/test_calc_001_typo.py": TYPO,
    }

    problems = check_change(calc, calc_milestone(), texts)

    named = [p for p in problems if "test_calc_001_typo" in p and "NameError" in p]
    assert named != [], problems
    assert [p for p in problems if "test_calc_001_same" in p] == [], problems


# A file of the code with one line that gets a mutant: `case -1:` gives `case +1:`, which does not
# compile. No docstring holds a sign of a mutant.
SIGN = (
    '"""The sign of a number."""\n\n\n'
    "def sign(a: int) -> str:\n"
    '    """Give the name of the sign of the number."""\n'
    "    match a:\n"
    "        case -1:\n"
    '            return "minus"\n'
    '    return "other"\n'
)
# Two new tests that load the code in their body. The weak one only calls `sign(-1)`, so the only
# mutant of its lines makes its import raise a `SyntaxError`. The strong one kills `return a - b`.
LAZY_TESTS = {
    "tests/test_calc_001_lazy_weak.py": "def test_calc_001_lazy_weak() -> None:\n"
    "    # EX-001: the sign of minus one.\n    from sign import sign\n\n    sign(-1)\n",
    "tests/test_calc_001_lazy_strong.py": "def test_calc_001_lazy_strong() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    from calc import add\n\n"
    "    assert add(1, 2) == 3\n",
}


def test_test_003_mutant_that_does_not_compile_kills_no_test(calc: CheckProject) -> None:
    # M31, TEST-003 and MUT-001: the test tool gives each exception of a test as a failed test.
    # The only mutant of the lines of the weak test does not compile, so its test fails with a
    # `SyntaxError` and no wrong result. Such a mutant does not count, and it kills no test: the
    # weak test kills no mutant, and a problem names its file. The strong test kills one.
    sign = calc.write("src/sign.py", "")
    sign.write_bytes(SIGN.encode("utf-8"))  # LF bytes: `write` gives CRLF on Windows
    calc.commit("The sign of a number")
    use_tools(calc, None, ("--pytest",))
    lines = range(1, len(SIGN.splitlines()) + 1)
    found = mutants.make_mutants(calc.root, {"src/sign.py": list(lines)})
    assert [mutant.new for mutant in found] == ["        case +1:"], found

    problems = check_change(calc, calc_milestone(), LAZY_TESTS)

    assert problems != [], "a mutant that does not compile killed the weak test"
    weak, strong = "tests/test_calc_001_lazy_weak.py", "tests/test_calc_001_lazy_strong.py"
    assert [p for p in problems if weak not in p] == [], problems
    assert [p for p in problems if strong in p] == [], problems


def test_test_003_with_no_row_wrong_result_broken_mutant_kills_no_test(
    calc: CheckProject,
) -> None:
    # Review of M31, TEST-003 and MUT-001: as the test above, but the Tools table has no row
    # `wrong-result`. The test tool gives each exception of a test as a failed test. The only
    # mutant of the lines of the weak test (`case +1:`) does not compile: the LCOV report of its run
    # has no line of `src/sign.py`, so its `SyntaxError` kills no test, also with no pattern. The
    # weak test kills no mutant, and a problem names its file. The strong test kills one.
    sign = calc.write("src/sign.py", "")
    sign.write_bytes(SIGN.encode("utf-8"))  # LF bytes: `write` gives CRLF on Windows
    calc.commit("The sign of a number")
    rows = [
        row
        for row in runner_rows(calc, calc.root.parent / "options.log.d", None, ("--pytest",))
        if row[0] != "wrong-result"
    ]
    calc.write_tools(rows)
    calc.commit("The unit command with options, and no row wrong-result")
    assert "wrong-result" not in (calc.root / "docs" / "design.md").read_text("utf-8")
    lines = range(1, len(SIGN.splitlines()) + 1)
    found = mutants.make_mutants(calc.root, {"src/sign.py": list(lines)})
    assert [mutant.new for mutant in found] == ["        case +1:"], found

    problems = check_change(calc, calc_milestone(), LAZY_TESTS)

    assert problems != [], "with no row wrong-result, a broken mutant killed the weak test"
    weak, strong = "tests/test_calc_001_lazy_weak.py", "tests/test_calc_001_lazy_strong.py"
    assert [p for p in problems if weak not in p] == [], problems
    assert [p for p in problems if strong in p] == [], problems


# A file of the code with one line that gets a mutant: `if place < len(items):` gives
# `if place >= len(items):`, which compiles. No docstring holds a sign of a mutant.
ITEM = (
    '"""The item of a list at a place."""\n\n\n'
    "def item(items: list[str], place: int) -> str:\n"
    '    """Give the item at the place, else the empty text."""\n'
    "    if place < len(items):\n"
    "        return items[place]\n"
    '    return ""\n'
)
# A new test that passes at once. On the mutant, the code raises an `IndexError`: no assertion.
RAISES = {
    "tests/test_calc_001_item.py": "from item import item\n\n\ndef test_calc_001_item() -> None:\n"
    '    # EX-001: a list with no item gives the empty text.\n    assert item([], 0) == ""\n',
}


def test_test_003_mutant_that_makes_the_code_raise_kills_the_test(calc: CheckProject) -> None:
    # Review of M31, TEST-003: a test is refused only when it passes on each mutant. The test tool
    # gives each exception of a test as a failed test, and the row `wrong-result` finds
    # `AssertionError`. The only mutant of the lines of the new test compiles, and it makes the code
    # raise an `IndexError`, with no `AssertionError` in the message or the text. The test fails on
    # that mutant, so it counts: no problem. A mutant that does not compile still kills no test
    # (`test_test_003_mutant_that_does_not_compile_kills_no_test`).
    calc.write("src/item.py", "").write_bytes(ITEM.encode("utf-8"))  # LF bytes, not CRLF
    calc.commit("The item of a list")
    use_tools(calc, None, ("--pytest",))
    lines = range(1, len(ITEM.splitlines()) + 1)
    found = mutants.make_mutants(calc.root, {"src/item.py": list(lines)})
    assert [mutant.new for mutant in found] == ["    if place >= len(items):"], found

    assert check_change(calc, calc_milestone(), RAISES) == []


@pytest.mark.parametrize("strength", list(PASSING))
def test_test_003_empty_failure_element_kills_by_the_output_of_its_file(
    strength: str, calc: CheckProject
) -> None:
    # Review of M31, TEST-003 and DEC-082 (2): the test tool writes each failed test as an empty
    # `<failure/>`, with no message and no text, and the message only in its line of the output.
    # A new test with a wrong result is valid by the part of the output of its file, so the
    # `strong` test that fails on the mutant `return a - b` with an `AssertionError` in that part
    # kills it too: no problem. `weak` kills no mutant: a problem names it.
    use_tools(calc, None, ("--bare",))
    name = f"test_calc_001_{strength}"
    texts = {
        f"tests/{name}.py": PASSING[strength],
        "tests/test_calc_001_same.py": VALID_FAILURES["wrong result"],
    }

    problems = check_change(calc, calc_milestone(), texts)

    if strength == "strong":
        assert problems == []
    else:
        assert problems != [], "a test that kills no mutant counts"
        assert [problem for problem in problems if name not in problem] == [], problems


# A dependency of the project in a top folder that the ignore rules exclude (DEC-081, (4)).
DEPENDENCY = "def double(a: int) -> int:\n    return a + a\n"
DOUBLE = (
    "from dep import double\n\n\ndef test_calc_001_double() -> None:\n"
    "    # EX-001: the double of 2 is 4.\n    assert double(2) == 4\n"
)


def test_test_003_lcov_path_into_a_linked_folder_gets_no_mutant(calc: CheckProject) -> None:
    # Review of M15: the worktree of the check has a link to the ignored folder `vendor/` of the
    # root (DEC-081, (4)). The new test runs only `vendor/dep.py`, so the LCOV report gives the
    # relative path `vendor/dep.py`. Through the link, that file is the file of the root: it gets no
    # mutant, and no call of the test tool sees a changed file of the root. The new test then kills
    # no mutant, and a problem names it.
    calc.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\nvendor/\n")
    dependency = calc.write("vendor/dep.py", "")
    dependency.write_bytes(DEPENDENCY.encode("utf-8"))  # LF bytes: `write` gives CRLF on Windows
    log = use_tools(calc, dependency, ("--lib", "vendor"))

    problems = check_change(calc, calc_milestone(), {"tests/test_calc_001_double.py": DOUBLE})

    entries = sorted(log.glob("*.json"), key=lambda path: path.name)
    seen = [json.loads(path.read_text("utf-8"))["watched"] for path in entries]
    assert seen != [], "the test command did not run"
    assert [text for text in seen if text != DEPENDENCY] == [], "a mutant reached the root"
    assert dependency.read_bytes() == DEPENDENCY.encode("utf-8")
    assert problems != [], "a test that kills no mutant counts"
    assert [p for p in problems if "test_calc_001_double" not in p] == [], problems


# A module of tests and a folder of tests with the same name (M32). The dotted path of the module,
# `tests.test_calc_001_sum`, starts the class of the report of the file in the folder,
# `tests.test_calc_001_sum.test_inner`.
SUM_MODULE = "tests/test_calc_001_sum.py"
SUM_INNER = "tests/test_calc_001_sum/test_inner.py"
MODULE_TEST = (
    "from calc import add\n\n\ndef test_calc_001_sum() -> None:\n"
    "    # EX-001: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n"
)
INNER_TESTS = {
    "strong": "from calc import same\n\n\ndef test_calc_001_inner() -> None:\n"
    "    # EX-001: 2 and 2 are equal.\n    assert same(2, 2)\n",
    "weak": "from calc import same\n\n\ndef test_calc_001_inner() -> None:\n"
    "    # EX-001: 2 and 2.\n    same(2, 2)\n",
}


def use_nested_test_files(project: CheckProject) -> None:
    """Commit the Tools table of `runner_rows`, whose test files are also in folders below `tests/`.

    The Files of the row `unit` are `src/*.py, tests/**/test_*.py`, and those of the row
    `test-files` are `tests/**/test_*.py`.
    """
    files = {"unit": "src/*.py, tests/**/test_*.py", "test-files": "tests/**/test_*.py"}
    rows = [
        (check_name, command, files.get(check_name, cell), report)
        for check_name, command, cell, report in runner_rows(
            project, project.root.parent / "nested.log.d"
        )
    ]
    assert sorted(name for name, *_ in rows if name in files) == sorted(files), rows
    project.write_tools(rows)
    project.commit("Test files in folders below tests")


@pytest.mark.parametrize("strength", list(INNER_TESTS))
def test_test_003_case_goes_to_the_test_file_with_the_longest_path(
    strength: str, calc: CheckProject
) -> None:
    # M32, TEST-003: the case of the file in the folder has the class
    # `tests.test_calc_001_sum.test_inner`, which the dotted path of the module starts too. The case
    # goes to the file with the longest path that fits: the file in the folder. `strong`: each new
    # test kills a mutant of its lines, and each file has its case: no problem. `weak`: the test in
    # the folder kills no mutant, and each problem names its file.
    use_nested_test_files(calc)
    module_class = SUM_MODULE.removesuffix(".py").replace("/", ".")
    inner_class = SUM_INNER.removesuffix(".py").replace("/", ".")
    assert inner_class.startswith(module_class + "."), (module_class, inner_class)
    texts = {SUM_MODULE: MODULE_TEST, SUM_INNER: INNER_TESTS[strength]}
    assert names_of_tests(MODULE_TEST) != names_of_tests(INNER_TESTS[strength])

    problems = check_change(calc, calc_milestone(), texts)

    if strength == "strong":
        assert problems == []
    else:
        assert problems != [], "the test in the folder kills no mutant, and no problem names it"
        assert [problem for problem in problems if SUM_INNER not in problem] == [], problems
        # DEC-087: the class in the file is the part of the class of the report after the form, here
        # empty, so the problem names the test as `<file>::<name>`, not with a wrong class such as
        # `test_inner`.
        inner_test = f"{SUM_INNER}::test_calc_001_inner"
        assert [problem for problem in problems if inner_test in problem] != [], problems


# A good test of CALC-001 and EX-003, which kills the mutant of `return a + b`.
COVERED = (
    "from calc import add\n\n\ndef test_calc_001_sum() -> None:\n"
    "    # EX-003: the sum of 1 and 2 is 3.\n    assert add(1, 2) == 3\n"
)


def ids_with(missing: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Give the requirements and the examples of a milestone that also asks for the missing ID."""
    if missing.startswith("EX-"):
        return ("CALC-001",), ("EX-003", missing)
    return ("CALC-001", missing), ("EX-003",)


@pytest.mark.parametrize("missing", ["EX-004", "CALC-002"])
def test_test_004_missing_example_is_a_problem(missing: str, calc: CheckProject) -> None:
    # EX-045: `EX-004` is in no test file, and the milestone has no human test: the problem names
    # `EX-004`. A requirement with no test (`CALC-002`) is the same. The good test of CALC-001 and
    # EX-003 gives no problem.
    requirements, examples = ids_with(missing)
    texts = {"tests/test_calc_001_sum.py": COVERED}

    problems = check_change(calc, calc_milestone(requirements, examples), texts)

    assert problems != [], f"{missing} has no test, and no problem names it"
    assert [problem for problem in problems if missing not in problem] == [], problems


@pytest.mark.parametrize("missing", ["EX-004", "CALC-002"])
def test_test_004_human_test_covers_its_id(missing: str, calc: CheckProject) -> None:
    # Point 23: an ID that is in no test file, but in the human test of the milestone, has its test.
    requirements, examples = ids_with(missing)
    steps = ("Start the calculator, and add 1 and 2 by hand.", f"Expected ({missing}): 3.")
    milestone = calc_milestone(requirements, examples, steps)

    assert check_change(calc, milestone, {"tests/test_calc_001_sum.py": COVERED}) == []


LANGUAGE_WORDS = ("pytest", "ruff", "mypy", "npm", "eslint", "tsc", "playwright", "conda")


def test_nfr_001_new_tests_and_reports_name_no_tool_of_a_language() -> None:
    # NFR-001: the two shipped modules that M15 changes name no tool of a language. Their entries
    # stay in NOT_YET (tests/helpers.py) until M26, so this test reads the files itself.
    found: dict[str, list[str]] = {}
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    for name in ("new_tests.py", "reports.py"):
        path = SHIPPED / "sherpa" / name
        assert path.is_file(), path
        text = path.read_bytes().decode("utf-8", errors="replace")
        named = sorted({match.group(1).lower() for match in pattern.finditer(text)})
        if named:
            found[name] = named
    assert found == {}
