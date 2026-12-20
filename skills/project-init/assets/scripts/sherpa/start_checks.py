"""The start checks of a run: all the problems at one time, and the first fix milestone.

START-001 to START-003, by point 17 and DEC-072. `start_problems` first runs the command `install`
of the Tools table, then gives one line for each problem that stops the start. `first_fix` runs the
fast checks through `check.py`, and makes a fix milestone from a failure. A failure of the fast
checks is no line of the list: the run starts, and the first milestone repairs it.
"""

import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Final

import check
import spec_coverage

from sherpa import commands, documents
from sherpa.documents import Milestone, Tool

DOCUMENTS: Final = ("spec", "design")
PARTS_TITLE: Final = "Approved parts"
# Their cell holds a pattern or a setting, not a command.
NO_COMMAND: Final = ("missing-part", "wrong-result", "real-services")
PART_SECONDS: Final = 300.0  # the time limit of the Check of one approved part
PROBE_SECONDS: Final = 60.0  # the time limit of a version or a sign-in check
PYTHONS: Final = ("python3", "python", "py -3")  # the programs that the scripts look for
PYTHON_VERSION: Final = re.compile(r"Python\s+(\d+)\.(\d+)")
MINIMUM_PYTHON: Final = (3, 12)
SIGN_INS: Final = ("claude", "gh")
SHORT_LINE: Final = 160  # the characters of a command output that a line of the list keeps
FIX_MODEL: Final = "opus"
FIX_EFFORT: Final = "high"
RENAMED: Final = "RC"  # the git states with a second path in the output of `status -z`


def first_line(text: str) -> str:
    """Return the first line of an output that has a text, cut to a short line."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0][:SHORT_LINE] if lines else ""


def failure(subject: str, done: commands.Done, what: str) -> str:
    """Return the line of a command that did not end with 0, with the first line of its output."""
    reason = "did not end in time" if done.timed_out else f"ended with exit code {done.code}"
    note = first_line(done.output)
    return f"{subject} {what}: the command {reason}." + (f" It said: {note}" if note else "")


def install_problems(root: Path, table: dict[str, Tool]) -> list[str]:
    """Run the command `install` and give a line when it fails. A row with no command is skipped."""
    tool = table.get("install")
    if tool is None or not tool.command:
        return []
    done = check.run_command(root, tool.command)
    if done.code == 0 and not done.timed_out:
        return []
    return [failure("The check install", done, "failed")]


def approval_problems(root: Path) -> list[str]:
    """Return a line for each document of the project with no approval, or a changed text."""
    return [
        f"docs/{name}.md has no approval, or its text changed after the approval."
        for name in DOCUMENTS
        if not documents.is_approved(root, name)
    ]


def tools_table(root: Path) -> tuple[dict[str, Tool], list[str]]:
    """Return the Tools table, and a line when the design has no table or a wrong table."""
    try:
        table = documents.tools(root)
    except ValueError as error:
        return {}, [f"The Tools table of docs/design.md is wrong: {error}"]
    if not table:
        return {}, ["The design has no Tools table, or the Tools table has no row."]
    return table, []


def program_of(command: str) -> str:
    """Return the program of a command: its first word, or the text in the first quotes."""
    text = command.strip()
    if text.startswith('"'):
        return text[1:].split('"', 1)[0]
    return text.split(maxsplit=1)[0] if text else ""


def program_exists(root: Path, program: str) -> bool:
    """Tell if the system finds the program: a file, or a name on the PATH."""
    if not program or "{" in program:  # a place that the checks fill, such as `{folder}`
        return True
    if "/" in program or "\\" in program:
        return Path(program).is_file() or (root / program).is_file()
    return shutil.which(program) is not None


def program_problems(root: Path, table: dict[str, Tool]) -> list[str]:
    """Return a line for each program of the Tools table that the system does not find.

    A row of two checks gives one line that names both. The check `install` is not here: its run
    shows that fault. A row `not applicable`, and the two rows with no command, have no program.
    """
    missing: dict[str, list[str]] = {}
    for name, tool in table.items():
        if name == "install" or name in NO_COMMAND or not tool.command:
            continue
        program = program_of(tool.command)
        if not program_exists(root, program):
            missing.setdefault(program, []).append(name)
    return [
        f"The tool of the check {', '.join(names)} does not start: the program {program} is not "
        "found."
        for program, names in missing.items()
    ]


def package_problems(table: dict[str, Tool]) -> list[str]:
    """Return a line for each row that a package needs, when the row `build` has a command.

    With no command `install-package`, the package installs nowhere. With an empty Report cell of
    `build`, the build names no package file. A build session cannot repair either (DEC-110).
    """
    build = table.get("build")
    if build is None or not build.command:
        return []
    install = table.get("install-package")
    problems = []
    if install is None or not install.command:
        problems.append(
            "The check build has a command, but the check install-package has none: the package "
            "installs nowhere, so the e2e and ui tests would run on an empty folder."
        )
    if not build.report:
        problems.append(
            "The check build has a command, but its Report cell is empty: it names no package file."
        )
    return problems


def part_problems(root: Path) -> list[str]:
    """Return a line for each row of Approved parts whose Check does not end with 0 (DEC-072)."""
    problems = []
    for row in documents.table(root, "design", PARTS_TITLE):
        command = row.get("Check", "").strip().strip("`").strip()
        kind = row.get("Kind", "").strip()
        part = row.get("Part", "").strip()
        if not command:
            problems.append(f"The {kind} {part} has no check command: its Check cell is empty.")
            continue
        done = check.run_command(root, command, PART_SECONDS)
        if done.code != 0 or done.timed_out:
            problems.append(failure(f"The {kind} {part}", done, "is missing"))
    return problems


def python_problems(root: Path) -> list[str]:
    """Return a line when no Python 3.12 or later is on the PATH (DEC-001)."""
    for entry in PYTHONS:
        name, *options = entry.split()
        program = shutil.which(name)  # the file that the PATH gives, not a name for the system
        if program is None:
            continue
        command = subprocess.list2cmdline([program, *options, "--version"])
        done = check.run_command(root, command, PROBE_SECONDS)
        found = PYTHON_VERSION.search(done.output)
        if done.code == 0 and found and (int(found[1]), int(found[2])) >= MINIMUM_PYTHON:
            return []
    return ["No Python 3.12 or later is on the PATH. The scripts of Sherpa need it."]


def sign_in_problems(root: Path) -> list[str]:
    """Return a line for each of `claude` and `gh` that has no sign-in (DEC-072)."""
    problems = []
    for name in SIGN_INS:
        program = shutil.which(name)
        if program is None:
            problems.append(f"The program {name} is not on the PATH.")
            continue
        command = subprocess.list2cmdline([program, "auth", "status"])
        done = check.run_command(root, command, PROBE_SECONDS)
        if done.code != 0 or done.timed_out:
            problems.append(failure(f"The sign-in of {name}", done, "is missing"))
    return problems


def state_of(code: str) -> str:
    """Return how git shows a file with the two letters of `status --porcelain`."""
    if code == "??":
        return "untracked"
    staged, changed = code[0] not in " ?", code[1] not in " ?"
    return {(True, True): "staged and changed", (True, False): "staged"}.get(
        (staged, changed), "changed"
    )


def commit_problems(root: Path) -> list[str]:
    """Return a line for each file that git shows as untracked, changed or staged."""
    try:
        output = check.git(root, "status", "--porcelain", "-z", "--untracked-files=all")
    except check.CheckError as error:
        return [f"The files of the project cannot be read: {error}"]
    entries = [item.decode("utf-8", errors="replace") for item in output.split(b"\0") if item]
    problems, skip = [], False
    for entry in entries:
        if skip:  # the old path of a rename or a copy
            skip = False
            continue
        skip = entry[0] in RENAMED or entry[1] in RENAMED
        problems.append(f"{entry[3:]} has no commit: git shows it as {state_of(entry[:2])}.")
    return problems


def _readable(find: Callable[[Path], list[str]], root: Path, files: str) -> list[str]:
    """Return the lines of a document check, or one line when a file cannot be read."""
    try:
        return find(root)
    except (UnicodeDecodeError, OSError) as error:
        return [f"{files} cannot be read: {error}"]


def start_problems(root: Path) -> list[str]:
    """Run the command `install`, then return one line for each problem of the start (START-001).

    The project is ready when the list is empty. The call changes no tracked file, but the command
    `install` can: a file that it changes is a line of the list too.
    """
    table, table_lines = tools_table(root)
    problems = install_problems(root, table)  # first: the checks below need what it installs
    problems += _readable(spec_coverage.spec_problems, root, "docs/spec.md")
    problems += _readable(
        spec_coverage.consistency_problems, root, "docs/spec.md, docs/design.md or docs/plan.md"
    )
    problems += approval_problems(root) + table_lines + program_problems(root, table)
    problems += package_problems(table)
    problems += _readable(part_problems, root, "docs/design.md")
    problems += python_problems(root) + sign_in_problems(root)
    problems += commit_problems(root)  # last: the command `install` can change a file
    return list(dict.fromkeys(problems))


def fix_milestone(names: list[str]) -> Milestone:
    """Return the fix milestone for the failed fast checks, with the number 0 (START-003)."""
    steps = tuple(
        f"Make the check {name} pass: run `python scripts/check.py --fast`, read what {name} "
        "says, and repair the cause."
        for name in names
    )
    return Milestone(
        id=0,
        title=f"Repair the failed fast checks: {', '.join(names)}",
        model=FIX_MODEL,
        effort=FIX_EFFORT,
        requirements=(),
        examples=(),
        module="",
        depends_on=(),
        build=steps,
        human_test=(),
        fixes=(),
        stays="",
    )


def first_fix(root: Path) -> Milestone | None:
    """Run the fast checks, and add one fix milestone when a check fails (START-003).

    A check that passed on the same files and the same installed packages does not run again
    (CHK-001). A fault that stops the checks (a wrong Tools table, git) is a line of
    `start_problems`, so it gives `None` here. A fault of a file (an `OSError`) is not caught. A
    second call with the same failure gives the open fix milestone that the first call added.

    Returns:
        The milestone that is now in the plan, with its number, or None when no check failed.
    """
    try:
        results = check.checks_of_mode(root, check.FAST)
    except (check.CheckError, ValueError):
        return None
    failed = [item.name for item in results if item.state == "failed"]
    if not failed:
        return None
    wanted = fix_milestone(failed)
    for item in documents.milestones(root):
        if item.title == wanted.title and not item.stays:
            return item
    number = documents.add_milestone(root, wanted)
    return next(item for item in documents.milestones(root) if item.id == number)
