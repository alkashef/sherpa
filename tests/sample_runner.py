"""A small test tool for a sample project of the mutants (M15): it stands in for a test tool.

Usage: sample_runner.py LOG WATCH REPORT LCOV FILES...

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
  with `test_`. An `AssertionError` is a `failure`, and another exception is an `error`. A test file
  that does not import gives one `error` case with the message of the exception.
- It writes the results as a JUnit XML report (REPORT), and the lines that ran in the files below
  `src/` as an LCOV report (LCOV), with paths relative to the folder of the call.
- It ends with exit code 1 if a test fails, else 0.
"""

import ast
import importlib.util
import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType, ModuleType
from typing import Any
from xml.sax.saxutils import quoteattr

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
    """The result of one test: its class, its name, its state and its message."""

    classname: str
    name: str
    state: str  # passed, failure or error
    message: str = ""


@dataclass
class Tracer:
    """Count the lines that run in the files below one folder."""

    folder: Path
    lines: dict[str, dict[int, int]] = field(default_factory=dict)

    def trace(self, frame: FrameType, event: str, arg: object) -> Any:
        """Count a line of a file below the folder, and trace each call."""
        del arg
        if event == "line":
            path = Path(frame.f_code.co_filename)
            if path.is_relative_to(self.folder):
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


def found(name: str, source: Path) -> bool:
    """Tell if a module is in the folder `src/` or is a module of Python."""
    if (source / f"{name}.py").is_file() or (source / name / "__init__.py").is_file():
        return True
    return importlib.util.find_spec(name) is not None


def compile_errors(code: list[Path], tests: list[Path], source: Path) -> str:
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
            missing = [name for name in imported(tree) if not found(name, source)]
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


def run_test(classname: str, name: str, test: Callable[[], object]) -> Case:
    """Run one test function and give its result."""
    try:
        test()
    except AssertionError as error:
        return Case(classname, name, "failure", f"AssertionError: {error}")
    except ERRORS as error:
        return Case(classname, name, "error", f"{type(error).__name__}: {error}")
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
    tests = [(n, f) for n, f in vars(module).items() if n.startswith("test_") and callable(f)]
    return [run_test(classname, name, test) for name, test in tests]


def junit(cases: list[Case]) -> str:
    """Give the text of a JUnit XML report of the cases."""
    body = []
    for case in cases:
        inner = ""
        if case.state != "passed":
            inner = f"<{case.state} message={quoteattr(case.message)}/>"
        names = f"classname={quoteattr(case.classname)} name={quoteattr(case.name)}"
        body.append(f"<testcase {names}>{inner}</testcase>")
    failed = sum(case.state == "failure" for case in cases)
    errors = sum(case.state == "error" for case in cases)
    head = f'<testsuite name="sample" tests="{len(cases)}" failures="{failed}" errors="{errors}">'
    return f'<?xml version="1.0" encoding="utf-8"?>\n{head}{"".join(body)}</testsuite>\n'


def lcov(lines: dict[str, dict[int, int]], cwd: Path) -> str:
    """Give the text of an LCOV report of the counted lines, with paths relative to cwd."""
    records = []
    for name in sorted(lines):
        counts = lines[name]
        relative = Path(name).relative_to(cwd).as_posix()
        rows = "".join(f"DA:{number},{counts[number]}\n" for number in sorted(counts))
        records.append(f"SF:{relative}\n{rows}LF:{len(counts)}\nLH:{len(counts)}\nend_of_record\n")
    return "TN:\n" + "".join(records)


def run_files(files: list[Path], cwd: Path) -> tuple[list[Case], dict[str, dict[int, int]]]:
    """Run the tests of the files, with `src/` on the path, and count the lines of `src/`."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(cwd / "src"))
    tracer = Tracer(cwd / "src")
    sys.settrace(tracer.trace)
    try:
        cases = [case for path in files for case in run_file(path, cwd)]
    finally:
        sys.settrace(None)
    return cases, tracer.lines


def main(arguments: list[str]) -> int:
    """Log the call, compile, run the tests, and write the two reports."""
    log, watch, report, coverage, *names = arguments
    cwd = Path.cwd().resolve()
    log_call(Path(log), Path(watch), cwd)
    files = [cwd / name for name in names]
    error = compile_errors(sorted((cwd / "src").rglob("*.py")), files, cwd / "src")
    if error:
        sys.stdout.write(error)
        return 1
    cases, lines = run_files(files, cwd)
    for path, text in ((report, junit(cases)), (coverage, lcov(lines, cwd))):
        (cwd / path).parent.mkdir(parents=True, exist_ok=True)
        (cwd / path).write_text(text, encoding="utf-8")
    return 1 if any(case.state != "passed" for case in cases) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
