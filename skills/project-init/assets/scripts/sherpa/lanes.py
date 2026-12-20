"""The build lane: one milestone from its tests to its merge, with one more try (M16).

LANE-001 to LANE-005, by points 18, 23, 24, 25 and 35, DEC-004, DEC-090, DEC-092 and DEC-095.
`build_milestone` takes the change of a test session. Each round makes a clean branch from the
version, applies the tests, checks them one time (TEST-003), starts a fresh build session and runs
the gate. When the gate passes, the milestone leaves the plan, and the runner commits it and merges
it into the version. When the second try fails, the milestone stays in the plan with its reason,
its tests wait for the next run in `.claude/pending-tests/`, and only its helpers and fakes go into
the version.

`gate` is the fast checks of `check.py`, and then each requirement of the milestone must be in the
name of a test that passed (DEC-004). No step raises an exception for the fault of one milestone:
an exception that nobody expects is a record `stop` and a failed outcome of its milestone only.
"""

import shutil
import sys
import time
import traceback
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

import check

from sherpa import documents, new_tests, records, reports, repository, sessions
from sherpa.documents import Milestone, Tool
from sherpa.new_tests import ChangedTests

PASSED: Final = "passed"
FAILED: Final = "failed"
FINISHED: Final = "finished"  # the state of a session that ended well
TRIES: Final = 2  # a failed try gets one more try in a fresh session (LANE-002)
BUILD_ROLE: Final = "build"
TEST_ROLE: Final = "test"
PENDING: Final = Path(".claude") / "pending-tests"  # the tests that wait for the next run (DEC-088)
EXAMPLES: Final = "Acceptance examples"  # the table of the spec that names the examples
STOP_CAUSE: Final = "unexpected-error"  # the cause of the record `stop` of an exception
REASON_CHARACTERS: Final = 1000  # a tool output in a reason keeps only its end
NO_JOIN: Final = "the test file does not join the test files of the version, so it has their text."
BUILD_RULES: Final = (
    "Do not change a test file, a locked file, docs/ (but docs/user/), .claude/, .githooks/,",
    ".github/, scripts/ or CLAUDE.md.",
    "While you work, run only the tests of this milestone. Before your report, run",
    "`python scripts/check.py --fast` one time, and repair each failure that it shows.",
    "Do not commit, push or merge: the runner does the git work.",
    "If a test goes against docs/spec.md, do not change the test. Write this line, and end:",
    "TESTFAULT: <test> | <requirement ID> | <reason from the spec>",
    "If you cannot build a requirement, for example because a library does not install, write",
    "this line, and build the other requirements:",
    "CANNOT: <requirement ID> | <reason>",
)


@dataclass(frozen=True)
class Outcome:
    """The end of the build of one milestone: its state and its reason.

    The state is `passed`, `failed` or `waits`. A failed or a waiting milestone has a reason.
    """

    state: str
    reason: str


@dataclass
class Build:
    """The state of the build of one milestone, from one round to the next."""

    root: Path
    milestone: Milestone  # the milestone as the plan has it
    change: ChangedTests  # the tests that each round applies
    unchecked: ChangedTests | None  # the tests that the check did not run yet (TEST-003, DEC-094)
    base: str = ""  # the commit of the version that the branch of the round starts from
    tries: int = 0  # the sessions that count as a try (LANE-002, DEC-095)
    decided: bool = False  # a finished test session decided on the TESTFAULT lines (LANE-005)
    repaired: bool = False  # a finished test session repaired the problems of the check (point 23)
    refused: list[str] = field(default_factory=list)  # the test files that did not join
    moved: dict[str, tuple[str, ChangedTests]] = field(default_factory=dict)  # reason, tests
    helpers: frozenset[str] = frozenset()  # the helpers and fakes of the last report (DEC-088)
    reason: str = ""  # the reason of the last failed try


def one_line(text: str) -> str:
    """Return the text on one line, with only its end when it is longer than REASON_CHARACTERS."""
    words = " ".join(text.split())
    return words if len(words) <= REASON_CHARACTERS else f"...{words[-REASON_CHARACTERS:]}"


def ids_text(ids: Sequence[str]) -> str:
    """Return the IDs or the names as one text, or `none`."""
    return ", ".join(ids) or "none"


# The gate (LANE-004, point 25).


def gate(root: Path, milestone: Milestone) -> Outcome:
    """Run the gate of a milestone on the files of the root (LANE-004, point 25).

    The gate is the fast checks of `check.py`: the static checks, all `unit` tests, and the `e2e`
    and `ui` tests that are new or changed since the branch of the version. Then each requirement
    of the milestone must be in the name of a test that passed, in a JUnit report of these checks
    (DEC-004). Each check gives a record `check`. A fault of the checks, such as a Tools table that
    cannot be read, is a failed gate, not an exception.
    """
    return run_gate(Path(root), milestone)[0]


def run_gate(root: Path, milestone: Milestone) -> tuple[Outcome, list[reports.CaseResult]]:
    """Run the gate, and also give the cases of the reports of the test checks that ran."""
    try:
        table = documents.tools(root)
        results = check.checks_of_mode(root, check.FAST, repository.start_version(root))
    except (check.CheckError, ValueError, OSError) as error:
        return Outcome(FAILED, f"The fast checks cannot run: {one_line(str(error))}"), []
    record_checks(root, milestone.id, results)
    cases = cases_of(root, table, results)
    failed = [result for result in results if result.state == FAILED]
    if failed:
        return Outcome(FAILED, failed_checks(failed)), cases
    missing = missing_ids(milestone, cases)
    if missing:
        reason = "no test that passed has the ID in its name, and a skipped test does not count"
        return Outcome(FAILED, f"{ids_text(missing)}: {reason} (DEC-004)."), cases
    return Outcome(PASSED, ""), cases


def record_checks(root: Path, number: int, results: Sequence[check.CheckResult]) -> None:
    """Add a record `check` for each result of the gate of the milestone."""
    for result in results:
        records.add(
            root,
            "check",
            milestone=number,
            name=result.name,
            state=result.state,
            detail=one_line(result.detail),
            seconds=result.seconds,
            cached=result.cached,
        )


def cases_of(
    root: Path, table: Mapping[str, Tool], results: Sequence[check.CheckResult]
) -> list[reports.CaseResult]:
    """Return the cases of the JUnit report of each test check that ran, or whose pass is cached.

    A test check that did not run (`skipped`) can have an old report, so its report does not count.
    """
    paths = {
        table[result.name].report
        for result in results
        if result.name in check.TESTS and result.state in (PASSED, FAILED)
    }
    return [case for path in sorted(paths - {""}) for case in reports.case_results(root / path)]


def failed_checks(failed: Sequence[check.CheckResult]) -> str:
    """Return the reason of a gate whose fast checks failed: their names and their output."""
    names = ids_text([result.name for result in failed])
    return f"The fast checks failed: {names}. {one_line(' '.join(r.detail for r in failed))}"


def missing_ids(milestone: Milestone, cases: Sequence[reports.CaseResult]) -> list[str]:
    """Return each requirement of the milestone that the name of no passed case holds (DEC-004)."""
    names = [case.name for case in cases if case.state == PASSED]
    return [
        requirement
        for requirement in milestone.requirements
        if not any(new_tests.id_pattern(requirement).search(name) for name in names)
    ]


# The helpers and the fakes of a change (point 35, DEC-088).


def helpers_of(
    root: Path, change: ChangedTests, cases: Sequence[reports.CaseResult]
) -> frozenset[str]:
    """Return the helpers and the fakes of the change: its test files with no case in the report.

    With no case, no file of the change is a helper (DEC-088). The fast checks do not run the files
    of the rows `live` and `random`, so such a file is not a helper either (DEC-091).
    """
    if not cases:
        return frozenset()
    table = documents.tools(root)
    with_cases = new_tests.files_of_cases(cases, new_tests.texts_of_tests(root, table, change))
    rows = [table[name] for name in check.TESTS if name not in check.FAST and name in table]
    not_run = tuple(pattern for row in rows for pattern in row.files)
    return frozenset(
        name
        for name, data in change.files.items()
        if data is not None and name not in with_cases and not check.matches(name, not_run)
    )


# The changes of the tests.


def part_of(change: ChangedTests, names: Collection[str]) -> ChangedTests:
    """Return the change with only these files."""
    return replace(
        change,
        files={name: data for name, data in change.files.items() if name in names},
        before={name: data for name, data in change.before.items() if name in names},
    )


def joined_change(root: Path, shown: ChangedTests, fix: ChangedTests) -> ChangedTests:
    """Return the change `shown` with the change of a test session on top of it.

    The session worked in a folder of the version with `shown` in it. A file of `shown` keeps its
    base, so its join with the version is as before. Another file has the base of the folder: the
    file of the version (DEC-073).
    """
    bases = new_tests.bases_of(root, shown)
    return replace(shown, files={**shown.files, **fix.files}, before={**fix.before, **bases})


def all_tests(job: Build) -> ChangedTests:
    """Return the change with the tests of the moved requirements: a kept milestone has them all."""
    files = dict(job.change.files)
    for _, part in job.moved.values():
        files.update(part.files)
    return replace(job.change, files=files)


def save_pending(root: Path, number: int, change: ChangedTests) -> None:
    """Write the tests of the change into `.claude/pending-tests/M<n>/` for the next run (DEC-088).

    The folder then holds only these files. A deleted file is not there.
    """
    folder = root / PENDING / f"M{number}"
    shutil.rmtree(folder, ignore_errors=True)
    for name, data in change.files.items():
        if data is not None:
            new_tests.put(folder, name, data)


# The test sessions of a build (points 23 and 24).


def run_test_session(job: Build, prompt: str, shown: ChangedTests) -> ChangedTests | None:
    """Run one test session in a folder of the version with the shown tests, and give its change.

    The folder holds the spec, the design and the tests, and no code (point 22). It goes away at
    the end. A session that did not finish gives None: no change, also when it wrote files, so no
    later session and no commit gets them (DEC-095).
    """
    folder = new_tests.make_folder(job.root, job.base, [shown])
    try:
        report = sessions.run_session(job.root, TEST_ROLE, prompt, job.milestone, folder)
        if report.state != FINISHED:
            return None
        return new_tests.read_change(folder, job.milestone.id, job.base)
    finally:
        new_tests.discard(folder)


def unfinished(job: Build, work: str) -> Outcome | None:
    """Count a test session that did not finish as a failed try: it did no work (DEC-095)."""
    job.tries += 1
    return failed_try(job, f"The test session that {work} did not finish, so it changed no test.")


def tests_intro(job: Build) -> list[str]:
    """Return the start of the prompt of a test session: the milestone, with no build step."""
    milestone = remaining(job)
    return [
        f"You are a test session of the milestone M{milestone.id}: {milestone.title}.",
        f"Its requirements: {ids_text(milestone.requirements)}.",
        f"Its examples: {ids_text(milestone.examples)}.",
        "This folder holds docs/spec.md, docs/design.md and the tests, and no code.",
        "You do not need the code. Change only the test files and the fakes.",
    ]


def decide_prompt(job: Build, faults: Sequence[tuple[str, ...]]) -> str:
    """Return the prompt of the test session that decides on the TESTFAULT lines (LANE-005)."""
    return "\n".join(
        [
            *tests_intro(job),
            "A build session reported these faults in the tests:",
            *(f"TESTFAULT: {' | '.join(parts)}" for parts in faults),
            "Decide one time for each fault, from docs/spec.md and docs/design.md. If the test",
            "goes against the spec, correct the test. Else keep the test as it is, and write the",
            "reason as a DECISION line.",
        ]
    )


def repair_prompt(job: Build, problems: Sequence[str]) -> str:
    """Return the prompt of the test session that repairs the problems of the check (point 23)."""
    return "\n".join(
        [
            *tests_intro(job),
            "The check of the tests of this milestone found these problems:",
            *(f"- {problem}" for problem in problems),
            "Correct each problem from docs/spec.md and docs/design.md. Before the build, a new or",
            "a changed test must fail with a wrong result, or because a part does not exist yet. A",
            "test that passes at once must fail when one line of the code that it runs changes.",
            "A test file that does not join has the text of the version now: write its tests into",
            "it again.",
        ]
    )


def decide(job: Build, faults: Sequence[tuple[str, ...]]) -> Outcome | None:
    """Let a test session decide one time from the spec on the TESTFAULT lines (LANE-005).

    A decision is not a try (point 24). The next round is fresh, and the check runs only the files
    that the test session changed, next to each file of the change (DEC-094). A test session that
    did not finish decided nothing: the TESTFAULT is a failed try, and the next TESTFAULT goes to a
    new test session (DEC-095). Give the outcome, or None when a new round follows.
    """
    fix = run_test_session(job, decide_prompt(job, faults), job.change)
    if fix is None:
        return unfinished(job, "decides on the faults in the tests")
    job.decided = True
    job.change = joined_change(job.root, job.change, fix)
    job.unchecked = fix if fix.files else None
    return None


def repair(job: Build, problems: Sequence[str]) -> Outcome | None:
    """Give the problems of the check of the tests to a test session, one time (point 23).

    A test file that does not join leaves the change, and the session writes it again on the file
    of the version. The check then reads the whole change again. After one repair, a problem keeps
    the milestone in the plan (point 35). A test session that did not finish repaired nothing: it
    is a failed try, and the next round gives the problems to a new test session (DEC-095).
    """
    if job.repaired:
        return keep(job, f"The tests have problems after one repair: {'; '.join(problems)}")
    shown = part_of(job.change, set(job.change.files) - set(job.refused))
    fix = run_test_session(job, repair_prompt(job, problems), shown)
    if fix is None:
        return unfinished(job, "repairs the problems of the check")
    job.repaired = True
    job.change = joined_change(job.root, shown, fix)
    job.unchecked = job.change
    return None


# The requirements that cannot be built (LANE-003).


def examples_of(root: Path, requirement: str, examples: Sequence[str]) -> tuple[str, ...]:
    """Return the examples among these that the spec gives for the requirement.

    A row of the table Acceptance examples has the ID of the example in its first cell and its
    requirement IDs in its second cell, as `spec_coverage.py` reads it, whatever the names of the
    columns (DEC-090(5)).
    """
    rows = [list(row.values()) for row in documents.table(root, "spec", EXAMPLES)]
    cited = {
        cells[0].strip()
        for cells in rows
        if len(cells) > 1 and requirement in documents.ids_in([cells[1]])
    }
    return tuple(example for example in examples if example in cited)


def remaining(job: Build) -> Milestone:
    """Return the milestone without the requirements that moved, and without their examples."""
    if not job.moved:
        return job.milestone
    source = job.milestone
    gone = {name for moved in job.moved for name in examples_of(job.root, moved, source.examples)}
    return replace(
        source,
        requirements=tuple(name for name in source.requirements if name not in job.moved),
        examples=tuple(name for name in source.examples if name not in gone),
    )


def restore(job: Build, names: Collection[str]) -> None:
    """Give each of these files of the root the bytes of the version again, or delete it."""
    if not names:
        return
    files: dict[str, bytes | None] = dict.fromkeys(names)
    bases = new_tests.bases_of(job.root, ChangedTests(job.milestone.id, job.base, files))
    for name, data in bases.items():
        new_tests.put(job.root, name, data)


def _naming(job: Build, requirements: Collection[str]) -> set[str]:
    """Return the files of the change whose text names one of these requirements (DEC-079)."""
    patterns = [new_tests.id_pattern(requirement) for requirement in requirements]
    texts = {
        name: data.decode("utf-8", errors="replace")
        for name, data in job.change.files.items()
        if data is not None
    }
    return {name for name, text in texts.items() if any(p.search(text) for p in patterns)}


def _split_prompt(job: Build, moving: Sequence[str], shared: Sequence[str]) -> str:
    """Return the prompt of the test session that splits the shared test files (DEC-092)."""
    return "\n".join(
        [
            *tests_intro(job),
            "The build session cannot build these requirements, so each one moves alone to a new",
            f"milestone: {ids_text(moving)}.",
            "These test files hold tests of a requirement that moves and of one more requirement:",
            f"{ids_text(shared)}.",
            "Put the tests of each requirement that moves into a test file of its own. Keep each",
            "test of a requirement that stays in its file. Do not change what a test checks. After",
            "the change, a test file that names a requirement that moves names no other",
            "requirement.",
        ]
    )


def _shared(job: Build, moving: Sequence[str]) -> list[str]:
    """Return the files of the change that name a moving requirement and one more requirement.

    The other requirement stays or moves too (DEC-090(4), DEC-092).
    """
    staying = [name for name in remaining(job).requirements if name not in moving]
    named = [name for requirement in moving for name in _naming(job, [requirement])]
    twice = {name for name in named if named.count(name) > 1}
    return sorted(twice | (set(named) & _naming(job, staying)))


def _split(job: Build, moving: Sequence[str]) -> None:
    """Let one test session split each test file that names a moving and one more requirement.

    The session puts the tests of each moving requirement into a file of its own, so the tests of
    the requirements that stay stay on the branch, and the tests of each moving requirement wait
    alone below its new milestone (DEC-090(4), DEC-092). It is not a try. Its change joins the
    change and the files of the root. With no shared file, no session starts. A session that did
    not finish, or changed nothing, leaves each shared file whole (DEC-095).
    """
    shared = _shared(job, moving)
    if not shared:
        return
    fix = run_test_session(job, _split_prompt(job, moving, shared), job.change)
    if fix is None or not fix.files:
        return
    job.change = joined_change(job.root, job.change, fix)
    new_tests.apply_change(job.root, fix)


def move(job: Build, lines: Sequence[tuple[str, ...]]) -> None:
    """Move each requirement of a CANNOT line, with its tests, out of the milestone (LANE-003).

    A test file that names a moving requirement and one more requirement, which stays or moves too,
    first goes to one test session, which puts the tests of each moving requirement into a file of
    its own (DEC-090(4), DEC-092). Then the tests of a requirement are the files of the change whose
    text names its ID (DEC-079). The files of each requirement are found before a file leaves the
    change, so a file that stays whole waits below the new milestone of each requirement that it
    names (DEC-095). They leave the change and the branch, so the gate reads only the other
    requirements. A line with an ID that the milestone does not build does nothing.
    """
    reasons: dict[str, str] = {}
    for requirement, reason in lines:
        if requirement in remaining(job).requirements:
            reasons.setdefault(requirement, reason)
    if not reasons:
        return
    _split(job, list(reasons))
    found = {requirement: _naming(job, [requirement]) for requirement in reasons}
    for requirement, reason in reasons.items():
        job.moved[requirement] = (reason, part_of(job.change, found[requirement]))
    gone = {name for names in found.values() for name in names}
    job.change = part_of(job.change, set(job.change.files) - gone)
    restore(job, gone)


def moved_milestone(job: Build, requirement: str) -> Milestone:
    """Return the new milestone of a moved requirement: it stays, with the reason of CANNOT."""
    source, reason = job.milestone, job.moved[requirement][0]
    return replace(
        source,
        id=0,
        title=f"{source.title} ({requirement})".strip(),
        requirements=(requirement,),
        examples=examples_of(job.root, requirement, source.examples),
        human_test=(),
        fixes=(),
        stays=one_line(f"{requirement} moved from M{source.id}: {reason}"),
    )


def cannot_reason(job: Build) -> str:
    """Return the reason of a milestone whose build session can build none of its requirements."""
    parts = "; ".join(f"{requirement}: {reason}" for requirement, (reason, _) in job.moved.items())
    return f"The build session can build no requirement of M{job.milestone.id}: {parts}"


# The end of a milestone: the merge, or the plan that keeps it (LANE-001, LANE-002).


def fast_failures(root: Path) -> str:
    """Run the fast checks on the files of the root, and give the names of the failed checks."""
    results = check.checks_of_mode(root, check.FAST, repository.start_version(root))
    return ", ".join(result.name for result in results if result.state == FAILED)


def commit(job: Build, milestone: Milestone) -> None:
    """Commit the milestone and merge it into the version, after a pass of the fast checks.

    The commit hook of the project needs the pass. The checks of the gate are cached, so only a row
    whose files the runner changed runs again.

    Raises:
        RuntimeError: If a fast check fails.
    """
    failed = fast_failures(job.root)
    if failed:
        raise RuntimeError(f"The fast checks fail before the commit of M{milestone.id}: {failed}")
    repository.commit_milestone(job.root, milestone)
    repository.merge_milestone(job.root, milestone.id)


def finish(job: Build) -> Outcome:
    """Merge the passed milestone into the version, with a new milestone for each moved ID.

    The passed milestone leaves the plan (LANE-001). Each moved requirement gets a new milestone
    that stays, and its tests wait for the next run below the number of that milestone (LANE-003).
    """
    added = {
        requirement: documents.add_milestone(job.root, moved_milestone(job, requirement))
        for requirement in job.moved
    }
    documents.remove_milestone(job.root, job.milestone.id)
    commit(job, remaining(job))
    for requirement, number in added.items():
        save_pending(job.root, number, job.moved[requirement][1])
    notes = [f"{requirement} moved to M{number}" for requirement, number in added.items()]
    return Outcome(PASSED, one_line("; ".join(notes)))


def prepare_kept(job: Build, reason: str, helpers: ChangedTests) -> None:
    """Make a clean branch with the plan that keeps the milestone, and with these helpers."""
    job.base = repository.start_milestone(job.root, job.milestone.id)
    documents.keep_milestone(job.root, job.milestone.id, reason)
    new_tests.apply_change(job.root, helpers)


def keep(job: Build, reason: str) -> Outcome:
    """Keep the milestone in the plan of the version with its reason (LANE-002, point 35).

    The commit holds the plan and each helper or fake of the change, and no code (DEC-088). When
    the fast checks fail with the helpers, the commit has only the plan. The tests then wait for
    the next run. The reason keeps its start: only a tool output in it is cut (`one_line`).

    A milestone that stays again with the same reason and the same helpers changes no file of the
    version. Then the version gets no commit, and its tests wait as before (DEC-096).
    """
    text = " ".join(reason.split())
    helpers = part_of(job.change, job.helpers)
    prepare_kept(job, text, helpers)
    if helpers.files and fast_failures(job.root):
        prepare_kept(job, text, part_of(job.change, ()))
    commit(job, replace(job.milestone, requirements=(), examples=(), stays=text))
    save_pending(job.root, job.milestone.id, all_tests(job))
    return Outcome(FAILED, text)


def failed_try(job: Build, reason: str) -> Outcome | None:
    """Count a failed try. After the second one, the milestone stays in the plan (LANE-002)."""
    job.reason = reason
    if job.tries < TRIES:
        return None
    return keep(job, f"{TRIES} tries failed. The last one: {reason}")


# The rounds of a build.


def build_notes(job: Build) -> list[str]:
    """Return the notes of a build session: the moved requirements, a decision, an earlier try."""
    notes = []
    if job.moved:
        notes.append(f"These requirements moved, so do not build them: {ids_text([*job.moved])}.")
    if job.decided:
        notes.append("A test session decided from the spec on a TESTFAULT of an earlier session.")
        notes.append("The tests are right as they are now.")
    if job.reason:
        notes.append(f"An earlier try failed, and its work is gone. Its reason: {job.reason}")
    return notes


def build_prompt(job: Build) -> str:
    """Return the prompt of a build session: the milestone, its tests, the rules and the notes."""
    milestone = remaining(job)
    files = ids_text(sorted(name for name, data in job.change.files.items() if data is not None))
    return "\n".join(
        [
            f"You are the build session of the milestone M{milestone.id} of docs/plan.md.",
            "Read docs/spec.md and docs/design.md in full, and its block in docs/plan.md.",
            f"Build these requirements: {ids_text(milestone.requirements)}.",
            f"Their examples: {ids_text(milestone.examples)}.",
            f"The tests of the milestone are in these files: {files}.",
            "Write the code that makes them pass.",
            *BUILD_RULES,
            *build_notes(job),
        ]
    )


def apply_tests(job: Build) -> list[str]:
    """Apply the change to the clean branch, check the tests that need it, and give the problems."""
    job.refused = new_tests.apply_change(job.root, job.change)
    problems = [f"{name}: {NO_JOIN}" for name in job.refused]
    if job.unchecked is not None:
        problems += new_tests.change_problems(job.root, remaining(job), job.change, job.unchecked)
    if not problems:
        job.unchecked = None
    return problems


def session_failure(report: sessions.SessionReport, faults: Sequence[tuple[str, ...]]) -> str:
    """Return why a build session failed, or "" when it finished with no new TESTFAULT."""
    if faults:
        lines = "; ".join(" | ".join(parts) for parts in faults)
        return f"The build session reported a fault in a test after the decision: {lines}"
    if report.state != FINISHED:
        return f"The build session ended as {report.state}."
    return ""


def gate_of(job: Build) -> Outcome:
    """Run the gate of the milestone without the moved requirements, and keep its helpers."""
    outcome, cases = run_gate(job.root, remaining(job))
    if cases:
        job.helpers = helpers_of(job.root, job.change, cases)
    return outcome


def after_session(job: Build, report: sessions.SessionReport) -> Outcome | None:
    """Act on the end of a build session. Give the outcome, or None when a new round follows.

    A TESTFAULT goes to a test session and is not a try until a test session that decides finishes
    (LANE-005, DEC-095). Else the session is a try: it fails, or its CANNOT lines move requirements
    and the gate decides.
    """
    faults = report.lines["TESTFAULT"]
    if faults and not job.decided:
        return decide(job, faults)
    job.tries += 1
    failure = session_failure(report, faults)
    if not failure:
        move(job, report.lines["CANNOT"])
        if job.moved and not remaining(job).requirements:
            return keep(job, cannot_reason(job))
        outcome = gate_of(job)
        if outcome.state == PASSED:
            return finish(job)
        failure = outcome.reason
    return failed_try(job, failure)


def one_round(job: Build) -> Outcome | None:
    """Run one round on a clean branch: the tests, their check, a build session and the gate.

    Give the outcome of the milestone, or None when a new round follows.
    """
    job.base = repository.start_milestone(job.root, job.milestone.id)
    problems = apply_tests(job)
    if problems:
        return repair(job, problems)
    report = sessions.run_session(job.root, BUILD_ROLE, build_prompt(job), job.milestone)
    return after_session(job, report)


def run_build(job: Build) -> Outcome:
    """Run the rounds of the build until the milestone passes or stays."""
    while True:
        outcome = one_round(job)
        if outcome is not None:
            return outcome


def _report_error(number: int) -> None:
    """Write the exception that is handled now, with its traceback, on the error output.

    The text does not depend on a configuration of `logging` (DEC-089(7)).
    """
    text = f"The build of M{number} stopped on an error that nobody expected.\n"
    text += traceback.format_exc()
    sys.stderr.write(check.printable(text, sys.stderr))
    sys.stderr.flush()


def build_milestone(root: Path, milestone: Milestone, change: ChangedTests) -> Outcome:
    """Build one milestone from the change of its test session, and give its outcome.

    LANE-001 to LANE-005: the milestone passes its gate and goes into the version, or it stays in
    the plan of the version with its reason after two tries. The first TESTFAULT is not a try, and
    a requirement of a CANNOT line moves alone. An exception that nobody expects gives a record
    `stop` and a failed outcome. Each call adds one record `milestone`.
    """
    began = time.monotonic()
    job = Build(Path(root), milestone, change, change)
    try:
        outcome = run_build(job)
    except Exception as error:  # noqa: BLE001 (it stops only this milestone, DEC-089(7))
        _report_error(milestone.id)
        reason = one_line(f"An error that nobody expected stopped M{milestone.id}: {error!r}")
        seconds = time.monotonic() - began
        records.add(job.root, "stop", cause=STOP_CAUSE, reason=reason, seconds=seconds)
        outcome = Outcome(FAILED, reason)
    seconds = time.monotonic() - began
    records.add(
        job.root,
        "milestone",
        milestone=milestone.id,
        state=outcome.state,
        tries=job.tries,
        seconds=seconds,
        reason=outcome.reason,
    )
    return outcome
