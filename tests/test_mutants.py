"""The mutants: sherpa/mutants.py and the worktree of sherpa/repository.py (M15).

MUT-001 (EX-046), by points 23 and 31, DEC-005 and DEC-078. A mutant changes one line, and it is
always in a worktree, never in the project. A sample project of tests/helpers.py has a calculator in
`src/`, its tests, and a `unit` command that runs tests/sample_runner.py: a small test tool that
compiles the code first, writes a JUnit XML report and an LCOV report, and logs what each call saw.
"""

import json
import os
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    CALC,
    SAMPLE_RUNNER,
    CheckProject,
    folder_link,
    make_runner_project,
    run,
    runner_rows,
)

from sherpa import mutants
from sherpa.mutants import Mutant, is_killed, make_mutants
from sherpa.repository import worktree


@dataclass
class Sample:
    """A committed sample project, and the log folder of its test tool."""

    project: CheckProject
    log: Path

    def calls(self) -> list[dict[str, Any]]:
        """Give what each call of the test tool saw, in order."""
        if not self.log.is_dir():
            return []
        entries = sorted(self.log.glob("*.json"), key=lambda path: path.name)
        return [json.loads(path.read_text("utf-8")) for path in entries]

    def state(self) -> tuple[dict[str, bytes], str, str, str]:
        """Give the tracked files, the status, the refs and the worktrees of the project."""
        project = self.project
        names = project.git("ls-files").splitlines()
        return (
            {name: (project.root / name).read_bytes() for name in names},
            project.git("status", "--porcelain", "--untracked-files=all"),
            project.git("for-each-ref"),
            project.git("worktree", "list", "--porcelain"),
        )


@pytest.fixture
def sample(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Sample:
    """A committed sample project. The temporary folder of the system is below tmp_path."""
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    for name in ("TMP", "TEMP", "TMPDIR"):
        monkeypatch.setenv(name, str(temp))
    project, log = make_runner_project(tmp_path)
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "PATH"):
        monkeypatch.setenv(name, project.env[name])
    return Sample(project, log)


def line_of(path: Path, text: str) -> int:
    """Give the number of the one line of the file that is equal to the text, from 1."""
    lines = path.read_bytes().decode("utf-8").splitlines()
    assert lines.count(text) == 1, (path, text)
    return lines.index(text) + 1


def check_worktree(root: Path, folder: Path, name: str) -> None:
    """Fail if the worktree is in the project, or its file is not the file of the project."""
    inside, project = folder.resolve(), root.resolve()
    assert folder.is_dir(), folder
    assert not inside.is_relative_to(project), folder
    assert not project.is_relative_to(inside), folder
    assert (folder / name).read_bytes() == (root / name).read_bytes(), name


def check_calls(sample: Sample, folder: Path, name: str, mutant: Mutant) -> None:
    """Fail if a call of the test tool ran outside the worktree, or the project had the mutant.

    The last call ran on the mutant: the file of the worktree had the new line.
    """
    calls = sample.calls()
    assert calls != [], "the test command did not run"
    original = CALC.splitlines()
    for call in calls:
        assert Path(call["cwd"]) == folder.resolve(), "a mutant ran outside the worktree"
        assert call["watched"].splitlines() == original, "the project had the mutant"
    assert mutant.new in calls[-1]["code"][name].splitlines(), "the last call had no mutant"


def check_restored(sample: Sample, folder: Path, name: str) -> None:
    """Fail if the file of the worktree is not the file of the commit, or the worktree changed."""
    root = sample.project.root
    assert (folder / name).read_bytes() == (root / name).read_bytes(), "the mutant stayed"
    assert sample.project.git("-C", str(folder), "status", "--porcelain") == ""


# A case of the first test: the file, the line of the mutant, and the test file that runs it.
CASES = {
    "killed": ("src/calc.py", "    if a == b:", "tests/test_calc.py"),
    "time limit": ("src/slow.py", "DELAY = 0", "tests/test_slow.py"),
}
# The time limit of a mutant in the case `time limit`, and the time of the whole test, in seconds.
# The test tool logs its call when it starts, so the limit leaves time for Python to start on a
# loaded machine (many workers of pytest-xdist). Both are far below the 30 seconds of the mutant.
SHORT_LIMIT = 5.0
TEST_LIMIT = 20.0


@pytest.mark.parametrize("case", list(CASES))
def test_mut_001_file_is_the_same_after_a_mutant(
    case: str, sample: Sample, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-046: the line `if a == b:` gives one mutant, a test kills it, and the project and the file
    # of the worktree do not change. `time limit`: the mutant of `DELAY = 0` makes the test command
    # wait 30 seconds, and the time limit of a mutant stops it. The file comes back all the same.
    root = sample.project.root
    name, text, test = CASES[case]
    if case == "time limit":
        monkeypatch.setattr(mutants, "TIME_LIMIT", SHORT_LIMIT)
    [mutant] = make_mutants(root, {name: [line_of(root / name, text)]})
    before, began = sample.state(), time.monotonic()

    with worktree(root, sample.project.git("rev-parse", "HEAD")) as folder:
        check_worktree(root, folder, name)
        killed = is_killed(folder, mutant, [test])
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, mutant)

    assert time.monotonic() - began < TEST_LIMIT, "the time limit did not stop the test command"
    assert killed is True or case == "time limit"
    assert not os.path.lexists(folder), "the worktree stayed"
    assert sample.state() == before, "the project changed"


DEPENDENCY = "def double(a: int) -> int:\n    return a + a\n"


def test_mut_001_file_in_a_linked_folder_gets_no_mutant(sample: Sample) -> None:
    # Review of M15: the worktree has a link (a junction on Windows) to the ignored folder `vendor/`
    # of the root (DEC-081, (4)). The relative path `vendor/dep.py` of the worktree leads to the
    # file of the root, so it is not below the worktree: `make_mutants` gives it no mutant, and
    # `is_killed` refuses its mutant with `ValueError` before it writes. In the root, where the
    # folder is real, the same line gets its mutant. The file of the root keeps its bytes.
    project = sample.project
    project.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\nvendor/\n")
    dependency = project.write("vendor/dep.py", "")
    dependency.write_bytes(DEPENDENCY.encode("utf-8"))  # LF bytes: `write` gives CRLF on Windows
    commit = project.commit("Ignore the folder of the dependencies")
    lines = {"vendor/dep.py": [line_of(dependency, "    return a + a")]}
    [mutant] = make_mutants(project.root, lines)
    before = sample.state()

    with (
        worktree(project.root, commit) as folder,
        folder_link(folder / "vendor", dependency.parent) as link,
    ):
        assert (link / "dep.py").read_bytes() == DEPENDENCY.encode("utf-8")
        assert make_mutants(folder, lines) == []
        with pytest.raises(ValueError, match=r".+"):
            is_killed(folder, mutant, ["tests/test_calc.py"])

    assert dependency.read_bytes() == DEPENDENCY.encode("utf-8"), "a mutant reached the root"
    assert sample.state() == before, "the project changed"


def test_mut_001_mutant_that_does_not_compile_does_not_count(sample: Sample) -> None:
    # A mutant that does not compile gives a test command with no report: it is not killed, and it
    # does not count (None). The report of the mutant before it is still in the worktree, and it is
    # not a report of this command.
    root = sample.project.root
    name, tests = "src/calc.py", ["tests/test_calc.py"]
    [mutant] = make_mutants(root, {name: [line_of(root / name, "    if a == b:")]})
    broken = replace(mutant, new=mutant.new.replace("!=", "!= ="))
    assert broken.new != mutant.new, mutant
    before = sample.state()

    with worktree(root, sample.project.git("rev-parse", "HEAD")) as folder:
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, broken, tests) is None
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, broken)

    assert sample.state() == before, "the project changed"


# A test that loads the code in its body: a file of the code that does not compile makes the test
# itself raise a `SyntaxError`, and the form of pytest gives it as a failed test.
LAZY = "def test_lazy() -> None:\n    from calc import same\n\n    assert same(2, 2)\n"


def lazy_report(folder: Path, code: str) -> str:
    """Run the test tool in the form of pytest on `LAZY` and this text of `src/calc.py`.

    The folder is a new folder outside the project. Give the text of the JUnit XML report.
    """
    for name, text in (("src/calc.py", code), ("tests/test_lazy.py", LAZY)):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(text.encode("utf-8"))
    places = [str(folder.parent / "lazy.log.d"), "src/calc.py", ".reports/unit.xml", "x.lcov"]
    run([sys.executable, str(SAMPLE_RUNNER), "--pytest", *places, "tests/test_lazy.py"], folder)
    report = folder / ".reports" / "unit.xml"
    assert report.is_file(), "the test tool wrote no report"
    return report.read_text(encoding="utf-8")


def lazy_mutants(
    sample: Sample, wrong_result: bool = True, files: dict[str, str] | None = None
) -> tuple[Mutant, Mutant]:
    """Commit a `unit` command with `--pytest` and the test file `LAZY`, and give two mutants.

    With `wrong_result` False, the Tools table has no row `wrong-result`. `files` are more test
    files to commit, by name. The mutants are those of `if a == b:`: the one of `make_mutants`
    (`!=`), and a broken one (`!= =`). Fail if the test tool does not give the broken one as a
    failed test.
    """
    project, name = sample.project, "src/calc.py"
    rows = runner_rows(project, sample.log, None, ("--pytest",))
    if not wrong_result:
        rows = [row for row in rows if row[0] != "wrong-result"]
        assert len(rows) == len(runner_rows(project, sample.log)) - 1, rows
    project.write_tools(rows)
    project.write("tests/test_lazy.py", LAZY)
    for test, text in (files or {}).items():
        project.write(test, text)
    project.commit("A test that loads the code in its body")
    [mutant] = make_mutants(project.root, {name: [line_of(project.root / name, "    if a == b:")]})
    broken = replace(mutant, new=mutant.new.replace("!=", "!= ="))
    assert broken.new != mutant.new, mutant
    code = CALC.replace(mutant.old, broken.new)
    assert '<failure message="SyntaxError' in lazy_report(project.root.parent / "lazy", code)
    return mutant, broken


def test_mut_001_failure_that_is_not_a_wrong_result_kills_no_mutant(sample: Sample) -> None:
    # M31, MUT-001 (EX-046): the test tool gives each exception of a test as a failed test (the row
    # `unit` has `--pytest`), and the row `wrong-result` finds `AssertionError`. The mutant `!=` of
    # `if a == b:` fails the test with an `AssertionError`: killed. The broken mutant of the same
    # line (`!= =`) does not compile: the import in the body of the test raises a `SyntaxError`,
    # and the test tool gives a failed test with no wrong result. It does not count (None). The
    # project does not change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_lazy.py"]
    mutant, broken = lazy_mutants(sample)
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        assert (folder / "tests" / "test_lazy.py").is_file()
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, broken, tests) is None
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, broken)

    assert sample.state() == before, "the project changed"


# A test file that passes and does not load the code: a broken mutant does not reach it.
OTHER = "def test_other() -> None:\n    assert 1 + 1 == 2\n"


def test_mut_001_failure_that_is_not_a_wrong_result_next_to_a_pass_kills_no_mutant(
    sample: Sample,
) -> None:
    # Review of M31, MUT-001: next to `LAZY`, a test file that passes and does not load the code.
    # The broken mutant (`!= =`) fails `LAZY` with a `SyntaxError`, which is not a wrong result,
    # and `OTHER` passes: the mutant does not count (None). It is not a surviving mutant (False).
    # The mutant `!=` fails `LAZY` with an `AssertionError`: killed.
    project, name = sample.project, "src/calc.py"
    tests = ["tests/test_lazy.py", "tests/test_other.py"]
    mutant, broken = lazy_mutants(sample, files={"tests/test_other.py": OTHER})
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        assert (folder / "tests" / "test_other.py").is_file()
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, broken, tests) is None
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, broken)

    assert sample.state() == before, "the project changed"


def unknown_name(sample: Sample, mutant: Mutant) -> Mutant:
    """Give the mutant `if a == c:` of the line of the mutant: `c` is not a name.

    Fail if the test tool does not fail `LAZY` with a `NameError` and no `AssertionError`.
    """
    unknown = replace(mutant, new=mutant.old.replace("a == b", "a == c"))
    assert unknown.new != mutant.old, mutant
    code = CALC.replace(mutant.old, unknown.new)
    report = lazy_report(sample.project.root.parent / "unknown", code)
    assert '<failure message="NameError' in report
    assert "AssertionError" not in report
    return unknown


def test_mut_001_with_no_row_wrong_result_mutant_that_ran_no_line_does_not_count(
    sample: Sample,
) -> None:
    # Review of M31, MUT-001 (EX-046): with no row `wrong-result`, a failed case kills only when the
    # LCOV report of the run has a line of the file of the mutant that ran. The unit command has
    # `--pytest`, and the row `coverage` names its LCOV report. The mutant `!=` fails `LAZY` with an
    # `AssertionError`, and the mutant `if a == c:` with a `NameError`: a line of `src/calc.py` ran,
    # so both kill (True). The broken mutant (`!= =`) fails `LAZY` with a `SyntaxError` of the
    # import: no line of `src/calc.py` ran, so it does not compile, and it does not count (None).
    # The project does not change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_lazy.py"]
    mutant, broken = lazy_mutants(sample, wrong_result=False)
    unknown = unknown_name(sample, mutant)
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        design = (folder / "docs" / "design.md").read_text("utf-8")
        assert "wrong-result" not in design
        assert "| coverage |" in design
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, unknown, tests) is True
        assert is_killed(folder, broken, tests) is None, "a mutant that ran no line counts"
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, broken)

    assert sample.state() == before, "the project changed"


def test_mut_001_with_no_lcov_report_each_failure_kills(sample: Sample) -> None:
    # Review of M31, MUT-001: with no row `wrong-result`, the Report cell of the row `coverage`
    # names `.reports/other.lcov`, which no command writes. The run leaves no LCOV report, so
    # nothing tells if a mutant compiles, and each failed case kills, as before: the mutant `!=`
    # (an `AssertionError`) and the mutant `if a == c:` (a `NameError`) both kill (True). A run with
    # no LCOV report is not a run in which the file of the mutant did not run. The project does not
    # change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_lazy.py"]
    mutant, _ = lazy_mutants(sample, wrong_result=False)
    unknown = unknown_name(sample, mutant)
    rows = [
        (kind, command, files, ".reports/other.lcov" if kind == "coverage" else report)
        for kind, command, files, report in runner_rows(project, sample.log, None, ("--pytest",))
        if kind != "wrong-result"
    ]
    project.write_tools(rows)
    project.commit("The LCOV report of the row coverage is not written")
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        assert "wrong-result" not in (folder / "docs" / "design.md").read_text("utf-8")
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, unknown, tests) is True, "a run with no LCOV report did not kill"
        assert not (folder / ".reports" / "other.lcov").is_file(), "a command wrote the report"
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, unknown)

    assert sample.state() == before, "the project changed"


def test_mut_001_with_a_pattern_and_no_lcov_report_broken_mutant_does_not_count(
    sample: Sample,
) -> None:
    # Review of M33, MUT-001: the Tools table has the row `wrong-result`, and the Report cell of the
    # row `coverage` names `.reports/other.lcov`, which no command writes. The unit command has
    # `--pytest`. The mutant `!=` fails `LAZY` with an `AssertionError`, which the pattern finds:
    # killed (True). The broken mutant (`!= =`) fails `LAZY` with a `SyntaxError`, which the pattern
    # does not find, and the run leaves no LCOV report to tell that a line ran. A run with no LCOV
    # report is not a run in which a line of the mutant ran: the mutant does not count (None). The
    # project does not change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_lazy.py"]
    mutant, broken = lazy_mutants(sample)
    rows = [
        (kind, command, files, ".reports/other.lcov" if kind == "coverage" else report)
        for kind, command, files, report in runner_rows(project, sample.log, None, ("--pytest",))
    ]
    project.write_tools(rows)
    project.commit("The LCOV report of the row coverage is not written")
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        assert "| wrong-result |" in (folder / "docs" / "design.md").read_text("utf-8")
        assert is_killed(folder, mutant, tests) is True
        assert is_killed(folder, broken, tests) is None, "a run with no LCOV report killed"
        assert not (folder / ".reports" / "other.lcov").is_file(), "a command wrote the report"
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, broken)

    assert sample.state() == before, "the project changed"


def test_mut_001_empty_failure_element_kills_by_the_output(sample: Sample) -> None:
    # Review of M31, MUT-001: the test tool writes each failed test as an empty `<failure/>`, with
    # no message and no text, and the `AssertionError` only in its line of the output (`--bare`).
    # The Tools table has the row `wrong-result` and no row `coverage`. The mutant `!=` of
    # `if a == b:` fails `test_same`, and the pattern of `wrong-result` finds the whole output of
    # the run: killed (True). The project does not change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_calc.py"]
    rows = [
        row for row in runner_rows(project, sample.log, None, ("--bare",)) if row[0] != "coverage"
    ]
    project.write_tools(rows)
    project.commit("Empty failure elements, and no row coverage")
    [mutant] = make_mutants(project.root, {name: [line_of(project.root / name, "    if a == b:")]})
    assert mutant.new == "    if a != b:", mutant
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        design = (folder / "docs" / "design.md").read_text("utf-8")
        assert "wrong-result" in design
        assert "| coverage |" not in design
        assert is_killed(folder, mutant, tests) is True, "the output of the run did not kill"
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, mutant)

    assert sample.state() == before, "the project changed"


def test_mut_001_mutant_that_compiles_and_makes_the_code_raise_is_killed(sample: Sample) -> None:
    # Review of M31, MUT-001 and DEC-085: the row `wrong-result` is in the Tools table, and the
    # unit command has `--pytest`. The mutant `if a == c:` compiles, and `LAZY` fails on it with a
    # `NameError` and no `AssertionError`. The pattern of the row `wrong-result` does not find the
    # failure, so only the line of `src/calc.py` that ran makes the kill (True). The project does
    # not change.
    project, name, tests = sample.project, "src/calc.py", ["tests/test_lazy.py"]
    mutant, _ = lazy_mutants(sample)
    unknown = unknown_name(sample, mutant)
    before = sample.state()

    with worktree(project.root, project.git("rev-parse", "HEAD")) as folder:
        assert "wrong-result" in (folder / "docs" / "design.md").read_text("utf-8")
        assert is_killed(folder, unknown, tests) is True
        check_restored(sample, folder, name)
        check_calls(sample, folder, name, unknown)

    assert sample.state() == before, "the project changed"


# Each line with one sign of a mutant, and the line of its one mutant. The swaps go both ways.
ONE_SIGN = (
    ("if a == b:", "if a != b:"),
    ("if a != b:", "if a == b:"),
    ("if a < b:", "if a >= b:"),
    ("if a >= b:", "if a < b:"),
    ("if a > b:", "if a <= b:"),
    ("if a <= b:", "if a > b:"),
    ("if (a && b) {", "if (a || b) {"),
    ("if (a || b) {", "if (a && b) {"),
    ("ok = a and b", "ok = a or b"),
    ("ok = a or b", "ok = a and b"),
    ("return a + b", "return a - b"),
    ("return a - b", "return a + b"),
    ("let ok = true;", "let ok = false;"),
    ("let ok = false;", "let ok = true;"),
    ("size = 41", "size = 42"),
    ("    count = 0", "    count = 1"),
)
# Lines with no mutant: a comment (also with an indent), a blank line, a line with no sign, and
# names that only hold the text of a word or a number of a mutant (DEC-078).
NO_SIGN = (
    "# a == b",
    "// a == b",
    " * a == b",
    "-- a == b",
    "    // if a < b:",
    "    # return a + 1",
    "",
    "print(name)",
    "order = brand",
    "untrue = falsehood",
    "value_2 = item3",
)
MANY_SIGNS = "return a + b > 10"  # one mutant of the three
MANY_MUTANTS = ("return a - b > 10", "return a + b <= 10", "return a + b > 11")
NOT_ASKED = "limit = 7"  # a line that is not in the lines of the call


def write_sample(root: Path) -> dict[str, int]:
    """Write `src/sample.js` and `src/calc.py` below root, and give the line of each text."""
    texts = [*(old for old, _ in ONE_SIGN), *NO_SIGN, MANY_SIGNS, NOT_ASKED]
    (root / "src").mkdir(parents=True)
    (root / "src" / "sample.js").write_bytes(("\n".join(texts) + "\n").encode("utf-8"))
    (root / "src" / "calc.py").write_bytes(CALC.encode("utf-8"))
    return {text: number for number, text in enumerate(texts, start=1) if text}


def test_mut_001_each_line_gets_one_mutant_or_none(tmp_path: Path) -> None:
    # EX-046 and the plan of M15: a mutant changes one line, with one swap. Each line of the call
    # gets one mutant or none, also when the call names it two times or it has three signs. A
    # comment line gets none. `make_mutants` changes no file.
    numbers = write_sample(tmp_path)
    asked = [number for text, number in numbers.items() if text != NOT_ASKED]
    calc = line_of(tmp_path / "src" / "calc.py", "    if a == b:")
    files = {path: path.read_bytes() for path in (tmp_path / "src").iterdir()}

    found = make_mutants(tmp_path, {"src/sample.js": [*asked, asked[0]], "src/calc.py": [calc]})

    assert {path: path.read_bytes() for path in (tmp_path / "src").iterdir()} == files
    counts = Counter((mutant.file, mutant.line) for mutant in found)
    assert [place for place, count in counts.items() if count > 1] == []
    by_place = {(mutant.file, mutant.line): mutant for mutant in found}
    expected = {
        ("src/sample.js", numbers[old]): Mutant("src/sample.js", numbers[old], old, new)
        for old, new in ONE_SIGN
    }
    expected["src/calc.py", calc] = Mutant("src/calc.py", calc, "    if a == b:", "    if a != b:")
    many = by_place.pop(("src/sample.js", numbers[MANY_SIGNS]), None)
    assert many is not None, "the line with three signs has no mutant"
    assert (many.old, many.new in MANY_MUTANTS) == (MANY_SIGNS, True), many
    assert by_place == expected
