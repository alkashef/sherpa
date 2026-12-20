"""Make a mutant, run it, and say if a test kills it (MUT-001, DEC-005, DEC-078).

A mutant changes one line with one swap of text: `==`/`!=`, `<`/`>=`, `>`/`<=`, `&&`/`||`,
`and`/`or`, `+`/`-`, `true`/`false`, or a whole number plus one. The swaps are the same for each
language, so no tool of a language makes them. A line that starts with `#`, `//`, `*` or `--` is a
comment and gets no mutant.

A mutant runs only in a worktree (`repository.worktree`), never in the project, so no other check
sees it. `is_killed` writes the line, runs the `unit` command of the Tools table on some test files,
and writes the old line back. A mutant that does not compile gives no report with a test, or a test
that fails while no line of the file of the mutant ran: it does not count.

`kills` is the one rule of a kill (DEC-086): a failed case kills a mutant when a line of the file of
the mutant ran in that run (the LCOV report of the row `coverage` shows it, so the mutant compiles).
Else, with the row `wrong-result`, it kills when the pattern of that row finds the failure. With no
such row, it kills only when the run left no LCOV report: then nothing tells if the mutant compiles.
When the LCOV report is there and has no line of the file that ran, the mutant does not compile,
and its failure does not count. `is_killed` and the check of new tests use it.
"""

import math
import os
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

import check

from sherpa import commands, documents, reports

TIME_LIMIT: float = 600.0  # seconds for the tests of one mutant; read at each call (DEC-078)
UNIT: Final = "unit"
COVERAGE: Final = "coverage"  # the row with the LCOV report that the `unit` command writes
WRONG_RESULT: Final = "wrong-result"  # the row with the pattern of a wrong result (DEC-082)
COMMENTS: Final = ("#", "//", "*", "--")
# The signs, the longest first at one place. A sign of the first line has no swap: it is a part of
# another sign, such as `->` or `++`, so that a mutant does not break it.
SIGNS: Final = re.compile(
    r"<=>|<<=|>>=|->|=>|<<|>>|\+\+|--"
    r"|==|!=|<=|>=|&&|\|\||<|>|\+|-"
    r"|\b(?:and|or|true|false)\b|\b[0-9]+\b"
)
SWAPS: Final = {
    "==": "!=",
    "!=": "==",
    "<": ">=",
    ">=": "<",
    ">": "<=",
    "<=": ">",
    "&&": "||",
    "||": "&&",
    "and": "or",
    "or": "and",
    "+": "-",
    "-": "+",
    "true": "false",
    "false": "true",
}
LINE_END: Final = re.compile(r"(\r\n|\r|\n)")  # the line ends of a text file


@dataclass(frozen=True)
class Mutant:
    """One changed line: the file below the root with `/`, the line from 1, its old and new text."""

    file: str
    line: int
    old: str
    new: str


@dataclass(frozen=True)
class MutantRun:
    """The run of the tests on a mutant: the cases of its report, its output, and if it loaded.

    `loaded` is True when the LCOV report of the run has a line of the file of the mutant that ran:
    the mutant compiles. It is False when the report is there and has no such line: the mutant does
    not compile. It is None when the Tools table has no row `coverage`, or the run left no LCOV
    report at the path of its Report cell: nothing tells if the mutant compiles (DEC-086).
    `timed_out` is True when the time limit stopped the run (DEC-117).
    """

    cases: list[reports.CaseResult]
    output: str
    loaded: bool | None
    timed_out: bool = False


def split_lines(data: bytes) -> list[tuple[str, str]]:
    """Return each line of a file as its text and its line end ("" for the last line with none)."""
    pieces = LINE_END.split(data.decode("utf-8", errors="surrogateescape"))
    lines = list(zip(pieces[::2], [*pieces[1::2], ""], strict=True))
    if lines and lines[-1] == ("", ""):
        lines.pop()  # the file ends with a line end, or it is empty
    return lines


def join_lines(lines: Sequence[tuple[str, str]]) -> bytes:
    """Return the bytes of a file from its lines, as `split_lines` gives them."""
    return "".join(text + end for text, end in lines).encode("utf-8", errors="surrogateescape")


def mutated(text: str) -> str | None:
    """Return the line with its first sign swapped, or None for a comment or a line with no sign."""
    if text.lstrip().startswith(COMMENTS):
        return None
    for found in SIGNS.finditer(text):
        sign = found.group()
        new = str(int(sign) + 1) if sign.isdigit() else SWAPS.get(sign)
        if new is not None:
            return text[: found.start()] + new + text[found.end() :]
    return None


def file_of(root: Path, name: str) -> Path | None:
    """Return the path of a file below the root from its relative name, or None for another path.

    A path that a link or a junction leads out of the root, such as a file of a dependency folder
    that the worktree links to the project (DEC-082), is another path: a mutant there would change
    the file of the project.
    """
    relative = PurePosixPath(name.replace("\\", "/"))
    if not relative.parts or relative.is_absolute() or ".." in relative.parts:
        return None
    path = Path(root).joinpath(*relative.parts)
    if not path.is_file() or not path.resolve().is_relative_to(Path(root).resolve()):
        return None
    return path


def make_mutants(root: Path, lines: Mapping[str, Sequence[int]]) -> list[Mutant]:
    """Return one mutant or none for each line of the files, in the order of the files and lines.

    A line that the mapping names two times still gets one mutant. A file that is not below the
    root, or a line that the file does not have, gets none. No file changes.
    """
    found: list[Mutant] = []
    for name, numbers in lines.items():
        path = file_of(root, name)
        if path is None:
            continue
        texts = [text for text, _ in split_lines(path.read_bytes())]
        label = PurePosixPath(name.replace("\\", "/")).as_posix()
        for number in sorted(set(numbers)):
            new = mutated(texts[number - 1]) if 1 <= number <= len(texts) else None
            if new is not None:
                found.append(Mutant(label, number, texts[number - 1], new))
    return found


def write_new(path: Path, data: bytes) -> None:
    """Write the bytes, and give the file a new whole second as its time of change.

    A test tool that keeps a compiled copy of a file by its time of change and its size then sees
    each mutant and each restore, also within one second and with the same size.
    """
    before = path.stat().st_mtime
    path.write_bytes(data)
    stamp = math.floor(max(before, time.time())) + 2
    os.utime(path, (stamp, stamp))


def unit_tool(worktree: Path) -> documents.Tool:
    """Return the row `unit` of the Tools table of the worktree.

    Raises:
        ValueError: If the table has no `unit` command, the row names no report, or the command
            has no `{files}`: with none, each run of a mutant runs the whole suite (DEC-081).
    """
    tool = documents.tools(worktree).get(UNIT)
    if tool is None or not tool.command or not tool.report:
        raise ValueError("The Tools table of docs/design.md has no unit command with a report.")
    if check.FILES not in tool.command:
        raise ValueError(f"The unit command of docs/design.md has no {check.FILES}.")
    return tool


def row_pattern(table: Mapping[str, documents.Tool], name: str) -> re.Pattern[str] | None:
    """Return the pattern of a row that holds a pattern, or None when the table has no such row.

    A text that is not a regular expression is a plain text to find.
    """
    row = table.get(name)
    if row is None or not row.command:
        return None
    try:
        return re.compile(row.command)
    except re.error:
        return re.compile(re.escape(row.command))


def kills(
    case: reports.CaseResult,
    wrong: re.Pattern[str] | None,
    loaded: bool | None = None,
    output: str = "",
) -> bool:
    """Tell if a case of the report of a mutant kills the mutant (DEC-086).

    `wrong` is the pattern of the row `wrong-result`, or None when the table has no such row.
    `loaded` tells if a line of the file of the mutant ran in the run (`MutantRun`): True, False, or
    None when no LCOV report tells it. `output` is the part of the output of the run for the file of
    the case. A case kills only when its state is `failed`. With `loaded` True, it kills. Else, with
    a pattern, it kills when the pattern finds its message or its text (with neither, its output).
    Else, with no pattern, it kills when `loaded` is None, and not when `loaded` is False: the
    mutant does not compile. An `error` never kills.
    """
    if case.state != "failed":
        return False
    if loaded:
        return True
    if wrong is None:
        return loaded is None
    texts = (case.message, case.text) if case.message or case.text else (output,)
    return any(wrong.search(text) for text in texts)


def file_ran(worktree: Path, coverage: Path, name: str) -> bool:
    """Tell if the LCOV report has a line of the file that ran. `name` is below the worktree."""
    inside = worktree.resolve()
    for found, counts in reports.covered_lines(coverage).items():
        path = Path(found).resolve() if Path(found).is_absolute() else None
        if not counts or (path is not None and not path.is_relative_to(inside)):
            continue
        relative = (
            PurePosixPath(found.replace("\\", "/")).as_posix()
            if path is None
            else path.relative_to(inside).as_posix()
        )
        if relative == name:
            return True
    return False


def _delete(*paths: Path | None) -> None:
    """Delete each file of the paths that exists. None is no file."""
    for path in paths:
        if path is not None:
            path.unlink(missing_ok=True)


def _lcov_record(coverage: Path | None) -> list[bytes]:
    """Return the bytes of the LCOV report with one line end at the end, or [] for no report."""
    if coverage is None or not coverage.is_file():
        return []
    return [coverage.read_bytes().rstrip(b"\r\n") + b"\n"]


def run_tests(
    worktree: Path, tests: Sequence[str], seconds: float, lcov: str = ""
) -> tuple[list[reports.CaseResult], commands.Done]:
    """Run the `unit` command on the test files in the worktree, and give its cases and its end.

    The test files are paths below the worktree with `/`, and they go to `{files}`. A long list
    runs as the commands that `check.batches` gives (DEC-023), and the cases of each report count.
    `seconds` is the time limit of all the commands together: each command gets the time that is
    left, and with no time left, no more command starts and the run timed out (DEC-117).
    A report from before a command does not count: the call deletes it first. `lcov` is the path
    below the worktree of an LCOV report that each command writes again, or "": at the end it holds
    the records of each command, one after the other (DEC-083).

    Raises:
        ValueError: If the Tools table has no `unit` command with a report and `{files}`.
    """
    tool = unit_tool(worktree)
    report = worktree / tool.report
    coverage = worktree.joinpath(*PurePosixPath(lcov).parts) if lcov else None
    cases: list[reports.CaseResult] = []
    ends: list[commands.Done] = []
    records: list[bytes] = []
    end = time.monotonic() + seconds
    for command in check.batches(tool.command, worktree, tests):
        _delete(report, coverage)
        ends.append(_run_until(worktree, command, end))
        cases += reports.case_results(report)
        records += _lcov_record(coverage)
    if coverage is not None and records:
        coverage.write_bytes(b"".join(records))
    return cases, _joined_end(ends)


def _run_until(worktree: Path, command: str, end: float) -> commands.Done:
    """Run one command with the time that is left before the end (a `time.monotonic` value).

    With no time left, the command does not start, and its end is a run that timed out.
    """
    left = end - time.monotonic()
    if left <= 0:
        return commands.Done(commands.NO_CODE, "No time was left for the command.", 0.0, True)
    return check.run_command(worktree, command, left)


def _joined_end(ends: Sequence[commands.Done]) -> commands.Done:
    """Return the end of a run of commands: the first exit code that is not 0, and all outputs."""
    code = next((done.code for done in ends if done.code), 0)
    output = "\n".join(done.output for done in ends)
    seconds_used = sum(done.seconds for done in ends)
    return commands.Done(code, output, seconds_used, any(d.timed_out for d in ends))


def _mutated_file(worktree: Path, mutant: Mutant) -> tuple[Path, bytes, bytes]:
    """Return the path of the file of the mutant, its old bytes, and its bytes with the mutant.

    Raises:
        ValueError: If the line of the file is not the old text of the mutant.
    """
    path = file_of(worktree, mutant.file)
    original = path.read_bytes() if path is not None else b""
    lines = split_lines(original)
    index = mutant.line - 1
    if path is None or not 0 <= index < len(lines) or lines[index][0] != mutant.old:
        raise ValueError(f"Line {mutant.line} of {mutant.file} is not {mutant.old!r}.")
    changed = list(lines)
    changed[index] = (mutant.new, lines[index][1])
    return path, original, join_lines(changed)


def mutant_results(
    worktree: Path, mutant: Mutant, tests: Sequence[str], seconds: float | None = None
) -> MutantRun:
    """Run the tests on the mutant in the worktree, and give the cases, the output and if it loaded.

    The run writes the LCOV report of the row `coverage` of the Tools table again. `loaded` is True
    when that report has a line of the file of the mutant that ran, and False when the report has no
    such line. It is None with no such row, or when the run left no report (DEC-086). The file gets
    its old bytes back at the end, also after the time limit or an error. `seconds` is the time
    limit of the run, and with None it is TIME_LIMIT (DEC-115).

    Raises:
        ValueError: If the line of the file is not the old text of the mutant, or the Tools table
            is wrong or has no `unit` command with a report.
    """
    row = documents.tools(worktree).get(COVERAGE)
    lcov = row.report if row is not None else ""
    path, original, changed = _mutated_file(worktree, mutant)
    write_new(path, changed)
    try:
        cases, done = run_tests(worktree, tests, TIME_LIMIT if seconds is None else seconds, lcov)
    finally:
        write_new(path, original)
    coverage = worktree.joinpath(*PurePosixPath(lcov).parts) if lcov else None
    if coverage is None or not coverage.is_file():
        # nothing tells if the mutant compiles
        return MutantRun(cases, done.output, None, done.timed_out)
    return MutantRun(cases, done.output, file_ran(worktree, coverage, mutant.file), done.timed_out)


def is_killed(
    worktree: Path, mutant: Mutant, tests: Sequence[str], seconds: float | None = None
) -> bool | None:
    """Tell if a test fails on the mutant in the worktree.

    The rows `coverage` and `wrong-result` of the Tools table of the worktree tell which failed case
    kills (`kills`, DEC-086). A case with no message and no text uses the whole output. With no row
    `wrong-result`, a failed case does not kill when the LCOV report of the run has no line of the
    file of the mutant that ran: the mutant does not compile. `seconds` is the time limit of the
    run, and with None it is TIME_LIMIT (DEC-115).

    Returns:
        True when a case of the report kills the mutant, False when each test that ran passed, and
        None when the mutant does not count: no case kills, and a case has an error, or a case
        failed with no kill (such as a mutant that does not compile, which a test loads in its
        body), or the report has no test that passed (a mutant that does not compile), or the
        time limit stopped the run (DEC-119).

    Raises:
        ValueError: If the line of the file is not the old text of the mutant, or the Tools table
            is wrong or has no `unit` command with a report.
    """
    return run_killed(worktree, mutant_results(worktree, mutant, tests, seconds))


def run_killed(worktree: Path, run: MutantRun) -> bool | None:
    """Tell if the run of the tests on a mutant kills it, as `is_killed` gives it (DEC-117).

    A run that timed out with no case that kills does not count, because not each test ran: it
    never gives False (DEC-119).
    """
    wrong = row_pattern(documents.tools(worktree), WRONG_RESULT)
    if any(kills(case, wrong, run.loaded, run.output) for case in run.cases):
        return True
    if run.timed_out:
        return None
    states = {case.state for case in run.cases}
    if states & {"error", "failed"} or "passed" not in states:
        return None
    return False
