"""The content of the run report, and the answers of the human tests (M23).

REP-001 and REP-002, by point 39, DEC-013 and DEC-149. `run_report` reads the records of one run in
`.claude/logs/run.jsonl` and the plan: the stops, the milestones that stay, the questions, the
decisions, the findings that stay, the human tests and the checks of the version and the release.
It writes nothing.

A human test is a record `human` with the state `open`. It leaves the plan when its milestone
passes, so the log keeps it. An answer is a record `human` with the state `passed` or `failed` and
the SHA-256 of the package that the human tested. An answer for an older package does not prove a
new one, so the test needs the human again. A failed test becomes one fix milestone of the next run.
"""

import hashlib
import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import check
from check import CheckResult

from sherpa import documents, fixes, records, repository
from sherpa.documents import Milestone
from sherpa.faults import Fault
from sherpa.start_checks import FIX_EFFORT, FIX_MODEL

HUMAN: Final = "human"
OPEN: Final = "open"
PASSED: Final = "passed"
FAILED: Final = "failed"
FINDING_SOURCES: Final = ("review", "use")  # the sources of a finding (DEC-140(6))
PROOF_GROUPS: Final = ("full checks", "hidden scenarios", "release checks")  # DEC-152(1)
PLAN_FILE: Final = "docs/plan.md"
KINDS: Final = ("stop", "fault", "decision", "check")  # the records of a run that it reads
BUILD: Final = "build"  # the row of the Tools table that names the package
RUN_VARIABLE: Final = "SHERPA_RUN"
_RUN_SETTING: Final = threading.Lock()  # one record at a time changes the variable
OK: Final = 200
NOT_FOUND: Final = 404
STALE: Final = 409
BROKEN: Final = 500


@dataclass(frozen=True)
class Report:
    """What the run report shows. The tuples hold one text for each item, except as named."""

    stops: tuple[str, ...]
    staying: tuple[Milestone, ...]
    questions: tuple[str, ...]
    decisions: tuple[str, ...]
    findings: tuple[Fault, ...]
    human_tests: tuple[str, ...]
    checks: tuple[CheckResult, ...]


@dataclass(frozen=True)
class OpenTest:
    """A human test: the line of its open record in the log, its requirement and its steps."""

    line: int
    requirement: str
    steps: str

    @property
    def key(self) -> tuple[str, str]:
        """Return what an answer must repeat to be the answer of this test."""
        return self.requirement, self.steps

    @property
    def text(self) -> str:
        """Return the requirement and the steps, on one line."""
        return f"{self.requirement}: {' '.join(self.steps.splitlines())}"


def _true(value: object) -> bool:
    """Say if a field of a record is true: a JSON `true`, or the text `true`, or the number 1."""
    return value is True or str(value).lower() in ("true", "1")


def _number(value: object) -> int:
    """Return the number of a field of a record, or -1 when it is not a whole number."""
    try:
        return int(str(value))
    except ValueError:
        return -1


def _seconds(value: object) -> float:
    """Return the seconds of a field of a record, or 0 when it is not a number."""
    try:
        return float(str(value))
    except ValueError:
        return 0.0


def _text(record: dict[str, Any], name: str) -> str:
    """Return a field of a record as text, with no spaces at its ends."""
    return str(record.get(name, "")).strip()


def last_run(root: Path) -> str:
    """Return the run of the last record `run` of the log, or "" when the log has none."""
    runs = records.read(root, "run")
    return str(runs[-1].get("run", "")) if runs else ""


def run_ended(root: Path) -> bool:
    """Say if the last record `run` of the log has the event `end`."""
    runs = records.read(root, "run")
    return bool(runs) and runs[-1].get("event") == "end"


def package_checksum(root: Path) -> str:
    """Return the SHA-256 of the package now, or "" when the project has no package file.

    The package is the file that the Report cell of the row `build` names (DEC-105(1)). The report
    builds nothing: a table with no such row, or a file that is not there, gives "".
    """
    try:
        row = documents.tools(root).get(BUILD)
        path = root / row.report if row is not None and row.report else None
        return hashlib.sha256(path.read_bytes()).hexdigest() if path is not None else ""
    except (OSError, ValueError):
        return ""


def _numbered(root: Path) -> list[tuple[int, dict[str, Any]]]:
    """Return each record `human` of the whole log with the number of its line, from 1."""
    path = root / records.LOG
    if not path.is_file():
        return []
    found: list[tuple[int, dict[str, Any]]] = []
    for number, raw in enumerate(path.read_bytes().split(records.END), 1):
        record = records.record_of(raw) if raw.strip() else None
        if record is not None and record.get("kind") == HUMAN:
            found.append((number, record))
    return found


def _opened(found: list[tuple[int, dict[str, Any]]]) -> dict[tuple[str, str], OpenTest]:
    """Return the last open record of each human test, by its requirement and its steps."""
    tests: dict[tuple[str, str], OpenTest] = {}
    for number, record in found:
        if record.get("state") == OPEN:
            test = OpenTest(number, _text(record, "requirement"), _text(record, "steps"))
            tests[test.key] = test
    return tests


def needs_human(root: Path) -> list[OpenTest]:
    """Return each human test with no answer for the package now (DEC-149(2)).

    The records come from the whole log, whatever their run, because a human test outlives its run.
    """
    found = _numbered(root)
    checksum = package_checksum(root)
    answered = {
        (_text(record, "requirement"), _text(record, "steps")): number
        for number, record in found
        if record.get("state") in (PASSED, FAILED) and record.get("sha256") == checksum
    }
    # An answer counts only when it comes after the last open record of its test: a failed test
    # that the lane opens again needs the human again, with the same package.
    return [test for key, test in _opened(found).items() if answered.get(key, 0) < test.line]


def _fault(record: dict[str, Any]) -> Fault:
    """Return the fault of a record `fault`."""
    return Fault(
        kind=_text(record, "fault"),
        text=_text(record, "text"),
        source=_text(record, "source"),
        requirement=_text(record, "requirement"),
        module=_text(record, "module"),
    )


def fault_text(fault: Fault) -> str:
    """Return the text of a question or a finding: the fault, its kind, source and requirement."""
    place = f"{fault.kind} from {fault.source}"
    return f"{fault.text} ({place}{', ' + fault.requirement if fault.requirement else ''})"


def _decision(record: dict[str, Any]) -> str:
    """Return the text of a decision: the decision, its reason and its cost."""
    number = _number(record.get("milestone"))
    where = f"M{number}: " if number > 0 else ""
    text = f"{where}{_text(record, 'decision')} Reason: {_text(record, 'reason')}"
    return f"{text} Cost if wrong: {_text(record, 'cost')}"


def _check(record: dict[str, Any]) -> CheckResult:
    """Return the result of a record `check`."""
    return CheckResult(
        name=_text(record, "name"),
        state=_text(record, "state"),
        detail=_text(record, "detail"),
        seconds=_seconds(record.get("seconds")),
        cached=_true(record.get("cached")),
    )


def run_report(root: Path, run: str, tests: list[OpenTest] | None = None) -> Report:
    """Return the run report of the run `run` (REP-001).

    The stops, the questions, the decisions, the findings and the checks are the records of that
    run. A question is a record `fault` that stays, and a finding is such a record with the source
    `review` or `use`. The checks are the version checks and the release checks: the records
    `check` with the milestone 0. The milestones that stay come from the plan, and the human tests
    from the whole log. A run of "" has no record. A caller that has `needs_human(root)` already
    gives it as `tests`, so that the log and the package are read one time (DEC-151).
    """
    tests = needs_human(root) if tests is None else tests
    found = [record for record in records.read(root) if record.get("run") == run and run]
    of_kind = {kind: [r for r in found if r.get("kind") == kind] for kind in KINDS}
    left = [_fault(record) for record in of_kind["fault"] if _true(record.get("stays"))]
    return Report(
        stops=tuple(f"{_text(r, 'cause')}: {_text(r, 'reason')}" for r in of_kind["stop"]),
        staying=tuple(milestone for milestone in documents.milestones(root) if milestone.stays),
        questions=tuple(fault_text(fault) for fault in left),
        decisions=tuple(_decision(record) for record in of_kind["decision"]),
        findings=tuple(fault for fault in left if fault.source in FINDING_SOURCES),
        human_tests=tuple(test.text for test in tests),
        checks=tuple(_check(r) for r in of_kind["check"] if _number(r.get("milestone")) == 0),
    )


# --- the answer of the human ----------------------------------------------------------------------


def _requirements(test: OpenTest) -> tuple[str, ...]:
    """Return the requirement IDs that the requirement of a test names."""
    return documents.ids_in([test.requirement])


def _built(root: Path, requirements: tuple[str, ...]) -> tuple[tuple[int, ...], str]:
    """Return the milestones that built the requirements, and the first module of `built_by`.

    A requirement that no milestone built gives no milestone. A project that git cannot read, such
    as a project with no commit, gives no milestone and no module.
    """
    numbers: set[int] = set()
    module = ""
    for requirement in requirements:
        try:
            number, found = repository.built_by(root, requirement)
        except check.CheckError:
            continue
        if number:
            numbers.add(number)
            module = module or found
    return tuple(sorted(numbers)), module


def fix_of(test: OpenTest, module: str, built: tuple[int, ...]) -> Milestone:
    """Return the fix milestone of a failed human test, with the number 0 (REP-002, DEC-149(4)).

    The steps of the test are its build steps, one for each line. They are its human test too, so
    the human tests the repair again.
    """
    steps = tuple(line.strip() for line in test.steps.splitlines() if line.strip())
    requirements = _requirements(test)
    return Milestone(
        id=0,
        title=f"Fix the human test of {', '.join(requirements)}",
        model=FIX_MODEL,
        effort=FIX_EFFORT,
        requirements=requirements,
        examples=(),
        module=module,
        depends_on=(),
        build=steps,
        human_test=steps,
        fixes=built,
        stays="",
    )


def _commit_fix(root: Path, milestone: Milestone) -> str:
    """Add the fix milestone to the plan and commit the plan alone. Give "" or the error text.

    A fault leaves the plan file as it was.
    """
    path = root / PLAN_FILE
    before = path.read_bytes()
    try:
        added = fixes.add(root, milestone)
        documents.commit_paths(root, [PLAN_FILE], f"Plan of the next run: M{added.id}")
    except (OSError, RuntimeError, ValueError) as error:
        path.write_bytes(before)
        return str(error)
    return ""


def _add(root: Path, kind: str, **fields: str) -> None:
    """Add a record that belongs to the run of the last record `run`, so its report shows it.

    The human answers after the run ended, when `SHERPA_RUN` has no value. The variable has the
    run only while the record is written.
    """
    with _RUN_SETTING:
        before = os.environ.get(RUN_VARIABLE)
        os.environ[RUN_VARIABLE] = last_run(root)
        try:
            records.add(root, kind, **fields)
        finally:
            if before is None:
                os.environ.pop(RUN_VARIABLE, None)
            else:
                os.environ[RUN_VARIABLE] = before


def _question_for(test: OpenTest) -> dict[str, str]:
    """Return the fields of the record `fault` that is the question of a test with no module."""
    text = f"The human test of {test.requirement} failed, and no module built it: {test.steps}"
    return {
        "fault": "behavior",
        "text": " ".join(text.split()),
        "source": HUMAN,
        "requirement": test.requirement,
        "module": "",
        "stays": "true",
    }


def _plan_fix(root: Path, test: OpenTest) -> str:
    """Make the fix of a failed test. Give "" when it worked, else the reason that it did not.

    With no module from `built_by`, the plan stays as it is and the test is a question.
    """
    built, module = _built(root, _requirements(test))
    if not module:
        _add(root, "fault", **_question_for(test))
        return ""
    return _commit_fix(root, fix_of(test, module, built))


def _test_at(root: Path, line: int) -> OpenTest | None:
    """Return the human test whose open record is at this line of the log, or None."""
    return next(iter(_opened([(n, r) for n, r in _numbered(root) if n == line]).values()), None)


def answer(root: Path, line: int, verdict: str, shown: str) -> tuple[int, str]:
    """Record the answer of the human to one test, and give the HTTP status and a text (REP-002).

    `line` is the line of the open record of the test, and `shown` is the checksum of the package
    that the page of the human showed. A test that the log does not hold gets 404. A run that has
    not ended, a page of an older package, or a test that already has an answer for this package,
    gets 409, and nothing is written. A failed answer first makes the fix milestone and commits the
    plan (DEC-149(4)). A fault of that step gets 500, and no answer is written.
    """
    test = _test_at(root, line)
    if test is None:
        return NOT_FOUND, f"The log has no human test at line {line}."
    if not run_ended(root):
        return STALE, "The run has not ended. Answer after the run."
    if shown != package_checksum(root):
        return STALE, "The package changed after the page was made. Refresh and test again."
    if test.key not in {open_test.key for open_test in needs_human(root)}:
        return STALE, "This test has an answer for this package already."
    problem = _plan_fix(root, test) if verdict == FAILED else ""
    if problem:
        return BROKEN, problem
    _add(
        root,
        HUMAN,
        requirement=test.requirement,
        state=verdict,
        steps=test.steps,
        sha256=shown,
    )
    return OK, json.dumps({"answered": verdict})
