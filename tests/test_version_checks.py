"""The version checks after the last milestone: the mutation tests and the reviews (M20).

MUT-002 (EX-047), REV-001 (EX-063), REV-002 (EX-064) and REV-003 (EX-065), points 31 and 32,
DEC-005 and DEC-114.

Three tests start the runner of a sample project of a whole run (`make_run_project`, as in
tests/test_runner.py) with a plan of three milestones and the fakes of `claude` and `gh`. The
fake `claude` plays each session in the state `session-steps`. Each review session gathers: it
waits until three sessions run at the same time, and it writes the most sessions that it saw. The
code of M1 has the line `if a == b:` whose mutant `if a != b:` survives, because the two branches
give the same total, and the line in the branch, which no test runs.

Two tests call `version_faults` of a small committed project on the branch of the version, with a
package of tests/sample_package.py, so that a test can make the time limit of the mutants short.
The commits of its milestones have the trailers of the runner (docs/design.md, section 3.6).

The tests of REV-003 call `is_valid_finding` with the files of a spec and a design (level `unit`).
"""

import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any

import pytest
from helpers import (
    CALC,
    LANE_SPEC,
    SLOW,
    TEST_CALC,
    TEST_SLOW,
    make_check_project,
    make_run_project,
    run_design,
    run_spec,
)
from test_lanes import (
    DIFFERENCE_FILE,
    DIFFERENCE_TEST,
    PRODUCT_CODE,
    PRODUCT_FILE,
    PRODUCT_TEST,
    TOTAL_CODE,
    TOTAL_FILE,
    TOTAL_TEST,
)
from test_package import FULL, package_design, write_app
from test_runner import TEST_STEPS, VERSION, Run, Step, use_fakes

from sherpa import version_checks
from sherpa.documents import approve
from sherpa.package import Package, build_package
from sherpa.records import read
from sherpa.version_checks import is_valid_finding, version_faults

# --- A run of three milestones --------------------------------------------------------------------

# The code of M1. The mutant of line 6 (`if a != b:`) survives: for 1 and 3 the two branches give
# the same total. No test runs line 7, the branch of two equal numbers.
SURVIVOR_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers."""\n'
    "    if a == b:\n"
    "        return b + a\n"
    "    return a + b\n"
)
IF_LINE = 6  # the line `    if a == b:` of SURVIVOR_CODE
UNTESTED_LINE = 7  # the line `        return b + a` of SURVIVOR_CODE, which no test runs
MUTANT_TEXT = "a != b"  # the text of the mutant of IF_LINE that survives
DIFFERENCE_CODE = (
    '"""The difference."""\n\n\n'
    "def difference(a: int, b: int) -> int:\n"
    '    """Give the difference of the two numbers."""\n'
    "    return a - b\n"
)
CODE_FILES = ("src/total.py", "src/product.py", "src/difference.py")
ONLY_M1 = frozenset(CODE_FILES[:1])  # the code in the worktree of the commit of M1
M1_M2 = frozenset(CODE_FILES[:2])  # the code in the worktree of the commit of M2
ALL_THREE = frozenset(CODE_FILES)  # the code of M3 and of the version
THREE_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Total | Total | sonnet | high | no | open |
| **M2** Product | Product | sonnet | high | no | open |
| **M3** Difference | Difference | sonnet | high | no | open |

## Milestones

### M1 — Total

- **Refs:** CALC-001, EX-001
- **Module:** `src/total.py`
- **Depends on:** none
- **Build:** Add the total of two numbers.

### M2 — Product

- **Refs:** CALC-003, EX-003
- **Module:** `src/product.py`
- **Depends on:** none
- **Build:** Add the product of two numbers.

### M3 — Difference

- **Refs:** CALC-004, EX-004
- **Module:** `src/difference.py`
- **Depends on:** none
- **Build:** Add the difference of two numbers.
"""
PRODUCT_ROW = (
    "| CALC-003 | When the user gives two numbers, Calc shall give their product. | Point 1 | "
    "EX-003 |\n"
)
DIFFERENCE_ROW = (
    "| CALC-004 | When the user gives two numbers, Calc shall give their difference. | Point 1 | "
    "EX-004 |\n"
)
PRODUCT_EXAMPLE = "| EX-003 | CALC-003 | The numbers 2 and 3 | 6 |\n"
DIFFERENCE_EXAMPLE = "| EX-004 | CALC-004 | The numbers 3 and 1 | 2 |\n"
LEVELS = "| CALC-001, CALC-003 | unit | None |"  # the test levels of `run_design`
THREE_LEVELS = "| CALC-001, CALC-003, CALC-004 | unit | None |"
# Each review session waits until three sessions run at the same time, at most this time.
GATHER: Step = {"gather": 3, "within": 5.0}
THREE_STEPS: dict[str, list[Step]] = {
    "test": [*TEST_STEPS, {"changes": {DIFFERENCE_FILE: DIFFERENCE_TEST}, "when": "CALC-004"}],
    "build": [
        {"changes": {"src/total.py": SURVIVOR_CODE}},
        {"changes": {"src/product.py": PRODUCT_CODE}},
        {"changes": {"src/difference.py": DIFFERENCE_CODE}},
    ],
    "review": [GATHER],
}


@dataclass(frozen=True)
class Ran:
    """A run of the sample project that ended, and its output."""

    made: Run
    done: CompletedProcess[str]

    def output(self) -> str:
        """Return the output of the runner, for the message of a failed assertion."""
        return self.done.stdout + self.done.stderr


def three_spec() -> str:
    """Give the spec of a whole run with a third requirement: CALC-004, the difference."""
    spec = run_spec()
    for old, new in (
        (PRODUCT_ROW, PRODUCT_ROW + DIFFERENCE_ROW),
        (PRODUCT_EXAMPLE, PRODUCT_EXAMPLE + DIFFERENCE_EXAMPLE),
    ):
        assert old in spec, old
        spec = spec.replace(old, new)
    return spec


@pytest.fixture(scope="module")
def three_milestones(tmp_path_factory: pytest.TempPathFactory) -> Ran:
    """One run of three milestones that pass. Then the runner does the version checks."""
    tmp_path = tmp_path_factory.mktemp("three-milestones")
    with pytest.MonkeyPatch.context() as patch:
        project = make_run_project(tmp_path, plan=THREE_PLAN)
        use_fakes(tmp_path, project, patch, THREE_STEPS)
        design = run_design(project, tmp_path / "runner.log.d")
        assert LEVELS in design
        project.write("docs/spec.md", three_spec())
        project.write("docs/design.md", design.replace(LEVELS, THREE_LEVELS))
        project.commit("The difference")
        approve(project.root, "spec")
        approve(project.root, "design")
        made = Run(project, tmp_path / "fake")
        return Ran(made, made.start())


def built(ran: Ran) -> None:
    """The three milestones passed, so the run reached the version checks."""
    assert ran.made.ended() == [(1, "passed"), (2, "passed"), (3, "passed")], ran.output()


def code_of(session: dict[str, Any]) -> frozenset[str]:
    """Return the files of the code of the three milestones in the folder of a session."""
    return frozenset(name for name in session["files"] if name in CODE_FILES)


def reviews_by_code(ran: Ran) -> dict[frozenset[str], list[dict[str, Any]]]:
    """Return each review session by the code in its folder."""
    found: dict[frozenset[str], list[dict[str, Any]]] = {}
    for session in ran.made.sessions("review"):
        found.setdefault(code_of(session), []).append(session)
    return found


def test_rev_001_each_milestone_gets_one_review(three_milestones: Ran) -> None:
    # EX-063: a version with three milestones gets three reviews and one review of the version.
    # Each review is a fresh session of the role `review`, after the last milestone: after each
    # test and build session. It works in a worktree, not in the root: the worktree of the commit
    # of its milestone (the code of M1, of M1 and M2, of the three) or of the version.
    ran = three_milestones
    built(ran)
    reviews = ran.made.sessions("review")
    assert len(reviews) == 4, f"{len(reviews)} review sessions\n{ran.output()}"
    assert Counter(code_of(review) for review in reviews) == {ONLY_M1: 1, M1_M2: 1, ALL_THREE: 2}
    assert len({review["pid"] for review in reviews}) == 4
    root = ran.made.root.resolve()
    assert [review for review in reviews if Path(review["folder"]).resolve() == root] == []
    sessions = ran.made.sessions()
    last_work = max(i for i, s in enumerate(sessions) if s.get("role") in ("test", "build"))
    first_review = min(i for i, s in enumerate(sessions) if s.get("role") == "review")
    assert first_review > last_work, "a review started before the last milestone ended"


def gathered(ran: Ran) -> list[dict[str, Any]]:
    """Return the result of each session that gathered: its role, its process and the most
    sessions that it saw at the same time."""
    folder = ran.made.logs / "gathered"
    if not folder.is_dir():
        return []
    return [json.loads(path.read_text("utf-8")) for path in sorted(folder.glob("*.json"))]


def test_rev_001_three_sessions_at_most_at_one_time(three_milestones: Ran) -> None:
    # Plan of M20 and section 2.7 of the design: the four reviews start at the same time, in
    # threads, and three sessions at most run at one time. Each review session waits until three
    # sessions run, so the first three see three. No session ever sees four.
    ran = three_milestones
    built(ran)
    results = [result for result in gathered(ran) if result["role"] == "review"]
    assert len(results) == 4, f"{results}\n{ran.output()}"
    most = max(result["most"] for result in results)
    assert most <= 3, f"{most} sessions ran at the same time"
    assert most == 3, "the reviews did not run at the same time"


def test_rev_002_review_gets_the_surviving_mutants_of_its_lines(three_milestones: Ran) -> None:
    # EX-064: one mutant of M1 survives. The log has the mutant with the state `survived`. The
    # prompt of the review of M1 has this mutant and the line of M1 that no test runs (DEC-114:
    # `<file>:<line>`). The review of the version has them too, because its diff holds the lines
    # of M1. The reviews of M2 and of M3 do not have the mutant: it is not on their lines.
    ran = three_milestones
    built(ran)
    states = [
        record["state"]
        for record in read(ran.made.root, "mutant")
        if record["file"] == "src/total.py" and int(record["line"]) == IF_LINE
    ]
    assert "survived" in states, states
    by_code = reviews_by_code(ran)
    assert [len(by_code.get(code, [])) for code in (ONLY_M1, M1_M2, ALL_THREE)] == [1, 1, 2]
    [first] = by_code[ONLY_M1]
    for text in (MUTANT_TEXT, f"src/total.py:{IF_LINE}", f"src/total.py:{UNTESTED_LINE}"):
        assert text in first["prompt"], text
    [second] = by_code[M1_M2]
    assert MUTANT_TEXT not in second["prompt"]
    with_mutant = [review for review in by_code[ALL_THREE] if MUTANT_TEXT in review["prompt"]]
    assert len(with_mutant) == 1, "the mutant is not only in the review of the version"
    assert f"src/total.py:{UNTESTED_LINE}" in with_mutant[0]["prompt"]


# --- The version checks of a small project --------------------------------------------------------

RUN_ID = "run-m20"  # the run of the commits of the milestones and of the records
EMPTY_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
"""
Milestone = tuple[str, str, dict[str, str]]  # the title, the requirement and the files


def milestone_message(number: int, milestone: Milestone) -> str:
    """Give the message of the commit of a milestone, with the trailers of the runner."""
    title, refs, files = milestone
    module = next(name for name in files if name.startswith("src/"))
    return (
        f"M{number}: {title}\n\nSherpa-Run: {RUN_ID}\nSherpa-Milestone: M{number}\n"
        f"Sherpa-Module: {module}\nSherpa-Refs: {refs}\n"
    )


def make_version(
    tmp_path: Path, patch: pytest.MonkeyPatch, milestones: list[Milestone], steps: dict[str, Any]
) -> tuple[Run, Package]:
    """Make a project whose branch of the version has a commit for each milestone after `main`.

    Put the fakes in place with these steps, set the run, build the package, and give the run
    of the project and the package. The root is on the branch of the version.
    """
    project = make_check_project(tmp_path)
    design = package_design(project, tmp_path / "runner.log.d", tmp_path / "package.log.d")
    texts = {
        "docs/design.md": design,
        "docs/spec.md": LANE_SPEC,
        "docs/plan.md": EMPTY_PLAN,
        ".gitignore": ".claude/logs/\n.reports/\n__pycache__/\ndist/\n",
        ".claude/settings.json": "{}\n",
        "src/calc.py": CALC,
        "tests/test_calc.py": TEST_CALC,
    }
    for name, text in texts.items():
        project.write(name, text)
    write_app(project, FULL, "ok")
    project.commit("Start")
    project.git("switch", "-c", VERSION)
    use_fakes(tmp_path, project, patch, steps)
    patch.setenv("SHERPA_RUN", RUN_ID)
    for number, milestone in enumerate(milestones, start=1):
        for name, text in milestone[2].items():
            project.write(name, text)
        project.commit(milestone_message(number, milestone))
    package = build_package(project.root)
    assert isinstance(package, Package), package
    return Run(project, tmp_path / "fake"), package


TOTAL_MILESTONE: Milestone = (
    "Total",
    "CALC-001",
    {"src/total.py": TOTAL_CODE, TOTAL_FILE: TOTAL_TEST},
)
PRODUCT_MILESTONE: Milestone = (
    "Product",
    "CALC-003",
    {"src/product.py": PRODUCT_CODE, PRODUCT_FILE: PRODUCT_TEST},
)
SLOW_MILESTONE: Milestone = (
    "Slow part",
    "CALC-001",
    {"src/slow.py": SLOW, "tests/test_slow.py": TEST_SLOW},
)
DELAY_LINE = SLOW.splitlines().index("DELAY = 0") + 1  # its mutant makes the test wait 30 seconds
# Each review session fails: exit code 1, with no usage limit and no outage.
FAILING: dict[str, Any] = {"review": [{"code": 1, "report": "The review cannot go on."}]}


def test_rev_001_failed_review_session_gets_one_more_try(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 35 and LANE-002: a review session that fails gets one more try in a fresh session, and
    # then no more. A version with two milestones has three reviews (M1, M2 and the version). Each
    # session fails, so each review has two sessions: two in the worktree of M1, and four with the
    # code of M1 and M2 (M2 and the version). The version checks still end.
    made, package = make_version(
        tmp_path, monkeypatch, [TOTAL_MILESTONE, PRODUCT_MILESTONE], FAILING
    )
    faults = version_faults(made.root, package)
    assert isinstance(faults, list)
    reviews = made.sessions("review")
    assert Counter(code_of(review) for review in reviews) == {ONLY_M1: 2, M1_M2: 4}, reviews
    assert len({review["pid"] for review in reviews}) == 6, "a try was not a fresh session"


def test_mut_002_time_limit_of_the_mutants_is_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-047: the time limit of the mutants ends before the last mutant. The limit is 30 minutes
    # (plan of M20), and `version_checks.MUTANTS_TIME` holds it in seconds (DEC-114), so the test
    # makes it short. The mutant of `DELAY = 0` makes the test command wait 30 seconds, and the
    # time limit of one mutant (`mutants.TIME_LIMIT`) is 600 seconds: only the time limit of the
    # mutants stops it. The log has `not run` for this mutant, and the run continues: the reviews
    # of M1 and of the version start.
    made, package = make_version(tmp_path, monkeypatch, [SLOW_MILESTONE], {})
    assert version_checks.MUTANTS_TIME == 1800
    monkeypatch.setattr(version_checks, "MUTANTS_TIME", 0.5)
    began = time.monotonic()
    faults = version_faults(made.root, package)
    assert time.monotonic() - began < 25, "the time limit did not stop the mutants"
    assert isinstance(faults, list)
    records = read(made.root, "mutant")
    assert records != [], "no mutant has a record"
    assert {record["state"] for record in records} <= {"killed", "survived", "not run"}, records
    delay = [
        record["state"]
        for record in records
        if record["file"] == "src/slow.py" and int(record["line"]) == DELAY_LINE
    ]
    assert delay != [], records
    assert set(delay) == {"not run"}, records
    assert len(made.sessions("review")) == 2, "the reviews did not start after the time limit"


# --- REV-003: the findings ------------------------------------------------------------------------

FINDING_SPEC = """# Spec of Calc

## 1. Version

- **Name:** v1

## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| CALC-001 | When the user gives two numbers, Calc shall give their total. | Point 1 | EX-001 |
| CALC-003 | When the user gives two numbers, Calc shall give their product. | Point 1 | EX-003 |

## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |
| NFR-001 | Calc shall answer in less than one second. | Point 1 | A test |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | CALC-001 | The numbers 1 and 3 | 4 |
| EX-003 | CALC-003 | The numbers 2 and 3 | 6 |
"""
FINDING_DESIGN = """# Design of Calc

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Decided | The numbers are whole numbers. | Point 1 |

## 2. Architecture
"""
# The parts of a FINDING line after its first part (docs/design.md, section 3.4).
REST = ("src/total.py:5", "The total of 2 and 2 is 5.", "Add the two numbers.")
NAMES = ("production-level", "correct", "readable", "tested", "maintainable", "spec gap")


def finding_project(root: Path) -> Path:
    """Write the spec and the design of the findings below root, and give root."""
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "spec.md").write_text(FINDING_SPEC, encoding="utf-8")
    (root / "docs" / "design.md").write_text(FINDING_DESIGN, encoding="utf-8")
    return root


def test_rev_003_finding_with_no_name_is_refused(tmp_path: Path) -> None:
    # EX-065: a finding that says only "not elegant" names nothing that the code breaks, so it is
    # not a fault. Its first part must be a requirement ID, a DEC-NNN, `production-level`,
    # `correct`, `readable`, `tested`, `maintainable` or `spec gap` (plan of M20).
    root = finding_project(tmp_path)
    for name in ("not elegant", "", "clean code", "style", "high"):
        assert is_valid_finding(root, (name, *REST)) is False, name
    for name in NAMES:
        assert is_valid_finding(root, (name, *REST)) is True, name


def test_rev_003_finding_with_an_unknown_id_is_refused(tmp_path: Path) -> None:
    # Point 32: a finding names a requirement or a design decision. An ID that the spec or the
    # design does not have names nothing, and an example is not a requirement.
    root = finding_project(tmp_path)
    for known in ("CALC-001", "CALC-003", "NFR-001", "DEC-001"):
        assert is_valid_finding(root, (known, *REST)) is True, known
    for unknown in ("CALC-009", "PAY-001", "NFR-009", "DEC-002", "EX-001"):
        assert is_valid_finding(root, (unknown, *REST)) is False, unknown
