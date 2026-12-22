"""The runner of a project: the run of the milestones, and the question gate.

With no option, the runner is the run (`run_version`, M17): the start checks, then the two lanes of
`sherpa.lanes`. It works in the root of the project: the folder where the command runs. It makes
the ID of the run (`SHERPA_RUN`), keeps the machine awake, and writes its process ID to
`.claude/logs/runner.lock`, which the guard reads (GUARD-004). While that lock names another
runner that works, a start changes nothing and ends with exit code 1 (DEC-104). It continues from
the branch of the version after a crash (RUN-001, DEC-009), and it changes no branch but the
version and the branches of the milestones (RUN-002). The terminal gets one line for each step,
and the last line has the number of stops.

After the last milestone, the runner builds the package one time and installs it in a new
temporary folder. The full checks then run with `SHERPA_PACKAGE` set to that folder, so the `e2e`
and `ui` tests run on the package that the user gets (PKG-001). A package that does not build,
install or start gets one fix milestone first, which is not a part of the round of fixes (PKG-002,
DEC-105).

The version checks and the release checks run at the same time as the full checks, in threads
(M20, point 32, DEC-116): the mutation tests of the changed lines, then one review for each
milestone and one for the version, three sessions at most at one time (MUT-002, REV-001 to
REV-003, DEC-114), then the hidden scenarios on the package (SCEN-002); the clean machine
(CLEAN-001); and, after the full checks, the update and the `live` tests (UPD-001, LIVE-001). Each
fault of these checks is a record `fault`. The hidden scenarios are written before the first
session of the run (SCEN-001, DEC-131).

Then the one round of fixes builds a fix milestone for the faults of each module (FIX-001 to
FIX-004, DEC-139). Each fault that is left is a question of the run report.

After these checks, and again after the round, each group of checks with no fault gets one record
`proof` for the commit of `HEAD` (REL-001, DEC-152(1), DEC-155(1), DEC-158): the full checks, the
hidden scenarios and the release checks. The proof holds the checksum of the package and the
requirement IDs that the names of the passed cases of the group hold. `release.py` reads them.
When the writing of the hidden scenarios stops on an error that nobody expects, the scenarios of
this run were not written, so the hidden scenarios get no proof (DEC-161).

At the end of each run, after the run report, the run review finds the causes of the stops and of
the blocks of the run, and counts them in the cause list of `docs/unapproved-ideas.md` (LEARN-001,
DEC-126). A review that fails is a record `fault`, not a stop (LEARN-005). `--review-run RUN`
starts the run review of the run `RUN` only, and starts no other session.

`--questions` is the question gate (GATE-001, DEC-067). It starts a fresh session that lists each
probable cause of a stop, and it prints the `QUESTION` lines of that session, one for each line. A
version of fix milestones only has no new requirement, so it needs no gate (DEC-010): the option
then starts no session and prints nothing. A person starts the option from `/write-plan`, so it
needs no `SHERPA_RUN`.
"""

import argparse
import ctypes
import io
import os
import secrets
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

import check

from sherpa import (
    guard,
    lanes,
    measures,
    new_tests,
    package,
    records,
    repository,
    run_report,
    run_review,
    scenarios,
    start_checks,
    version_checks,
)
from sherpa.documents import Milestone, add_milestone, milestones, read_plan, tools
from sherpa.faults import Fault
from sherpa.fixes import keep_cases, on_version, run_round
from sherpa.live_checks import LIVE, live_faults
from sherpa.package import (
    Package,
    build_package,
    clean_machine_faults,
    installed,
    package_setting,
    update_faults,
)
from sherpa.scenarios import scenario_faults, write_scenarios
from sherpa.sessions import ask_questions
from sherpa.version_checks import version_faults

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INTERRUPTED = 130
STATES = (lanes.PASSED, lanes.FAILED, lanes.WAITS)  # the states of a milestone at the end
# The flags of SetThreadExecutionState that keep the machine awake while the runner works.
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
AWAKE = (
    "The run keeps the machine awake until it ends. Keep the lid open: a closed lid still makes "
    "the machine sleep."
)
GROUPS: Final = run_report.PROOF_GROUPS  # the groups of a proof (DEC-152(1))
FULL_GROUP, SCENARIOS_GROUP, RELEASE_GROUP = GROUPS
RELEASE_SOURCES: Final = (package.CLEAN, package.UPDATE, LIVE)
# The sources of the evidence: their faults refuse no release (point 43).
EVIDENCE: Final = (version_checks.ROLE, version_checks.USE_ROLE, version_checks.MUTATION)
SHORT: Final = 12  # the characters of a commit in a line of the terminal


@dataclass
class Proofs:
    """What the checks after the last milestone and after the round proved, by source (DEC-158).

    `passed` holds each source that ran, with the names of its passed cases. `failed` holds each
    source with a fault. A later run of a source takes the place of the earlier one.
    """

    full: bool  # the full checks ran
    scenarios: bool  # the hidden scenarios ran on the package, or do not apply (no command `build`)
    passed: dict[str, tuple[str, ...]] = field(default_factory=dict)
    failed: set[str] = field(default_factory=set)


def needs_gate(plan: list[Milestone]) -> bool:
    """Return True when the version has a new requirement (DEC-010, DEC-067).

    A plan with no milestone needs the gate. A plan whose milestones each fix an earlier one
    needs none.
    """
    return not plan or any(not milestone.fixes for milestone in plan)


def run_questions(root: Path) -> int:
    """Print the QUESTION lines of a fresh session, or nothing for a version of fixes only.

    Returns:
        The exit code: 0, also when the session gives no question, and 1 when the plan cannot be
        read or the session fails (the text of the fault goes to the error output).
    """
    try:
        read_plan(root)  # a missing or unreadable plan is a fault, not a plan with no milestone
        if not needs_gate(milestones(root)):
            return EXIT_OK
        lines = ask_questions(root)
    except (OSError, RuntimeError, ValueError) as error:
        sys.stderr.write(f"{error}\n")
        return EXIT_FAILED
    for line in lines:
        sys.stdout.write(f"{line}\n")
    return EXIT_OK


# The machine and the lock (moved from the runner of the rebuild).


def keep_awake(on: bool) -> None:
    """Keep the machine awake while the runner works, on Windows.

    The flag holds while this thread lives, so Windows ends it also after a crash.
    """
    if sys.platform == "win32":
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


def write_lock(root: Path) -> None:
    """Write the process ID of the runner to `.claude/logs/runner.lock` (GUARD-004).

    The guard refuses an edit in a chat while this process lives.
    """
    path = root / guard.RUNNER_LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{os.getpid()}\n", encoding="utf-8")


def remove_lock(root: Path) -> None:
    """Delete the lock when it holds the ID of this process, and not the ID of another run."""
    path = root / guard.RUNNER_LOCK
    try:
        if path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            path.unlink()
    except OSError:
        return


# The start of a run (START-001, RUN-001, DEC-009).


def current_branch(root: Path) -> str:
    """Return the branch that HEAD names, or "" when HEAD names no branch."""
    done = check.run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", codes=(0, 1))
    return done.stdout.decode("utf-8", errors="replace").strip()


def recover(root: Path) -> None:
    """After a crash in a milestone, put the root back on the branch of the version (DEC-009).

    HEAD on `milestone/M<n>` is the work of the runner that did not pass its gate. Its changes and
    its new files go away, so the milestone starts again from its tests. Another branch, and the
    files of a person, do not change.
    """
    if not current_branch(root).startswith(repository.MILESTONE_PREFIX):
        return
    version = version_branch(root)
    if repository.has_branch(root, version):
        check.git(root, "checkout", "--quiet", "--force", version)
        check.git(root, "clean", "--force", "-d", "--quiet")


def enter_version(root: Path) -> list[str]:
    """Check out the branch of the version, and make it from HEAD when it is not there (RUN-001).

    A root with uncommitted files stays as it is: the start checks name each file. Give a line for
    each problem that stops the start, such as a spec with no name of the version.
    """
    try:
        recover(root)
        if check.git(root, "status", "--porcelain", "--untracked-files=all").strip():
            return []
        check.git(root, "checkout", "--quiet", repository.start_version(root))
    except (check.CheckError, ValueError) as error:
        return [f"The branch of the version cannot be checked out: {error}"]
    return []


def start_lines(root: Path) -> list[str]:
    """Go to the branch of the version, and give all the problems of the start (START-001)."""
    problems = enter_version(root)
    return list(dict.fromkeys([*problems, *start_checks.start_problems(root)]))


# The run (RUN-001, RUN-002, point 20).


def new_run_id() -> str:
    """Return a new ID of a run: the time of its start and a random part."""
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"


def counted(number: int, noun: str) -> str:
    """Return a number with its noun, such as "1 stop" or "0 stops"."""
    return f"{number} {noun}{'' if number == 1 else 's'}"


def last_line(outcomes: Sequence[lanes.Outcome], stops: int) -> str:
    """Return the last line of a run: the milestones by their state, and the number of stops."""
    states = [outcome.state for outcome in outcomes]
    parts = (f"{states.count(state)} {state}" for state in STATES)
    return f"The run ended: {', '.join(parts)}, and {counted(stops, 'stop')}."


def run_lanes(root: Path) -> list[lanes.Outcome] | None:
    """Run the two lanes. An error that nobody expects is a record `stop` and None."""
    began = time.monotonic()
    try:
        return lanes.run_milestones(root)
    except Exception as error:  # noqa: BLE001 (the run ends with a stop, not a traceback alone)
        lanes.stopped(root, "the run", error, began)
        return None


# The package and the full checks after the last milestone (PKG-001, PKG-002, DEC-105).


def full_checks(root: Path, folder: Path | None) -> list[Fault]:
    """Run the full checks, with the `e2e` and `ui` tests on the installed package in the folder.

    The caller sets SHERPA_PACKAGE to the folder (`package_setting`). Each check gives a record
    `check` with the milestone 0, and the terminal gets one line. Give a fault of the kind `tool`
    for each check that failed, with the name of the check as its source, as after the round of
    fixes (DEC-143). The names of the passed cases are kept for the proof (`keep_cases`), before
    the update writes the report of `e2e` again.
    """
    results = check.checks_of_mode(root, check.FULL)
    lanes.record_checks(root, 0, results)
    keep_cases(root, results)
    failed = [result for result in results if result.state == lanes.FAILED]
    where = "on the installed package" if folder is not None else "on the files of the project"
    names = ", ".join(result.name for result in failed)
    end = f"these failed: {names}" if names else "none failed"
    lanes.say(f"The full checks ran {where}: {end}.")
    return [
        Fault(
            package.TOOL_KIND,
            f"The check {item.name} failed: {lanes.one_line(item.detail)}",
            item.name,
        )
        for item in failed
    ]


def local_checks(root: Path, built: Package | None, folder: Path | None, full: bool) -> list[Fault]:
    """Run the checks that use the files of the root, one after the other, and give their faults.

    These are the full checks (when `full` is true), the update (with a package only) and the
    `live` tests. They write the reports of their rows into the root, so no two of them run at the
    same time (DEC-116). A full check that failed is a fault too (DEC-143).
    """
    faults = full_checks(root, folder) if full else []
    faults += update_faults(root, built) if built is not None else []
    return [*faults, *live_faults(root)]


def add_faults(root: Path, faults: Sequence[Fault]) -> None:
    """Add a record `fault` that does not stay for each fault, with one line each."""
    for fault in faults:
        text = lanes.one_line(fault.text, start=True)
        records.add(
            root,
            "fault",
            fault=fault.kind,
            text=text,
            source=fault.source,
            requirement=fault.requirement,
            module=fault.module,
            stays=False,
        )
        lanes.say(f"Fault ({fault.kind}): {text}")


def record_faults(root: Path, faults: Sequence[Fault]) -> None:
    """Add a record `fault` for each fault of the version and release checks, with one line each."""
    add_faults(root, faults)
    lanes.say(f"The version and release checks ended: {counted(len(faults), 'fault')}.")


def start_scenarios(root: Path) -> list[Fault] | None:
    """Write the hidden scenarios of the milestones of the plan, before the first session.

    Each fault gets a record `fault` and goes into the round of fixes (DEC-131, DEC-140(7)). A
    fault that stops the writing, such as a Tools table that cannot be read, is a fault of the kind
    `tool` with the source `scenarios`, and the run continues. An error that nobody expects is a
    record `stop`, and the run continues with no fault of the scenarios (DEC-143). It then gives
    None: the scenarios of this run were not written, so the run has no proof of the hidden
    scenarios (DEC-161).
    """
    began = time.monotonic()
    try:
        faults = write_scenarios(root, milestones(root))
    except (OSError, ValueError, check.CheckError) as error:
        text = f"The hidden scenarios cannot be written: {error}"
        faults = [Fault(package.TOOL_KIND, text, scenarios.SOURCE)]
    except Exception as error:  # noqa: BLE001 (a stop, not a traceback, and the run continues)
        lanes.stopped(root, "the writing of the hidden scenarios", error, began)
        return None
    add_faults(root, faults)
    return faults


def version_and_scenarios(root: Path, built: Package | None) -> list[Fault]:
    """Run the version checks, then the hidden scenarios on the package, and give the faults.

    They run in one thread, one after the other, so that no more than three sessions work at one
    time (DEC-131). A package that does not install or start, or that has no proof, gives one fault
    of the kind `tool` with the source `scenarios` (DEC-140(7)).
    """
    faults = version_faults(root, built)
    if built is None:
        return faults
    try:
        return [*faults, *scenario_faults(root, built)]
    except (ValueError, RuntimeError, check.CheckError) as error:
        text = f"The hidden scenarios cannot run on the package: {error}"
        return [*faults, Fault(package.TOOL_KIND, text, scenarios.SOURCE)]


def checks_at_once(
    root: Path, built: Package | None, folder: Path | None, *, full: bool = True
) -> list[Fault]:
    """Run the full checks, the version checks and the release checks at the same time (point 32).

    Three threads: the checks of the root (`local_checks`), the version checks (the mutation tests,
    then the reviews, then the hidden scenarios: `version_and_scenarios`), and the clean machine.
    SHERPA_PACKAGE holds the folder of the installed package for the threads, or nothing for a
    project with no package. It is set before the threads start, so no thread changes the
    environment while another one starts a process. Each fault of the threads gives a record
    `fault` (DEC-116). When a thread raises, the faults of the other threads still get their
    records, and then the error goes up (DEC-117). Give the faults.
    """
    with package_setting(folder), ThreadPoolExecutor(max_workers=3) as pool:
        local = pool.submit(local_checks, root, built, folder, full)
        found = pool.submit(version_and_scenarios, root, built)
        clean = pool.submit(clean_machine_faults, root)
        threads = (local, clean, found)
        ended = [thread for thread in threads if thread.exception() is None]
        faults = [fault for thread in ended for fault in thread.result()]
        record_faults(root, faults)
        for thread in threads:
            thread.result()  # the error of a thread that raised
    return faults


def record_fault(root: Path, fault: Fault) -> None:
    """Add a record `check` with the milestone 0 for the step of the package that failed."""
    text = lanes.one_line(fault.text)
    records.add(
        root,
        "check",
        milestone=0,
        name=fault.source,
        state=lanes.FAILED,
        detail=text,
        seconds=0.0,
        cached=False,
    )
    lanes.say(f"The package: the step {fault.source} failed. {text}")


def numbered(root: Path, milestone: Milestone) -> Milestone:
    """Give the milestone the next free number of the plan, and leave the plan file as it was.

    As for the fix of the start, only the clean branch of the milestone holds its block (DEC-099).
    The number is also above each number of a record `milestone`, because a milestone that
    finished left the plan (DEC-107).
    """
    path = root / lanes.PLAN_FILE
    before = path.read_bytes()
    used = max((int(item["milestone"]) for item in records.read(root, "milestone")), default=0)
    try:
        number = add_milestone(root, milestone)
        if number <= used:
            path.write_bytes(before)
            number = add_milestone(root, replace(milestone, id=used + 1))
        return next(item for item in milestones(root) if item.id == number)
    finally:
        path.write_bytes(before)


def package_fix(root: Path, fault: Fault) -> Milestone:
    """Return the one fix milestone of a package that does not build, install or start (PKG-002).

    Its build step holds the text of the fault. It is not a part of the round of fixes.
    """
    last = (
        "Then the commands of the rows build, install-package and start of the Tools table of "
        "docs/design.md must build, install and start the package."
    )
    first = f"Make the step {fault.source} of the package pass."
    wanted = replace(
        start_checks.fix_milestone([fault.source]),
        title=f"Repair the package: the step {fault.source} fails",
        build=(lanes.one_line(f"{first} Its command said: {fault.text}"), last),
    )
    try:
        return numbered(root, wanted)
    except ValueError:  # a text that the plan cannot hold as it is
        return numbered(root, replace(wanted, build=(first, last)))


def version_branch(root: Path) -> str:
    """Return the name of the branch of the version, `version/<name>`."""
    return f"{repository.VERSION_PREFIX}{repository.version_name(root)}"


def _on_version(root: Path) -> bool:
    """Tell if the root is on the branch of the version. Else say that no check runs (DEC-106)."""
    if on_version(root):
        return True
    lanes.say("The checks after the last milestone do not run: the root is not on the version.")
    return False


def proved_package(root: Path) -> tuple[Package | Fault | None, list[lanes.Outcome]]:
    """Build the package. When it fails, build one fix milestone first, then the package again.

    A second fault gives no second fix milestone (PKG-002), and a fix milestone that leaves the root
    off the branch of the version gives no second build. Give the package, the fault of the second
    build, or None, and the outcome of the fix milestone, if any.
    """
    built = build_package(root)
    if isinstance(built, Package):
        return built, []
    record_fault(root, built)
    fix = package_fix(root, built)
    outcome = lanes.build_milestone(root, fix, lanes.empty_change(fix))
    if not _on_version(root):  # the fix milestone stopped on an error (DEC-106(4))
        return None, [outcome]
    built = build_package(root)
    if isinstance(built, Package):
        return built, [outcome]
    record_fault(root, built)
    return built, [outcome]


def checked_faults(root: Path) -> tuple[list[Fault], list[lanes.Outcome], Proofs | None]:
    """Build the package, and run the full checks with the `e2e` and `ui` tests on it (PKG-001).

    With no command `build`, the project has no package, and the full checks run on the files of
    the project (DEC-021). A package that does not build, install or start gets one fix milestone
    before the full checks (PKG-002). Give the faults of the checks, the outcome of that fix
    milestone, if any, and what the checks can prove: nothing when no check ran (DEC-158).
    """
    tool = tools(root).get(package.BUILD)
    if tool is None or not tool.command:
        return checks_at_once(root, None, None), [], Proofs(full=True, scenarios=True)
    built, outcomes = proved_package(root)
    if isinstance(built, Package):
        with installed(root, built) as folder:
            return checks_at_once(root, built, folder), outcomes, Proofs(full=True, scenarios=True)
    if on_version(root):  # a second fault of the package: no full check and no scenario ran
        faults = checks_at_once(root, None, None, full=False)
        failed = {built.source} if built is not None else set()  # no group gets a proof
        return faults, outcomes, Proofs(full=False, scenarios=False, failed=failed)
    return [], outcomes, None


# The proofs of a release (REL-001, DEC-152(1), DEC-155(1), DEC-158).


def group_of(source: str) -> str:
    """Return the group of checks of a source of a fault or of a pass, or "" for no group."""
    if source in check.FULL:
        return FULL_GROUP
    if source == scenarios.SOURCE:
        return SCENARIOS_GROUP
    return RELEASE_GROUP if source in RELEASE_SOURCES else ""


def proved_groups(proofs: Proofs, faults: Sequence[Fault]) -> list[str]:
    """Return each group of checks that ran or does not apply, with no fault, in the order GROUPS.

    The clean machine always applies, so the release checks need its pass. A fault of no group and
    of no evidence, such as a package that does not build or an error of the round, gives no group.
    It stays in `proofs.failed`, so a fault of the package of the checks also gives none after the
    round (DEC-158(2)). An error that stops the checks after the round (`Fault.error`) gives no
    group too, also with the source `scenarios` (DEC-160).
    """
    sources = {*proofs.failed, *(fault.source for fault in faults)}
    if any(fault.error for fault in faults):
        return []
    if any(not group_of(source) and source not in EVIDENCE for source in sources):
        return []
    bad = {group_of(source) for source in proofs.failed}
    ran = {
        FULL_GROUP: proofs.full,
        SCENARIOS_GROUP: proofs.scenarios,
        RELEASE_GROUP: package.CLEAN in proofs.passed,
    }
    return [group for group in GROUPS if ran[group] and group not in bad]


def proved_ids(root: Path, proofs: Proofs, group: str) -> str:
    """Return the requirement IDs that the names of the passed cases of the group hold (DEC-004).

    The IDs are sorted and joined with `, `, or "" with none.
    """
    names = [
        name
        for source, found in proofs.passed.items()
        if group_of(source) == group
        for name in found
    ]
    return ", ".join(sorted(new_tests.held_ids(version_checks.requirement_ids(root), names)))


def write_proofs(root: Path, proofs: Proofs, faults: Sequence[Fault]) -> None:
    """Add one record `proof` for each group with no fault, for the commit of `HEAD` now.

    First the passes that the checks kept take the place of the earlier ones, and the source of
    each fault fails. `faults` are the faults of the checks, or the faults that are left after the
    round. A proof that the run already has is not added again.
    """
    for source, names in package.taken_passes().items():
        proofs.passed[source] = names
        proofs.failed.discard(source)
    proofs.failed.update(fault.source for fault in faults)
    commit = repository.commit_of(root, "HEAD")
    sha256 = run_report.package_checksum(root)
    run = os.environ.get(repository.RUN_VARIABLE, "")
    known = [
        (item.get("name"), item.get("commit"), item.get("sha256"), item.get("requirements"))
        for item in records.read(root, "proof", run)
    ]
    for group in proved_groups(proofs, faults):
        ids = proved_ids(root, proofs, group)
        if (group, commit, sha256, ids) not in known:
            records.add(root, "proof", name=group, commit=commit, sha256=sha256, requirements=ids)
            lanes.say(f"Proof: the {group} passed on the commit {commit[:SHORT]}.")


def add_proofs(root: Path, proofs: Proofs | None, faults: Sequence[Fault]) -> None:
    """Write the proofs on the branch of the version. A fault of the files writes none.

    A missing proof is safe: the release then refuses, and says which group has no proof.
    """
    if proofs is None or not on_version(root):
        return
    try:
        write_proofs(root, proofs, faults)
    except (OSError, ValueError, check.CheckError) as error:
        lanes.say(f"The proofs cannot be written: {lanes.one_line(str(error))}")


def check_versions(root: Path, early: Sequence[Fault] | None) -> list[lanes.Outcome]:
    """Run the checks after the last milestone, then the one round of fixes (FIX-001 to FIX-004).

    The round gets the faults of the hidden scenarios of the start (`early`) and of the checks. It
    runs after the package of the checks stops, on the branch of the version (DEC-139). After the
    checks, and again after the round, each group with no fault gets its proof (DEC-158). When the
    writing of the hidden scenarios stopped (`early` is None) and the project has a command
    `build`, the scenarios of this run were not written, so that group gets no proof, after the
    checks and after the round. With no command `build`, the hidden scenarios do not apply, and
    the group keeps its proof (DEC-161, DEC-158(2)). Give the outcome of the fix milestone of the
    package, if any.
    """
    package.taken_passes()  # a pass from before these checks proves nothing
    faults, outcomes, proofs = checked_faults(root)
    build = tools(root).get(package.BUILD)
    if early is None and proofs is not None and build is not None and build.command:
        proofs.scenarios = False
    found = [*(early or []), *faults]
    add_proofs(root, proofs, found)
    if on_version(root):
        left = run_round(root, found)
        add_proofs(root, proofs, left)
    return outcomes


def after_milestones(root: Path, early: Sequence[Fault] | None) -> list[lanes.Outcome]:
    """Run the checks after the last milestone on the branch of the version (DEC-105).

    An error that nobody expects is a record `stop`. When the root is not on the branch of the
    version, a milestone stopped on such an error, and no check runs.
    """
    began = time.monotonic()
    try:
        if not _on_version(root):
            return []
        return check_versions(root, early)
    except Exception as error:  # noqa: BLE001 (the run ends with a stop, not a traceback alone)
        lanes.stopped(root, "the checks after the last milestone", error, began)
        return []


def run_started(root: Path) -> int:
    """Run the milestones after the start checks passed, then the checks and the round of fixes.

    The hidden scenarios are written before the first session (DEC-131). Before the run review,
    a root that a milestone left on `milestone/M<n>` goes back to the branch of the version
    (DEC-009), so the commit of the cause list stays (LEARN-001). An error of git, of the name of
    the version or of a read on that way back does not end the run: the runner says it on one
    line, and the run review and the last line come as with no error. It gives no record, and the
    stops and the exit code do not change (DEC-167). Give the exit code.
    """
    run = os.environ[repository.RUN_VARIABLE]
    records.add(root, "run", event="start", **measures.versions(root))
    early = start_scenarios(root)
    outcomes = run_lanes(root)
    if outcomes is not None:
        outcomes += after_milestones(root, early)
    records.add(root, "run", event="end")
    stops = len(records.read(root, "stop", run))
    try:
        recover(root)
    except (check.CheckError, ValueError, OSError) as error:
        lanes.say(lanes.one_line(f"The root cannot go back to the branch of the version: {error}"))
    review(root, run)
    lanes.say(last_line(outcomes or [], stops))
    return EXIT_OK if stops == 0 else EXIT_FAILED


def review(root: Path, run: str) -> bool:
    """Run the run review of the run `run` after its run report, and say how it ended (DEC-126).

    A review that fails, also on an error that nobody expects, is one record `fault` with the
    source `run-review`. It is no stop, and the run ends as it would with no review (LEARN-005).

    Returns:
        True when the causes are in the cause list, and False when the review failed.
    """
    try:
        done = run_review.run_review(root, run)
    except Exception as error:  # noqa: BLE001 (a review that fails is a fault, not a stop)
        reason = lanes.one_line(f"An error that nobody expected stopped the run review: {error!r}")
        run_review.record_failure(root, reason)
        done = False
    if done:
        lanes.say(f"The run review of {run} wrote its causes into {run_review.IDEAS.as_posix()}.")
    else:
        lanes.say(f"The run review of {run} failed. The log has its record `fault`.")
    return done


def review_only(root: Path, run: str) -> int:
    """Run the run review of the run `run` only, as `--review-run RUN` asks (DEC-126).

    The records of the review belong to that run. An empty RUN, a run with no record in the log, a
    run that the cause list already names, and a lock that names another runner that works, get no
    session (DEC-165).

    Returns:
        The exit code: 0 when the review wrote its causes, else 1.
    """
    if not run.strip():
        lanes.say("--review-run needs the ID of a run. No run review starts.")
        return EXIT_FAILED
    other = guard.working_runner(root)
    if other is not None and other != os.getpid():
        lanes.say(f"Another run works in this project (process {other}). No run review starts.")
        return EXIT_FAILED
    if run_review.reviewed(root, run):
        lanes.say(f"The cause list already counts the run {run}. No run review starts.")
        return EXIT_FAILED
    if not run_review.numbered_records(root, run):
        lanes.say(f"The log has no record of the run {run}. No run review starts.")
        return EXIT_FAILED
    os.environ[repository.RUN_VARIABLE] = run
    return EXIT_OK if review(root, run) else EXIT_FAILED


def _run_locked(root: Path) -> int:
    """Run the start checks, then the milestones, while the lock names this runner."""
    lanes.say(AWAKE)
    problems = start_lines(root)
    for problem in problems:
        lanes.say(f"Problem: {problem}")
    if problems:
        lanes.say(f"The run does not start: {counted(len(problems), 'problem')}, 0 stops.")
        return EXIT_FAILED
    return run_started(root)


def run_version(root: Path) -> int:
    """Run the version: the start checks, then the two lanes, and give the exit code.

    The exit code is 0 for a run with no stop, and 1 for a run with a stop or a start problem. In
    the order of DEC-098(7), the start first puts the root back on the branch of the version after
    a crash in a milestone (DEC-009), and checks out that branch, or makes it from HEAD (RUN-001).
    Then a start problem stops the start: the run starts no session and adds no record
    (START-001). When the lock names another runner that works, the start changes no file, no
    branch and no lock, so the guard still refuses an edit in a chat (GUARD-004, DEC-104). A lock
    whose process started after the lock was written names no runner that works.
    """
    root = Path(root)
    other = guard.working_runner(root)
    if other is not None and other != os.getpid():
        lanes.say(f"Another run works in this project (process {other}). This run does not start.")
        return EXIT_FAILED
    os.environ[repository.RUN_VARIABLE] = new_run_id()
    write_lock(root)
    keep_awake(on=True)
    try:
        return _run_locked(root)
    finally:
        keep_awake(on=False)
        remove_lock(root)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line: no option for the run, `--questions` or `--review-run RUN`."""
    parser = argparse.ArgumentParser(description="Run the milestones of the project.")
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--questions",
        action="store_true",
        help="print the QUESTION lines of the question gate, with the causes of a stop",
    )
    options.add_argument(
        "--review-run",
        metavar="RUN",
        default=None,
        help="start the run review of the run RUN only, and count its causes (DEC-126)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the run, or the option of the command line, in the folder where the command runs."""
    arguments = parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # the lines of a session hold any text
            stream.reconfigure(encoding="utf-8")
    if arguments.questions:
        return run_questions(Path.cwd())
    if arguments.review_run is not None:
        return review_only(Path.cwd(), arguments.review_run)
    try:
        return run_version(Path.cwd())
    except KeyboardInterrupt:
        sys.stderr.write("Interrupted. The next start continues from the branch of the version.\n")
        return EXIT_INTERRUPTED


if __name__ == "__main__":
    sys.exit(main())
