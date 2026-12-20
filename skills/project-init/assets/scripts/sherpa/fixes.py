"""The fix milestones and the one round of fixes after the checks of a version (M22).

FIX-001 to FIX-004, by points 15, 31 and 33, DEC-139 and DEC-140. `fix_milestones` puts the faults
of one module into one fix milestone of `docs/plan.md`. A fault that names only a requirement gets
the module of the milestone that built it (`built_by`). A `spec gap` makes no milestone: it is a
question of the run report.

`run_round` builds each fix milestone one time, as the build lane builds a milestone. A milestone
with a fault of the behavior first gets one test session, in a folder with no code. The session
gets each fault as a behavior, never as code. A new test of a `missing test` counts only when it
kills the mutant of the fault (`is_killed`). After the round, a check runs again only when a file
that it reads changed. The mutation tests run on the lines of the round, and one review reads its
diff. A run has one round: each fault that is left is a record `fault` that stays, which is a
question of the run report, and a fault of a check after the round is a fix milestone of the next
run.
"""

import contextlib
import os
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

import check

from sherpa import documents, lanes, mutants, new_tests, records, repository, version_checks
from sherpa.documents import Milestone
from sherpa.faults import Fault
from sherpa.live_checks import live_faults
from sherpa.new_tests import ChangedTests
from sherpa.package import (
    BUILD,
    TOOL_KIND,
    Package,
    build_package,
    clean_machine_faults,
    installed,
    package_setting,
    update_faults,
)
from sherpa.scenarios import scenario_faults
from sherpa.start_checks import FIX_EFFORT, FIX_MODEL

SPEC_GAP: Final = "spec gap"
BEHAVIOR: Final = "behavior"
MISSING_TEST: Final = "missing test"
TESTED: Final = (BEHAVIOR, MISSING_TEST, "wrong test", "wrong fake")  # they get a test session
NEEDS_TEST: Final = (BEHAVIOR, MISSING_TEST)  # the test session must write or change a test
FINDINGS: Final = ("review", "use")  # the sources of a finding (DEC-140(6))
REVIEW: Final = "review"
DOCS: Final = "docs/"  # a change of these files is no change for a check or the review (DEC-139)
LIVE: Final = "live"
NO_TEST: Final = "The test session wrote no test of the faults, so the round cannot prove a repair."
TEST_RULES: Final = (
    "Use /write-tests. This folder has no docs/plan.md: the milestone is the one above.",
    "For a behavior fault, write a test that fails now, because the code has the fault.",
    "For a missing test, write a test that fails when the code has the fault.",
    "For a wrong test, decide one time from docs/spec.md: correct the test, or keep it and write",
    "the reason as a DECISION line.",
    "For a wrong fake, correct the fake from the recorded answer of the service.",
    "The name of a test holds the ID of its requirement in lower case, with _ in place of -, as",
    "test_pay_001_refund for PAY-001. Keep each other test as it is.",
)


@dataclass(frozen=True)
class Planned:
    """One fix milestone of the plan, and the faults that it repairs."""

    milestone: Milestone
    faults: tuple[Fault, ...]


@dataclass(frozen=True)
class Start:
    """The state of the version at the start of the round: its commit and its row hashes."""

    commit: str
    hashes: dict[str, str]


# The fix milestones (FIX-001, FIX-002, DEC-139(1)).


def module_of(root: Path, fault: Fault) -> str:
    """Return the module of a fault, or else the module of the milestone of its requirement."""
    if fault.module or not fault.requirement:
        return fault.module
    return repository.built_by(root, fault.requirement)[1]


def module_milestones(root: Path) -> dict[str, set[int]]:
    """Return each module of a milestone commit of the version, with the milestones of the module.

    The module is the trailer `Sherpa-Module` of the commit (section 3.6 of the design).
    """
    found: dict[str, set[int]] = {}
    for review in version_checks.milestone_reviews(root, version_checks.version_base(root)):
        milestone = review.milestone
        if milestone is not None and milestone.module:
            found.setdefault(milestone.module, set()).add(milestone.id)
    return found


def fixes_of(root: Path, module: str, faults: Sequence[Fault]) -> tuple[int, ...]:
    """Return the milestones that made the faults, sorted.

    A fault with a requirement was made by the milestone that built the requirement. A fault with
    only a module was made by each milestone of the version with this module.
    """
    numbers: set[int] = set()
    modules: dict[str, set[int]] | None = None
    for fault in faults:
        number = repository.built_by(root, fault.requirement)[0] if fault.requirement else 0
        if number:
            numbers.add(number)
            continue
        modules = module_milestones(root) if modules is None else modules
        numbers |= modules.get(module, set())
    return tuple(sorted(numbers))


def step_of(fault: Fault) -> str:
    """Return the build step of a fault: its kind, its source and its text, on one line."""
    return lanes.one_line(f"Repair this {fault.kind} fault that {fault.source} found: {fault.text}")


def wanted(root: Path, module: str, faults: Sequence[Fault]) -> Milestone:
    """Return the fix milestone of the faults of one module, with the number 0."""
    requirements = tuple(dict.fromkeys(fault.requirement for fault in faults if fault.requirement))
    return Milestone(
        id=0,
        title=f"Fix the faults of {module}",
        model=FIX_MODEL,
        effort=FIX_EFFORT,
        requirements=requirements,
        examples=(),
        module=module,
        depends_on=(),
        build=tuple(step_of(fault) for fault in faults),
        human_test=(),
        fixes=fixes_of(root, module, faults),
        stays="",
    )


def add(root: Path, milestone: Milestone) -> Milestone:
    """Add the milestone to the plan with a new number, and give it with that number.

    The number is also above each number of a record `milestone`, because a milestone that
    finished left the plan (DEC-107, DEC-140(5)).
    """
    path = root / lanes.PLAN_FILE
    before = path.read_bytes()
    used = max((int(item["milestone"]) for item in records.read(root, "milestone")), default=0)
    number = documents.add_milestone(root, milestone)
    if number <= used:
        path.write_bytes(before)
        number = documents.add_milestone(root, replace(milestone, id=used + 1))
    return replace(milestone, id=number)


def planned(root: Path, faults: Sequence[Fault]) -> list[Planned]:
    """Put the faults of each module into one fix milestone of the plan, and give the milestones.

    A `spec gap`, and a fault with no module, make no milestone.
    """
    groups: dict[str, list[Fault]] = {}
    for fault in faults:
        module = "" if fault.kind == SPEC_GAP else module_of(root, fault)
        if module:
            groups.setdefault(module, []).append(fault)
    return [
        Planned(add(root, wanted(root, module, group)), tuple(group))
        for module, group in groups.items()
    ]


def fix_milestones(root: Path, faults: Sequence[Fault]) -> list[Milestone]:
    """Add one fix milestone for the faults of each module to the plan, and give the milestones.

    FIX-001: the faults of one module make one milestone, in the order of the first fault of each
    module. Its requirements are those of its faults, its build steps hold the text of each fault,
    and its `fixes` are the milestones that made the faults. A fault that names only a requirement
    gets the module of the milestone that built it (point 15). FIX-002: a `spec gap`, and a fault
    with no module, make no milestone and do not change the plan (DEC-139(1)).

    Raises:
        ValueError: If the plan cannot hold a milestone.
        check.CheckError: If git fails.
    """
    return [item.milestone for item in planned(Path(root), faults)]


# The tests of a fix milestone (point 33, FIX-004).


def test_prompt(milestone: Milestone, faults: Sequence[Fault]) -> str:
    """Return the prompt of the test session of a fix milestone: each fault as a behavior.

    The prompt holds the kind, the requirement and the text of each fault, and no text of a
    mutant or of the code (point 22).
    """
    return "\n".join(
        [
            *lanes.tests_intro(milestone),
            "The checks of the version found these faults. Each one is a behavior, not code:",
            *(
                f"- {fault.kind} of {fault.requirement or 'no requirement'}: "
                f"{lanes.one_line(fault.text)}"
                for fault in faults
            ),
            *TEST_RULES,
        ]
    )


def kill_prompt(milestone: Milestone, problems: Sequence[str]) -> str:
    """Return the prompt of the test session that repairs a test that does not find its fault."""
    return "\n".join(
        [
            *lanes.tests_intro(milestone),
            "The check of the new tests found these problems:",
            *(f"- {problem}" for problem in problems),
            "Correct the tests from docs/spec.md: a test must fail when the code has the fault.",
        ]
    )


def first_change(root: Path, milestone: Milestone, prompt: str) -> ChangedTests | None:
    """Run the test session in a folder of the version with no code, with one more try (LANE-002).

    Give its change, or None when the session did not finish two times.
    """
    base = lanes.Folder(repository.commit_of(root, repository.start_version(root)), [])
    for _ in range(lanes.TRIES):
        change = lanes.session_change(root, milestone, prompt, base)
        if change is not None:
            return change
    return None


def unit_tests(root: Path, change: ChangedTests) -> list[str]:
    """Return the files of the change that the row `unit` selects, sorted."""
    unit = documents.tools(root).get(mutants.UNIT)
    patterns = unit.files if unit is not None else ()
    return sorted(
        name
        for name, data in change.files.items()
        if data is not None and check.matches(name, patterns)
    )


def kill_problems(root: Path, change: ChangedTests, faults: Sequence[Fault]) -> list[str]:
    """Return a problem for each mutant of a `missing test` that no new test kills (FIX-004).

    The new tests run in a worktree of the version with the change. A test counts only when
    `is_killed` gives True for the mutant of the fault. A problem names the behavior of the fault,
    and no text of its mutant.
    """
    missing = [fault for fault in faults if fault.kind == MISSING_TEST and fault.mutant]
    if not missing:
        return []
    tests = unit_tests(root, change)
    table = documents.tools(root)
    commit = repository.commit_of(root, repository.start_version(root))
    with (
        repository.worktree(root, commit) as folder,
        new_tests.dependency_links(root, folder, table),
    ):
        for name, data in change.files.items():
            new_tests.put(folder, name, data)
        return [
            f"No new test fails when the code has this fault: {lanes.one_line(fault.text)}"
            for fault in missing
            if fault.mutant is None or mutants.is_killed(folder, fault.mutant, tests) is not True
        ]


def repaired(job: lanes.Build, item: Planned, problems: Sequence[str]) -> str:
    """Give the problems of the new tests to one test session, and give the problems that stay.

    The change of the session joins the change of the job (point 23, DEC-089(4)).
    """
    base = lanes.Folder(job.base, [job.change])
    prompt = kill_prompt(job.milestone, problems)
    fix = lanes.session_change(job.root, job.milestone, prompt, base)
    if fix is None:
        return "The test session that repairs the new tests did not finish."
    job.change = job.unchecked = lanes.joined_change(job.root, job.change, fix)
    left = kill_problems(job.root, job.change, item.faults)
    return f"The tests have problems after one repair: {'; '.join(left)}" if left else ""


def tests_reason(job: lanes.Build, item: Planned) -> str:
    """Run the test session of a fix milestone, and give why the milestone stays, or ""."""
    tested = [fault for fault in item.faults if fault.kind in TESTED]
    change = first_change(job.root, job.milestone, test_prompt(job.milestone, tested))
    if change is None:
        job.tries = lanes.TRIES
        return lanes.UNTESTED
    job.change = job.unchecked = change
    if not change.files and any(fault.kind in NEEDS_TEST for fault in tested):
        return NO_TEST
    problems = kill_problems(job.root, change, item.faults)
    if not problems:
        return ""
    job.base = repository.commit_of(job.root, repository.start_version(job.root))
    return repaired(job, item, problems)


def fixed(job: lanes.Build, item: Planned) -> lanes.Outcome:
    """Build one fix milestone: its test session when it needs one, then the build lane.

    A milestone with only `tool` and `quality` faults gets no test session (DEC-139(2)).
    """
    if any(fault.kind in TESTED for fault in item.faults):
        reason = tests_reason(job, item)
        if reason:
            return lanes.keep(job, reason)
    return lanes.run_build(job)


def build_fix(root: Path, item: Planned) -> lanes.Outcome:
    """Build one fix milestone one time, with its one record `milestone` (DEC-140(9)).

    The test session is a part of the milestone, so an error that nobody expects in it stops only
    this milestone, as in `build_milestone`. Its build session gets the text of each fault in its
    prompt, as the build steps of the milestone (DEC-141(1)).
    """
    milestone = item.milestone
    empty = lanes.empty_change(milestone)
    job = lanes.Build(root, milestone, empty, empty, steps=milestone.build)
    return lanes.guarded(job, lambda built: fixed(built, item))


# The checks after the round (FIX-003, DEC-139(4)).


def row_hashes(root: Path) -> dict[str, str]:
    """Return the input hash of each row with a command, with no file of docs/ (DEC-140(3)).

    The hash does not hold SHERPA_PACKAGE, so a new install of the package is no change.
    """
    with package_setting(None):
        table = documents.tools(root)
        rows = [tool for tool in table.values() if tool.command]
        state = check.snapshot(root, table, rows, staged=False)
        kept = {name: data for name, data in state.files.items() if not name.startswith(DOCS)}
        state = replace(state, files=kept)
        return {name: check.row_hash(state, tool) for name, tool in table.items() if tool.command}


def code_changed(root: Path, commit: str) -> bool:
    """Tell if the round changed a file outside docs/ since the commit."""
    return any(not name.startswith(DOCS) for name in check.changed_files(root, commit))


def on_version(root: Path) -> bool:
    """Tell if HEAD of the root is on the branch of the version."""
    done = check.run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", codes=(0, 1))
    branch = done.stdout.decode("utf-8", errors="replace").strip()
    return branch == repository.start_version(root)


def full_again(root: Path, names: Sequence[str]) -> list[Fault]:
    """Run the full checks among the names again, and give a fault for each one that fails."""
    chosen = [name for name in check.FULL if name in names]
    if not chosen:
        return []
    results = check.run_checks(root, chosen)
    lanes.record_checks(root, 0, results)
    start = "failed after the round of fixes:"
    return [
        Fault(TOOL_KIND, f"The check {item.name} {start} {lanes.one_line(item.detail)}", item.name)
        for item in results
        if item.state == lanes.FAILED
    ]


@contextlib.contextmanager
def new_package(root: Path) -> Iterator[Package | Fault | None]:
    """Build and install the package again, with SHERPA_PACKAGE set to its folder (DEC-140(3)).

    Give None for a project with no command `build`, and the fault of a package that does not
    build, install or start. A second fault makes no milestone in the round (DEC-139(6)).
    """
    tool = documents.tools(root).get(BUILD)
    built = build_package(root) if tool is not None and tool.command else None
    if not isinstance(built, Package):
        yield built
        return
    with installed(root, built) as folder, package_setting(folder):
        yield built


def rows_again(root: Path, names: Sequence[str]) -> list[Fault]:
    """Run each check whose files changed again, and give the faults.

    With a package, the package is built and installed again, and the `e2e` and `ui` tests, the
    update and the hidden scenarios run on it.
    """
    faults: list[Fault] = []
    with new_package(root) as built:
        if isinstance(built, Package):
            faults += full_again(root, [*names, *check.CHANGED_ONLY])
            faults += [*update_faults(root, built), *scenario_faults(root, built)]
        else:
            faults += [*([built] if built else []), *full_again(root, names)]
    return [*faults, *(live_faults(root) if LIVE in names else [])]


def review_prompt(review: version_checks.Review, changed: version_checks.Changed) -> str:
    """Return the prompt of the one review of the round: its diff, its lines and its mutants."""
    untested, survived = version_checks.review_facts(review, changed)
    return "\n".join(
        [
            version_checks.SKILL,
            "Review the change of the round of fixes of this run.",
            f"The diff is `git diff {review.base} {review.commit}`. The folder holds the commit "
            f"{review.commit}. Do not change a file.",
            *version_checks.listed("The lines with no test (<file>:<line>)", untested),
            *version_checks.listed(
                "The mutants that survived (<file>:<line>: <the changed line>)", survived
            ),
            "Start each finding with what the code breaks: a requirement ID of docs/spec.md, a "
            "DEC-NNN of docs/design.md, or one of the words production-level, correct, readable, "
            "tested, maintainable or spec gap. The runner refuses each other finding.",
            "FINDING: <what it breaks> | <file:line> | <fault> | <simplest repair>",
        ]
    )


def finding_fault(root: Path, parts: Sequence[str]) -> Fault:
    """Return the fault of a valid finding of the review of the round."""
    first = parts[0].strip()
    kind = version_checks.finding_kind(root, first)
    text = f"The review of the round of fixes: {' | '.join(parts)}"
    return Fault(kind, text, REVIEW, first if kind == BEHAVIOR else "")


def round_review(root: Path, commit: str) -> list[Fault]:
    """Run the mutation tests on the lines of the round, then one review of its diff."""
    changed = version_checks.mutation_tests(root, commit)
    head = repository.commit_of(root, "HEAD")
    review = version_checks.Review(None, head, commit)
    table = documents.tools(root)
    with repository.worktree(root, head) as folder, new_tests.dependency_links(root, folder, table):
        prompt = review_prompt(review, changed)
        findings = version_checks.review_session(root, review, folder, prompt)
    valid = [parts for parts in findings if version_checks.is_valid_finding(root, parts)]
    return [*changed.faults, *(finding_fault(root, parts) for parts in valid)]


def checks_after(root: Path, start: Start) -> list[Fault]:
    """Run the checks after the round whose files changed, and give their faults (FIX-003).

    With no changed file outside docs/, no check runs again, no mutant runs and no review starts.
    Else each row whose input hash changed runs again, the mutation tests run on the lines of the
    round, one review reads its diff, and the clean machine, which reads each file, runs again.
    """
    if not on_version(root) or not code_changed(root, start.commit):
        return []
    hashes = row_hashes(root)
    names = [name for name, value in hashes.items() if start.hashes.get(name) != value]
    return [
        *rows_again(root, names),
        *round_review(root, start.commit),
        *clean_machine_faults(root),
    ]


# The faults that are left (DEC-139(5)).


def commit_plan(root: Path, made: Sequence[Milestone]) -> None:
    """Commit the plan with the fix milestones of the next run to the version (DEC-140(4)).

    The commit has the trailer `Sherpa-Run` and no `Sherpa-Milestone`, so no review and no
    `built_by` reads it. When a fast check fails, the commit hook would refuse it, so the plan
    stays as a change that is not committed.
    """
    run = os.environ.get(repository.RUN_VARIABLE, "").strip()
    if not made or not run or not on_version(root) or lanes.fast_failures(root):
        return
    numbers = ", ".join(f"M{milestone.id}" for milestone in made)
    message = f"Plan of the next run: {numbers}\n\n{repository.RUN}: {run}\n"
    try:
        check.git(root, "add", "--", lanes.PLAN_FILE)
        check.git(root, "commit", "--quiet", "--file", "-", stdin=message.encode("utf-8"))
    except check.CheckError as error:
        lanes.say(f"The plan of the next run is not committed: {lanes.one_line(str(error))}")


def record_left(root: Path, left: Sequence[Fault]) -> None:
    """Add one record `fault` that stays for each fault that is left: a question of the report.

    A finding that stays also gets a record `decision` (point 34).
    """
    for fault in left:
        text = lanes.one_line(fault.text, start=True)
        records.add(
            root,
            "fault",
            fault=fault.kind,
            text=text,
            source=fault.source,
            requirement=fault.requirement,
            module=fault.module,
            stays=True,
        )
        if fault.source in FINDINGS:
            decision = f"The finding stays after the round of fixes: {text}"
            reason = "A run has one round of fixes (FIX-003)."
            cost = "The human answers its question in the run report."
            records.add(root, "decision", milestone=0, decision=decision, reason=reason, cost=cost)
        lanes.say(f"Fault that stays ({fault.kind}): {text}")


def _round_work(root: Path, faults: Sequence[Fault]) -> list[Planned]:
    """Give the fix milestones of the round, and leave the plan file as it was (DEC-141(2)).

    Only the clean branch of each fix milestone holds its block (`lanes.clean_branch`), as for the
    fix of the start (DEC-099, DEC-102). So a crash in the round leaves no change of the plan, and
    the next start continues (RUN-001).
    """
    path = root / lanes.PLAN_FILE
    before = path.read_bytes()
    try:
        return planned(root, faults)
    finally:
        path.write_bytes(before)


def left_after(root: Path, work: Sequence[Planned], faults: Sequence[Fault]) -> list[Fault]:
    """Build each fix milestone one time, and give the faults that are left.

    A fault that makes no milestone is left, and so is each fault of a milestone that stays.
    """
    left = [fault for fault in faults if all(fault not in item.faults for item in work)]
    for item in work:
        if build_fix(root, item).state != lanes.PASSED:
            left += item.faults
    return left


def run_round(root: Path, faults: Sequence[Fault]) -> list[Fault]:
    """Run the one round of fixes, and give the faults that are left (FIX-001 to FIX-004).

    Each fix milestone of `fix_milestones` is built one time. After the round, a check runs again
    only when its input hash changed, the mutation tests run on the lines of the round, and one
    review reads its diff. A fault after the round starts no second round: it is a fix milestone of
    the next run. Each fault that is left gets one record `fault` that stays (DEC-139).

    Raises:
        ValueError: If the Tools table or the plan cannot be read.
        check.CheckError: If git fails.
    """
    root = Path(root)
    start = Start(repository.commit_of(root, "HEAD"), row_hashes(root))
    left = left_after(root, _round_work(root, faults), faults)
    after = checks_after(root, start)
    commit_plan(root, fix_milestones(root, after))
    left += after
    record_left(root, left)
    lanes.say(f"The round of fixes ended: {len(left)} faults stay.")
    return left
