"""A small test tool for a sample project of the mutants (M15): it stands in for a test tool.

Usage: sample_runner.py [--pytest] [--titles] [--bare] [--statements] [--lib FOLDER]
    LOG WATCH REPORT LCOV FILES...

- LOG: a folder outside the project. Each call first writes one JSON file there: the folder of the
  call (`cwd`), the text of `src/` below that folder (`code`, by name), and the text of the file
  WATCH (`watched`), so that a test knows what each call saw.
- Then it compiles each `.py` file below `src/` and each test file in FILES, and it finds each
  module that a test file imports at its top (in `src/`, or a module of Python), as a compiler of a
  typed language does. Each error goes to the output: a file that does not compile gives its
  `SyntaxError`, and a module that is not found gives `ModuleNotFoundError: No module named ...`
  with the path of the test file. One error stops the call: it writes no report, and it ends with
  exit code 1.
- Then it imports each test file, with `src/` on the path, and runs each function whose name starts
  with `test_`, then each method whose name starts with `test_` of each class whose name starts
  with `Test`, on a new object of the class. The class of the report is the dotted path of the
  file (`tests.test_calc`) for a function, and `<dotted path>.<name of the class>` for a method; the
  name is the name of the function or the method. An `AssertionError` is a `failure`, and another
  exception is an `error`. A test file that does not import gives one `error` case with the message
  of the exception. A test that raises `unittest.SkipTest` is `skipped` (M16), in each form: it is
  not a failure.
- It writes the results as a JUnit XML report (REPORT), and the lines of the files below `src/` as
  an LCOV report (LCOV), with paths relative to the folder of the call. As a real tool does, the
  LCOV report lists each line that can run, with the count 0 when no test ran it (M35): for each
  file that the tracer counted, `DA:<line>,0` for each line that can run and that did not run. The
  lines that can run are the line numbers of `co_lines()` of the code object of the file (`compile`
  of its text) and of each code object in its `co_consts`, at each depth; a line number that is
  None or below 1 does not count. `LF` is the count of the `DA` records of the file, and `LH` the
  count of those with a count of 1 or more. A file with no counted line gets no record.
- It ends with exit code 1 if a test fails, else 0.

`--statements` lists each statement only on its first line, as coverage.py does (review of M35):
each line that can run and each line that ran counts for the first line of the innermost statement
(`ast.stmt`) whose lines hold it. So a statement of more than one line has one `DA` record, on its
first line, and its other lines (a continuation line, such as an argument on its own line) have
none.

`--lib FOLDER` (relative to the folder of the call, such as a dependency folder that the project
ignores) is one more folder like `src/`: on the path, a place of modules, and in the LCOV report.

`--titles` (not with `--pytest`) gives each case the class `suite`, and as its name the name of the
test with a space in place of each `_` (`test calc 001 strong`), as a tool that reports titles does:
no test file holds the name of a case.

`--bare` (not with `--pytest`) writes each case that did not pass as an empty element, `<failure/>`
or `<error/>`, with no message and no text (review of M31). The output then has one line for each
such case, `FAILED <path of the test file>::<name> - <message>`, so the message is only there.

`--pytest` writes the report in the form of pytest (`--junitxml`), and the output has no detail:
- It compiles nothing first. A test file that does not import is a collection error: one case with
  the class `""`, the dotted path of the file as its name (`tests.test_calc`), and
  `<error message="collection failure">` with the traceback only in the text of the element. With a
  collection error, it runs no test, and it ends with exit code 2.
- Each exception of a test is a `failure`, also a `NameError`, and a `SyntaxError` that a test
  raises, such as the import of a file that does not compile in its body (M31). The text of the
  element has the traceback and ends with `<file>:<line>: <type of the exception>`. The message of
  an `AssertionError` is the line of the assert (`assert same(2, 3)`), with no `AssertionError`; the
  message of another exception is `<type>: <message>`.
"""

import ast
import importlib.util
import json
import os
import sys
import time
import traceback
import unittest
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import CodeType, FrameType, ModuleType
from typing import Any
from xml.sax.saxutils import escape, quoteattr

# The errors that a test or the import of a test file can raise in the sample projects.
ERRORS = (
    ArithmeticError,
    AttributeError,
    ImportError,
    LookupError,
    NameError,
    OSError,
    RuntimeError,
    TypeError,
    ValueError,
)


@dataclass
class Case:
    """The result of one test: its class, its name, its state, its message and its text."""

    classname: str
    name: str
    state: str  # passed, failure, error or skipped
    message: str = ""
    text: str = ""  # the text of the element of the state (the form of pytest only)


@dataclass(frozen=True)
class Options:
    """The options of a call: the form of pytest, the folders of the code, titles, bare cases, and
    the lines of the LCOV report only on the first line of each statement."""

    pytest: bool = False
    folders: tuple[str, ...] = ("src",)
    titles: bool = False
    bare: bool = False
    statements: bool = False


@dataclass
class Tracer:
    """Count the lines that run in the files below the folders."""

    folders: list[Path]
    lines: dict[str, dict[int, int]] = field(default_factory=dict)

    def trace(self, frame: FrameType, event: str, arg: object) -> Any:
        """Count a line of a file below a folder, and trace each call."""
        del arg
        if event == "line":
            path = Path(frame.f_code.co_filename)
            if any(path.is_relative_to(folder) for folder in self.folders):
                counts = self.lines.setdefault(path.as_posix(), {})
                counts[frame.f_lineno] = counts.get(frame.f_lineno, 0) + 1
        return self.trace


def log_call(log: Path, watch: Path, cwd: Path) -> None:
    """Write what this call sees into one new file of the log folder."""
    log.mkdir(parents=True, exist_ok=True)
    source = cwd / "src"
    code = {
        path.relative_to(cwd).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(source.rglob("*.py"))
    }
    watched = watch.read_text(encoding="utf-8") if watch.is_file() else ""
    entry = {"cwd": str(cwd.resolve()), "code": code, "watched": watched}
    name = f"{time.time_ns():020d}-{os.getpid()}.json"
    (log / name).write_text(json.dumps(entry), encoding="utf-8")


def imported(tree: ast.Module) -> list[str]:
    """Give the first part of each module that the top of a Python file imports, in order."""
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            names += [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append(node.module.split(".")[0])
    return names


def found(name: str, sources: list[Path]) -> bool:
    """Tell if a module is in a folder of the code or is a module of Python."""
    for source in sources:
        if (source / f"{name}.py").is_file() or (source / name / "__init__.py").is_file():
            return True
    return importlib.util.find_spec(name) is not None


def compile_errors(code: list[Path], tests: list[Path], sources: list[Path]) -> str:
    """Give the error of each file that does not compile and of each module not found, or ''."""
    errors: list[str] = []
    for path in [*code, *tests]:
        text = path.read_text(encoding="utf-8")
        try:
            compile(text, str(path), "exec")
            tree = ast.parse(text, str(path))
        except SyntaxError as error:
            errors.append("".join(traceback.format_exception_only(error)))
            continue
        if path in tests:
            missing = [name for name in imported(tree) if not found(name, sources)]
            errors += [f"{path}: ModuleNotFoundError: No module named '{n}'\n" for n in missing]
    return "".join(errors)


def load(path: Path) -> ModuleType:
    """Import a test file as a module of its own."""
    spec = importlib.util.spec_from_file_location(f"sample_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def method_test(kind: type, name: str) -> Callable[[], object]:
    """Give a test that runs the method of this name on a new object of the class."""

    def test() -> object:
        return getattr(kind(), name)()

    return test


def cases_of(module: ModuleType, dotted: str) -> list[tuple[str, str, Callable[[], object]]]:
    """Give the class of the report, the name and the test of each test of a module, in order.

    A function whose name starts with `test_` has the class `dotted`. A method whose name starts
    with `test_` of a class whose name starts with `Test` has the class `<dotted>.<class>`.
    """
    tests: list[tuple[str, str, Callable[[], object]]] = []
    for name, value in vars(module).items():
        if isinstance(value, type) and name.startswith("Test"):
            methods = [n for n, f in vars(value).items() if n.startswith("test_") and callable(f)]
            tests += [(f"{dotted}.{name}", n, method_test(value, n)) for n in methods]
        elif name.startswith("test_") and callable(value):
            tests.append((dotted, name, value))
    return tests


def run_test(classname: str, name: str, test: Callable[[], object]) -> Case:
    """Run one test function and give its result."""
    try:
        test()
    except unittest.SkipTest as skip:
        return Case(classname, name, "skipped", f"SkipTest: {skip}")
    except AssertionError as error:
        return Case(classname, name, "failure", f"AssertionError: {error}")
    except ERRORS as error:
        return Case(classname, name, "error", f"{type(error).__name__}: {error}")
    return Case(classname, name, "passed")


def pytest_failure(classname: str, name: str, error: BaseException) -> Case:
    """Give the `failure` case of an exception of a test, as pytest writes it."""
    frames = error.__traceback__
    this_tool = Path(__file__).resolve()
    # The frames of this tool, which pytest does not show either.
    while (
        frames is not None
        and frames.tb_next is not None
        and Path(frames.tb_frame.f_code.co_filename).resolve() == this_tool
    ):
        frames = frames.tb_next
    last = traceback.extract_tb(frames)[-1]
    kind = type(error).__name__
    text = "".join(traceback.format_exception(type(error), error, frames))
    text += f"\n{Path(last.filename).name}:{last.lineno}: {kind}\n"
    if isinstance(error, AssertionError):
        message = (last.line or "assert").strip()
    else:
        message = f"{kind}: {error}"
    return Case(classname, name, "failure", message, text)


def run_pytest_test(classname: str, name: str, test: Callable[[], object]) -> Case:
    """Run one test function and give its result, as pytest does: each exception is a failure.

    A `SyntaxError` that the test raises is a failure too (M31).
    """
    try:
        test()
    except unittest.SkipTest as skip:
        return Case(classname, name, "skipped", str(skip))
    except (AssertionError, SyntaxError, *ERRORS) as error:
        return pytest_failure(classname, name, error)
    return Case(classname, name, "passed")


def run_file(path: Path, cwd: Path) -> list[Case]:
    """Import one test file and run each of its tests."""
    classname = path.relative_to(cwd).with_suffix("").as_posix().replace("/", ".")
    try:
        module = load(path)
    except ERRORS as error:
        message = f"{type(error).__name__}: {error}"
        sys.stdout.write(message + "\n")
        return [Case(classname, path.stem, "error", message)]
    return [run_test(kind, name, test) for kind, name, test in cases_of(module, classname)]


def run_pytest_file(path: Path, cwd: Path) -> list[Case]:
    """Import one test file and run each of its tests, as pytest does.

    A file that does not import gives one collection error: the class `""`, the dotted path of the
    file as its name, the message `collection failure`, and the traceback as its text.
    """
    dotted = path.relative_to(cwd).with_suffix("").as_posix().replace("/", ".")
    try:
        module = load(path)
    except (SyntaxError, *ERRORS) as error:
        text = "".join(traceback.format_exception(error))
        return [Case("", dotted, "error", "collection failure", text)]
    return [run_pytest_test(kind, name, test) for kind, name, test in cases_of(module, dotted)]


def element(case: Case, pytest: bool, bare: bool) -> str:
    """Give the element of the state of a case in a JUnit XML report, or '' when it passed."""
    if case.state == "passed":
        return ""
    if bare:
        return f"<{case.state}/>"
    state = f"{case.state} message={quoteattr(case.message)}"
    return f"<{state}>{escape(case.text)}</{case.state}>" if pytest else f"<{state}/>"


def junit(cases: list[Case], pytest: bool = False, bare: bool = False) -> str:
    """Give the text of a JUnit XML report of the cases: the sample form, or the form of pytest.

    With `bare`, the element of a case that did not pass has no message and no text.
    """
    body = []
    for case in cases:
        inner = element(case, pytest, bare)
        names = f"classname={quoteattr(case.classname)} name={quoteattr(case.name)}"
        body.append(f"<testcase {names}>{inner}</testcase>")
    failed = sum(case.state == "failure" for case in cases)
    errors = sum(case.state == "error" for case in cases)
    tool = "pytest" if pytest else "sample"
    head = f'<testsuite name="{tool}" tests="{len(cases)}" failures="{failed}" errors="{errors}">'
    suite = f"{head}{''.join(body)}</testsuite>"
    if pytest:
        suite = f"<testsuites>{suite}</testsuites>"
    return f'<?xml version="1.0" encoding="utf-8"?>\n{suite}\n'


def code_lines(code: CodeType) -> set[int]:
    """Give the line numbers of a code object and of each code object in it, at each depth."""
    found = {number for _, _, number in code.co_lines() if number is not None and number >= 1}
    for value in code.co_consts:
        if isinstance(value, CodeType):
            found |= code_lines(value)
    return found


def runnable_lines(name: str) -> set[int]:
    """Give the lines of a file that can run, or none when the file does not compile."""
    path = Path(name)
    try:
        return code_lines(compile(path.read_text(encoding="utf-8"), str(path), "exec"))
    except (OSError, SyntaxError, ValueError):
        return set()


def first_lines(name: str) -> dict[int, int]:
    """Give the first line of the innermost statement of each line of a file, as coverage.py does.

    `ast.walk` gives a statement before the statements in it, so an inner statement writes last.
    """
    path = Path(name)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    except (OSError, SyntaxError, ValueError):
        return {}
    first: dict[int, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt):
            end = node.end_lineno if node.end_lineno is not None else node.lineno
            for number in range(node.lineno, end + 1):
                first[number] = node.lineno
    return first


def file_counts(name: str, ran: dict[int, int], statements: bool) -> dict[int, int]:
    """Give the count of each line of a file that can run: 0 when it did not run.

    With `statements`, each line counts for the first line of its statement.
    """
    if not statements:
        counts = {number: 0 for number in runnable_lines(name)}
        counts.update(ran)
        return counts
    first = first_lines(name)
    counts = {first.get(number, number): 0 for number in runnable_lines(name)}
    for number, count in ran.items():
        line = first.get(number, number)
        counts[line] = counts.get(line, 0) + count
    return counts


def lcov(lines: dict[str, dict[int, int]], cwd: Path, statements: bool = False) -> str:
    """Give the text of an LCOV report of the counted files, with paths relative to cwd.

    Each line of a counted file that can run is in the report, with the count 0 when it did not
    run. With `statements`, only the first line of each statement is. A file with no counted line
    has no record.
    """
    records = []
    for name in sorted(lines):
        counts = file_counts(name, lines[name], statements)
        ran = sum(count >= 1 for count in counts.values())
        relative = Path(name).relative_to(cwd).as_posix()
        rows = "".join(f"DA:{number},{counts[number]}\n" for number in sorted(counts))
        records.append(f"SF:{relative}\n{rows}LF:{len(counts)}\nLH:{ran}\nend_of_record\n")
    return "TN:\n" + "".join(records)


def run_files(
    files: list[Path], cwd: Path, options: Options
) -> tuple[list[Case], dict[str, dict[int, int]]]:
    """Run the tests of the files, with the folders of the code on the path, and count their lines.

    In the form of pytest, a collection error stops the run before any test.
    """
    sys.dont_write_bytecode = True
    sources = [cwd / folder for folder in options.folders]
    sys.path[:0] = [str(source) for source in sources]
    tracer = Tracer(sources)
    sys.settrace(tracer.trace)
    try:
        if options.pytest:
            cases = pytest_cases(files, cwd)
        else:
            cases = [case for path in files for case in run_file(path, cwd)]
            cases = titled(cases) if options.titles else cases
    finally:
        sys.settrace(None)
    return cases, tracer.lines


def pytest_cases(files: list[Path], cwd: Path) -> list[Case]:
    """Run the test files as pytest does: with a collection error, give only the errors."""
    cases = [case for path in files for case in run_pytest_file(path, cwd)]
    collection = [case for case in cases if case.message == "collection failure"]
    return collection or cases


def read_options(arguments: list[str]) -> tuple[Options, list[str]]:
    """Give the options at the start of the arguments, and the arguments after them."""
    flags, folders, rest = set[str](), ["src"], list(arguments)
    while rest and rest[0].startswith("--"):
        flag = rest.pop(0)
        if flag in ("--pytest", "--titles", "--bare", "--statements"):
            flags.add(flag)
        elif flag == "--lib" and rest:
            folders.append(rest.pop(0))
        else:
            raise SystemExit(f"sample_runner.py: unknown option {flag}")
    pytest = "--pytest" in flags
    for flag in ("--titles", "--bare"):
        if pytest and flag in flags:
            raise SystemExit(f"sample_runner.py: {flag} is not for the form of pytest")
    options = Options(
        pytest, tuple(folders), "--titles" in flags, "--bare" in flags, "--statements" in flags
    )
    return options, rest


def bare_output(cases: list[Case], files: list[Path], cwd: Path) -> str:
    """Give a line for each case that did not pass: its test file, its name and its message."""
    paths = {
        path.relative_to(cwd).with_suffix("").as_posix().replace("/", "."): path for path in files
    }
    lines = []
    for case in cases:
        if case.state in ("passed", "skipped"):
            continue
        dotted = case.classname
        while dotted not in paths and "." in dotted:
            dotted = dotted.rsplit(".", 1)[0]
        path = paths.get(dotted)
        name = path.relative_to(cwd).as_posix() if path is not None else case.classname
        lines.append(f"FAILED {name}::{case.name} - {case.message}\n")
    return "".join(lines)


def titled(cases: list[Case]) -> list[Case]:
    """Give each case the class `suite`, and its name with a space in place of each `_`."""
    return [
        Case("suite", case.name.replace("_", " "), case.state, case.message, case.text)
        for case in cases
    ]


def exit_code(cases: list[Case], options: Options) -> int:
    """Give 2 for a collection error of pytest, 1 if a test failed or had an error, else 0."""
    if options.pytest and any(case.message == "collection failure" for case in cases):
        sys.stdout.write(f"{len(cases)} error during collection\n")
        return 2
    failed = sum(case.state in ("failure", "error") for case in cases)
    if options.pytest:
        sys.stdout.write(f"{failed} failed\n")
    return 1 if failed else 0


def main(arguments: list[str]) -> int:
    """Log the call, compile, run the tests, and write the two reports."""
    options, (log, watch, report, coverage, *names) = read_options(arguments)
    cwd = Path.cwd().resolve()
    log_call(Path(log), Path(watch), cwd)
    files = [cwd / name for name in names]
    sources = [cwd / folder for folder in options.folders]
    if not options.pytest:
        error = compile_errors(sorted((cwd / "src").rglob("*.py")), files, sources)
        if error:
            sys.stdout.write(error)
            return 1
    cases, lines = run_files(files, cwd, options)
    sys.stdout.write(bare_output(cases, files, cwd) if options.bare else "")
    texts = (
        (report, junit(cases, options.pytest, options.bare)),
        (coverage, lcov(lines, cwd, options.statements)),
    )
    for path, text in texts:
        (cwd / path).parent.mkdir(parents=True, exist_ok=True)
        (cwd / path).write_text(text, encoding="utf-8")
    return exit_code(cases, options)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
