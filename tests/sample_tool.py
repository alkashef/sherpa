"""A small tool for the Tools table of a sample project: it stands in for a linter or a test tool.

Usage: sample_tool.py LOG ACTION LABEL [ARGUMENTS...]

Each call writes one JSON file into the folder LOG with the label and the arguments, so that a
test knows which check ran and which files it got. A file of its own for each call keeps the calls
of checks that run at the same time. An argument with a `*` is a pattern below the current folder.

- `versions LABEL FILE`: write the text of FILE, as a list of installed packages.
- `lint LABEL FILES...`: write `<file>:<line>: <WORD> fault` for each AUTOFIX or MANUAL; exit 1 if
  there is one.
- `fix LABEL FILES...`: change each AUTOFIX to `fixed`.
- `test LABEL REPORT MODE FILES...`: MODE `write` writes a JUnit XML report with one test for each
  file (a file that holds FAIL fails); `none` writes no report; `empty` writes a report with no
  test; `skipped` writes a report in which each test is skipped. Exit 1 if a test fails.
- `scan LABEL`: do nothing, as a scan that finds no problem.
- `exit LABEL CODE [FILES...]`: write nothing, and exit with CODE, as a tool that fails silently.
- `make LABEL FILE`: write the file FILE, as an install that adds a library.
- `exists LABEL FILE`: exit 0 if the file FILE is there, else 1, as the check of a library.
"""

import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

FAULTS = ("AUTOFIX", "MANUAL")


def expand(arguments: list[str]) -> list[Path]:
    """Return the files of the arguments; an argument with a `*` is a pattern."""
    files: list[Path] = []
    for argument in arguments:
        if "*" in argument:
            files.extend(sorted(Path().glob(argument)))
        else:
            files.append(Path(argument))
    return files


def lint(files: list[Path]) -> int:
    """Write each fault of the files, and give 1 if there is one."""
    found = 0
    for file in files:
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
            for word in FAULTS:
                if word in line:
                    sys.stdout.write(f"{file.as_posix()}:{number}: {word} fault\n")
                    found += 1
    return 1 if found else 0


def fix(files: list[Path]) -> int:
    """Repair each AUTOFIX of the files."""
    for file in files:
        text = file.read_text(encoding="utf-8")
        file.write_text(text.replace("AUTOFIX", "fixed"), encoding="utf-8")
    return 0


def run_tests(label: str, report: Path, mode: str, files: list[Path]) -> int:
    """Run one test for each file, and write the report that the mode asks for."""
    skipped = mode == "skipped"
    failed = [] if skipped else [f for f in files if "FAIL" in f.read_text(encoding="utf-8")]
    if mode == "none":
        return 0
    report.parent.mkdir(parents=True, exist_ok=True)
    cases = [] if mode == "empty" else [*files] or [Path("all")]
    body = "".join(
        f'<testcase classname="{label}" name="test_{file.stem.replace(" ", "_")}">'
        + ('<failure message="FAIL"/>' if file in failed else "")
        + ('<skipped message="SKIP"/>' if skipped else "")
        + "</testcase>"
        for file in cases
    )
    report.write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n<testsuite name="{label}" '
        f'tests="{len(cases)}" failures="{len(failed)}" '
        f'skipped="{len(cases) if skipped else 0}">{body}</testsuite>\n',
        encoding="utf-8",
    )
    return 1 if failed else 0


def main(arguments: list[str]) -> int:
    """Log the call, then do the action."""
    log, action, label, *rest = arguments
    # One file for each call: processes that run at the same time never write to one file.
    folder = Path(log)
    folder.mkdir(parents=True, exist_ok=True)
    entry = folder / f"{time.time_ns():020d}-{os.getpid()}.json"
    entry.write_text(json.dumps({"label": label, "action": action, "args": rest}), "utf-8")
    if action == "test":
        return run_tests(label, Path(rest[0]), rest[1], expand(rest[2:]))
    simple: dict[str, Callable[[], int]] = {
        "versions": lambda: sys.stdout.write(Path(rest[0]).read_text(encoding="utf-8")) and 0,
        "lint": lambda: lint(expand(rest)),
        "fix": lambda: fix(expand(rest)),
        "exit": lambda: int(rest[0]),
        "make": lambda: Path(rest[0]).write_text("installed\n", encoding="utf-8") and 0,
        "exists": lambda: 0 if Path(rest[0]).is_file() else 1,
    }
    return simple[action]() if action in simple else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
