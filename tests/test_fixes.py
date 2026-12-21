"""The one round of fixes after the checks of a version (M22).

FIX-001 (EX-069), FIX-002 (EX-070), FIX-003 (EX-071) and FIX-004 (EX-072), points 15, 31 and 33,
and DEC-139. FIX-001, FIX-003 and FIX-004 are of the level `e2e`, with real git, the fake `claude`
and small commands. FIX-002 is of the level `unit`, with real files (docs/design.md, section 5.2).

A sample project is the project of the build lane (`make_lane_project`): a real git repository with
the shipped scripts, a `unit` command that runs tests/sample_runner.py, and a plan with no
milestone and the counter of the next number. Its branch of the version has one commit for each
milestone that the run built, with the trailers of the runner (docs/design.md, section 3.6), so
`built_by` finds the milestone and the module of a requirement. `main` is on a local bare remote
that the fake `gh` knows, and the clean machine of the fake gives a report with only passed tests,
so the release checks give no fault of their own. The tests work in the root of the project, as
the runner does.

The tests of FIX-001 and FIX-002 give faults to `fix_milestones`, with the spec of a store
(STORE-001 to STORE-003) and three built milestones: M1 and M3 in `src/store.py`, and M2 in
`src/report.py`. The tests of FIX-003 and FIX-004 give faults to `run_round`, with the spec of the
build lane (CALC-001 to CALC-004) and one built milestone, M1, the total in `src/total.py`. The fake
`claude` plays each session in the state `session-steps`: the n-th session of a role does the n-th
step of that role, and logs its prompt and the files of its folder.

The review of M22 adds four cases. A full check whose file the round changes runs again, and its
failure is left (DEC-139(4), DEC-140(3)). A milestone with only `tool` and `quality` faults gets no
test session (DEC-139(2)), and a test session that writes no test keeps its milestone
(DEC-140(1)). RUN-001 with DEC-102: the machine stops in the test session of the round, and the
next start continues. That case starts the runner of a sample project of a whole run
(`make_run_project`), as tests/test_runner.py does.

The second review of M22 adds three cases. DEC-143(2): the checks of the package after the round
raise, and the faults that are left still get their records `fault` that stay. The error comes
from `update_faults` or `scenario_faults`, which the test makes raise `RuntimeError`: no real local
part of the sample makes them raise at that point. DEC-140(4): the fix milestone of the next run is
in a commit `Plan of the next run: M<n>` of the version. DEC-143(1): a full check that fails after
the last milestone of a whole run is a fault of the kind `tool` that the round gets.

The third review of M22 adds DEC-145: a fault after the round that is not a `spec gap` and that has
no module after `built_by` gets the module of the first fix milestone of the round that passed, so
it is a fix milestone of the next run (EX-071), and it stays a question too. The failed scan whose
file the round changed and a finding of the review of the round with no requirement show it.

M39 adds LANE-003 (EX-050) and point 35 in the round: two fix milestones, the total and the
product, and the build session of the first one cannot build CALC-002. The milestone of the moved
requirement stays in the plan of the version, and the second fix milestone gets a number of its
own (the rule of M39, an addition to DEC-141(2)).

M40 adds FIX-004 from the review to the round, with no fault made by hand: the version checks
(`version_faults` with no package) give the missing test of a review at a mutant that survived, and
the round gives it to a test session. The new test counts only if it kills that mutant.

M41 adds PKG-001 after the round: when the package does not build after the round, the `e2e` and
`ui` checks do not run again on the files of the project (`rows_again`), and each other check whose
hash changed still runs again. A project with no row `build` has no package, so its `e2e` and `ui`
checks still run again, on the files of the project (DEC-021).
"""

import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import check
import pytest
from helpers import (
    LANE_SPEC,
    Process,
    make_lane_project,
    make_run_project,
    run_design,
    runner_rows,
    without_error,
)
from test_documents import block_lines, entry, plan_text
from test_lanes import (
    AVERAGE_FILE,
    AVERAGE_TEST,
    CANNOT,
    PRODUCT_CODE,
    PRODUCT_FILE,
    PRODUCT_TEST,
    TOTAL_CODE,
    TOTAL_FILE,
    TOTAL_TEST,
    TWO_REFS,
    WRONG_CODE,
    only,
)
from test_package import (
    FAILURES,
    FULL,
    PACKAGE_STEPS,
    PASSED,
    add_origin,
    all_calls,
    calls,
    junit,
    package_rows,
    write_app,
)
from test_runner import (
    PRODUCT_BUILD,
    RUN_LIMIT,
    TEST_STEPS,
    TOTAL_BUILD,
    Run,
    Step,
    start_runner,
    use_fakes,
    wait_for_mark,
)

from sherpa import package, scenarios
from sherpa.documents import Milestone, approve, milestones
from sherpa.faults import Fault
from sherpa.fixes import fix_milestones, rows_again, run_round
from sherpa.mutants import Mutant
from sherpa.records import read
from sherpa.version_checks import version_faults

RUN_ID = "run-m22"
VERSION = "version/v1"  # the name of the version in the two specs is `v1`
TRUE = (True, "true")  # the value `stays` of a record `fault` that stays after the round
Built = tuple[int, str, str, str, dict[str, str]]  # number, title, refs, module and files
Row = tuple[str, str, str, str]  # check, command, files and report


def round_plan(number: int) -> str:
    """Give the plan of a version after its milestones: no milestone, and the next number."""
    return f"""# Plan

The milestones of the version, in their order.

**Next milestone number: M{number}**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
"""


def milestone_message(number: int, title: str, refs: str, module: str) -> str:
    """Give the message of the commit of a milestone, with the trailers of the runner."""
    return (
        f"M{number}: {title}\n\nSherpa-Run: {RUN_ID}\nSherpa-Milestone: M{number}\n"
        f"Sherpa-Module: {module}\nSherpa-Refs: {refs}\n"
    )


def lane_rows(tmp_path: Path, made: Run) -> list[Row]:
    """Give the rows of the Tools table of the project of the build lane."""
    return [
        (name, command, "tests/*.py" if name == "test-files" else files, report)
        for name, command, files, report in runner_rows(made.project, tmp_path / "runner.log.d")
    ]


def make_project(
    tmp_path: Path,
    patch: pytest.MonkeyPatch,
    spec: str,
    built: list[Built],
    *,
    steps: dict[str, list[Step]],
) -> Run:
    """Make the sample project with this spec, on its branch of the version with a commit for each
    built milestone. Put the fakes in place with these steps, set the run, and go to the root."""
    project = make_lane_project(tmp_path, plan=round_plan(len(built) + 1))
    project.write("docs/spec.md", spec)
    if project.git("status", "--porcelain"):
        project.commit("The spec of the version")
    add_origin(project, tmp_path / "remote.git")
    project.git("switch", "-c", VERSION)
    for number, title, refs, module, files in built:
        for name, text in files.items():
            project.write(name, text)
        project.commit(milestone_message(number, title, refs, module))
    use_fakes(tmp_path, project, patch, steps)
    use_clean_machine(tmp_path, patch)
    patch.setenv("SHERPA_RUN", RUN_ID)
    patch.chdir(project.root)
    return Run(project, tmp_path / "fake")


def use_clean_machine(tmp_path: Path, patch: pytest.MonkeyPatch) -> None:
    """Let the fake `gh` know the remote, and let its clean machine give only passed tests."""
    report = tmp_path / "clean.xml"
    report.write_text(junit(PASSED), encoding="utf-8")
    patch.setenv("FAKE_GH_REMOTE", str(tmp_path / "remote.git"))
    patch.setenv("FAKE_GH_JUNIT", str(report))


def questions(made: Run, kind: str) -> list[dict[str, Any]]:
    """Return each record `fault` of this kind that stays after the round: a question."""
    return [
        record
        for record in read(made.root, "fault")
        if record.get("fault") == kind and record.get("stays") in TRUE
    ]


# --- FIX-001 and FIX-002: the fix milestones of a store ------------------------------------------

STORE_SPEC = """# Spec of Store

## 1. Version

- **Name:** v1

## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| STORE-001 | When the user saves a key, Store shall keep one row for it. | Point 1 | EX-001 |
| STORE-002 | When the user opens the report, Store shall show the total. | Point 1 | EX-002 |
| STORE-003 | When the user lists the rows, Store shall sort them by key. | Point 1 | EX-003 |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | STORE-001 | The key `a`, saved two times | One row `a` |
| EX-002 | STORE-002 | The rows 1 and 3 | The total 4 |
| EX-003 | STORE-003 | The keys `b` and `a` | `a`, then `b` |
"""
STORE_CODE = (
    '"""The store of the rows."""\n\n\n'
    "def save(rows: dict[str, int], key: str, value: int) -> None:\n"
    '    """Keep one row for the key."""\n'
    "    rows[key] = value\n"
)
ORDERED_CODE = STORE_CODE + (
    "\n\ndef keys(rows: dict[str, int]) -> list[str]:\n"
    '    """Give the keys in their order."""\n'
    "    return sorted(rows)\n"
)
REPORT_CODE = (
    '"""The report of the rows."""\n\n\n'
    "def total(rows: dict[str, int]) -> int:\n"
    '    """Give the total of the rows."""\n'
    "    return sum(rows.values())\n"
)
STORE = "src/store.py"
REPORT = "src/report.py"
# M1 and M3 made the module of the store, and M2 the module of the report.
STORE_BUILT: list[Built] = [
    (1, "Save rows", "STORE-001, EX-001", STORE, {STORE: STORE_CODE}),
    (2, "Report", "STORE-002, EX-002", REPORT, {REPORT: REPORT_CODE}),
    (3, "Order of the rows", "STORE-003, EX-003", STORE, {STORE: ORDERED_CODE}),
]
# Three faults of the module of the store (EX-069): with a requirement and the module, with only
# the module, and with only a requirement that M3 built in the store.
SAVE_FAULT = Fault(
    kind="behavior",
    text="Two saves of the key a give two rows, and EX-001 gives one row.",
    source="review",
    requirement="STORE-001",
    module=STORE,
)
LONG_FAULT = Fault(
    kind="quality",
    text="The function that saves a row has 60 lines.",
    source="complexity",
    module=STORE,
)
ORDER_FAULT = Fault(
    kind="behavior",
    text="The list of the keys b and a gives b first, and EX-003 gives a first.",
    source="scenarios",
    requirement="STORE-003",
)
# A fault of the module of the report, with only a requirement that M2 built.
TOTAL_FAULT = Fault(
    kind="behavior",
    text="The report of the rows 1 and 3 shows no total, and EX-002 gives 4.",
    source="review",
    requirement="STORE-002",
)
# EX-070: the spec does not say the order of a list.
GAP = Fault(
    kind="spec gap",
    text="The spec does not say the order of the rows in the report.",
    source="review",
    requirement="STORE-002",
)


def make_store(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make the project of the store, with M1, M2 and M3 built in its version, and the fakes."""
    return make_project(tmp_path, patch, STORE_SPEC, STORE_BUILT, steps={})


def by_module(made: list[Milestone]) -> dict[str, list[Milestone]]:
    """Return the milestones by their module."""
    found: dict[str, list[Milestone]] = {}
    for milestone in made:
        found.setdefault(milestone.module, []).append(milestone)
    return found


def in_the_plan(root: Path, made: list[Milestone]) -> None:
    """Each milestone is in the plan with its number, its module and its `fixes`, and the numbers
    are new: no built milestone (M1 to M3) has one of them."""
    planned = {(each.id, each.module, each.fixes) for each in milestones(root)}
    given = {(each.id, each.module, each.fixes) for each in made}
    assert given <= planned, (given, planned)
    assert [each.id for each in made if each.id in (1, 2, 3)] == [], made


def test_fix_001_three_faults_of_one_module_make_one_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-069: three faults of the module of the store, and one fault of the module of the report.
    # The three faults of the store make one fix milestone, which holds their requirements and the
    # text of each one in its build steps. Its `fixes` are M1 and M3, the milestones that made the
    # store, and not M2. The fault of the report makes the second milestone. The plan holds the two
    # milestones with new numbers.
    made = make_store(tmp_path, monkeypatch)
    faults = [SAVE_FAULT, TOTAL_FAULT, LONG_FAULT, ORDER_FAULT]

    result = without_error(lambda: fix_milestones(made.root, faults), "fix_milestones")

    modules = by_module(result)
    assert sorted(modules) == [REPORT, STORE], result
    store = only(modules[STORE], f"fix milestones of {STORE}")
    assert set(store.requirements) == {"STORE-001", "STORE-003"}, store
    steps = "\n".join(store.build)
    store_faults = (SAVE_FAULT, LONG_FAULT, ORDER_FAULT)
    assert [fault.text for fault in store_faults if fault.text not in steps] == [], store.build
    assert TOTAL_FAULT.text not in steps, store.build
    assert store.fixes == (1, 3), store
    check_report(modules[REPORT])
    in_the_plan(made.root, result)


def check_report(made: list[Milestone]) -> None:
    """The one milestone of the report holds the fault of the report, and fixes M2 only."""
    report = only(made, f"fix milestones of {REPORT}")
    assert report.requirements == ("STORE-002",), report
    assert report.fixes == (2,), report
    assert TOTAL_FAULT.text in "\n".join(report.build), report.build


def test_fix_001_module_comes_from_the_milestone_of_the_requirement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 15: a fault that names only a requirement gets the module of the milestone that built
    # the requirement (`built_by`). STORE-003 was built by M3 in the store, and STORE-002 by M2 in
    # the report. So the two faults make two milestones, each in the module of its requirement,
    # and each one fixes the milestone that built its requirement.
    made = make_store(tmp_path, monkeypatch)

    result = without_error(
        lambda: fix_milestones(made.root, [ORDER_FAULT, TOTAL_FAULT]), "fix_milestones"
    )

    found = {each.module: (each.requirements, each.fixes) for each in result}
    assert found == {STORE: (("STORE-003",), (3,)), REPORT: (("STORE-002",), (2,))}, result
    in_the_plan(made.root, result)


def test_fix_001_fixes_entry_names_the_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-069 and point 15: the `Fixes:` entry of the block of the fix milestone in the plan names
    # the milestones that made its faults: M1 (STORE-001) and M3 (STORE-003), in this order, and
    # not M2. The plan reads back the same `fixes`.
    made = make_store(tmp_path, monkeypatch)

    result = without_error(
        lambda: fix_milestones(made.root, [ORDER_FAULT, SAVE_FAULT]), "fix_milestones"
    )

    store = only(result, "fix milestones")
    assert store.fixes == (1, 3), store
    lines = block_lines(made.root, store.id)
    fixes = entry(lines, "Fixes")
    assert len(fixes) == 1, lines
    assert re.findall(r"\bM\d+\b", fixes[0]) == ["M1", "M3"], fixes
    planned = only([each for each in milestones(made.root) if each.id == store.id], "blocks")
    assert planned.fixes == (1, 3), planned


def test_fix_002_spec_gap_makes_no_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-070: the spec does not say the order of a list. The round gives the gap back as a fault
    # that is left, starts no session and does not change the plan. The gap is one question: one
    # record `fault` of the kind `spec gap` that stays, with its text (DEC-139(5)). With a fault of
    # the same requirement, `fix_milestones` makes one milestone for that fault only, and the gap
    # is not in it and not in the plan.
    made = make_store(tmp_path, monkeypatch)
    plan = plan_text(made.root)

    left = without_error(lambda: run_round(made.root, [GAP]), "run_round")

    check_gap_is_a_question(made, left, plan)
    assert without_error(lambda: fix_milestones(made.root, [GAP]), "fix_milestones") == []
    assert plan_text(made.root) == plan
    result = without_error(lambda: fix_milestones(made.root, [GAP, TOTAL_FAULT]), "fix_milestones")
    report = only(result, "fix milestones")
    assert report.module == REPORT, report
    assert GAP.text not in "\n".join(report.build), report.build
    assert GAP.text not in plan_text(made.root)


def check_gap_is_a_question(made: Run, left: list[Fault], plan: str) -> None:
    """The round gave the gap back, started no session and did not change the plan. The gap is
    one record `fault` of the kind `spec gap` that stays, with its text."""
    assert [(fault.kind, fault.text) for fault in left] == [("spec gap", GAP.text)], left
    assert made.sessions() == []
    assert plan_text(made.root) == plan
    asked = questions(made, "spec gap")
    assert len(asked) == 1, read(made.root, "fault")
    assert GAP.text in str(asked[0].get("text")), asked


# --- FIX-003 and FIX-004: the round of the total -------------------------------------------------

# The fault of the scenario of CALC-001 (EX-067): the code of M1 gives a difference.
WRONG_TOTAL = Fault(
    kind="behavior",
    text="The total of the numbers 1 and 3 is -2, and EX-001 gives 4.",
    source="scenarios",
    requirement="CALC-001",
    module="src/total.py",
)
# A valid finding of CALC-001 (REV-003), in the form of docs/design.md, section 3.4.
FINDING = "FINDING: CALC-001 | src/total.py:6 | The total of 2 and 2 is 5. | Add the two numbers."
TEST_STEP: Step = {"changes": {TOTAL_FILE: TOTAL_TEST}}  # the test of the behavior of the fault
REPAIR_STEP: Step = {"changes": {"src/total.py": TOTAL_CODE}}  # the repair of the total
# The two scans of the full checks read only `config/settings.txt`, which the round does not
# change. `security` fails, as a scan with a finding does, and `dependencies` passes.
SCANS = ("security", "dependencies")


def make_total(
    tmp_path: Path, patch: pytest.MonkeyPatch, steps: dict[str, list[Step]], code: str
) -> Run:
    """Make the project of the build lane, with M1 (CALC-001) built in `src/total.py` with this
    code and with no test of the total, and the fakes with these steps."""
    built: list[Built] = [(1, "Total", "CALC-001, EX-001", "src/total.py", {"src/total.py": code})]
    return make_project(tmp_path, patch, LANE_SPEC, built, steps=steps)


def add_scans(tmp_path: Path, made: Run, security: str = "config/*.txt") -> None:
    """Add the rows of the two scans to the Tools table, and their file, in a commit of the
    version. `security` is the Files cell of the scan that fails. Run the full checks of the scans
    one time, as the version checks did."""
    project = made.project
    scans: list[Row] = [
        ("security", project.tool("exit", "security", "1"), security, ""),
        ("dependencies", project.tool("scan", "dependencies"), "config/*.txt", ""),
    ]
    project.write_tools([*lane_rows(tmp_path, made), *scans])
    project.write("config/settings.txt", "level 1\n")
    project.commit("The scans")
    results = {result.name: result.state for result in check.run_checks(made.root, list(SCANS))}
    assert results == {"security": "failed", "dependencies": "passed"}, results


def test_fix_003_run_has_one_round(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # EX-071: the round builds the fix of the total: one test session writes the test of the
    # behavior, and one build session repairs the code. Then the one review of the diff of the
    # round finds a fault of CALC-001, so a check fails after the round. That fault starts no
    # second round: no more test, build or review session. `run_round` gives it back, it is one
    # question (a record `fault` that stays), and it is one fix milestone of the next run in the
    # plan, which the round did not build. That plan is in the version: in one commit `Plan of the
    # next run: M<n>` with only the trailer `Sherpa-Run`, and `docs/plan.md` has no change that is
    # not committed (DEC-140(4)).
    steps: dict[str, list[Step]] = {
        "test": [TEST_STEP],
        "build": [REPAIR_STEP],
        "review": [{"report": FINDING}],
    }
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)

    left = without_error(lambda: run_round(made.root, [WRONG_TOTAL]), "run_round")

    assert made.in_version("src/total.py") == TOTAL_CODE
    assert made.in_version(TOTAL_FILE) == TOTAL_TEST
    counts = {role: len(made.sessions(role)) for role in ("test", "build", "review")}
    assert counts == {"test": 1, "build": 1, "review": 1}, counts
    found = [fault for fault in left if fault.source == "review"]
    assert [(fault.kind, fault.requirement) for fault in found] == [("behavior", "CALC-001")], left
    asked = [record for record in questions(made, "behavior") if record.get("source") == "review"]
    assert len(asked) == 1, read(made.root, "fault")
    check_next_run_committed(made, tmp_path / "version-plan")


def of_calc_001(milestone: Milestone) -> bool:
    """Tell if the milestone holds the requirement CALC-001."""
    return "CALC-001" in milestone.requirements


def naming(text: str) -> Callable[[Milestone], bool]:
    """Give the test of a milestone that has a build step that holds this text."""
    return lambda milestone: any(text in step for step in milestone.build)


def check_next_run_committed(
    made: Run, folder: Path, picks: Callable[[Milestone], bool] = of_calc_001
) -> Milestone:
    """The plan of the version holds exactly one fix milestone that `picks` selects, in
    `src/total.py`. The version has one commit `Plan of the next run: M<n>` of it, with the trailer
    `Sherpa-Run` and no trailer of a milestone, and `docs/plan.md` has no change that is not
    committed. Give that milestone."""
    planned = made.version_plan(folder)
    later = [each for each in planned if picks(each)]
    assert len(later) == 1, planned
    assert later[0].module == "src/total.py", later
    project = made.project
    subjects = project.git("log", VERSION, "--format=%s").splitlines()
    next_run = [subject for subject in subjects if subject.startswith("Plan of the next run")]
    assert next_run == [f"Plan of the next run: M{later[0].id}"], subjects
    body = project.git("log", VERSION, "-1", "--format=%B", "--grep=^Plan of the next run")
    assert "Sherpa-Run:" in body, body
    assert "Sherpa-Milestone:" not in body, body
    assert project.git("status", "--porcelain", "--", "docs/plan.md") == ""
    return later[0]


def test_fix_003_check_with_no_changed_file_does_not_run_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # FIX-003 and DEC-139(4): the scans of the full checks ran before the round, and `security`
    # failed. The round repairs the total, so it changes only `src/total.py` and the test of the
    # total. The two scans read only `config/settings.txt`, so after the round neither one runs
    # again: not the scan that passed, and not the scan that failed. The changed code still gets
    # its one review.
    steps: dict[str, list[Step]] = {"test": [TEST_STEP], "build": [REPAIR_STEP]}
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)
    add_scans(tmp_path, made)
    before = {name: len(made.project.calls(name)) for name in SCANS}
    assert before == {"security": 1, "dependencies": 1}, before

    without_error(lambda: run_round(made.root, [WRONG_TOTAL]), "run_round")

    assert made.in_version("src/total.py") == TOTAL_CODE
    after = {name: len(made.project.calls(name)) for name in SCANS}
    assert after == before
    assert len(made.sessions("review")) == 1, made.sessions("review")


def test_fix_003_check_whose_file_changed_runs_again_and_its_failure_is_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-071, DEC-139(4) and DEC-140(3) (review of M22): the scan `security` reads `src/*.py` and
    # fails, and `dependencies` reads only `config/settings.txt`. The round repairs the total, so
    # it changes `src/total.py`: `security` runs again one time, and `dependencies` does not. The
    # scan still fails after the round, so its failure is a fault of the kind `tool` with the name
    # of the check as its source. It starts no second round: no more test or build session. The
    # round gives it back, and it is one question (a record `fault` that stays, DEC-139(5)).
    # DEC-145 (third review of M22): the fault has no module after `built_by`, and the fix
    # milestone of the total passed in the round, so the fault gets the module of the round,
    # `src/total.py`. It is one fix milestone of the next run: its build step names the check, it
    # fixes M1, and it is in one commit `Plan of the next run: M<n>` of the version (EX-071).
    steps: dict[str, list[Step]] = {"test": [TEST_STEP], "build": [REPAIR_STEP]}
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)
    add_scans(tmp_path, made, security="src/*.py")
    before = {name: len(made.project.calls(name)) for name in SCANS}
    assert before == {"security": 1, "dependencies": 1}, before

    left = without_error(lambda: run_round(made.root, [WRONG_TOTAL]), "run_round")

    assert made.in_version("src/total.py") == TOTAL_CODE
    after = {name: len(made.project.calls(name)) for name in SCANS}
    assert after == {"security": 2, "dependencies": 1}, after
    counts = {role: len(made.sessions(role)) for role in ("test", "build")}
    assert counts == {"test": 1, "build": 1}, counts
    check_security_left(made, left)
    later = check_next_run_committed(made, tmp_path / "version-plan", naming("security"))
    assert 1 in later.fixes, later


def check_security_left(made: Run, left: list[Fault]) -> None:
    """The round gave back one fault of the kind `tool` with the source `security`, and it is one
    record `fault` that stays."""
    failed = [fault for fault in left if fault.source == "security"]
    assert [fault.kind for fault in failed] == ["tool"], left
    asked = [record for record in questions(made, "tool") if record.get("source") == "security"]
    assert len(asked) == 1, read(made.root, "fault")


# A finding of the review of the round with no requirement (docs/design.md, section 3.4).
NO_REQUIREMENT_TEXT = "The total stops when a number is a text."
NO_REQUIREMENT_FINDING = (
    f"FINDING: production-level | src/total.py:6 | {NO_REQUIREMENT_TEXT} "
    "| Give an error with a message."
)


def test_fix_003_fault_with_no_module_after_the_round_gets_a_fix_milestone_of_the_next_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-071 and DEC-145 (third review of M22): the round builds the fix of the total with one test
    # session and one build session, and it passes. Then the one review of the diff of the round
    # gives a finding with no requirement, so a fault of the kind `quality` with no module after
    # `built_by`. It starts no second round. `run_round` gives it back with no requirement, and it
    # is one question (a record `fault` that stays). It also gets the module of the round, the
    # module of the first fix milestone of the round that passed: `src/total.py`. So it is one fix
    # milestone of the next run in the plan of the version, in one commit `Plan of the next run:
    # M<n>` with only the trailer `Sherpa-Run`, and `docs/plan.md` has no change that is not
    # committed.
    steps: dict[str, list[Step]] = {
        "test": [TEST_STEP],
        "build": [REPAIR_STEP],
        "review": [{"report": NO_REQUIREMENT_FINDING}],
    }
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)

    left = without_error(lambda: run_round(made.root, [WRONG_TOTAL]), "run_round")

    counts = {role: len(made.sessions(role)) for role in ("test", "build", "review")}
    assert counts == {"test": 1, "build": 1, "review": 1}, counts
    found = [fault for fault in left if fault.source == "review"]
    assert [(fault.kind, bool(fault.requirement)) for fault in found] == [("quality", False)], left
    asked = [record for record in questions(made, "quality") if record.get("source") == "review"]
    assert len(asked) == 1, read(made.root, "fault")
    check_next_run_committed(made, tmp_path / "version-plan", naming(NO_REQUIREMENT_TEXT))


# A fault of a tool and a fault of the quality of the total, each with the module of the total and
# with no requirement (DEC-139(2)). The build session of their milestone changes the docstring.
LINT_FAULT = Fault(
    kind="tool",
    text="The lint of the total fails: the docstring of the function ends with no full stop.",
    source="lint",
    module="src/total.py",
)
LONG_TOTAL = Fault(
    kind="quality",
    text="The function of the total has a name of one word for two numbers.",
    source="complexity",
    module="src/total.py",
)
TIDY_CODE = TOTAL_CODE.replace("Give the total of the two numbers.", "Give the sum of a and b.")
TIDY_STEP: Step = {"changes": {"src/total.py": TIDY_CODE}}
# A test session that finishes and writes no test (DEC-140(1)).
NO_TEST_STEP: Step = {"report": "The tests of the total are already there."}
SOURCE = WRONG_TOTAL.source  # `scenarios`


def test_fix_003_milestone_of_tool_and_quality_faults_gets_no_test_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-139(2) (review of M22): the two faults of the module of the total are of the kinds `tool`
    # and `quality`, so they make one fix milestone that gets no test session. Its build session
    # gets the text of each fault, and its change is in the version.
    steps: dict[str, list[Step]] = {"test": [TEST_STEP], "build": [TIDY_STEP]}
    made = make_total(tmp_path, monkeypatch, steps, TOTAL_CODE)

    without_error(lambda: run_round(made.root, [LINT_FAULT, LONG_TOTAL]), "run_round")

    assert made.sessions("test") == []
    builds = made.sessions("build")
    assert builds, "the round started no build session"
    for fault in (LINT_FAULT, LONG_TOTAL):
        assert fault.text in builds[0]["prompt"], builds[0]["prompt"]
    assert made.in_version("src/total.py") == TIDY_CODE


def test_fix_003_test_session_that_writes_no_test_keeps_the_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-140(1) (review of M22): the fix milestone of a `behavior` fault gets one test session,
    # which finishes and writes no test. The round cannot prove a repair with no test, so the
    # milestone stays in the plan with a reason, and the version gets no change of the total and no
    # test. The session finished, so it gets no second try. The fault is left, and it is one
    # question (a record `fault` that stays).
    steps: dict[str, list[Step]] = {"test": [NO_TEST_STEP], "build": [REPAIR_STEP]}
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)

    left = without_error(lambda: run_round(made.root, [WRONG_TOTAL]), "run_round")

    assert len(made.sessions("test")) == 1, made.sessions("test")
    assert made.in_version("src/total.py") == WRONG_CODE
    assert made.in_version(TOTAL_FILE) is None
    total = [fault for fault in left if fault.requirement == "CALC-001"]
    assert [(fault.kind, fault.text) for fault in total] == [("behavior", WRONG_TOTAL.text)], left
    asked = [record for record in questions(made, "behavior") if record.get("source") == SOURCE]
    assert len(asked) == 1, read(made.root, "fault")
    assert WRONG_TOTAL.text in str(asked[0].get("text")), asked
    staying = [each for each in milestones(made.root) if "CALC-001" in each.requirements]
    assert len(staying) == 1, milestones(made.root)
    assert staying[0].module == "src/total.py", staying
    assert staying[0].stays.strip(), staying


# A gap of the spec of the build lane, and a fault of a tool with no file, so with no module.
LANE_GAP = Fault(
    kind="spec gap",
    text="The spec does not say what the total of no number is.",
    source="review",
    requirement="CALC-001",
)
NO_MODULE = Fault(
    kind="tool",
    text="The scan of the licenses finds no file of licenses.",
    source="licenses",
)


def add_package(tmp_path: Path, made: Run) -> Path:
    """Add the rows of the package and of its `e2e` and `ui` tests to the Tools table, and the
    files of the app, in a commit of the version. Give the log folder of the package tool."""
    project = made.project
    log = tmp_path / "package.log.d"
    project.write_tools([*lane_rows(tmp_path, made), *package_rows(log)])
    ignored = (made.root / ".gitignore").read_text(encoding="utf-8")
    project.write(".gitignore", f"{ignored.rstrip()}\ndist/\n")
    write_app(project, FULL, "ok")
    project.commit("The package of the app")
    return log


def raise_in_the_package_checks(patch: pytest.MonkeyPatch) -> list[str]:
    """Make `update_faults` and `scenario_faults` raise `RuntimeError`, as an error of the package
    or of the hidden scenarios after the round (DEC-143(2)). Each module of `sherpa` that imported
    one of them by its name gets the same change. Give a list that gets the name at each raise."""
    raised: list[str] = []

    def failing(name: str) -> Any:
        def fail(*_args: Any, **_named: Any) -> list[Fault]:
            raised.append(name)
            raise RuntimeError(f"The {name} of the package stops: the folder is gone.")

        return fail

    owned = [
        module
        for key, module in list(sys.modules.items())
        if key.split(".")[0] == "sherpa" and module is not None
    ]
    for owner, name in ((package, "update_faults"), (scenarios, "scenario_faults")):
        original = getattr(owner, name)
        for module in owned:
            for attribute, value in list(vars(module).items()):
                if value is original:
                    patch.setattr(module, attribute, failing(name))
    return raised


def test_fix_002_faults_that_are_left_stay_when_the_checks_after_the_round_raise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # FIX-002, DEC-139(5) and DEC-143(2) (review of M22): the round gets a `spec gap`, a fault of a
    # tool with no module, and the fault of the total. It repairs the total, so the package is
    # built and installed again after the round, and then the checks of the package raise. The
    # error gives one fault of the kind `tool` with the source `scenarios`, and `run_round` still
    # ends: it gives back the gap, the fault with no module and that fault, and each one is one
    # question (a record `fault` that stays). The gap still makes no milestone.
    steps: dict[str, list[Step]] = {"test": [TEST_STEP], "build": [REPAIR_STEP]}
    made = make_total(tmp_path, monkeypatch, steps, WRONG_CODE)
    add_package(tmp_path, made)
    raised = raise_in_the_package_checks(monkeypatch)

    left = without_error(
        lambda: run_round(made.root, [LANE_GAP, NO_MODULE, WRONG_TOTAL]), "run_round"
    )

    assert made.in_version("src/total.py") == TOTAL_CODE
    assert raised, "no check of the package ran after the round"
    check_left_after_the_error(made, left)


def check_left_after_the_error(made: Run, left: list[Fault]) -> None:
    """The round gave back the gap, the fault with no module and one fault of the kind `tool` with
    the source `scenarios`. Each one is one record `fault` that stays, and the gap is in no
    milestone of the plan."""
    pairs = [(fault.kind, fault.text) for fault in left]
    assert ("spec gap", LANE_GAP.text) in pairs, left
    assert ("tool", NO_MODULE.text) in pairs, left
    failed = [fault for fault in left if fault.source == "scenarios"]
    assert [fault.kind for fault in failed] == ["tool"], left
    for kind, text, source in (
        ("spec gap", LANE_GAP.text, LANE_GAP.source),
        ("tool", NO_MODULE.text, NO_MODULE.source),
    ):
        asked = [each for each in questions(made, kind) if text in str(each.get("text"))]
        assert len(asked) == 1, read(made.root, "fault")
        assert asked[0].get("source") == source, asked
    asked = [each for each in questions(made, "tool") if each.get("source") == "scenarios"]
    assert len(asked) == 1, read(made.root, "fault")
    gap = [each for each in milestones(made.root) if LANE_GAP.text in "\n".join(each.build)]
    assert gap == [], gap


# --- FIX-001: a full check that fails after the last milestone of a run ---------------------------

ABSENT_SECURITY = "| security | not applicable: the sample has no such tool |  |  |"


def make_failing_scan_run(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make a sample project of a whole run whose scan `security` reads `config/settings.txt` and
    always fails, approve its documents, and put the fakes in place."""
    project = make_run_project(tmp_path)
    steps: dict[str, list[Step]] = {"test": TEST_STEPS, "build": [TOTAL_BUILD, PRODUCT_BUILD]}
    use_fakes(tmp_path, project, patch, steps)
    design = run_design(project, tmp_path / "runner.log.d")
    assert ABSENT_SECURITY in design, design
    failing = f"| security | {project.tool('exit', 'security', '1')} | config/*.txt |  |"
    project.write("docs/design.md", design.replace(ABSENT_SECURITY, failing))
    project.write("config/settings.txt", "level 1\n")
    project.commit("A scan that fails")
    approve(project.root, "spec")
    approve(project.root, "design")
    return Run(project, tmp_path / "fake")


def test_fix_001_full_check_that_fails_after_the_last_milestone_goes_to_the_round(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-143(1) (review of M22): a whole run whose scan `security` fails. M1 and M2 pass. After
    # the last milestone, the full checks run (`full_checks` of the runner): the scan has its
    # record `check` that failed, and its failure is a fault of the kind `tool` with the name of
    # the check as its source, which the round gets. The fault has no module, so the round builds
    # no milestone for it and gives it back: it is one question (a record `fault` that stays).
    made = make_failing_scan_run(tmp_path, monkeypatch)

    done = made.start()

    output = done.stdout + done.stderr
    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert "unexpected-error" not in causes, output
    assert made.ended()[:2] == [(1, "passed"), (2, "passed")], output
    states = [
        record["state"]
        for record in read(made.root, "check")
        if (record["name"], int(record["milestone"])) == ("security", 0)
    ]
    assert "failed" in states, read(made.root, "check")
    asked = [each for each in questions(made, "tool") if each.get("source") == "security"]
    assert len(asked) == 1, f"{read(made.root, 'fault')}\n{output}"


# --- RUN-001: the machine stops in the round -----------------------------------------------------

ROUND_MARK = "round-test.mark"  # the file that the test session of the round writes at its start
ROUND_RELEASE = "round-release.mark"  # the file that lets that session end
# The steps of the role `test` in a whole run. The sessions whose prompt holds CALC-001 are the
# test session of M1, then the test session of the round of the first start, which works until
# the test kills the runner, then the test session of the round of the next start, which writes no
# test. The test session of M2 writes the test of the product.
CRASH_TESTS: list[Step] = [
    {"changes": {TOTAL_FILE: TOTAL_TEST}, "when": "CALC-001"},
    {
        "changes": {},
        "mark": ROUND_MARK,
        "after": ROUND_RELEASE,
        "within": RUN_LIMIT,
        "when": "CALC-001",
    },
    {**NO_TEST_STEP, "when": "CALC-001"},
    {"changes": {PRODUCT_FILE: PRODUCT_TEST}, "when": "CALC-003"},
]


def make_crash_run(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make a sample project of a whole run with approved documents, and the fakes.

    Each review session finds the fault FINDING of CALC-001 in `src/total.py`, so the checks after
    the last milestone give the round a fix milestone of the total.
    """
    project = make_run_project(tmp_path)
    steps: dict[str, list[Step]] = {
        "test": CRASH_TESTS,
        "build": [TOTAL_BUILD, PRODUCT_BUILD],
        "review": [{"report": FINDING}],
    }
    use_fakes(tmp_path, project, patch, steps)
    approve(project.root, "spec")
    approve(project.root, "design")
    return Run(project, tmp_path / "fake")


def kill_in_the_round(made: Run, output: Path) -> int:
    """Start the runner, and kill it while the test session of the round works, as a machine stops.

    Then the session gets its release and ends with no change, so nothing works in the project.
    Give the number of test sessions until the kill.
    """
    runner = start_runner(made, output)
    try:
        wait_for_mark(made.logs / ROUND_MARK, runner, output)
        tests = made.sessions("test")
        session = Process(int(tests[-1]["pid"]))
        stop(runner)
    finally:
        (made.logs / ROUND_RELEASE).write_text("", encoding="utf-8")
        stop(runner)
    let_end(session)
    return len(tests)


def stop(runner: subprocess.Popen[bytes]) -> None:
    """Kill the runner if it still works, and wait for its end."""
    if runner.poll() is None:
        runner.kill()
    runner.wait(timeout=60)


def let_end(session: Process) -> None:
    """Fail if the session does not end soon after its release, and free its handle."""
    try:
        assert session.ended(60), "the test session of the round did not end after its release"
    finally:
        session.close()


def test_run_001_start_after_a_crash_in_the_round_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review of M22 (RUN-001, DEC-009, DEC-102): M1 and M2 pass, and the reviews after the last
    # milestone find a fault of CALC-001, so the round makes a fix milestone and starts its test
    # session. The machine stops in that session. The next start continues from the branch of the
    # version: no start problem names `docs/plan.md` (a plan that is not committed), and the round
    # of the fault starts again with a test session of CALC-001. M1 and M2 stay in the version.
    made = make_crash_run(tmp_path, monkeypatch)
    crashed = kill_in_the_round(made, tmp_path / "first-run.txt")

    done = made.start()

    output = done.stdout + done.stderr
    refused = [line for line in output.splitlines() if "plan.md" in line]
    assert [line for line in refused if "commit" in line.lower()] == [], output
    later = made.sessions("test")[crashed:]
    assert [session for session in later if "CALC-001" in session["prompt"]], output
    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert "unexpected-error" not in causes, output
    assert made.ended()[:2] == [(1, "passed"), (2, "passed")], output
    for name, text in {"src/total.py": TOTAL_CODE, "src/product.py": PRODUCT_CODE}.items():
        assert made.in_version(name) == text, name


# The fault of a missing test (point 31): the mutant of line 6 of TOTAL_CODE gives the product in
# place of the total, and no test of the version kills it. The text of the fault is the behavior,
# with no text of the code.
MUTANT = Mutant(file="src/total.py", line=6, old="    return a + b", new="    return a * b")
MISSING = Fault(
    kind="missing test",
    text="No test gives the total of the numbers 1 and 3 (EX-001), so a wrong total can pass.",
    source="review",
    requirement="CALC-001",
    module="src/total.py",
    mutant=MUTANT,
)
# A new test that passes on the code and on the mutant: two times 2 is also 2 and 2 added. A
# mutant of the usual check of new tests (`a - b`) kills it, but the mutant of the fault does not.
WEAK_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_equal_numbers() -> None:\n"
    "    # The numbers 2 and 2 give 4.\n"
    "    assert total(2, 2) == 4\n"
)


def check_behavior_not_code(made: Run) -> None:
    """The round gave the missing test to one test session, and to one more at most (point 23).
    The prompt of the first one has the text of the fault and no text of its mutant, and its
    folder has no code (point 22)."""
    tests = made.sessions("test")
    assert 1 <= len(tests) <= 2, tests
    first = tests[0]
    assert MISSING.text in first["prompt"], first["prompt"]
    assert MUTANT.new.strip() not in first["prompt"], first["prompt"]
    assert [name for name in first["files"] if name.startswith("src/")] == [], first["files"]


@pytest.mark.parametrize("written", ["weak", "strong"])
def test_fix_004_new_test_must_kill_the_mutant_of_its_fault(
    written: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-072 and point 31: the round gives the missing test of CALC-001 to a test session. Its
    # prompt has the behavior and no text of the mutant, and its folder has no code (point 22).
    # `weak`: the new test passes on the mutant of the fault, so the test is refused: it is not in
    # the version, and the fault is left. `strong`: the new test (EX-001: 1 and 3 give 4) kills
    # the mutant, so it counts: it is in the version, and no fault of CALC-001 is left.
    text = TOTAL_TEST if written == "strong" else WEAK_TEST
    steps: dict[str, list[Step]] = {"test": [{"changes": {TOTAL_FILE: text}}]}
    made = make_total(tmp_path, monkeypatch, steps, TOTAL_CODE)

    left = without_error(lambda: run_round(made.root, [MISSING]), "run_round")

    check_behavior_not_code(made)
    missing = [fault for fault in left if fault.requirement == "CALC-001"]
    if written == "strong":
        assert made.in_version(TOTAL_FILE) == TOTAL_TEST
        assert missing == [], left
    else:
        assert made.in_version(TOTAL_FILE) is None
        assert [fault.kind for fault in missing] == ["missing test"], left


# M40: the test of M1 gives 2 and 0, so the mutant `return a - b` of line 6 of TOTAL_CODE survives.
ZERO_FILE = "tests/test_calc_001_zero.py"
ZERO_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_with_zero() -> None:\n"
    "    # The numbers 2 and 0 give 2.\n"
    "    assert total(2, 0) == 2\n"
)
SURVIVOR = "a - b"  # the text of the mutant of line 6 that survives
ABOVE_ZERO = "no test gives the total of two numbers above 0"
# A valid finding of CALC-001 at the mutant that survived, with a fault that starts with `Missing
# test:` and says the behavior with no text of the code (docs/design.md, section 3.4).
MISSING_FINDING = (
    f"FINDING: CALC-001 | src/total.py:6 | Missing test: {ABOVE_ZERO}. | "
    "Add a test of the numbers 1 and 3."
)
# A new test of CALC-001 that passes on the code and on the mutant: 5 and 0 give 5 also with `-`.
ZERO_WEAK_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_five_and_zero() -> None:\n"
    "    # The numbers 5 and 0 give 5.\n"
    "    assert total(5, 0) == 5\n"
)


def is_missing_at_the_survivor(fault: Fault) -> bool:
    """Tell if the fault is a missing test of CALC-001 with the mutant `a - b` of line 6 of the
    total."""
    mutant = fault.mutant
    return (
        (fault.kind, fault.requirement) == ("missing test", "CALC-001")
        and mutant is not None
        and (mutant.file, mutant.line) == ("src/total.py", 6)
        and SURVIVOR in mutant.new
    )


def make_zero_total(tmp_path: Path, patch: pytest.MonkeyPatch, text: str) -> Run:
    """Make the project of the build lane with M1 (CALC-001) built in `src/total.py` with
    TOTAL_CODE and the test of 2 and 0. The first two review sessions report MISSING_FINDING, and
    the third, the review of the round, reports `Done.`. The test session writes TOTAL_FILE with
    this text."""
    steps: dict[str, list[Step]] = {
        "test": [{"changes": {TOTAL_FILE: text}}],
        "review": [{"report": MISSING_FINDING}, {"report": MISSING_FINDING}, {"report": "Done."}],
    }
    files = {"src/total.py": TOTAL_CODE, ZERO_FILE: ZERO_TEST}
    built: list[Built] = [(1, "Total", "CALC-001, EX-001", "src/total.py", files)]
    return make_project(tmp_path, patch, LANE_SPEC, built, steps=steps)


def review_faults(made: Run) -> list[Fault]:
    """Run the version checks with no package, and give their faults. One fault or more has the
    source `review`, and each one is the missing test of CALC-001 at the mutant `a - b`."""
    faults = without_error(lambda: version_faults(made.root, None), "version_faults")
    reviewed = [fault for fault in faults if fault.source == "review"]
    assert reviewed != [], faults
    assert [fault for fault in reviewed if not is_missing_at_the_survivor(fault)] == [], reviewed
    return faults


def check_behavior_of_the_review(made: Run) -> None:
    """The prompt of the first test session of the round has the behavior of the finding and no
    text of its mutant, and its folder has no code (point 22)."""
    tests = made.sessions("test")
    assert tests != [], "the round started no test session"
    first = tests[0]
    assert ABOVE_ZERO in first["prompt"], first["prompt"]
    assert SURVIVOR not in first["prompt"], first["prompt"]
    assert [name for name in first["files"] if name.startswith("src/")] == [], first["files"]


@pytest.mark.parametrize("written", ["weak", "strong"])
def test_fix_004_missing_test_of_a_review_must_kill_its_mutant(
    written: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # FIX-004 (EX-072), points 31 and 33, and the rule of M40 (an addition to the kind of a finding
    # and to DEC-139(3)): a valid finding of a review is a `missing test` when these three are
    # true. (1) Its first part is a requirement ID. (2) Its third part starts with the words
    # `missing test`, in any case, after its spaces. (3) Its second part, with no space at its
    # ends, is the `<file>:<line>` of a mutant that survived, as the prompt of this review shows it.
    # Then the fault has the kind `missing test`, the requirement of the first part, and that
    # mutant in its field `mutant`. Its text, its source and its module are as they are now. Each
    # other finding gives the fault that it gives now.
    # No fault is made by hand: the two reviews of the version checks (M1 and the version) report
    # the missing test at the mutant `a - b`, which survives the test of 2 and 0. The round gives
    # the behavior to a test session, with no text of the mutant and no code (point 22). `strong`:
    # the new test (EX-001: 1 and 3 give 4) kills the mutant, so it counts, and no fault of
    # CALC-001 is left. `weak`: the new test (5 and 0 give 5) passes on the mutant, so it is
    # refused (DEC-139(3), DEC-140(2)), and the missing test is left.
    text = TOTAL_TEST if written == "strong" else ZERO_WEAK_TEST
    made = make_zero_total(tmp_path, monkeypatch, text)

    faults = review_faults(made)

    left = without_error(lambda: run_round(made.root, faults), "run_round")

    check_behavior_of_the_review(made)
    total = [fault for fault in left if fault.requirement == "CALC-001"]
    if written == "strong":
        assert made.in_version(TOTAL_FILE) == TOTAL_TEST
        assert total == [], left
    else:
        assert made.in_version(TOTAL_FILE) is None
        assert total != [], left
        assert {fault.kind for fault in total} == {"missing test"}, left


# --- LANE-003 in the round: a requirement that moves keeps its milestone (M39) -------------------

WRONG_PRODUCT = PRODUCT_CODE.replace("a * b", "a + b")  # the product of M2 gives the total
# The fault of CALC-002 in the module of the total, and the fault of CALC-003 in the module of the
# product. The text of each one names no other requirement.
NO_AVERAGE = Fault(
    kind="behavior",
    text="The average of the numbers 1 and 3 is not given, and EX-002 gives 2.",
    source="scenarios",
    requirement="CALC-002",
    module="src/total.py",
)
WRONG_PRODUCT_FAULT = Fault(
    kind="behavior",
    text="The product of the numbers 2 and 3 is 5, and EX-003 gives 6.",
    source="scenarios",
    requirement="CALC-003",
    module="src/product.py",
)


def test_lane_003_requirement_that_moves_in_the_round_keeps_its_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # LANE-003 (EX-050) and point 35, with the rule of M39 (an addition to DEC-141(2)): each fix
    # milestone of the round gets its number just before its build. In `left_after`, before
    # `build_fix`, the item gets a new number from `add`: the next free number of the plan of the
    # root at that time, above each record `milestone`. Then the plan file gets back its text from
    # before, as in `_round_work`. So a milestone that an earlier fix milestone of the round put
    # into the plan of the version (a moved requirement, or a fix milestone that stays) never has
    # the number of a later fix milestone. The rest of DEC-141(2) stays: the root holds no change
    # of the plan while the round works, and only the clean branch of a fix milestone holds its
    # block.
    # The round makes two fix milestones: the total (CALC-001 and CALC-002, `src/total.py`) and the
    # product (CALC-003, `src/product.py`). The build session of the total cannot build CALC-002,
    # so CALC-002 and its test move to a new milestone of the plan of the version, with a Stays
    # reason. The total and the product pass with two numbers of their own, and neither is the
    # number of the milestone of CALC-002.
    built: list[Built] = [
        (1, "Total", TWO_REFS, "src/total.py", {"src/total.py": WRONG_CODE}),
        (2, "Product", "CALC-003, EX-003", "src/product.py", {"src/product.py": WRONG_PRODUCT}),
    ]
    steps: dict[str, list[Step]] = {
        "test": [
            {"changes": {TOTAL_FILE: TOTAL_TEST, AVERAGE_FILE: AVERAGE_TEST}, "when": "CALC-001"},
            {"changes": {PRODUCT_FILE: PRODUCT_TEST}, "when": "CALC-003"},
        ],
        "build": [
            {"changes": {"src/total.py": TOTAL_CODE}, "report": CANNOT, "when": "CALC-001"},
            {"changes": {"src/product.py": PRODUCT_CODE}, "when": "CALC-003"},
        ],
    }
    made = make_project(tmp_path, monkeypatch, LANE_SPEC, built, steps=steps)
    faults = [WRONG_TOTAL, NO_AVERAGE, WRONG_PRODUCT_FAULT]

    without_error(lambda: run_round(made.root, faults), "run_round")

    assert made.in_version("src/total.py") == TOTAL_CODE
    assert made.in_version("src/product.py") == PRODUCT_CODE
    assert made.in_version(TOTAL_FILE) == TOTAL_TEST
    assert made.in_version(PRODUCT_FILE) == PRODUCT_TEST
    assert made.in_version(AVERAGE_FILE) is None
    check_moved_keeps_its_milestone(made, tmp_path / "version-plan")


def check_moved_keeps_its_milestone(made: Run, folder: Path) -> None:
    """In the plan of the version, exactly one milestone holds CALC-002: it has a Stays reason and
    does not hold CALC-001. No milestone holds CALC-003. The records `milestone` are two, each
    passed, with two numbers that differ, and neither is the number of the milestone of CALC-002."""
    planned = made.version_plan(folder)
    moved = only([each for each in planned if "CALC-002" in each.requirements], "CALC-002")
    assert moved.stays.strip(), moved
    assert "CALC-001" not in moved.requirements, moved
    assert [each for each in planned if "CALC-003" in each.requirements] == [], planned
    ended = made.ended()
    assert [state for _, state in ended] == ["passed", "passed"], ended
    numbers = [number for number, _ in ended]
    assert len(set(numbers)) == 2, ended
    assert moved.id not in numbers, (moved, ended)


# --- PKG-001 after the round: no package, so no `e2e` and `ui` checks again (M41) -----------------

AGAIN = ["dependencies", "e2e", "ui"]  # the checks whose hash changed in the round


def break_the_package(tmp_path: Path, made: Run, log: Path) -> None:
    """Commit into the version the rows of the lane, of the package and of the scan
    `dependencies`, the new file `config/settings.txt`, and the manifest of the failed build of
    tests/test_package.py, which names a missing file. So the command `build` fails."""
    project = made.project
    scan = ("dependencies", project.tool("scan", "dependencies"), "config/*.txt", "")
    project.write_tools([*lane_rows(tmp_path, made), *package_rows(log), scan])
    project.write("config/settings.txt", "level 1\n")
    project.write("app/MANIFEST", FAILURES["build"][0])
    project.commit("The scan, and a manifest that names a missing file")


def test_pkg_001_e2e_and_ui_do_not_run_again_when_the_package_does_not_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # PKG-001, the rule of M41 (an addition to DEC-140(3)): with no package after the round, the
    # `e2e` and `ui` checks do not run again. When `new_package` gives a fault, the names of
    # `check.CHANGED_ONLY` (`e2e` and `ui`) leave `names` before `full_again`. Each other check
    # whose hash changed still runs again (FIX-003), and the fault of the package stays in the
    # result. A project with no command `build` does not change: its `e2e` and `ui` tests run on
    # the files of the project (DEC-021). Without the rule, `e2e` and `ui` run with no
    # SHERPA_PACKAGE, so `{folder}` is the root and the tests run on the files of the project, not
    # on the installed package. Here the command `build` fails after the round, so the package tool
    # gets no call `check`, the scan `dependencies` runs one time, and the result has one fault of
    # the package with the source `build` and no fault of `e2e` or `ui`.
    made = make_total(tmp_path, monkeypatch, {}, TOTAL_CODE)
    log = add_package(tmp_path, made)
    break_the_package(tmp_path, made, log)
    assert calls(log, "check") == []
    assert made.project.calls("dependencies") == []

    result = without_error(lambda: rows_again(made.root, AGAIN), "rows_again")

    assert calls(log, "check") == [], "the e2e or ui tests ran on the files of the project"
    assert len(made.project.calls("dependencies")) == 1, made.project.calls("dependencies")
    assert [fault.source for fault in result if fault.source == "build"] == ["build"], result
    assert [fault for fault in result if fault.source in ("e2e", "ui")] == [], result


def test_fix_003_e2e_and_ui_run_again_on_the_project_with_no_command_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # FIX-003, DEC-148 and DEC-021: a project with no row `build` has no package (`new_package`
    # gives None), so the rule of M41 does not apply. The `e2e` and `ui` checks whose hash changed
    # in the round still run again, on the files of the project: `{folder}` is the root, with no
    # SHERPA_PACKAGE. The scan `dependencies` runs again too. The files of the app are in the root,
    # so the tests pass, and the result has no fault of the package, of `e2e` or of `ui`.
    made = make_total(tmp_path, monkeypatch, {}, TOTAL_CODE)
    log = add_tests_with_no_package(tmp_path, made)
    assert all_calls(log) == []

    result = without_error(lambda: rows_again(made.root, AGAIN), "rows_again")

    check_ran_on_the_project(made, log)
    assert len(made.project.calls("dependencies")) == 1, made.project.calls("dependencies")
    sources = ("e2e", "ui", *PACKAGE_STEPS)
    assert [fault for fault in result if fault.source in sources] == [], result


def add_tests_with_no_package(tmp_path: Path, made: Run) -> Path:
    """Commit into the version the rows of the lane, the rows `e2e` and `ui` of the package tool
    with no row `build`, `install-package` or `start`, the row of the scan `dependencies`, its file
    `config/settings.txt`, and the files of the app. Give the log folder of the package tool."""
    project = made.project
    log = tmp_path / "package.log.d"
    tested = [row for row in package_rows(log) if row[0] in ("e2e", "ui")]
    scan = ("dependencies", project.tool("scan", "dependencies"), "config/*.txt", "")
    project.write_tools([*lane_rows(tmp_path, made), *tested, scan])
    project.write("config/settings.txt", "level 1\n")
    write_app(project, FULL, "ok")
    project.commit("The e2e and ui tests of the app, with no package")
    return log


def check_ran_on_the_project(made: Run, log: Path) -> None:
    """The package tool got exactly one call `check` of `e2e` and one of `ui`, and no other call.
    Each one ran on the root, with no SHERPA_PACKAGE."""
    checked = calls(log, "check")
    assert sorted(call["label"] for call in checked) == ["e2e", "ui"], checked
    for call in checked:
        assert Path(call["folder"]).resolve() == made.root.resolve(), call
        assert call["package"] == "", call
    assert [call["action"] for call in all_calls(log)] == ["check", "check"], all_calls(log)
