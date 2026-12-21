"""The two lanes of a run: the test lane and the build lane (M16, M17).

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

`run_milestones` runs the two lanes (LANE-006, LANE-007, START-003, point 20, DEC-103). The test
lane is one thread: it runs the test sessions in the order of the plan, in folders outside the
project, and gives each change to the build lane. The build lane first builds the fix of the start
(`first_fix`), then each milestone in the order of the plan. A milestone that depends on a
requirement of a milestone that stays in the plan waits (PLAN-002). The test lane gives it no
session when the wait is sure at its turn. Each session of a milestone gives a record `step` when
it starts (DEC-097), and the terminal gets one line for each step.
"""

import shutil
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

import check

from sherpa import documents, new_tests, records, reports, repository, sessions, start_checks
from sherpa.documents import Milestone, Tool
from sherpa.new_tests import ChangedTests

PASSED: Final = "passed"
FAILED: Final = "failed"
WAITS: Final = "waits"  # the state of a milestone that depends on a milestone that stays
PLAN_FILE: Final = "docs/plan.md"
WAIT_SECONDS: Final = 1.0  # a lane that waits looks again after this time, so Ctrl+C works
UNTESTED: Final = "The test session did not finish two times, so the milestone has no tests."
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
    steps: tuple[str, ...] = ()  # the build steps for the prompt of a fix milestone (DEC-141(1))


@dataclass(frozen=True)
class Folder:
    """The base of the folder of a test session: a commit, and the changes on top of it."""

    commit: str
    earlier: Sequence[ChangedTests]


_SAYING: Final = threading.Lock()  # the two lanes print whole lines


def one_line(text: str, *, start: bool = False) -> str:
    """Return the text on one line, with only its end when it is longer than REASON_CHARACTERS.

    With `start`, it keeps the start of the text, such as the part of a fault that says what it
    breaks and where (DEC-117).
    """
    words = " ".join(text.split())
    if len(words) <= REASON_CHARACTERS:
        return words
    return f"{words[:REASON_CHARACTERS]}..." if start else f"...{words[-REASON_CHARACTERS:]}"


def ids_text(ids: Sequence[str]) -> str:
    """Return the IDs or the names as one text, or `none`."""
    return ", ".join(ids) or "none"


def say(text: str) -> None:
    """Print one line of the run on the terminal: one step (point 20)."""
    with _SAYING:
        sys.stdout.write(check.printable(" ".join(text.split()), sys.stdout) + "\n")
        sys.stdout.flush()


def duration(seconds: float) -> str:
    """Return a time as `m:ss`, or as `h:mm:ss` from one hour on."""
    hours, rest = divmod(max(int(seconds), 0), 3600)
    minutes, part = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{part:02d}" if hours else f"{minutes}:{part:02d}"


def start_session(
    root: Path, role: str, prompt: str, milestone: Milestone, *folder: Path
) -> sessions.SessionReport:
    """Start a session of a milestone: a record `step` (DEC-097), a line, and the session."""
    records.add(root, "step", milestone=milestone.id, step=role)
    say(f"M{milestone.id}: the {role} session starts.")
    return sessions.run_session(root, role, prompt, milestone, *folder)


# The gate (LANE-004, point 25).


def gate(
    root: Path, milestone: Milestone, cases: list[reports.CaseResult] | None = None
) -> Outcome:
    """Run the gate of a milestone on the files of the root (LANE-004, point 25).

    The gate is the fast checks of `check.py`: the static checks, all `unit` tests, and the `e2e`
    and `ui` tests that are new or changed since the branch of the version. Then each requirement
    of the milestone must be in the name of a test that passed, in a JUnit report of these checks
    (DEC-004). Each check gives a record `check`. A fault of the checks, such as a Tools table that
    cannot be read, is a failed gate, not an exception. When `cases` is a list, the gate adds to it
    the cases of the reports of the test checks that ran (DEC-166).
    """
    outcome, found = run_gate(Path(root), milestone)
    if cases is not None:
        cases.extend(found)
    return outcome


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
    held = new_tests.held_ids(milestone.requirements, names)
    return [requirement for requirement in milestone.requirements if requirement not in held]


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


def session_change(
    root: Path, milestone: Milestone, prompt: str, base: Folder
) -> ChangedTests | None:
    """Run one test session in a new folder of the base, and give its change.

    The folder holds the spec, the design and the tests, and no code (point 22). It goes away at
    the end. A session that did not finish gives None: no change, also when it wrote files, so no
    later session and no commit gets them (DEC-095).
    """
    folder = new_tests.make_folder(root, base.commit, base.earlier)
    try:
        report = start_session(root, TEST_ROLE, prompt, milestone, folder)
        if report.state != FINISHED:
            return None
        return new_tests.read_change(folder, milestone.id, base.commit)
    finally:
        new_tests.discard(folder)


def run_test_session(job: Build, prompt: str, shown: ChangedTests) -> ChangedTests | None:
    """Run one test session in a folder of the version with the shown tests, and give its change."""
    return session_change(job.root, job.milestone, prompt, Folder(job.base, [shown]))


def unfinished(job: Build, work: str) -> Outcome | None:
    """Count a test session that did not finish as a failed try: it did no work (DEC-095)."""
    job.tries += 1
    return failed_try(job, f"The test session that {work} did not finish, so it changed no test.")


def tests_intro(milestone: Milestone) -> list[str]:
    """Return the start of the prompt of a test session: the milestone, with no build step."""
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
            *tests_intro(remaining(job)),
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
            *tests_intro(remaining(job)),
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
            *tests_intro(remaining(job)),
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


def open_human_test(job: Build) -> None:
    """Add a record `human` with the state `open` when the passed milestone has a human test.

    The block of the milestone leaves the plan, so the log keeps the requirement IDs and the steps
    for the run report (REP-001, DEC-149). The steps are one on each line. A milestone with no
    requirement gives its own number.
    """
    steps = job.milestone.human_test
    if steps:
        names = remaining(job).requirements or (f"M{job.milestone.id}",)
        records.add(
            job.root,
            "human",
            requirement=", ".join(names),
            state="open",
            steps="\n".join(steps),
            sha256="",
        )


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
    open_human_test(job)
    for requirement, number in added.items():
        save_pending(job.root, number, job.moved[requirement][1])
    notes = [f"{requirement} moved to M{number}" for requirement, number in added.items()]
    return Outcome(PASSED, one_line("; ".join(notes)))


def clean_branch(job: Build) -> None:
    """Check out a clean branch of the milestone from the version, with the milestone in its plan.

    The plan of the version can lack the milestone: the fix of the start is not in it, because the
    commit hook refuses a commit on a version whose fast checks fail (DEC-099). Its block then goes
    into the plan of the branch, so the build session reads it, and `finish` or `keep` finds it.
    """
    job.base = repository.start_milestone(job.root, job.milestone.id)
    if all(item.id != job.milestone.id for item in documents.milestones(job.root)):
        documents.add_milestone(job.root, job.milestone)


def prepare_kept(job: Build, reason: str, helpers: ChangedTests) -> None:
    """Make a clean branch with the plan that keeps the milestone, and with these helpers."""
    clean_branch(job)
    documents.keep_milestone(job.root, job.milestone.id, reason)
    new_tests.apply_change(job.root, helpers)


def keep(job: Build, reason: str) -> Outcome:
    """Keep the milestone in the plan of the version with its reason (LANE-002, point 35).

    The commit holds the plan and each helper or fake of the change, and no code (DEC-088). When
    the fast checks fail with the helpers, the commit has only the plan. The tests then wait for
    the next run. The reason keeps its start: only a tool output in it is cut (`one_line`).

    A milestone that stays again with the same reason and the same helpers changes no file of the
    version. Then the version gets no commit, and its tests wait as before (DEC-096).

    When the fast checks fail also with only the plan, the commit hook would refuse the commit
    (CHK-002). An example is the fix of the start while its fault is in the version. The version
    then gets no commit and no record `stop`: the milestone gets the commit of the version, so its
    merge adds nothing, and the plan of the version does not hold its reason (DEC-100).
    """
    text = " ".join(reason.split())
    helpers = part_of(job.change, job.helpers)
    prepare_kept(job, text, helpers)
    failed = fast_failures(job.root)
    if failed and helpers.files:
        prepare_kept(job, text, part_of(job.change, ()))
        failed = fast_failures(job.root)
    if failed:
        repository.start_milestone(job.root, job.milestone.id)
        repository.merge_milestone(job.root, job.milestone.id)
    else:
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
    """Return the notes of a build session: the steps of a fix, the moves, a decision, a try."""
    notes = []
    if job.steps:
        notes.append("Do these build steps of its block:")
        notes += [f"- {step}" for step in job.steps]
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
    """Run the gate of the milestone without the moved requirements, and keep its helpers.

    The build lane runs the gate through `gate`, the one name of the gate (DEC-166).
    """
    cases: list[reports.CaseResult] = []
    outcome = gate(job.root, remaining(job), cases)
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
    clean_branch(job)
    problems = apply_tests(job)
    if problems:
        return repair(job, problems)
    report = start_session(job.root, BUILD_ROLE, build_prompt(job), job.milestone)
    return after_session(job, report)


def run_build(job: Build) -> Outcome:
    """Run the rounds of the build until the milestone passes or stays."""
    while True:
        outcome = one_round(job)
        if outcome is not None:
            return outcome


def _report_error(what: str) -> None:
    """Write the exception that is handled now, with its traceback, on the error output.

    The text does not depend on a configuration of `logging` (DEC-089(7)).
    """
    text = f"{what[:1].upper()}{what[1:]} stopped on an error that nobody expected.\n"
    text += traceback.format_exc()
    sys.stderr.write(check.printable(text, sys.stderr))
    sys.stderr.flush()


def stopped(root: Path, what: str, error: Exception, began: float) -> str:
    """Record an error that nobody expected as a record `stop`, and give its reason (DEC-089(7))."""
    _report_error(what)
    reason = one_line(f"An error that nobody expected stopped {what}: {error!r}")
    seconds = time.monotonic() - began
    records.add(root, "stop", cause=STOP_CAUSE, reason=reason, seconds=seconds)
    return reason


def end_line(job: Build, outcome: Outcome, seconds: float) -> str:
    """Return the line of the end of a milestone: its state, its tries, its time and its reason."""
    tries = f", {job.tries} {'try' if job.tries == 1 else 'tries'}" if job.tries else ""
    reason = f" {outcome.reason}" if outcome.reason else ""
    return f"M{job.milestone.id}: {outcome.state}{tries}, in {duration(seconds)}.{reason}"


def guarded(job: Build, action: Callable[[Build], Outcome]) -> Outcome:
    """Do the action of a milestone, and add its one record `milestone` and its line.

    An exception that nobody expects gives a record `stop` and a failed outcome: the milestone does
    not stay, and no test waits (DEC-089(7)).
    """
    began = time.monotonic()
    try:
        outcome = action(job)
    except Exception as error:  # noqa: BLE001 (it stops only this milestone, DEC-089(7))
        outcome = Outcome(FAILED, stopped(job.root, f"M{job.milestone.id}", error, began))
    seconds = time.monotonic() - began
    records.add(
        job.root,
        "milestone",
        milestone=job.milestone.id,
        state=outcome.state,
        tries=job.tries,
        seconds=seconds,
        reason=outcome.reason,
    )
    say(end_line(job, outcome, seconds))
    return outcome


def build_milestone(root: Path, milestone: Milestone, change: ChangedTests) -> Outcome:
    """Build one milestone from the change of its test session, and give its outcome.

    LANE-001 to LANE-005: the milestone passes its gate and goes into the version, or it stays in
    the plan of the version with its reason after two tries. The first TESTFAULT is not a try, and
    a requirement of a CANNOT line moves alone. An exception that nobody expects gives a record
    `stop` and a failed outcome. Each call adds one record `milestone`.
    """
    return guarded(Build(Path(root), milestone, change, change), run_build)


# The two lanes of a run (LANE-006, LANE-007, point 20, DEC-103).


@dataclass
class Lanes:
    """What the two lanes share: the milestones of the run, their changes and their ends."""

    root: Path
    version: str  # the branch of the version
    order: list[Milestone]  # the fix of the start first, then the plan in its order
    ready: threading.Condition = field(default_factory=threading.Condition)
    changes: dict[int, ChangedTests | None] = field(default_factory=dict)  # None: no tests
    reasons: dict[int, str] = field(default_factory=dict)  # the test lane stopped on an error
    ended: set[int] = field(default_factory=set)  # the milestones whose build ended
    stopping: bool = False  # the build lane ended, so the test lane starts no session (DEC-103)


def empty_change(milestone: Milestone, commit: str = "") -> ChangedTests:
    """Return a change with no file for the milestone."""
    return ChangedTests(milestone.id, commit, {})


def write_prompt(milestone: Milestone) -> str:
    """Return the prompt of the test session of a milestone: its IDs, with no build step."""
    return "\n".join(
        [
            *tests_intro(milestone),
            "Use /write-tests. This folder has no docs/plan.md: the milestone is the one above.",
            "Write the tests of each requirement and each example, from docs/spec.md and",
            "docs/design.md. The name of a test holds the ID of its requirement in lower case,",
            "with _ in place of -, as test_pay_001_refund for PAY-001. A new test fails now, with",
            "a wrong result or because a part of the design does not exist yet. Keep each earlier",
            "test as it is.",
        ]
    )


def folder_base(lanes: Lanes, milestone: Milestone) -> Folder:
    """Return the base of the folder of a test session: the version now, and the earlier changes.

    An earlier change is the change of a milestone before this one whose build did not end, so its
    tests are not in the version yet (TEST-001). The ended milestones are read before the commit:
    a milestone that ended is then in the commit, or out of the version.
    """
    before = lanes.order[: lanes.order.index(milestone)]
    with lanes.ready:
        found = [lanes.changes.get(item.id) for item in before if item.id not in lanes.ended]
    earlier = [change for change in found if change is not None]
    return Folder(repository.commit_of(lanes.root, lanes.version), earlier)


def tests_of(lanes: Lanes, milestone: Milestone) -> ChangedTests | None:
    """Return the change of the test session of the milestone, with one more try (LANE-002).

    A milestone with no requirement and no example, such as the fix of the start, gets no session
    and a change with no file. After two sessions that did not finish, there is no change (None).
    When the build lane ended, no session starts (DEC-103).
    """
    if not milestone.requirements and not milestone.examples:
        return empty_change(milestone)
    for _ in range(TRIES):
        if lanes.stopping:
            return None
        base = folder_base(lanes, milestone)
        change = session_change(lanes.root, milestone, write_prompt(milestone), base)
        if change is not None:
            return change
    return None


def give(lanes: Lanes, number: int, change: ChangedTests | None, reason: str = "") -> None:
    """Give the change of a milestone to the build lane, with the reason of an error, if any."""
    with lanes.ready:
        lanes.changes[number] = change
        if reason:
            lanes.reasons[number] = reason
        lanes.ready.notify_all()


def planned(root: Path, version: str) -> list[Milestone]:
    """Return the milestones of the plan of the branch of the version."""
    text = check.git(root, "show", f"{version}:{PLAN_FILE}")
    with tempfile.TemporaryDirectory() as folder:
        new_tests.put(Path(folder), PLAN_FILE, text)
        return documents.milestones(Path(folder))


def sure_wait(lanes: Lanes, milestone: Milestone) -> str:
    """Return a dependency that makes the milestone wait for sure now, or "" (DEC-103).

    The test lane does not wait for the build of an earlier milestone (point 20, LANE-006). A
    dependency makes the milestone wait for sure when a milestone of the plan of the version holds
    it, and that milestone is not an earlier milestone of the run whose build did not end. The
    ended milestones are read before the plan, so a milestone that ends between the two reads
    counts as one whose build did not end.
    """
    if not milestone.depends_on:
        return ""
    before = lanes.order[: lanes.order.index(milestone)]
    with lanes.ready:
        building = {item.id for item in before if item.id not in lanes.ended}
    plan = planned(lanes.root, lanes.version)
    return documents.waits_for(milestone, [item for item in plan if item.id not in building])


def run_tester(lanes: Lanes) -> None:
    """Run the test sessions in the order of the plan, and give each change to the build lane.

    The lane changes nothing in the project: each session works in a folder outside it. A
    milestone that waits for sure gets no session (DEC-103). An error that nobody expects is a
    record `stop`, and only its milestone fails with the reason (DEC-089(7)): the lane continues
    with the next milestone. When the build lane ended, the lane starts no session.
    """
    for milestone in lanes.order:
        if lanes.stopping:
            return
        began = time.monotonic()
        try:
            change = None if sure_wait(lanes, milestone) else tests_of(lanes, milestone)
        except Exception as error:  # noqa: BLE001 (it stops only this milestone, DEC-089(7))
            what = f"the test lane of M{milestone.id}"
            give(lanes, milestone.id, None, stopped(lanes.root, what, error, began))
            continue
        give(lanes, milestone.id, change)


def change_for(lanes: Lanes, milestone: Milestone) -> tuple[ChangedTests | None, str]:
    """Wait for the change of the milestone, and give it, with the reason of an error, if any."""
    with lanes.ready:
        while milestone.id not in lanes.changes:
            lanes.ready.wait(WAIT_SECONDS)
        return lanes.changes[milestone.id], lanes.reasons.get(milestone.id, "")


def built_or_waits(lanes: Lanes, job: Build, change: ChangedTests | None, reason: str) -> Outcome:
    """Let the milestone wait, or build it from its change (LANE-007, PLAN-002).

    A milestone waits when it depends on a requirement of another milestone of the plan of the
    version: a milestone that stays, or one that the run did not build yet. It gets no build
    session and no commit. With no change, the test lane stopped on an error (the reason), or its
    test session did not finish two times, and the milestone then stays in the plan.
    """
    number = job.milestone.id
    held = documents.waits_for(job.milestone, planned(lanes.root, lanes.version))
    if held:
        return Outcome(WAITS, f"M{number} depends on {held}, which stays in the plan (PLAN-002).")
    if change is not None:
        return run_build(job)
    if reason:
        return Outcome(FAILED, reason)
    job.tries = TRIES
    return keep(job, UNTESTED)


def build_next(lanes: Lanes, milestone: Milestone) -> Outcome:
    """Build the next milestone of the build lane, or let it wait, and give its outcome.

    The lane first waits for the change of the test lane, so the time of the milestone does not
    hold its test sessions. The check of the wait is a part of the milestone, so an error that
    nobody expects in it stops only this milestone (DEC-089(7), DEC-103).
    """
    change, reason = change_for(lanes, milestone)
    tests = empty_change(milestone) if change is None else change
    job = Build(lanes.root, milestone, tests, change)
    return guarded(job, lambda built: built_or_waits(lanes, built, change, reason))


def build_lane(lanes: Lanes) -> list[Outcome]:
    """Build each milestone of the run in its order, and give the outcome of each one."""
    outcomes = []
    for milestone in lanes.order:
        outcomes.append(build_next(lanes, milestone))
        with lanes.ready:
            lanes.ended.add(milestone.id)
    return outcomes


def run_order(root: Path) -> list[Milestone]:
    """Return the milestones of the run: the fix of the start first, then the plan (START-003).

    `first_fix` runs the fast checks, and adds one fix milestone to the plan when one fails. After
    the order is read, the plan file gets its text from before `first_fix` again. Only the clean
    branch of the fix holds its block (DEC-099), so a crash before that branch leaves no change of
    the plan for the next start (RUN-001, DEC-102).
    """
    path = root / PLAN_FILE
    before = path.read_bytes() if path.is_file() else None
    fix = start_checks.first_fix(root)
    plan = documents.milestones(root)
    if fix is None:
        return plan
    if before is not None:
        path.write_bytes(before)
    return [fix, *(item for item in plan if item.id != fix.id)]


def run_milestones(root: Path) -> list[Outcome]:
    """Run the two lanes on the plan, and give the outcome of each milestone in its order.

    LANE-006: the test lane runs the test session of a later milestone while a build session
    works. LANE-007: a milestone that stays does not stop the others. START-003: the fix of the
    start is built first. When the build lane ends, also on an error or after Ctrl+C, the test lane
    starts no session, and the call waits for its end, so the folder of its last session goes away
    (DEC-103).

    At the end, the root is on the branch of the version. But when the last milestone that the
    build lane built stopped on an error that nobody expects, the root can stay on its branch
    `milestone/M<n>`, with its changes. The next start goes back to the version (DEC-009).
    """
    root = Path(root)
    lanes = Lanes(root, repository.start_version(root), run_order(root))
    tester = threading.Thread(target=run_tester, args=(lanes,), name="test lane", daemon=True)
    tester.start()
    try:
        return build_lane(lanes)
    finally:
        with lanes.ready:
            lanes.stopping = True
            lanes.ready.notify_all()
        while tester.is_alive():
            tester.join(WAIT_SECONDS)
