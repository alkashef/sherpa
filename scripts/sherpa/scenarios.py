"""The hidden scenarios of a version: their folder, their run and their faults (M21).

SCEN-001 and SCEN-002, by point 37, DEC-128, DEC-129 and DEC-132. At the start of a run, one session
of the role `test` writes end-to-end scenarios from the spec, in a folder with no code
(`write_scenarios`). A scenario is a file that the row `e2e` or `ui` of the Tools table selects. The
scenarios go to `<home>/.sherpa/<project>-<hash>/scenarios/` (`guard.scenarios_folder`), outside
the project, and the guard refuses each tool call of the role `build` that names that folder.

After the last milestone, `scenario_faults` copies the scenarios into a temporary worktree of HEAD,
and runs each one alone against the installed package. A scenario of a requirement that stays in
the plan does not run. A scenario that fails goes to one session of the role `test`, which compares
it with the spec one time. When the session changes the scenario, the scenario was wrong: the
hidden folder gets the new text, and the scenario runs again one time. Else the scenario is right,
and the fault holds only the requirement ID and the symptom, never a line of the scenario. A new
scenario file of that session is the second scenario of the requirement: it goes to the hidden
folder, and it runs after the fix.
"""

import contextlib
import os
import shutil
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import check
import spec_coverage

from sherpa import documents, guard, new_tests, repository, sessions
from sherpa.documents import Milestone, Tool
from sherpa.faults import Fault
from sherpa.new_tests import ChangedTests
from sherpa.package import (
    TOOL_KIND,
    CasesRun,
    Package,
    installed,
    run_batch,
    runner_folder,
    setting,
    unproved_faults,
)

ROLE: Final = "test"
SKILL: Final = "/write-scenarios"
SOURCE: Final = "scenarios"  # the source of a fault of a hidden scenario
FINISHED: Final = "finished"
ROWS: Final = ("e2e", "ui")  # the rows whose files are scenarios
BEHAVIOR: Final = "behavior"
TRIES: Final = 2  # the session that writes the scenarios gets one more try (point 35)
SHORT_LINE: Final = 3  # a line of a scenario with fewer signs, such as `)`, tells nothing of it
HIDDEN_NOTE: Final = "The message repeats a line of the scenario, so it is not shown."
VERSION_FILE: Final = "version"  # beside the hidden folder: the version of its scenarios


@dataclass(frozen=True)
class Place:
    """Where the scenarios run: the root, the worktree, the installed package and the rows."""

    root: Path
    worktree: Path
    installed: Path
    rows: Mapping[str, Tool]


# The scenarios and their requirements.


def scenario_rows(table: Mapping[str, Tool]) -> dict[str, Tool]:
    """Return the rows `e2e` and `ui` that have a command and a Files cell."""
    return {
        name: tool
        for name in ROWS
        if (tool := table.get(name)) is not None and tool.command and tool.files
    }


def row_of(rows: Mapping[str, Tool], name: str) -> Tool | None:
    """Return the first row whose Files cell selects the file, or None."""
    return next((tool for tool in rows.values() if check.matches(name, tool.files)), None)


def hidden_files(folder: Path) -> dict[str, bytes]:
    """Return each file below the folder, by its path below it with `/`, with its bytes."""
    found: dict[str, bytes] = {}
    for top, _, names in os.walk(folder):
        for name in names:
            path = Path(top, name)
            if path.is_file() and not path.is_symlink():
                found[path.relative_to(folder).as_posix()] = path.read_bytes()
    return dict(sorted(found.items()))


def save(folder: Path, files: Mapping[str, bytes]) -> None:
    """Write each scenario into the hidden folder at its path in the project."""
    for name, data in files.items():
        new_tests.put(folder, name, data)


def requirement_ids(root: Path) -> list[str]:
    """Return the ID of each requirement row of docs/spec.md that is not withdrawn."""
    return spec_coverage.spec_ids_of(spec_coverage.read_lines(documents.path_of(root, "spec")))


def requirements_of(name: str, data: bytes, ids: Sequence[str]) -> list[str]:
    """Return the requirements that a scenario names in its path or its text (DEC-004)."""
    text = f"{name}\n{data.decode('utf-8', errors='replace')}"
    return [found for found in ids if new_tests.id_pattern(found).search(text)]


def staying_requirements(root: Path) -> set[str]:
    """Return each requirement of a milestone that stays in the plan (its entry Stays)."""
    return {
        item
        for milestone in documents.milestones(root)
        if milestone.stays
        for item in milestone.requirements
    }


def scenarios_of(change: ChangedTests, rows: Mapping[str, Tool]) -> dict[str, bytes]:
    """Return each new or changed file of a session that the row `e2e` or `ui` selects."""
    return {
        name: data
        for name, data in change.files.items()
        if data is not None and row_of(rows, name) is not None
    }


# The session that writes the scenarios (SCEN-001).


def write_prompt(milestones: Sequence[Milestone], rows: Mapping[str, Tool]) -> str:
    """Return the prompt of the session that writes the scenarios of the milestones."""
    requirements = list(dict.fromkeys(item for m in milestones for item in m.requirements))
    examples = list(dict.fromkeys(item for m in milestones for item in m.examples))
    files = ", ".join(f"{name}: {', '.join(tool.files)}" for name, tool in rows.items())
    return "\n".join(
        [
            SKILL,
            "Write the hidden end-to-end scenarios of this version from docs/spec.md and "
            "docs/design.md. The folder holds no code: do not look for it.",
            f"The requirements: {', '.join(requirements)}.",
            f"The acceptance examples: {', '.join(examples) or 'none'}.",
            "Write each scenario as a new test file that a row of the Tools table selects "
            f"({files}).",
            "The name of each test of a scenario holds the ID of its requirement, as `calc_001` "
            "for CALC-001. The scenarios run against the installed package after the last "
            "milestone.",
        ]
    )


def written_change(root: Path, prompt: str) -> ChangedTests | None:
    """Run the session that writes the scenarios in a new folder, and give its change, or None.

    The folder holds the spec, the design and the test files of HEAD, and no code (point 22). It
    goes away at the end. A session that does not finish gets one more try.
    """
    head = repository.commit_of(root, "HEAD")
    for _ in range(TRIES):
        folder = new_tests.make_folder(root, head, [])
        try:
            report = sessions.run_session(root, ROLE, prompt, None, folder)
            if report.state == FINISHED:
                return new_tests.read_change(folder, 0, head)
        finally:
            new_tests.discard(folder)
    return None


def _store(hidden: Path, version: str, written: Mapping[str, bytes]) -> None:
    """Save the scenarios of this version into the hidden folder (DEC-142).

    The folder first loses its scenarios when the file `version` beside it names another version.
    """
    marker = hidden.parent / VERSION_FILE
    try:
        same = marker.read_text(encoding="utf-8").strip() == version
    except OSError:
        same = False
    if not same:
        shutil.rmtree(hidden, ignore_errors=True)
    save(hidden, written)
    marker.write_text(f"{version}\n", encoding="utf-8")


def write_scenarios(root: Path, milestones: Sequence[Milestone]) -> list[Fault]:
    """Write the hidden scenarios of the requirements of the milestones (SCEN-001, DEC-142).

    One session of the role `test` writes them in a folder outside the root with no code. Each new
    or changed file that the row `e2e` or `ui` selects goes to the hidden folder. The folder first
    loses the scenarios of an earlier version, and keeps those of an earlier run of this version,
    whose milestones left the plan. Nothing goes into the root or into a commit. With no row `e2e`
    or `ui`, or no requirement, no session starts. A session that does not finish two times, or
    that finishes and writes no scenario, removes the hidden folder and gives one fault of the kind
    `tool` with the source `scenarios`: the version has no scenario.

    Raises:
        ValueError: If the Tools table cannot be read, it has no row `test-files` with files, or
            the spec names no version.
        check.CheckError: If git fails.
    """
    root = Path(root)
    rows = scenario_rows(documents.tools(root))
    if not rows or not any(milestone.requirements for milestone in milestones):
        return []
    version = repository.version_name(root)
    change = written_change(root, write_prompt(milestones, rows))
    hidden = guard.scenarios_folder(root)
    if change is None:
        shutil.rmtree(hidden, ignore_errors=True)
        text = "The session that writes the hidden scenarios did not finish two times."
        return [Fault(TOOL_KIND, text, SOURCE)]
    written = scenarios_of(change, rows)
    if not written:  # it finished, so it gets no second try (DEC-136)
        shutil.rmtree(hidden, ignore_errors=True)
        text = (
            "The session that writes the hidden scenarios wrote no scenario that the row e2e or ui"
            " selects."
        )
        return [Fault(TOOL_KIND, text, SOURCE)]
    _store(hidden, version, written)
    return []


# The run of the scenarios (SCEN-002).


def run_one(place: Place, name: str) -> CasesRun:
    """Run one scenario alone in the worktree, against the installed package, and read its report.

    The command of its row gets the installed folder in `{folder}` and in SHERPA_PACKAGE.
    """
    tool = row_of(place.rows, name)
    if tool is None or check.FILES not in tool.command or not tool.report:
        return CasesRun([], f"The row of {name} has no {check.FILES} or no report.", True)
    command = tool.command.replace(check.FOLDER, check.quoted([str(place.installed)]))
    extra = setting(place.worktree, place.installed)
    runs = [
        run_batch(place.worktree, part, place.worktree / tool.report, extra)
        for part in check.batches(command, place.worktree, [name])
    ]
    cases = [case for ran in runs for case in ran.cases]
    return CasesRun(cases, "".join(ran.output for ran in runs), any(ran.failed for ran in runs))


def failed(ran: CasesRun) -> bool:
    """Tell if a run of a scenario has a test that failed or has an error."""
    return any(case.state in check.BAD_CASES for case in ran.cases)


def hidden_text(text: str, scenario: bytes) -> str:
    """Return the text with no line that holds a line of the scenario (DEC-129(5))."""
    lines = scenario.decode("utf-8", errors="replace").splitlines()
    parts = {line.strip() for line in lines if len(line.strip()) >= SHORT_LINE}
    kept = [line for line in text.splitlines() if not any(part in line for part in parts)]
    return "\n".join(kept)


def symptom_fault(ran: CasesRun, scenario: bytes, requirements: Sequence[str]) -> Fault:
    """Return the fault of a right scenario that failed: the requirement ID and the symptom.

    The symptom is the message of each failed case, as the report gives it. The requirement is the
    one that the name of a failed case holds, else the first one of the scenario.
    """
    bad = [case for case in ran.cases if case.state in check.BAD_CASES]
    named = [
        found
        for case in bad
        for found in requirements
        if new_tests.id_pattern(found).search(f"{case.classname} {case.name}")
    ]
    requirement = next(iter([*named, *requirements]), "")
    messages = [case.message or (case.text.strip().splitlines() or [""])[-1] for case in bad]
    shown = hidden_text("\n".join(message.strip() for message in messages), scenario)
    head = f"A hidden scenario of {requirement or 'the version'} failed on the installed package."
    return Fault(BEHAVIOR, f"{head}\n{shown or HIDDEN_NOTE}", SOURCE, requirement)


def unproved_fault(ran: CasesRun, scenario: bytes, requirements: Sequence[str]) -> list[Fault]:
    """Return the fault of a run of a scenario that proves nothing, with no line of the scenario."""
    where = f"of a hidden scenario of {', '.join(requirements) or 'the version'}"
    return [
        Fault(found.kind, hidden_text(found.text, scenario), found.source, found.requirement)
        for found in unproved_faults(ran, SOURCE, where)
    ]


def compare_prompt(name: str, requirements: Sequence[str], ran: CasesRun) -> str:
    """Return the prompt of the session that compares a failed scenario with the spec."""
    bad = [case for case in ran.cases if case.state in check.BAD_CASES]
    failures = [f"- {case.name}: {case.message or case.state}" for case in bad]
    return "\n".join(
        [
            SKILL,
            f"The hidden scenario {name} of {', '.join(requirements) or 'the version'} failed on "
            "the installed package. Compare it with docs/spec.md one time.",
            "The failures:",
            *failures,
            "If the scenario does not follow the spec, correct it in its file, and write nothing "
            "else. If it follows the spec, do not change it: write one second scenario of the same "
            "requirement, in a new test file.",
        ]
    )


def compared_change(root: Path, name: str, data: bytes, prompt: str) -> ChangedTests | None:
    """Run the session of the comparison in a folder that holds the scenario, and give its change.

    A session that does not finish gives None: it compared nothing.
    """
    head = repository.commit_of(root, "HEAD")
    folder = new_tests.make_folder(root, head, [ChangedTests(0, head, {name: data})])
    try:
        report = sessions.run_session(root, ROLE, prompt, None, folder)
        return new_tests.read_change(folder, 0, head) if report.state == FINISHED else None
    finally:
        new_tests.discard(folder)


def compare(place: Place, name: str, data: bytes, ran: CasesRun) -> list[Fault]:
    """Compare a failed scenario with the spec one time, and give its fault, or none.

    A changed scenario was wrong: it goes to the hidden folder and runs again one time, with the
    requirements that its new text names. A scenario that the session left as it was, deleted, or
    did not compare is right: its failure is a fault. A new scenario of the session goes to the
    hidden folder.
    """
    root = place.root
    ids = requirement_ids(root)
    requirements = requirements_of(name, data, ids)
    change = compared_change(root, name, data, compare_prompt(name, requirements, ran))
    hidden = guard.scenarios_folder(root)
    if change is not None:
        save(
            hidden,
            {key: text for key, text in scenarios_of(change, place.rows).items() if key != name},
        )
    corrected = change.files.get(name) if change is not None else None
    if corrected is not None and corrected != data:
        save(hidden, {name: corrected})
        new_tests.put(place.worktree, name, corrected)
        data, ran = corrected, run_one(place, name)
        requirements = requirements_of(name, data, ids)
    if failed(ran):
        return [symptom_fault(ran, data, requirements)]
    return unproved_fault(ran, data, requirements)


def run_scenario(place: Place, name: str, data: bytes) -> list[Fault]:
    """Run one scenario, compare it when it fails, and give its faults."""
    ran = run_one(place, name)
    if failed(ran):
        return compare(place, name, data, ran)
    return unproved_fault(ran, data, requirements_of(name, data, requirement_ids(place.root)))


def runnable(root: Path, rows: Mapping[str, Tool]) -> dict[str, bytes]:
    """Return the hidden scenarios that run now: a row selects them, and no requirement stays."""
    ids = requirement_ids(root)
    staying = staying_requirements(root)
    return {
        name: data
        for name, data in hidden_files(guard.scenarios_folder(root)).items()
        if row_of(rows, name) is not None
        and not staying.intersection(requirements_of(name, data, ids))
    }


@contextlib.contextmanager
def place_of(root: Path, built: Package, rows: Mapping[str, Tool]) -> Iterator[Place]:
    """Install the package and make a worktree of HEAD with the dependency links of the root.

    When SHERPA_PACKAGE names the folder of the install of the runner, the scenarios use that
    install, and the package does not install a second time (DEC-135). At the end, the worktree and
    the folder of an install of this call go away.
    """
    table = documents.tools(root)
    head = repository.commit_of(root, "HEAD")
    with contextlib.ExitStack() as stack:
        folder = runner_folder() or stack.enter_context(installed(root, built))
        worktree = stack.enter_context(repository.worktree(root, head))
        stack.enter_context(new_tests.dependency_links(root, worktree, table))
        yield Place(root, worktree, folder, rows)


def scenario_faults(root: Path, package: Package) -> list[Fault]:
    """Run the hidden scenarios against the installed package, and give their faults (SCEN-002).

    Each scenario runs alone in a temporary worktree of HEAD, but not a scenario of a requirement
    that stays in the plan. A failed scenario goes to one comparison with the spec (`compare`). A
    fault holds the requirement ID and the symptom, and no line of the scenario (DEC-129).

    Raises:
        ValueError: If the Tools table cannot be read, or the package has no proof (PKG-003).
        RuntimeError: If the package does not install or start.
        check.CheckError: If git fails.
    """
    root = Path(root)
    rows = scenario_rows(documents.tools(root))
    chosen = runnable(root, rows)
    if not chosen:
        return []
    with place_of(root, package, rows) as place:
        for name, data in chosen.items():
            new_tests.put(place.worktree, name, data)
        return [fault for name, data in chosen.items() for fault in run_scenario(place, name, data)]
