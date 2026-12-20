"""A small package tool for the Tools table of a sample project (M18, point 47).

It stands in for the build, the installer and the start of a package, and for the `e2e` and `ui`
tests that run against the installed package.

Usage: sample_package.py LOG ACTION [ARGUMENTS...]

Each call writes one JSON file into the folder LOG, with the action, the process ID, the value
of SHERPA_PACKAGE and, in the field `real`, the value of SAMPLE_REAL (the setting of the row
`real-services` of a sample) that the call saw, or null when the call has no such setting, so that a
test knows what ran, on which folder, with which services and in which order: the name of a file
starts with the time of the call. The messages go to the standard output.

- `build MANIFEST OUT`: write the package OUT, a JSON object of each file that MANIFEST names (one
  path below the current folder on each line) with its text. When a named file is not there, the
  build writes nothing and ends with the exit code 1.
- `install PACKAGE FOLDER`: write each file of the package below FOLDER. When the text of a file
  holds BREAK-INSTALL, the install writes nothing and ends with the exit code 1. When the text of a
  file holds RESET-DATA, the install first removes FOLDER/data: the data of the user (M19).
- `update OLD NEW FOLDER` (M19): install the package OLD of the last release below FOLDER, write the
  data of the user as the old app does (FOLDER/data/note.txt with `Buy milk`), then install the new
  package NEW, as `install` does. With no file OLD, write an error and end with 1. It logs the
  action `update`, and no action `install`.
- `start FOLDER`: read FOLDER/app/config.txt. `ok`: end at once with 0, as a program that ran.
  `server`: write FOLDER/run/server.txt (M19: an `e2e` test that needs the server needs this
  file), start a child process that sleeps, log the two process IDs, and sleep, as a server
  that never ends by itself. Another text, or no file: write an error and end with 1. When
  SAMPLE_BREAK_START has a value that is not empty (M38), `start` writes its log entry, writes
  `the app cannot start: SAMPLE_BREAK_START has a value` and ends with 1, for each config.
- `install-and-write PACKAGE FOLDER FILE`: install as `install` does, then write a new text into
  FILE, a path below the current folder, and end with 0. It logs the action `install`.
- `start-and-write FOLDER FILE`: write a new text into FILE, a path below the current folder, and
  end with 0, as a program that ran. It logs the action `start`.
- `child`: sleep, as the child process of a server. It logs nothing.
- `nothing`: end with 0 and write nothing, as a build that writes no package.
- `check LABEL REPORT FOLDER FILES...`: one test for each file. A file names the path that it needs
  in its line `NEEDS = "<path>"`, and the test `test_<stem of the file>` passes when FOLDER has that
  file. A file with a line `HOLDS = "<text>"` also needs that text in the file (M19). Write the
  JUnit XML report REPORT, and end with 1 if a test fails. When a file has the line
  `REPORT = "none"` (M19), write no report and end with 0, as a tool that ran no test and said
  nothing: a report that an earlier command wrote stays. With FOLDER `-`, the
  folder is the value of SHERPA_PACKAGE, or the current folder when it has none: the command then
  has no `{folder}`.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import quoteattr

LIFE = 60.0  # seconds: the longest life of a server and of its child, so no process stays for good
NEEDS = re.compile(r'^NEEDS = "(.*)"$', re.MULTILINE)
HOLDS = re.compile(r'^HOLDS = "(.*)"$', re.MULTILINE)
SILENT = re.compile(r'^REPORT = "none"$', re.MULTILINE)  # a check that writes no report (M19)
SERVER_MARK = Path("run") / "server.txt"  # the server writes it in the folder of its start (M19)
BREAK = "BREAK-INSTALL"
RESET = "RESET-DATA"  # a package whose install removes the data of the user (M19)
NOTE = Path("data") / "note.txt"  # the data that the app of the last release writes (EX-061)
NOTE_TEXT = "Buy milk\n"
REAL = "SAMPLE_REAL"  # the setting of the row `real-services` of a sample: SAMPLE_REAL=1
BREAK_START = "SAMPLE_BREAK_START"  # with a value, each `start` fails (M38)


def log(folder: Path, entry: dict[str, object]) -> None:
    """Write one JSON file of this call into the log folder."""
    folder.mkdir(parents=True, exist_ok=True)
    fields = {**entry, "pid": os.getpid(), "package": os.environ.get("SHERPA_PACKAGE", "")}
    fields["real"] = os.environ.get(REAL)  # None (null) when the call has no such setting
    path = folder / f"{time.time_ns():020d}-{os.getpid()}.json"
    # A test can read the folder while a server writes: the file comes whole, with its name.
    part = path.with_suffix(".part")
    part.write_text(json.dumps(fields), encoding="utf-8")
    part.replace(path)


def config_of(folder: Path) -> str:
    """Return the text of app/config.txt in the folder, with no spaces at its ends, or ''."""
    path = folder / "app" / "config.txt"
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def build(logs: Path, manifest: Path, out: Path) -> int:
    """Write the package of the files that the manifest names."""
    lines = manifest.read_text(encoding="utf-8").splitlines()
    names = [line.strip() for line in lines if line.strip()]
    missing = [name for name in names if not Path(name).is_file()]
    log(logs, {"action": "build", "manifest": str(manifest), "out": str(out)})
    if missing:
        sys.stdout.write(f"the manifest names a missing file: {missing[0]}\n")
        return 1
    files = {name: Path(name).read_text(encoding="utf-8") for name in names}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(files, sort_keys=True), encoding="utf-8")
    return 0


def unpack(package: Path, folder: Path) -> int:
    """Write each file of the package below the folder, as an installer does."""
    files: dict[str, str] = json.loads(package.read_text(encoding="utf-8"))
    if any(BREAK in text for text in files.values()):
        sys.stdout.write("the installer stops: the package is damaged\n")
        return 1
    if any(RESET in text for text in files.values()):
        shutil.rmtree(folder / "data", ignore_errors=True)
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return 0


def install(logs: Path, package: Path, folder: Path) -> int:
    """Write each file of the package below the folder."""
    log(logs, {"action": "install", "file": str(package), "folder": str(folder)})
    return unpack(package, folder)


def update(logs: Path, old: Path, new: Path, folder: Path) -> int:
    """Install the last release, let it write the data of the user, then install the new package."""
    entry: dict[str, object] = {"action": "update", "old": str(old), "new": str(new)}
    entry["folder"] = str(folder)
    log(logs, entry)
    if not old.is_file():
        sys.stdout.write(f"the last release has no package: {old}\n")
        return 1
    if unpack(old, folder) != 0:
        return 1
    note = folder / NOTE
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(NOTE_TEXT, encoding="utf-8")
    return unpack(new, folder)


def start(logs: Path, folder: Path) -> int:
    """Start the installed app, by the text of its config."""
    config = config_of(folder)
    entry: dict[str, object] = {"action": "start", "folder": str(folder), "config": config}
    if os.environ.get(BREAK_START):
        log(logs, {**entry, "child": 0})
        sys.stdout.write(f"the app cannot start: {BREAK_START} has a value\n")
        return 1
    if config == "server":
        return serve(logs, folder, entry)
    log(logs, {**entry, "child": 0})
    if config == "ok":
        return 0
    sys.stdout.write(f"the app cannot start: the config says {config or 'nothing'}\n")
    return 1


def serve(logs: Path, folder: Path, entry: dict[str, object]) -> int:
    """Start as a server: write the mark, start a child that sleeps, log the two IDs, and sleep."""
    mark = folder / SERVER_MARK
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(f"{os.getpid()}\n", encoding="utf-8")
    quiet = subprocess.DEVNULL
    arguments = [sys.executable, str(Path(__file__).resolve()), str(logs), "child"]
    child = subprocess.Popen(arguments, stdin=quiet, stdout=quiet, stderr=quiet)
    log(logs, {**entry, "child": child.pid})
    time.sleep(LIFE)
    return 0


def write_new_text(name: str) -> None:
    """Write a new text into the file of this path below the current folder."""
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"A new text of the package tool, {time.time_ns()}\n", encoding="utf-8")


def install_and_write(logs: Path, package: Path, folder: Path, name: str) -> int:
    """Install the package below the folder, then write a new text into a file of the root."""
    code = install(logs, package, folder)
    if code == 0:
        write_new_text(name)
    return code


def start_and_write(logs: Path, folder: Path, name: str) -> int:
    """Start as a program that ran, and write a new text into a file of the current folder."""
    config = config_of(folder)
    log(logs, {"action": "start", "folder": str(folder), "config": config, "child": 0})
    write_new_text(name)
    return 0


def case(label: str, name: str, needed: str, passed: bool) -> str:
    """Return the JUnit XML element of one test."""
    failure = "" if passed else f"<failure message={quoteattr(f'the package has no {needed}')}/>"
    return f"<testcase classname={quoteattr(label)} name={quoteattr(name)}>{failure}</testcase>"


def needs(folder: Path, text: str) -> tuple[str, bool]:
    """Return the path that a test file needs, and whether the folder has it with its text."""
    match, holds = NEEDS.search(text), HOLDS.search(text)
    needed = match.group(1) if match else ""
    path = folder / needed
    if not needed or not path.is_file():
        return needed, False
    return needed, holds is None or holds.group(1) in path.read_text(encoding="utf-8")


def run_tests(label: str, folder: Path, names: list[str]) -> tuple[dict[str, str], str, bool]:
    """Run the test of each file against the folder.

    Give the result of each test, the JUnit XML elements, and whether a file asks for no report.
    """
    results: dict[str, str] = {}
    body = ""
    silent = False
    for name in names:
        text = Path(name).read_text(encoding="utf-8")
        silent = silent or SILENT.search(text) is not None
        needed, passed = needs(folder, text)
        results[f"test_{Path(name).stem}"] = "passed" if passed else "failed"
        body += case(label, f"test_{Path(name).stem}", needed, passed)
    return results, body, silent


def check(logs: Path, arguments: list[str]) -> int:
    """Run one test for each file against the folder, and write the report."""
    label, report, given, *names = arguments
    folder = given if given != "-" else os.environ.get("SHERPA_PACKAGE") or str(Path.cwd())
    results, body, silent = run_tests(label, Path(folder), names)
    entry = {"action": "check", "label": label, "folder": folder, "results": results}
    log(logs, {**entry, "config": config_of(Path(folder)), "silent": silent})
    if silent:
        return 0
    failures = list(results.values()).count("failed")
    Path(report).parent.mkdir(parents=True, exist_ok=True)
    Path(report).write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n<testsuite name={quoteattr(label)} '
        f'tests="{len(results)}" failures="{failures}">{body}</testsuite>\n',
        encoding="utf-8",
    )
    return 1 if failures else 0


def main(arguments: list[str]) -> int:
    """Do the action of the arguments."""
    logs, action, *rest = arguments
    folder = Path(logs)
    if action == "child":
        time.sleep(LIFE)
        return 0
    if action == "nothing":
        log(folder, {"action": "nothing"})
        return 0
    if action == "build":
        return build(folder, Path(rest[0]), Path(rest[1]))
    if action == "install":
        return install(folder, Path(rest[0]), Path(rest[1]))
    if action == "update":
        return update(folder, Path(rest[0]), Path(rest[1]), Path(rest[2]))
    return started(folder, action, rest)


def started(folder: Path, action: str, rest: list[str]) -> int:
    """Do a start, a check, or an action that also writes a new text into a file of the root."""
    if action == "start":
        return start(folder, Path(rest[0]))
    if action == "install-and-write":
        return install_and_write(folder, Path(rest[0]), Path(rest[1]), rest[2])
    if action == "start-and-write":
        return start_and_write(folder, Path(rest[0]), rest[1])
    return check(folder, rest)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
