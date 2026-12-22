"""The folder of a test session, the change of the tests that it gives, and the check of the change.

TEST-001 and TEST-002, by points 20 and 22, DEC-011 and DEC-073. `make_folder` makes a new folder
below the temporary folder of the system. It holds the spec, the design, the test files and the
locked files of a commit, the files of Sherpa that a test session needs, and the tests of the
earlier changes. It holds no code, no plan and no git history. `read_change` gives the test files
that the session changed, added or deleted. The change stays outside the project until the build
lane gives it to `apply_change`, which joins it with the test files of the project.

TEST-003 and TEST-004, by point 23 and DEC-078. `change_problems` checks the change before the
build: each ID of the milestone is in a test file or in its human test, and each new or changed
test fails for a valid reason, or fails on a mutant of the lines that it runs. The tests and the
mutants run in a worktree, never in the project.
"""

import contextlib
import os
import re
import shutil
import sys
import tempfile
import threading
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Final

import check

from sherpa import commands, documents, mutants, reports, repository
from sherpa.documents import Milestone, Tool
from sherpa.sessions import ROLE_SKILLS

if sys.platform == "win32":
    import _winapi  # a junction to a folder needs no right of an administrator

DOCUMENTS: Final = ("docs/spec.md", "docs/design.md")
SHERPA_FILES: Final = (".claude/settings.json", "scripts/")  # the guard of the session needs them
SKILLS: Final = ".claude/skills"
FOLDER_PREFIX: Final = "sherpa-tests-"
FILE_MODES: Final = ("100644", "100755")  # a file of git: no link and no submodule
MISSING_PART: Final = "missing-part"
COVERAGE: Final = mutants.COVERAGE
OUTPUT_CHARACTERS: Final = 1000  # the end of the output of a command that a problem holds


@dataclass(frozen=True)
class ChangedTests:
    """The test files that one test session changed (None: deleted), with the commit of its folder.

    `before` holds the bytes of each of these files in the folder as `make_folder` made it (None:
    the file was not there). `apply_change` joins the change from it (DEC-073).
    """

    milestone: int
    base: str
    files: dict[str, bytes | None]
    before: dict[str, bytes | None] = field(default_factory=dict)


@dataclass(frozen=True)
class Made:
    """A folder as `make_folder` made it: the patterns of its test files, these files, the root."""

    patterns: tuple[str, ...]
    tests: dict[str, bytes]
    root: Path  # its ignore rules leave the generated files out of a change


_MADE: dict[str, Made] = {}
_LOCK: Final = threading.Lock()


def relative_path(name: str) -> PurePosixPath:
    """Return a path below a folder, with `/`.

    Raises:
        ValueError: If the path is empty, absolute, or leads out of the folder.
    """
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name:
        raise ValueError(f"The path {name!r} is not a relative path below the folder.")
    return path


def put(folder: Path, name: str, data: bytes | None) -> None:
    """Write the bytes into a file below the folder, or delete the file when the bytes are None."""
    target = folder.joinpath(*relative_path(name).parts)
    if data is None:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def checkout_files(root: Path, commit: str, files: Mapping[str, str]) -> dict[str, bytes]:
    """Return the bytes of each file, by its path and object ID, as a checkout of the commit gives.

    The filters and the line ends of the attributes of the commit apply (DEC-077), so a `.cmd` file
    that `eol=crlf` selects has CRLF. The call changes nothing in the project. Each file has its own
    `git cat-file --filters`: in `--batch` mode, git gives the size before the filters.

    Raises:
        check.CheckError: If git cannot read an object.
    """
    source = f"--attr-source={commit}"
    return {
        name: check.git(root, source, "cat-file", "--filters", f"--path={name}", files[name])
        for name in sorted(files)
    }


def committed_files(root: Path, commit: str) -> dict[str, str]:
    """Return each file of the commit, with no link and no submodule: its path and its object ID."""
    listing = check.git(root, "ls-tree", "-r", "-z", "--full-tree", commit)
    files: dict[str, str] = {}
    for entry in filter(None, listing.split(b"\0")):
        info, _, path = entry.partition(b"\t")
        mode, kind, object_id = info.decode("ascii").split()
        if kind == "blob" and mode in FILE_MODES:
            files[path.decode("utf-8", errors="surrogateescape")] = object_id
    return files


def copy_files(root: Path, folder: Path, commit: str, files: Mapping[str, str]) -> None:
    """Write the files of the commit into the folder, by their object IDs, as a checkout does."""
    for name, data in checkout_files(root, commit, files).items():
        put(folder, name, data)


def test_patterns(folder: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return the patterns of the test files and of the locked files of the design in the folder.

    Raises:
        ValueError: If the Tools table is wrong, or it has no row `test-files` with files.
    """
    table = documents.tools(folder)
    tests = table.get(check.TEST_FILES)
    if tests is None or not tests.files:
        raise ValueError("The Tools table of docs/design.md has no row test-files with files.")
    locked = table.get(check.LOCKED_FILES)
    return tests.files, locked.files if locked else ()


def session_patterns(tests: tuple[str, ...], locked: tuple[str, ...]) -> tuple[str, ...]:
    """Return the patterns of the files of a test session, but the documents."""
    skills = tuple(f"{SKILLS}/{name}/" for name in sorted(ROLE_SKILLS["test"]))
    return (*tests, *locked, *SHERPA_FILES, *skills)


def files_of(folder: Path, patterns: tuple[str, ...]) -> dict[str, bytes]:
    """Return each file below the folder that matches the patterns, with its bytes. No link."""
    found: dict[str, bytes] = {}
    for top, _, names in os.walk(folder):
        for name in names:
            path = Path(top, name)
            relative = path.relative_to(folder).as_posix()
            if not path.is_symlink() and path.is_file() and check.matches(relative, patterns):
                found[relative] = path.read_bytes()
    return found


def fill_folder(root: Path, folder: Path, commit: str, earlier: Sequence[ChangedTests]) -> Made:
    """Write the files of the commit and of the earlier changes, and return the folder as made.

    Raises:
        ValueError: If the folder is in the root.
    """
    if folder.is_relative_to(root.resolve()):
        raise ValueError(f"The temporary folder {folder} is in the project.")
    files = committed_files(root, commit)
    copy_files(root, folder, commit, {name: files[name] for name in DOCUMENTS if name in files})
    tests, locked = test_patterns(folder)
    patterns = session_patterns(tests, locked)
    chosen = {name: object_id for name, object_id in files.items() if check.matches(name, patterns)}
    copy_files(root, folder, commit, chosen)
    for change in earlier:
        for name, data in change.files.items():
            put(folder, name, data)
    return Made(tests, files_of(folder, tests), root)


def make_folder(root: Path, commit: str, earlier: Sequence[ChangedTests]) -> Path:
    """Make the folder of a test session from a commit and the earlier changes (TEST-001).

    The folder is new, below `tempfile.gettempdir()` and outside the root. It has the spec, the
    design, the test files and the locked files of the commit, not the working files of the root.
    Then it has the files of each earlier change, in their order, so a later change of one file
    wins. It has no code, no plan and no git history. The call changes nothing in the root.

    Raises:
        ValueError: If the design of the commit has no row `test-files`, or a path is wrong.
        check.CheckError: If git cannot read the commit.
    """
    folder = Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX)).resolve()
    try:
        made = fill_folder(Path(root), folder, commit, earlier)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with _LOCK:
        _MADE[str(folder)] = made
    return folder


def discard(folder: Path) -> None:
    """Remove a folder that `make_folder` made, and its record. Another folder stays as it is."""
    key = str(Path(folder).resolve())
    with _LOCK:
        made = _MADE.pop(key, None)
    if made is not None:
        shutil.rmtree(key, ignore_errors=True)


def ignored(root: Path, names: Sequence[str]) -> set[str]:
    """Return the names that the ignore rules of the root exclude, such as `__pycache__/`.

    Raises:
        check.CheckError: If git fails.
    """
    if not names:
        return set()
    request = b"".join(name.encode("utf-8", errors="surrogateescape") + b"\0" for name in names)
    args = ("check-ignore", "--no-index", "-z", "--stdin")
    done = check.run_git(root, *args, stdin=request, codes=(0, 1))  # 1: no name is ignored
    return set(check.names_of(done.stdout))


def read_change(folder: Path, milestone: int, commit: str) -> ChangedTests:
    """Return the test files that the session changed, added or deleted in its folder (TEST-002).

    A test file is a file that the row `test-files` selects. A change of another file of the folder
    is not in the result, and neither is a new file that the ignore rules of the root exclude.

    Raises:
        ValueError: If `make_folder` did not make the folder.
    """
    with _LOCK:
        made = _MADE.get(str(Path(folder).resolve()))
    if made is None:
        raise ValueError(f"The folder {folder} is not a folder of a test session.")
    now = files_of(Path(folder).resolve(), made.patterns)
    files: dict[str, bytes | None] = {
        name: data for name, data in now.items() if made.tests.get(name) != data
    }
    for name in ignored(made.root, [name for name in files if name not in made.tests]):
        del files[name]
    files.update({name: None for name in made.tests if name not in now})
    before = {name: made.tests.get(name) for name in files}
    return ChangedTests(milestone, commit, dict(sorted(files.items())), before)


def merged(root: Path, ours: bytes, base: bytes, theirs: bytes) -> bytes | None:
    """Return the join of two changes of one base with `git merge-file`, or None on a conflict.

    Raises:
        check.CheckError: If git fails (an exit code above 127).
    """
    with tempfile.TemporaryDirectory(prefix=FOLDER_PREFIX) as temp:
        paths = [Path(temp, name) for name in ("ours", "base", "theirs")]
        for path, data in zip(paths, (ours, base, theirs), strict=True):
            path.write_bytes(data)
        done = check.run_git(root, "merge-file", "-p", *map(str, paths), codes=range(128))
    return done.stdout if done.returncode == 0 else None


def joined(
    root: Path, current: bytes | None, base: bytes | None, new: bytes | None
) -> tuple[bool, bytes | None]:
    """Return if a file of the root joins with the change, and its bytes after the join.

    None as bytes is no file. A deletion of a changed file, or two different new files, do not
    join. A file that does not join keeps its bytes.
    """
    if current == base:
        return True, new
    if current == new:
        return True, current
    if current is None or base is None or new is None:
        return False, current
    result = merged(root, current, base, new)
    return result is not None, current if result is None else result


def bases_of(root: Path, change: ChangedTests) -> dict[str, bytes | None]:
    """Return the base of each file of the change: the folder as made, else the commit.

    A file of the commit has the form that a checkout writes, as in the folder (DEC-077).

    Raises:
        ValueError: If a path of the change is not a relative path below the root, or a link in the
            root leads it out of the root.
    """
    names = sorted(change.files)
    inside = Path(root).resolve()
    for name in names:
        if not Path(root).joinpath(*relative_path(name).parts).resolve().is_relative_to(inside):
            raise ValueError(f"A link in the root leads the path {name!r} out of the root.")
    bases: dict[str, bytes | None] = {}
    missing = [name for name in names if name not in change.before]
    if missing:
        files = committed_files(root, change.base)
        chosen = {name: files[name] for name in missing if name in files}
        bases.update(checkout_files(root, change.base, chosen))
    return {name: change.before.get(name, bases.get(name)) for name in names}


def apply_change(root: Path, change: ChangedTests) -> list[str]:
    """Apply the change to the working files of the root, and return the files that do not join.

    A file of the root that is equal to its base gets the new bytes, or goes away. Else
    `git merge-file` joins the two changes. A file that does not join keeps its bytes, with no
    conflict marks (TEST-002, DEC-073). A path that is a folder in the root, or that has a file
    among its parents in the root, does not join (DEC-075).

    Raises:
        ValueError: If a path of the change is not a relative path below the root, or a link in the
            root leads it out of the root. No file changes then.
    """
    root = Path(root)
    refused: list[str] = []
    for name, base in bases_of(root, change).items():
        path = relative_path(name)
        target = root.joinpath(*path.parts)
        blocked = any(root.joinpath(*parent.parts).is_file() for parent in path.parents)
        if blocked or (target.exists() and not target.is_file()):
            refused.append(name)
            continue
        current = target.read_bytes() if target.is_file() else None
        joins, data = joined(root, current, base, change.files[name])
        if not joins:
            refused.append(name)
        elif data != current:
            put(root, name, data)
    return refused


# The check of a change (TEST-003, TEST-004).


def id_pattern(identifier: str) -> re.Pattern[str]:
    """Return the pattern of an ID in a text: `SYNC-001` or `sync_001`, in any case (DEC-004).

    An ID has one `-` (`documents.ANY_ID`): the part before it and the number after it.
    """
    prefix, _, number = identifier.partition("-")
    form = rf"{re.escape(prefix)}[-_]{re.escape(number)}" if number else re.escape(identifier)
    return re.compile(rf"(?<![A-Za-z0-9]){form}(?![0-9])", re.IGNORECASE)


def held_ids(ids: Iterable[str], names: Sequence[str]) -> list[str]:
    """Return each ID, in its order, that one of the names of the cases holds (DEC-004)."""
    return [item for item in ids if any(id_pattern(item).search(name) for name in names)]


def texts_of_tests(root: Path, table: Mapping[str, Tool], change: ChangedTests) -> dict[str, str]:
    """Return the text of each test file by its path: the row `test-files`, and the change."""
    row = table.get(check.TEST_FILES)
    patterns = row.files if row is not None else ()
    names = {name for name in check.listed_files(root) if check.matches(name, patterns)}
    names.update(name for name, data in change.files.items() if data is not None)
    paths = {name: root.joinpath(*relative_path(name).parts) for name in sorted(names)}
    return {
        name: path.read_bytes().decode("utf-8", errors="replace")
        for name, path in paths.items()
        if path.is_file()
    }


def missing_ids(
    root: Path, milestone: Milestone, table: Mapping[str, Tool], change: ChangedTests
) -> list[str]:
    """Return a problem for each ID of the milestone that no test file and no human test holds."""
    texts = [*texts_of_tests(root, table, change).values(), "\n".join(milestone.human_test)]
    problems = []
    for identifier in (*milestone.requirements, *milestone.examples):
        pattern = id_pattern(identifier)
        if not any(pattern.search(text) for text in texts):
            problems.append(f"{identifier} has no test and no human test: no test file holds it.")
    return problems


def missing_part(table: Mapping[str, Tool]) -> re.Pattern[str] | None:
    """Return the pattern of the row `missing-part`, or None when the table has none.

    A text that is not a regular expression is a plain text to find.
    """
    return mutants.row_pattern(table, MISSING_PART)


def is_missing_part(pattern: re.Pattern[str] | None, *texts: str) -> bool:
    """Tell if the pattern of `missing-part` finds one of the texts."""
    return pattern is not None and any(pattern.search(text) for text in texts)


def output_end(output: str) -> str:
    """Return the end of the output of a command, on one line."""
    return " ".join(output.split())[-OUTPUT_CHARACTERS:]


def _path_pattern(name: str) -> re.Pattern[str]:
    """Return the pattern of the path of a file in a text, with either slash, not inside a name."""
    form = r"[/\\]".join(re.escape(part) for part in relative_path(name).parts)
    return re.compile(rf"(?<![\w.-]){form}(?![\w.-])")


def _file_outputs(output: str, tests: Sequence[str]) -> dict[str, str | None]:
    """Return the part of the output of each test file (DEC-080).

    A part runs from a line that names the file to the next line that names a test file. A file
    that no line names gets None, when a line names another file. When no line names a test file,
    each file gets the whole output.
    """
    patterns = {name: _path_pattern(name) for name in tests}
    parts: dict[str, list[str]] = {name: [] for name in tests}
    current: list[str] = []
    for line in output.splitlines():
        named = [name for name, pattern in patterns.items() if pattern.search(line)]
        current = named or current
        for name in current:
            parts[name].append(line)
    if not any(parts.values()):
        return dict.fromkeys(tests, output)
    return {name: "\n".join(lines) if lines else None for name, lines in parts.items()}


def _word(text: str) -> re.Pattern[str]:
    """Return the pattern of a text as a whole word."""
    return re.compile(rf"(?<!\w){re.escape(text)}(?!\w)")


def _function_name(case: reports.CaseResult) -> str:
    """Return the name of a test with no parameters, such as `test_sum` for `test_sum[1-2]`."""
    return case.name.split("[", 1)[0]


def _holders(case: reports.CaseResult, texts: Mapping[str, str]) -> list[str]:
    """Return the test files whose text names the test of the case."""
    word = _word(_function_name(case))
    return [name for name, text in texts.items() if word.search(text)]


def _case_place(case: reports.CaseResult, texts: Mapping[str, str]) -> tuple[str, str]:
    """Return the test file of a case and its class in the file, or "" for a part that is not clear.

    The class of the report is the path of the file with `.` or `/` (`tests.test_calc`), maybe with
    a class after it (`tests.test_calc.TestSum` gives the class `TestSum`). A case with no class
    whose name is that path is the file itself, such as a collection error of a test tool
    (DEC-082). The file is the one with the longest form of its path that fits, so a case of
    `tests.a.test_b` does not go to the file `tests.a` (DEC-087). Else the file is the one
    test file whose text names the test, with no class.
    """
    best: tuple[str, str, str] | None = None  # the form, the file and the class in the file
    for name in texts:
        stem = relative_path(name).with_suffix("").as_posix()
        for form in (stem.replace("/", "."), stem, name):
            fits = case.classname == form or (not case.classname and case.name == form)
            if (fits or case.classname.startswith(f"{form}.")) and (
                best is None or len(form) > len(best[0])
            ):
                best = form, name, "" if fits else case.classname.removeprefix(f"{form}.")
    if best is not None:
        return best[1], best[2]
    holders = _holders(case, texts)
    return (holders[0], "") if len(holders) == 1 else ("", "")


def _test_texts(text: str, names: Sequence[str]) -> dict[str, list[str]]:
    """Return the lines of each test in the text of its file, with no blank line (DEC-083).

    The lines of a test start after the last blank line above the first line that names it, but
    not above the line after the first line that names the test before it. They end before the
    first line that names the next test. Thus the lines between a blank line and the name of the
    next test, such as a decorator, are lines of the two tests. A test that no line names is not in
    the result.
    """
    lines = text.splitlines()
    named: dict[str, int] = {}
    for name in names:
        word = _word(name)
        at = next((index for index, line in enumerate(lines) if word.search(line)), None)
        if at is not None:
            named[name] = at
    result: dict[str, list[str]] = {}
    for name, at in named.items():
        floor = max((other + 1 for other in named.values() if other < at), default=0)
        blanks = [index for index in range(floor, at) if not lines[index].strip()]
        start = blanks[-1] + 1 if blanks else floor
        end = min((other for other in named.values() if other > at), default=len(lines))
        result[name] = [line.rstrip() for line in lines[start:end] if line.strip()]
    return result


TestKey = tuple[str, str, str]  # the file of a test (or ""), its class, and its name (DEC-083)


def _key(case: reports.CaseResult, texts: Mapping[str, str]) -> TestKey:
    """Return the key of a case: its file, the class of its report and its name (DEC-083).

    Two tests of one name in two files, or in two classes of one file, are two tests. With no
    clear file, the class is the class of the report.
    """
    file, cls = _case_place(case, texts)
    return file, cls if file else case.classname, case.name


def _label(key: TestKey) -> str:
    """Return the name of a test in a problem: its file, its class and its name, if not empty."""
    return "::".join(part for part in key if part)


def _older_tests(
    cases: Sequence[reports.CaseResult],
    texts: Mapping[str, str],
    bases: Mapping[str, bytes | None],
) -> set[TestKey]:
    """Return the tests that the change did not add or change (DEC-080, DEC-083).

    Such a test is in a file of the change, and its lines are the same in the base of the file. A
    test name that the cases of two classes have in one file is not an older test.
    """
    classes: dict[str, dict[str, set[str]]] = {}  # the classes of each test name, by file
    for case in cases:
        file, cls = _case_place(case, texts)
        if file:
            classes.setdefault(file, {}).setdefault(_function_name(case), set()).add(cls)
    same: set[tuple[str, str]] = set()
    for file, found in classes.items():
        base = bases.get(file)
        if base is None:
            continue
        old = _test_texts(base.decode("utf-8", errors="replace"), sorted(found))
        new = _test_texts(texts[file], sorted(found))
        same.update(
            (file, name) for name in old if len(found[name]) == 1 and old[name] == new.get(name)
        )
    return {
        _key(case, texts)
        for case in cases
        if (_case_place(case, texts)[0], _function_name(case)) in same
    }


def code_name(folder: Path, name: str, tests: tuple[str, ...]) -> str | None:
    """Return the path below the folder, with `/`, of a file name of an LCOV report, or None.

    A file of the tests, or a file outside the folder, gives None: it is not a file of the code.
    """
    inside = folder.resolve()
    path = Path(name).resolve() if Path(name).is_absolute() else None
    if path is not None and not path.is_relative_to(inside):
        return None
    relative = name.replace("\\", "/") if path is None else path.relative_to(inside).as_posix()
    return None if check.matches(relative, tests) else relative


def code_lines(folder: Path, report: Path, tests: tuple[str, ...]) -> dict[str, list[int]]:
    """Return the lines that the tests ran by the LCOV report, by file below the folder.

    A file of the tests, or a file outside the folder, is not in the result (`code_name`).
    """
    lines: dict[str, list[int]] = {}
    for name, counts in reports.covered_lines(report).items():
        relative = code_name(folder, name, tests)
        if relative is not None:
            lines[relative] = sorted(counts)
    return lines


def unkilled(
    folder: Path, table: Mapping[str, Tool], texts: Mapping[str, str], passing: set[TestKey]
) -> set[TestKey]:
    """Return the passing tests that kill no mutant of the lines that the tests ran.

    `texts` holds the text of each test file of the run, by its path. The lines come from the LCOV
    report of the row `coverage`, which the first run wrote. A test kills a mutant when one of its
    cases kills it (`mutants.kills`, DEC-085), with the part of the output of its file: a failure
    while no line of the file of the mutant ran, such as a mutant that does not compile, kills only
    with a wrong result. A mutant runs only the files of the tests that did not kill a mutant yet,
    and the mutants stop when each passing test killed one (DEC-081).
    """
    row, test_row = table.get(COVERAGE), table.get(check.TEST_FILES)
    if row is None or not row.report:
        return passing
    tests = sorted(texts)
    patterns = (*(test_row.files if test_row is not None else ()), *tests)
    wrong = mutants.row_pattern(table, mutants.WRONG_RESULT)
    left = set(passing)
    for mutant in mutants.make_mutants(folder, code_lines(folder, folder / row.report, patterns)):
        if not left:
            break
        files = sorted({key[0] for key in left})  # only the files of the tests that are left
        run = files if set(files) <= texts.keys() else tests
        left -= _killers(mutants.mutant_results(folder, mutant, run), wrong, texts, run)
    return left


def _killers(
    result: mutants.MutantRun,
    wrong: re.Pattern[str] | None,
    texts: Mapping[str, str],
    run: Sequence[str],
) -> set[TestKey]:
    """Return the tests that kill the mutant of a run, with the part of the output of each file.

    `run` holds the test files of the run (DEC-085).
    """
    parts = _file_outputs(result.output, run)
    killers: set[TestKey] = set()
    for case in result.cases:
        key = _key(case, texts)
        if mutants.kills(case, wrong, result.loaded, _own_output(parts, result.output, key[0])):
            killers.add(key)
    return killers


def _own_output(parts: Mapping[str, str | None], output: str, file: str) -> str:
    """Return the part of the output of a test file, or the whole output for an unknown file."""
    return (parts[file] or "") if file in parts else output


def _own_texts(case: reports.CaseResult, own_output: str) -> tuple[str, ...]:
    """Return the texts of a case: its message and the text of its element, else its output."""
    return (case.message, case.text) if case.message or case.text else (own_output,)


def _error_of(case: reports.CaseResult, own_output: str) -> str:
    """Return the error of a case on one line: its message and the last line of its text.

    A case with neither gives the end of the part of the output of its file.
    """
    lines = [line.strip() for line in case.text.splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    found = [case.message] if last and last in case.message else [case.message, last]
    return ": ".join(part for part in found if part) or output_end(own_output)


def _is_valid_failure(
    case: reports.CaseResult,
    patterns: tuple[re.Pattern[str] | None, re.Pattern[str] | None],
    own: tuple[str, ...],
) -> bool:
    """Tell if a failed or an error case fails for a valid reason (DEC-082).

    `patterns` holds the pattern of `missing-part` and that of `wrong-result`. An error is valid
    when the first finds one of its texts. A failed case is valid also when the second finds one,
    or when the table has no row `wrong-result`.
    """
    missing, wrong = patterns
    if is_missing_part(missing, *own):
        return True
    return case.state == "failed" and (wrong is None or is_missing_part(wrong, *own))


def case_problems(
    cases: Sequence[reports.CaseResult],
    patterns: tuple[re.Pattern[str] | None, re.Pattern[str] | None],
    output: str,
    texts: Mapping[str, str],
) -> tuple[list[str], set[TestKey]]:
    """Return the problems of the cases of a first run, and the keys of the passing tests.

    `patterns` holds the pattern of `missing-part` and that of `wrong-result`. `texts` holds the
    text of each test file of the run, by its path. A failed test is valid when it has a wrong
    result: the pattern of `wrong-result` finds its message or the text of its element, or the table
    has no such row. An error is valid only when the pattern of `missing-part` finds its message or
    its text, or, with neither, the part of the output of its file (DEC-080, DEC-082). A skipped
    test is a problem.
    """
    parts = _file_outputs(output, sorted(texts))
    problems: list[str] = []
    passing: set[TestKey] = set()
    for case in cases:
        key = _key(case, texts)
        if case.state == "passed":
            passing.add(key)
        elif case.state == "skipped":
            problems.append(f"{_label(key)}: the test is skipped, so it proves nothing.")
        elif case.state in ("failed", "error"):
            own_output = _own_output(parts, output, key[0])
            if not _is_valid_failure(case, patterns, _own_texts(case, own_output)):
                error = _error_of(case, own_output)
                problems.append(f"{_label(key)}: the test fails with an error of its own: {error}")
    return problems, passing


def copy_change(root: Path, folder: Path, change: ChangedTests) -> None:
    """Write each file of the change, as the root has it now, into the folder (None: delete it)."""
    for name in change.files:
        source = root.joinpath(*relative_path(name).parts)
        put(folder, name, source.read_bytes() if source.is_file() else None)


def files_of_cases(cases: Sequence[reports.CaseResult], texts: Mapping[str, str]) -> set[str]:
    """Return the test files that have a case in the report.

    `texts` holds the text of each test file, by its path. A case whose file is not clear counts
    for each test file whose text names its test. When a case is in no test file (no file by its
    class or its name, and no file whose text holds the name), such as a title of a test tool, each
    test file counts: none gets a problem for no case (DEC-083), and none is a helper (DEC-088).
    """
    found: set[str] = set()
    for case in cases:
        file, _ = _case_place(case, texts)
        found.update([file] if file else _holders(case, texts) or texts)
    return found


def _no_report_problems(
    pattern: re.Pattern[str] | None,
    done: commands.Done,
    tests: Sequence[str],
    found: set[str] | None,
) -> list[str]:
    """Return a problem for each test file that has no case in the report (DEC-081).

    `found` holds the files that have a case, or None when the report has no case. A file is valid
    when the pattern of `missing-part` finds the part of the output of the file. With no case, a
    file that the output does not name, when it names another file, gets no problem (DEC-080).
    """
    reason = "the test command wrote no report with a test of it"
    if done.timed_out:
        reason = f"the test command did not end in {check.CHECK_SECONDS:.0f} seconds, and {reason}"
    problems: list[str] = []
    for name, part in _file_outputs(done.output, tests).items():
        if name in (found or ()) or (part is None and found is None):
            continue
        if not is_missing_part(pattern, part or ""):
            end = output_end(part or "") or "the output does not name the file"
            problems.append(f"{name}: {reason}: {end}")
    return problems


def checked_tests(
    folder: Path,
    table: Mapping[str, Tool],
    tests: Sequence[str],
    bases: Mapping[str, bytes | None],
) -> list[str]:
    """Run the test files in the folder, then the mutants of their lines, and return the problems.

    `bases` holds each test file before the change (None: a new file). Only a new or changed test
    must fail on a mutant. A test file with no test in the report is valid only when the pattern
    of `missing-part` finds its part of the output, such as a module that does not exist yet.

    Raises:
        ValueError: If the Tools table has no `unit` command with a report and `{files}`.
    """
    pattern = missing_part(table)
    coverage = table.get(COVERAGE)
    lcov = coverage.report if coverage is not None else ""
    cases, done = mutants.run_tests(folder, tests, check.CHECK_SECONDS, lcov)
    if not cases:
        return _no_report_problems(pattern, done, tests, None)
    texts = {
        name: folder.joinpath(*relative_path(name).parts).read_bytes().decode("utf-8", "replace")
        for name in tests
    }
    older = _older_tests(cases, texts, bases)  # their errors count, but they need no mutant
    counted = [case for case in cases if case.state == "error" or _key(case, texts) not in older]
    patterns = (pattern, mutants.row_pattern(table, mutants.WRONG_RESULT))
    problems, passing = case_problems(counted, patterns, done.output, texts)
    problems += _no_report_problems(pattern, done, tests, files_of_cases(cases, texts))
    left = unkilled(folder, table, texts, passing) if passing else set()
    reason = "the test passes, and it fails on no mutant of the lines that it runs."
    return [*problems, *(f"{_label(key)}: {reason}" for key in sorted(left))]


def _dependency_folders(root: Path, table: Mapping[str, Tool]) -> list[str]:
    """Return the top folders of the root that the ignore rules exclude, such as `node_modules`.

    A worktree does not have them, and a test tool can need them (DEC-081). `.claude` and the
    folders of the reports of the Tools table are not in the result: a run of the tests writes
    there.

    Raises:
        check.CheckError: If git fails.
    """
    args = ("ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory")
    reports_of = (PurePosixPath(tool.report).parts[0] for tool in table.values() if tool.report)
    written = {".claude", *reports_of}
    folders: list[str] = []
    for name in check.names_of(check.git(root, *args)):
        top = name.removesuffix("/")
        if name.endswith("/") and "/" not in top and top not in written:
            folders.append(top)
    return folders


def _link_folders(root: Path, folder: Path, names: Sequence[str], links: list[Path]) -> None:
    """Link each folder of the root into the folder, and add each new link to `links`."""
    for name in names:
        link, target = folder / name, root.resolve() / name
        if link.exists() or link.is_symlink():
            continue
        if sys.platform == "win32":
            _winapi.CreateJunction(str(target), str(link))
        else:
            link.symlink_to(target, target_is_directory=True)
        links.append(link)


def _unlink_folders(links: Sequence[Path]) -> None:
    """Remove the links, and keep the folders of the root that they lead to."""
    for link in links:
        if sys.platform == "win32":
            link.rmdir()  # removes the junction, not the files of its folder
        else:
            link.unlink()


@contextlib.contextmanager
def dependency_links(root: Path, folder: Path, table: Mapping[str, Tool]) -> Iterator[None]:
    """Link each dependency folder of the root into the folder while the block runs (DEC-081).

    At the end, also after an error, the links go away, and the folders of the root stay.

    Raises:
        check.CheckError: If git fails.
    """
    links: list[Path] = []
    try:
        _link_folders(root, folder, _dependency_folders(root, table), links)
        yield
    finally:
        _unlink_folders(links)


def _unit_files(root: Path, change: ChangedTests) -> list[str]:
    """Return the test files of the change that the row `unit` selects, as in `check.py` (DEC-020).

    Raises:
        ValueError: If the change has a file and the Tools table has no `unit` command with a
            report and `{files}`.
    """
    written = [name for name, data in change.files.items() if data is not None]
    if not written:
        return []
    unit = mutants.unit_tool(root)
    return sorted(name for name in written if check.matches(name, unit.files))


def run_problems(
    root: Path, table: Mapping[str, Tool], change: ChangedTests, checked: ChangedTests | None = None
) -> list[str]:
    """Run the test files of the change in a worktree of HEAD, and return their problems (TEST-003).

    Only the files of the change that the row `unit` selects run (DEC-020). With `checked`, a part
    of the change, only its files run, with its bases, and the worktree still gets each file of the
    change, such as a conftest or a fake (DEC-094). The worktree gets a link to each dependency
    folder of the root (DEC-081).

    Raises:
        ValueError: If the Tools table has no `unit` command with a report and `{files}`.
        check.CheckError: If git fails.
    """
    run = change if checked is None else checked
    tests = _unit_files(root, run)
    if not tests:
        return []
    bases = bases_of(root, run)
    head = check.git(root, "rev-parse", "HEAD").decode("ascii").strip()
    with repository.worktree(root, head) as folder, dependency_links(root, folder, table):
        copy_change(root, folder, change)
        return checked_tests(folder, table, tests, bases)


def change_problems(
    root: Path, milestone: Milestone, change: ChangedTests, checked: ChangedTests | None = None
) -> list[str]:
    """Return the problems of the change of a test session, or [] (TEST-003, TEST-004).

    The root has the change applied and not committed, as the build lane gives it. Each ID of the
    milestone must be in a test file, or in its human test. Each test of the change must fail with
    a wrong result or a message that the row `missing-part` finds, or pass and fail on a mutant of
    the lines that it runs. With `checked`, a part of the change such as the files of a decision on
    a TESTFAULT, only the tests of that part run, next to each file of the change (DEC-094). The
    tests run in a worktree, so the call changes no file, branch or worktree of the root (DEC-078).

    Raises:
        ValueError: If the Tools table is wrong, or has no `unit` command with a report.
        check.CheckError: If git fails.
    """
    root = Path(root)
    table = documents.tools(root)
    return [
        *missing_ids(root, milestone, table, change),
        *run_problems(root, table, change, checked),
    ]
