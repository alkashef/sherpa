"""The version checks after the last milestone: the mutation tests and the reviews (M20).

MUT-002 (EX-047), REV-001 (EX-063), REV-002 (EX-064) and REV-003 (EX-065), points 31 and 32,
DEC-005 and DEC-114.

Four tests start the runner of a sample project of a whole run (`make_run_project`, as in
tests/test_runner.py) with a plan of three milestones and the fakes of `claude` and `gh`. The
fake `claude` plays each session in the state `session-steps`. Each review session gathers: it
waits until three sessions run at the same time, and it writes the most sessions that it saw. Then
it reports a finding that names nothing ("not elegant") and a valid finding. The code of M1 has the
line `if a == b:` whose mutant `if a != b:` survives, because the two branches give the same total,
and the line in the branch, which no test runs.

One test starts the runner of a run of two milestones whose project has a local bare remote, which
the fake `gh` knows. The clean machine of the release checks gives a report with a failed test.

Nine tests call `version_faults` of a small committed project on the branch of the version, with a
package of tests/sample_package.py, so that a test can make the time limit of the mutants short.
The commits of its milestones have the trailers of the runner (docs/design.md, section 3.6). Five
of them are of REV-002: a milestone that stayed, a row `unit` that selects no test file, a mutant
stopped by its own time limit, which is not a survivor (DEC-119), a line that cannot run, which
is not a line with no test (M35), and a changed continuation line of a statement that no test
runs, in an LCOV report that lists each statement only on its first line, as coverage.py does.

Two tests of REV-003 call `is_valid_finding` with the files of a spec and a design (level `unit`).

M21: USE-001 (EX-068), point 45 and DEC-130. One test calls `version_faults` of the small project
with a spec of five acceptance examples, a `.mcp.json` and a row `real-services`, and reads the
record of the session of the role `use` that the fake `claude` writes: its prompt, its arguments,
its SHERPA_PACKAGE with the files below it, and the setting of the real services. A second test
calls `version_faults` as the runner does (DEC-115(6), DEC-116(1)): in the block of
`installed(root, package)`, with SHERPA_PACKAGE set to its folder, and counts the installs and the
starts of the package tool.

M38: the faults of the session `use` (DEC-130, DEC-134). One test gives the session four findings
and reads the faults with the source `use`: one for each valid finding, and none for the finding
that names nothing. One test makes each start of the package fail (SAMPLE_BREAK_START) after the
proof of the package: one fault of the kind `tool`, and no session `use`.

M40: FIX-004 (EX-072), points 31 and 33, and DEC-147. One test calls `version_faults` of the small
project with the code whose mutant `a != b` survives. Each review reports four findings: of
CALC-001, a `Missing test` at the mutant that survived, a `Missing test` at a line with no survivor
and a behavior at the mutant; and a `Missing test` of the quality word `tested` at the mutant. Only
the first gives a fault of the kind `missing test` with its mutant. One test adds a second milestone
that moves the lines of `src/total.py`: a finding is a missing test only at the line that the
prompt of its review shows for the mutant, and the review of a milestone that does not show the
mutant gives none.
"""

import json
import os
import re
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any

import check
import pytest
from fake_gh import run_id
from helpers import (
    CALC,
    LANE_SPEC,
    SAMPLE_RUNNER,
    SLOW,
    TEST_CALC,
    TEST_SLOW,
    WINDOWS,
    logged_calls,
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
from test_package import (
    CLEAN_WORKFLOW,
    CLEAN_YML,
    FAILED,
    FULL,
    LOCAL_TEST,
    calls,
    junit,
    package_design,
    write_app,
)
from test_runner import (
    PRODUCT_BUILD,
    TEST_STEPS,
    TOTAL_BUILD,
    VERSION,
    Run,
    Step,
    add_remote,
    remote_branches,
    use_fakes,
)

from sherpa import mutants, version_checks
from sherpa.documents import approve
from sherpa.faults import Fault
from sherpa.package import Package, build_package, installed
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
# The fault text of a finding that names nothing that the code breaks (EX-065).
ELEGANT = "The code is not elegant."
# The report of a review: a finding that names nothing, and a valid finding of CALC-001, in the form
# of docs/design.md, section 3.4.
FINDINGS_REPORT = (
    f"FINDING: not elegant | src/total.py:6 | {ELEGANT} | Write it again.\n"
    "FINDING: CALC-001 | src/total.py:6 | The total of 2 and 2 is 5. | Add the two numbers.\n"
)
# Each review session waits until three sessions run at the same time, at most this time. Then it
# reports the two findings.
GATHER: Step = {"gather": 3, "within": 5.0, "report": FINDINGS_REPORT}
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


def has_untested_line(prompt: str, file: str, line: int) -> bool:
    """Tell if the prompt gives the line as a line with no test: `<file>:<line>` (DEC-114(3)).

    A mutant `<file>:<line>: <text>` of the same line does not count.
    """
    return re.search(rf"{re.escape(file)}:{line}(?![\d:])", prompt) is not None


def has_mutant_on(prompt: str, file: str, line: int) -> bool:
    """Tell if the prompt gives a mutant of the line: `<file>:<line>: <text>` (DEC-114(3))."""
    return re.search(rf"{re.escape(file)}:{line}:", prompt) is not None


def mutants_on(root: Path, file: str, line: int) -> list[dict[str, Any]]:
    """Return the records `mutant` of the line of the file."""
    return [
        record
        for record in read(root, "mutant")
        if record.get("file") == file and int(record.get("line", 0)) == line
    ]


def no_mutant_on(root: Path, prompts: Sequence[str], file: str, line: int) -> None:
    """DEC-120: only a changed line with a count of 1 or more gets a mutant. The line has none, so
    no record `mutant` and no prompt has a mutant of it."""
    records = mutants_on(root, file, line)
    assert records == [], f"{file}:{line} has no count of 1 or more, but has mutants: {records}"
    for prompt in prompts:
        assert not has_mutant_on(prompt, file, line), f"a mutant of {file}:{line}\n{prompt}"


def built(ran: Ran) -> None:
    """The three milestones passed, so the run reached the version checks.

    From M22, the fix milestones of the round come after them (DEC-139).
    """
    assert ran.made.ended()[:3] == [(1, "passed"), (2, "passed"), (3, "passed")], ran.output()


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
    # The build session of M3 is the third one. From M22, the round of fixes after the reviews
    # can start more test and build sessions (DEC-139), so only the three of the milestones count.
    sessions = ran.made.sessions()
    builds = [i for i, s in enumerate(sessions) if s.get("role") == "build"]
    assert len(builds) >= 3, [s.get("role") for s in sessions]
    first_review = min(i for i, s in enumerate(sessions) if s.get("role") == "review")
    assert first_review > builds[2], "a review started before the last milestone ended"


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
    for text in (MUTANT_TEXT, f"src/total.py:{IF_LINE}"):
        assert text in first["prompt"], text
    assert has_untested_line(first["prompt"], "src/total.py", UNTESTED_LINE), first["prompt"]
    [second] = by_code[M1_M2]
    assert MUTANT_TEXT not in second["prompt"]
    with_mutant = [review for review in by_code[ALL_THREE] if MUTANT_TEXT in review["prompt"]]
    assert len(with_mutant) == 1, "the mutant is not only in the review of the version"
    assert has_untested_line(with_mutant[0]["prompt"], "src/total.py", UNTESTED_LINE)
    # DEC-120: no test runs UNTESTED_LINE (count 0), so it gets no mutant.
    no_mutant_on(
        ran.made.root,
        [review["prompt"] for review in ran.made.sessions("review")],
        "src/total.py",
        UNTESTED_LINE,
    )


def test_rev_003_run_records_only_the_valid_finding(three_milestones: Ran) -> None:
    # EX-065 and DEC-115(5): each review reports a finding that says only "not elegant" and a
    # valid finding of CALC-001. The runner adds a record `fault` for each fault of the version
    # checks. Only the valid finding is there: the source `review`, the kind `behavior`, the
    # requirement CALC-001, `stays` false, and the module of a reviewed milestone. No record holds
    # the finding "not elegant". From M22, a finding that is left after the round gets one more
    # record, with `stays` true (DEC-139(5)), after the records of the version checks.
    ran = three_milestones
    built(ran)
    faults = read(ran.made.root, "fault")
    reviewed = [record for record in faults if record.get("source") == "review"]
    assert reviewed != [], f"no fault of a review\n{faults}\n{ran.output()}"
    found = {(record.get("fault"), record.get("requirement")) for record in reviewed}
    assert found == {("behavior", "CALC-001")}, reviewed
    assert reviewed[0].get("stays") in (False, "false"), reviewed
    states = [record.get("stays") in (False, "false") for record in reviewed]
    assert states == sorted(states, reverse=True), reviewed
    assert "src/total.py" in {record.get("module") for record in reviewed}, reviewed
    text = json.dumps(faults)
    assert ELEGANT not in text, faults
    assert "not elegant" not in text, faults


# --- CLEAN-001: the release checks of a run -------------------------------------------------------

# The fake `claude` writes REVIEW_MARK at the start of each review session, and the fake `gh`
# writes GH_MARK at each call of `gh run`. Each review session waits for GH_MARK, and `gh run watch`
# waits for REVIEW_MARK. So the reviews finish and the clean machine gives its report only when the
# release checks and the version checks work at the same time.
REVIEW_MARK = "review.mark"
GH_MARK = "gh-run.mark"
CLEAN_STEPS: dict[str, list[Step]] = {
    "test": TEST_STEPS,
    "build": [TOTAL_BUILD, PRODUCT_BUILD],
    "review": [{"mark": REVIEW_MARK, "after": GH_MARK, "within": 60.0}],
}
# The row `random` of the run project has no command. The clean machine runs this row (DEC-111), so
# the project of the release checks gets the command of `unit`, with the reports of `random`.
NO_RANDOM = "| random | not applicable: the sample has no such tool |  |  |\n"


def with_random_row(design: str) -> str:
    """Give the design with a command in the row `random`: that of `unit`, with its own reports."""
    assert NO_RANDOM in design, design
    unit = next(line for line in design.splitlines() if line.startswith("| unit |"))
    random = unit.replace("| unit |", "| random |").replace(".reports/unit.", ".reports/random.")
    return design.replace(NO_RANDOM, random + "\n")


def clean_machine_project(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make the project of a whole run with the row `random` and `clean.yml`, and approve it.

    Put the fakes in place with CLEAN_STEPS.
    """
    project = make_run_project(tmp_path)
    design = (project.root / "docs" / "design.md").read_text(encoding="utf-8")
    project.write("docs/design.md", with_random_row(design))
    project.write(CLEAN_WORKFLOW, CLEAN_YML)
    project.commit("The clean machine")
    use_fakes(tmp_path, project, patch, CLEAN_STEPS)
    approve(project.root, "spec")
    approve(project.root, "design")
    return Run(project, tmp_path / "fake")


@pytest.fixture(scope="module")
def released_run(tmp_path_factory: pytest.TempPathFactory) -> Ran:
    """One run of two milestones that pass, on a project whose `main` is on a local bare remote.

    The fake `gh` knows the remote, and its run of the clean machine gives a JUnit report with a
    test that failed (LOCAL_TEST). The runner pushes the branch of the version to the remote.
    """
    tmp_path = tmp_path_factory.mktemp("released-run")
    with pytest.MonkeyPatch.context() as patch:
        made = clean_machine_project(tmp_path, patch)
        remote = tmp_path / "remote.git"
        add_remote(made, remote)
        report = tmp_path / "clean.xml"
        report.write_text(junit(FAILED), encoding="utf-8")
        for name, value in {
            "FAKE_GH_REMOTE": remote,
            "FAKE_GH_JUNIT": report,
            "FAKE_GH_MARK": made.logs / GH_MARK,
            "FAKE_GH_AWAIT": made.logs / REVIEW_MARK,
        }.items():
            patch.setenv(name, str(value))
        return Ran(made, made.start())


def read_the_clean_run(ran: Ran) -> None:
    """The runner pushed the branch of the version to the remote, waited with `gh run watch` for
    the run of the clean machine of the pushed commit, and downloaded its report."""
    head = ran.made.project.git("rev-parse", VERSION)
    pushed = remote_branches(ran.made.logs.parent / "remote.git")
    assert pushed.get(VERSION) == head, f"the version was not pushed: {pushed}\n{ran.output()}"
    calls = logged_calls(ran.made.logs / "gh.log")
    number = str(run_id(VERSION, head))
    used = [call[:2] for call in calls if number in call]
    assert ["run", "watch"] in used, calls
    assert ["run", "download"] in used, calls


def test_clean_001_run_starts_the_release_checks_with_the_version_checks(
    released_run: Ran,
) -> None:
    # EX-060 and the plan of M20: after the last milestone, the version checks and the release
    # checks start at the same time, in threads. The runner pushes the branch of the version, waits
    # for the run of the clean machine of the pushed commit with `gh run watch`, and downloads its
    # report. The test that failed there gives a record `fault` with the source `clean` that names
    # it. Each review session finished: it saw a call of `gh run`, and `gh run watch` saw a review
    # session start.
    ran = released_run
    assert ran.made.ended() == [(1, "passed"), (2, "passed")], ran.output()
    read_the_clean_run(ran)
    faults = read(ran.made.root, "fault")
    clean = [record for record in faults if record.get("source") == "clean"]
    assert [record for record in clean if LOCAL_TEST in str(record.get("text"))] != [], faults
    sessions = read(ran.made.root, "session")
    reviews = [record.get("state") for record in sessions if record.get("role") == "review"]
    assert reviews != [], f"no review session\n{ran.output()}"
    assert set(reviews) == {"finished"}, f"a review did not overlap the clean machine: {reviews}"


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
    tmp_path: Path,
    patch: pytest.MonkeyPatch,
    milestones: list[Milestone],
    steps: dict[str, Any],
    *,
    numbers: Sequence[int] = (),
    edit: Callable[[str], str] | None = None,
    spec: str = LANE_SPEC,
    files: Mapping[str, str] | None = None,
) -> tuple[Run, Package]:
    """Make a project whose branch of the version has a commit for each milestone after `main`.

    The commits have the numbers `numbers`, or with none 1, 2, 3 and on. `edit` changes the text
    of the design. `spec` is the text of the spec, and `files` are more files of `main` (M21). Put
    the fakes in place with these steps, set the run, build the package, and give the run of the
    project and the package. The root is on the branch of the version.
    """
    project = make_check_project(tmp_path)
    design = package_design(project, tmp_path / "runner.log.d", tmp_path / "package.log.d")
    texts = {
        "docs/design.md": design if edit is None else edit(design),
        "docs/spec.md": spec,
        "docs/plan.md": EMPTY_PLAN,
        ".gitignore": ".claude/logs/\n.reports/\n__pycache__/\ndist/\n",
        ".claude/settings.json": "{}\n",
        "src/calc.py": CALC,
        "tests/test_calc.py": TEST_CALC,
        **(files or {}),
    }
    for name, text in texts.items():
        project.write(name, text)
    write_app(project, FULL, "ok")
    project.commit("Start")
    project.git("switch", "-c", VERSION)
    use_fakes(tmp_path, project, patch, steps)
    patch.setenv("SHERPA_RUN", RUN_ID)
    order = numbers or range(1, len(milestones) + 1)
    for number, milestone in zip(order, milestones, strict=True):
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
# The commit of a milestone that stays (lanes.py): `M<n>: <title> (stays)`, with the trailers of the
# runner, and code that is not finished: SURVIVOR_CODE with a wrong last line. The next build of the
# milestone adds a second commit, which corrects only that line. So lines 1 to 7 of `src/total.py`
# in HEAD come from the commit that stayed, also IF_LINE, whose mutant survives, and UNTESTED_LINE.
LAST_LINE = "    return a + b\n"
STAYS_CODE = SURVIVOR_CODE.replace(LAST_LINE, "    return a - b\n")
STAYS_MILESTONE: Milestone = ("Total (stays)", "CALC-001", {"src/total.py": STAYS_CODE})
SURVIVOR_MILESTONE: Milestone = (
    "Total",
    "CALC-001",
    {"src/total.py": SURVIVOR_CODE, TOTAL_FILE: TOTAL_TEST},
)
# The Files cell of the row `unit` of `package_design`, and one that selects no test file.
UNIT_FILES = "| src/*.py, tests/test_*.py |"
CODE_ONLY = "| src/*.py |"
DELAY_LINE = SLOW.splitlines().index("DELAY = 0") + 1  # its mutant makes the test wait 30 seconds
# The same milestone, but the mutant of `DELAY = 0` makes the test wait 300 seconds: a bound on the
# time of the version checks shows that the time limit of the mutants stopped it, also on a machine
# that runs many tests at once and is slow.
SLOWER = SLOW.replace("DELAY * 30", "DELAY * 300")
assert SLOWER != SLOW
SLOWER_MILESTONE: Milestone = (
    "Slow part",
    "CALC-001",
    {"src/slow.py": SLOWER, "tests/test_slow.py": TEST_SLOW},
)
# Each review session fails: exit code 1, with no usage limit and no outage.
FAILING: dict[str, Any] = {"review": [{"code": 1, "report": "The review cannot go on."}]}
# Each review session reports a finding that names nothing, and a valid finding (EX-065).
FINDINGS: dict[str, Any] = {"review": [{"report": FINDINGS_REPORT}]}


def test_rev_001_milestone_that_stayed_gets_one_review_of_its_last_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REV-001: each milestone gets one review. M1 stayed: its commit `M1: Total (stays)` is in the
    # version, then M2, then the build of M1 that passed. The version checks give three reviews:
    # M1 in the worktree of its last commit, M2, and the version. Each one has the code of M1 and
    # M2. No review works in the worktree of the commit that stayed, which has only the code of M1.
    made, package = make_version(
        tmp_path,
        monkeypatch,
        [STAYS_MILESTONE, PRODUCT_MILESTONE, SURVIVOR_MILESTONE],
        {},
        numbers=(1, 2, 1),
    )
    faults = version_faults(made.root, package)
    assert isinstance(faults, list)
    reviews = made.sessions("review")
    assert Counter(code_of(review) for review in reviews) == {M1_M2: 3}, reviews


def test_rev_002_milestone_that_stayed_gets_the_lines_of_all_its_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-064 and REV-002: M1 stayed. Its commit `M1: Total (stays)` wrote IF_LINE and
    # UNTESTED_LINE, and these lines are still in HEAD: the last commit of M1 changed only the last
    # line. The mutant `a != b` of IF_LINE survives, and no test runs UNTESTED_LINE. The review of
    # M1 maps the lines of all the commits of M1, so its prompt has the mutant and the line. The
    # review of the version has them too. The review of M2 does not: they are not in its diff.
    assert STAYS_CODE != SURVIVOR_CODE
    made, package = make_version(
        tmp_path,
        monkeypatch,
        [STAYS_MILESTONE, PRODUCT_MILESTONE, SURVIVOR_MILESTONE],
        {},
        numbers=(1, 2, 1),
    )
    version_faults(made.root, package)
    states = [
        record["state"]
        for record in read(made.root, "mutant")
        if record["file"] == "src/total.py" and int(record["line"]) == IF_LINE
    ]
    assert "survived" in states, states
    prompts = [review["prompt"] for review in made.sessions("review")]
    assert len(prompts) == 3, prompts
    with_mutant = [prompt for prompt in prompts if MUTANT_TEXT in prompt]
    assert len(with_mutant) == 2, "the review of M1 or of the version has no mutant of its commits"
    for prompt in with_mutant:
        assert has_untested_line(prompt, "src/total.py", UNTESTED_LINE), prompt
    [other] = [prompt for prompt in prompts if MUTANT_TEXT not in prompt]
    assert "M2" in other, other
    assert not has_untested_line(other, "src/total.py", UNTESTED_LINE), other


def test_rev_002_review_gets_each_line_when_no_test_file_is_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REV-002 and DEC-114(3): the Files cell of the row `unit` selects the code and no test file, so
    # no test runs a changed line. A line with no test is a changed line that the LCOV report does
    # not give as run, so each review gives each changed line of the code as a line with no test:
    # the review of M1 and the review of the version. These are the lines in the body of `total`;
    # an import of the file, by a tool that gets it as a test file, runs only its top lines.
    def code_only(design: str) -> str:
        assert UNIT_FILES in design, design
        return design.replace(UNIT_FILES, CODE_ONLY, 1)

    made, package = make_version(tmp_path, monkeypatch, [SURVIVOR_MILESTONE], {}, edit=code_only)
    version_faults(made.root, package)
    prompts = [review["prompt"] for review in made.sessions("review")]
    assert len(prompts) == 2, prompts
    body = range(IF_LINE, len(SURVIVOR_CODE.splitlines()) + 1)  # lines 6, 7 and 8
    for prompt in prompts:
        missing = [n for n in body if not has_untested_line(prompt, "src/total.py", n)]
        assert missing == [], f"the lines {missing} are not given as lines with no test\n{prompt}"


# The code of the milestone of M35. The function `total` has a docstring of four lines, an `else:`
# line and one call on four lines. An LCOV report lists only the lines that can run: the docstring
# of the function, `else:` and `)` cannot run, so the report has no `DA` record of them. TOTAL_TEST
# gives 1 and 3, so the test runs the `else` branch, and no test runs `return b + a`.
CANNOT_RUN_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers.\n'
    "\n"
    "    Two equal numbers give the same total.\n"
    '    """\n'
    "    if a == b:\n"
    "        return b + a\n"
    "    else:\n"
    "        return max(\n"
    "            a + b,\n"
    "            a + b,\n"
    "        )\n"
)
NO_TEST_RUNS = "        return b + a"  # the line of CANNOT_RUN_CODE that no test runs
# A file that no test file imports, so the LCOV report has no record of it.
SPARE_CODE = "def spare() -> int:\n    return 1\n"
SPARE_RETURN = "    return 1"  # the line of SPARE_CODE that no test runs


def line_number(text: str, line: str) -> int:
    """Give the number of the one line of the text that is equal to `line`."""
    lines = text.splitlines()
    assert lines.count(line) == 1, f"{line!r} is not one line of the text"
    return lines.index(line) + 1


def test_rev_002_line_that_cannot_run_is_not_a_line_with_no_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REV-002, EX-064 and point 32: a review gets the lines that no test runs. A line with no test
    # is a changed line of code that the LCOV report lists with the count 0, or a line of a file
    # that the report has no record of. A line of a file that has a record, with no `DA` record of
    # its own, cannot run: it is not a line with no test (plan of M35). tests/sample_runner.py
    # lists each line that can run, with the count 0 when no test ran it, as a real tool does.
    # The two review sessions (M1 and the version) give only `return b + a` of `src/total.py` as a
    # line with no test, and the `return` line of `src/spare.py`, which no test file imports.
    milestone: Milestone = (
        "Total",
        "CALC-001",
        {"src/total.py": CANNOT_RUN_CODE, TOTAL_FILE: TOTAL_TEST, "src/spare.py": SPARE_CODE},
    )
    made, package = make_version(tmp_path, monkeypatch, [milestone], {})
    version_faults(made.root, package)
    prompts = [review["prompt"] for review in made.sessions("review")]
    assert len(prompts) == 2, prompts
    untested = line_number(CANNOT_RUN_CODE, NO_TEST_RUNS)
    spare = line_number(SPARE_CODE, SPARE_RETURN)
    numbered = list(enumerate(CANNOT_RUN_CODE.splitlines(), start=1))
    for prompt in prompts:
        wrong = [
            f"{number}: {line.strip()!r} (expected {number == untested})"
            for number, line in numbered
            if has_untested_line(prompt, "src/total.py", number) != (number == untested)
        ]
        assert wrong == [], (
            f"these lines of src/total.py are wrong as lines with no test: {wrong}\n{prompt}"
        )
        assert has_untested_line(prompt, "src/spare.py", spare), prompt
    # DEC-120: only a changed line with a count of 1 or more gets a mutant. `return b + a` has the
    # count 0, and the report has no record of `src/spare.py`, so neither line gets a mutant.
    no_mutant_on(made.root, prompts, "src/total.py", untested)
    no_mutant_on(made.root, prompts, "src/spare.py", spare)


# The code of M1 of the continuation line (review of M35). The call `max(...)` is one statement on
# four lines, in the branch of two equal numbers. TOTAL_TEST gives 1 and 3, so no test runs it.
EQUAL_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers."""\n'
    "    if a == b:\n"
    "        return max(\n"
    "            a + b,\n"
    "            b + a,\n"
    "        )\n"
    "    return a + b\n"
)
CALL_LINE = "        return max("  # the first line of the statement that no test runs
OLD_ARGUMENT = "            b + a,"
NEW_ARGUMENT = "            2 * a,"  # M2 changes only this continuation line of the call
CHANGED_CODE = EQUAL_CODE.replace(OLD_ARGUMENT, NEW_ARGUMENT)
RAN_LINES = ("    if a == b:", "    return a + b")  # the lines in the body that TOTAL_TEST runs


def statements_only(design: str) -> str:
    """Give the design whose unit command lists each statement only on its first line in the LCOV
    report (`--statements` of tests/sample_runner.py), as coverage.py does."""
    tool = f'"{SAMPLE_RUNNER.as_posix()}"'
    assert design.count(tool) == 1, design
    return design.replace(tool, f"{tool} --statements")


def test_rev_002_changed_continuation_line_of_a_statement_that_never_runs_has_no_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REV-002, EX-064, DEC-114(3) and DEC-120 (review of M35): coverage.py lists a statement of
    # more than one line only on its first line, so a continuation line has no `DA` record of its
    # own, in a file that has a record. The unit command lists the lines as coverage.py does. M1
    # writes the call `max(...)` on four lines, which no test runs: its first line has the count 0.
    # M2 changes only its continuation line `b + a,`. The change has no test, so each of the three
    # reviews (M1, M2 and the version) gives the statement as a line with no test: the changed
    # line or the first line of its statement. Before M35 was reviewed, the review of M2 counted the
    # changed line as a line that cannot run and gave nothing. No review gives a line that ran.
    assert CHANGED_CODE != EQUAL_CODE
    milestones: list[Milestone] = [
        ("Total", "CALC-001", {"src/total.py": EQUAL_CODE, TOTAL_FILE: TOTAL_TEST}),
        ("Equal numbers", "CALC-001", {"src/total.py": CHANGED_CODE}),
    ]
    made, package = make_version(tmp_path, monkeypatch, milestones, {}, edit=statements_only)
    version_faults(made.root, package)
    prompts = [review["prompt"] for review in made.sessions("review")]
    assert len(prompts) == 3, prompts
    call = line_number(CHANGED_CODE, CALL_LINE)
    changed = line_number(CHANGED_CODE, NEW_ARGUMENT)
    ran = [line_number(CHANGED_CODE, line) for line in RAN_LINES]
    for prompt in prompts:
        given = [n for n in (call, changed) if has_untested_line(prompt, "src/total.py", n)]
        assert given != [], (
            f"src/total.py:{changed} (changed, in the statement of line {call}, which no test "
            f"runs) is not given as a line with no test\n{prompt}"
        )
        wrong = [n for n in ran if has_untested_line(prompt, "src/total.py", n)]
        assert wrong == [], f"the lines {wrong} ran, but are given as lines with no test\n{prompt}"
    # DEC-120: the statement has the count 0, so neither line gets a mutant.
    no_mutant_on(made.root, prompts, "src/total.py", call)
    no_mutant_on(made.root, prompts, "src/total.py", changed)


def lines_with_no_test(tmp_path: Path, text: Sequence[str], counts: dict[int, int]) -> list[int]:
    """Write the lines of `text` to `src/code.py` below `tmp_path`, with each line changed, and
    give the lines of the file that `version_checks.untested_lines` gives as lines with no test.
    `counts` holds the `DA` records of a report that lists a statement only on its first line."""
    code = tmp_path / "src" / "code.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("\n".join(text) + "\n", encoding="utf-8")
    lines = {"src/code.py": {n: ("0" * 40, n) for n in range(1, len(text) + 1)}}
    listed = {"src/code.py": dict(counts)}
    result = version_checks.untested_lines(tmp_path, lines, listed)
    return sorted(result.get("src/code.py", []))


def test_rev_002_bracket_in_a_trailing_comment_does_not_count(tmp_path: Path) -> None:
    # REV-002, EX-064 and DEC-122 (review of M35): a bracket in a trailing comment is not code.
    # Text 1: the `(` of the comment opens no bracket, so `else:` is not a part of line 3.
    opens = [
        "def pick(x):",
        "    if x:",
        "        y = g(x)  # see (note",
        "    else:",
        "        y = 0",
        "    return y",
    ]
    assert lines_with_no_test(tmp_path, opens, {1: 1, 2: 1, 3: 0, 5: 1, 6: 1}) == [3]
    # Text 2: the `)` of the comment closes no bracket, so the call stays open to its `)`.
    closes = [
        "def pick(x):",
        "    if x:",
        "        return foo(  # )",
        "            x,",
        "        )",
        "    return 0",
    ]
    assert lines_with_no_test(tmp_path, closes, {1: 1, 2: 1, 3: 0, 6: 1}) == [3, 4, 5]


def test_rev_002_line_that_starts_with_a_star_closes_its_bracket(tmp_path: Path) -> None:
    # REV-002, EX-064 and DEC-122 (review of M35): `**kwargs)` is code, so its `)` closes the call,
    # and `else:` is not a part of the call.
    text = [
        "def pick(a, kwargs):",
        "    if a:",
        "        return call(a,",
        "            **kwargs)",
        "    else:",
        "        return 0",
    ]
    given = lines_with_no_test(tmp_path, text, {1: 1, 2: 1, 3: 0, 6: 1})
    assert 3 in given, given
    assert 5 not in given, given


def test_rev_002_changed_line_of_a_string_on_more_than_one_line_has_no_test(
    tmp_path: Path,
) -> None:
    # REV-002, EX-064 and DEC-122 (review of M35): a line of a string on more than one line is a
    # part of the statement of the listed line, as a line in an open bracket is. The `(` in the
    # string opens no bracket, so `else:` after the string is not a part of the statement.
    double = [
        "def query(x):",
        "    if x:",
        '        text = """',
        "        select (a",
        "        from b",
        '        """',
        "    else:",
        '        text = ""',
        "    return text",
    ]
    single = [line.replace('"""', "'''") for line in double]
    assert single != double
    for text in (double, single):
        assert lines_with_no_test(tmp_path, text, {1: 1, 2: 1, 3: 0, 8: 1, 9: 1}) == [3, 4, 5, 6]
        assert lines_with_no_test(tmp_path, text, {1: 1, 2: 1, 3: 1, 8: 1, 9: 1}) == []


def test_rev_002_backslash_at_the_end_of_a_comment_joins_no_line(tmp_path: Path) -> None:
    # REV-002, EX-064 and DEC-122 (review of M35): only a `\` at the end of the code joins the next
    # line. Text 1: the `\` ends the comment, so `else:` is not a part of line 3.
    comment = [
        "def load_all(x):",
        "    if x:",
        "        y = load()  # C:\\data\\",
        "    else:",
        "        y = 0",
        "    return y",
    ]
    assert lines_with_no_test(tmp_path, comment, {1: 1, 2: 1, 3: 0, 5: 1, 6: 1}) == [3]
    # Text 2: the `\` ends the code, so `load()` is a part of line 3.
    code = [
        "def load_all(x):",
        "    if x:",
        "        y = load() + \\",
        "            load()",
        "    else:",
        "        y = 0",
        "    return y",
    ]
    assert lines_with_no_test(tmp_path, code, {1: 1, 2: 1, 3: 0, 6: 1, 7: 1}) == [3, 4]


def test_rev_002_bracket_after_a_quote_with_no_closing_quote_counts(tmp_path: Path) -> None:
    # REV-002, EX-064, DEC-127 and the plan of M36 (last review of M35): a `"` or a `'` with no
    # closing quote on its line, on a line that does not end with `\`, opens no string. It is a
    # usual character, and the brackets, the `#` and the quotes after it count. Nothing compiles
    # the texts: in the code of texts 1, 2, 4 and 5, a `'` is not always a string sign.
    # Text 1: the `(` after the quote opens the call, so `y,` and `);` are a part of line 3.
    opens = [
        "fn pick(x: i32, y: i32) -> i32 {",
        "    if x > 0 {",
        "        return g::<'a>(",
        "            y,",
        "        );",
        "    }",
        "    0",
        "}",
    ]
    assert lines_with_no_test(tmp_path, opens, {1: 1, 2: 1, 3: 0, 7: 1}) == [3, 4, 5]
    # Text 2: the `)` after the quote closes the call, so `} else {` is not a part of line 3.
    closes = [
        "fn pick(x: i32) -> i32 {",
        "    if x > 0 {",
        "        y = keep(g::<'a>(x));",
        "    } else {",
        "        y = 0;",
        "    }",
        "    y",
        "}",
    ]
    assert lines_with_no_test(tmp_path, closes, {1: 1, 2: 1, 3: 0, 5: 1, 7: 1}) == [3]
    # Text 3: the case of DEC-122(1), which stays. The line ends with `\`, so the string stays open
    # on the next line, and its `(` opens no bracket: `c"` is a part of line 3, and `else:` is not.
    joined = [
        "def text(x):",
        "    if x:",
        '        y = "a (b \\',
        'c"',
        "    else:",
        '        y = ""',
        "    return y",
    ]
    assert lines_with_no_test(tmp_path, joined, {1: 1, 2: 1, 3: 0, 6: 1, 7: 1}) == [3, 4]
    # Text 4 (DEC-127): the `#` after the quote counts, so `# )` is a comment and its `)` closes no
    # bracket. The `(` keeps the call open, so `y,` and `);` are a part of line 3.
    comment = [
        "fn pick(x: i32, y: i32) -> i32 {",
        "    if x > 0 {",
        "        return f::<'a>(  # )",
        "            y,",
        "        );",
        "    }",
        "    0",
        "}",
    ]
    assert lines_with_no_test(tmp_path, comment, {1: 1, 2: 1, 3: 0, 7: 1}) == [3, 4, 5]
    # Text 5 (DEC-127): the later `"` after the quote opens a real string, so its `(` opens no
    # bracket. The call closes on its line, so `} else {` is not a part of line 3.
    string = [
        "fn pick(x: i32) -> i32 {",
        "    if x > 0 {",
        '        y = keep(g::<\'a>(x, "("));',
        "    } else {",
        "        y = 0;",
        "    }",
        "    y",
        "}",
    ]
    assert lines_with_no_test(tmp_path, string, {1: 1, 2: 1, 3: 0, 5: 1, 7: 1}) == [3]


def test_rev_003_version_faults_hold_only_the_valid_finding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-065 and DEC-115(5): each review session reports a finding that says only "not elegant"
    # and a valid finding of CALC-001. `version_faults` gives only the valid one: a fault with the
    # source `review`, the kind `behavior`, the requirement CALC-001 and the module of M1. No
    # fault holds the finding "not elegant".
    made, package = make_version(tmp_path, monkeypatch, [TOTAL_MILESTONE], FINDINGS)
    faults = version_faults(made.root, package)
    assert len(made.sessions("review")) == 2, made.sessions("review")
    reviewed = [fault for fault in faults if fault.source == "review"]
    assert reviewed != [], faults
    assert {(fault.kind, fault.requirement) for fault in reviewed} == {("behavior", "CALC-001")}
    assert "src/total.py" in {fault.module for fault in reviewed}, reviewed
    assert [fault for fault in faults if "elegant" in fault.text] == [], faults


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
    # makes it short. The mutant of `DELAY = 0` makes the test command wait 300 seconds, and the
    # time limit of one mutant (`mutants.TIME_LIMIT`) is 600 seconds: only the time limit of the
    # mutants stops it. The bound of 150 seconds leaves time for the other mutants and the reviews
    # on a slow machine. The log has `not run` for this mutant, and the run continues: the reviews
    # of M1 and of the version start.
    made, package = make_version(tmp_path, monkeypatch, [SLOWER_MILESTONE], {})
    assert version_checks.MUTANTS_TIME == 1800
    assert mutants.TIME_LIMIT > 300
    monkeypatch.setattr(version_checks, "MUTANTS_TIME", 0.5)
    began = time.monotonic()
    faults = version_faults(made.root, package)
    assert time.monotonic() - began < 150, "the time limit did not stop the mutants"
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


def test_rev_002_mutant_stopped_by_its_own_time_limit_is_not_a_survivor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # REV-002, EX-064 and DEC-119: a run of a mutant that timed out never gives `survived`. With
    # one character a command, `tests/test_calc.py` and `tests/test_slow.py` run in two commands.
    # The command of `tests/test_calc.py` passes on the mutant of `DELAY = 0`, and the mutant makes
    # the command of `tests/test_slow.py` wait 30 seconds, so the time limit of one mutant
    # (`mutants.TIME_LIMIT`, made 5 seconds) stops it. Far more than that limit of `MUTANTS_TIME`
    # is left, so the time limit of the mutants did not stop it. No case kills the mutant, so it
    # has no record `mutant` and is in no review prompt, and the two review sessions start.
    made, package = make_version(tmp_path, monkeypatch, [SLOW_MILESTONE], {})
    assert version_checks.MUTANTS_TIME == 1800
    monkeypatch.setattr(check, "COMMAND_CHARACTERS", 1)
    monkeypatch.setattr(mutants, "TIME_LIMIT", 5.0)
    faults = version_faults(made.root, package)
    assert isinstance(faults, list)
    records = read(made.root, "mutant")
    delay = [
        record
        for record in records
        if record["file"] == "src/slow.py" and int(record["line"]) == DELAY_LINE
    ]
    assert delay == [], f"the mutant stopped by its own time limit has a record\n{records}"
    prompts = [review["prompt"] for review in made.sessions("review")]
    assert len(prompts) == 2, "the two reviews did not start"
    assert [prompt for prompt in prompts if "DELAY = 1" in prompt] == [], prompts


# --- USE-001: the use of the installed software (M21) ---------------------------------------------

# The five acceptance examples of the version of EX-068: the ID, the requirement, the situation and
# the expected result. Each situation is different, so a test can find each one in a prompt.
USE_EXAMPLES = (
    ("EX-001", "CALC-001", "The numbers 1 and 3", "4"),
    ("EX-002", "CALC-002", "The numbers 2 and 6", "4"),
    ("EX-003", "CALC-003", "The numbers 2 and 3", "6"),
    ("EX-004", "CALC-004", "The numbers 9 and 1", "8"),
    ("EX-005", "CALC-001", "The numbers 5 and 7", "12"),
)
EXAMPLES_HEADING = "## 7. Acceptance examples"
USE_SPEC = (
    LANE_SPEC.split(EXAMPLES_HEADING)[0]
    + f"{EXAMPLES_HEADING}\n\n"
    + "| ID | Requirement IDs | Situation and input | Expected result |\n"
    + "| --- | --- | --- | --- |\n"
    + "".join(f"| {' | '.join(example)} |\n" for example in USE_EXAMPLES)
)
# The servers of the screens (plan of M21): the session gets them from `.mcp.json`.
MCP = '{"mcpServers": {"screens": {"command": "screens-server", "args": []}}}\n'
REAL = "SAMPLE_REAL"  # the setting of the row `real-services`: with it, the app uses the service
ABSENT_REAL = "| real-services | not applicable: the sample has no such tool |  |  |\n"
INSTALLED = {"app/main.txt", "app/config.txt", "app/data/greeting.txt"}  # the files of FULL


def with_real_services(design: str) -> str:
    """Give the design with the setting of the real services in the row `real-services`."""
    assert ABSENT_REAL in design
    return design.replace(ABSENT_REAL, f"| real-services | {REAL}=1 |  |  |\n")


def names_folder(prompt: str, folder: str) -> bool:
    """Tell if the prompt names the folder, with `\\` or `/`, and on Windows with no case."""
    forms = {str(Path(folder)), Path(folder).as_posix()}
    forms |= {str(Path(folder).resolve()), Path(folder).resolve().as_posix()}
    if WINDOWS:
        return any(form.lower() in prompt.lower() for form in forms)
    return any(form in prompt for form in forms)


def test_use_001_use_session_gets_the_installed_package_and_the_examples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-068: a version with five acceptance examples. After the last milestone, the version checks
    # start one session of the role `use` (point 45, DEC-130). It gets the folder of the installed
    # package: SHERPA_PACKAGE names it, its prompt names it, and the folder holds the installed
    # files of the app when the session starts, outside the project. Its prompt has each of the five
    # examples. It gets the settings with the fakes (DEC-130, DEC-111(3), DEC-112(4)): the runner
    # has the setting of the row `real-services` (SAMPLE_REAL=1), and the session gets it with an
    # empty value, while the environment of the runner keeps it. The software that it uses also
    # starts with the fakes: each start of the package gets the setting with an empty value
    # (DEC-109, DEC-134). It uses the servers of `.mcp.json` for the screens.
    monkeypatch.setenv(REAL, "1")
    monkeypatch.setenv("FAKE_CLAUDE_WATCH", REAL)
    made, package = make_version(
        tmp_path,
        monkeypatch,
        [TOTAL_MILESTONE],
        {},
        edit=with_real_services,
        spec=USE_SPEC,
        files={".mcp.json": MCP},
    )
    log = tmp_path / "package.log.d"
    starts = len(calls(log, "start"))
    faults = version_faults(made.root, package)
    assert isinstance(faults, list)
    check_starts_with_fakes(log, starts)
    uses = made.sessions("use")
    assert len(uses) == 1, uses
    session, prompt = uses[0], uses[0]["prompt"]
    check_installed_folder(session, made.root)
    missing = [
        (example, situation)
        for example, _, situation, _ in USE_EXAMPLES
        if example not in prompt or situation not in prompt
    ]
    assert missing == [], prompt
    check_use_settings(session)


def test_use_001_use_session_gets_the_install_of_the_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-115(6), DEC-116(1) and DEC-130: the runner installs the package one time with
    # `installed(root, package)`, sets SHERPA_PACKAGE to its folder, and calls `version_faults` in
    # that block. The session `use` gets that install: the package does not install or start a
    # second time, and SHERPA_PACKAGE of the session names the folder of the runner.
    made, package = make_version(tmp_path, monkeypatch, [TOTAL_MILESTONE], {}, spec=USE_SPEC)
    log = tmp_path / "package.log.d"
    installs, starts = len(calls(log, "install")), len(calls(log, "start"))
    with installed(made.root, package) as folder:
        monkeypatch.setenv("SHERPA_PACKAGE", str(folder))
        faults = version_faults(made.root, package)
    assert isinstance(faults, list)
    assert len(calls(log, "install")) - installs == 1, calls(log, "install")
    assert len(calls(log, "start")) - starts == 1, calls(log, "start")
    uses = made.sessions("use")
    assert len(uses) == 1, uses
    assert Path(str(uses[0].get("package", ""))).resolve() == folder.resolve(), uses[0]


# M38: the report of the session `use`, in the form of docs/design.md, section 3.4. A finding that
# names nothing ("not elegant"), a finding of CALC-001, a finding of production-level and a gap of
# the spec. Each third part is different, so a test can find it in the text of its fault.
USE_REPORT = (
    "FINDING: not elegant | the screen Total | The screen is not elegant. | Draw it again.\n"
    "FINDING: CALC-001 | the screen Total | The total of 2 and 2 is 5. | Add the two numbers.\n"
    "FINDING: production-level | the screen Total | The app stops when the input is a letter. | "
    "Show a message.\n"
    "FINDING: spec gap | the screen Total | The spec does not say what an empty input gives. | "
    "Add a requirement.\n"
)
# The pair (kind, requirement) of each valid finding of USE_REPORT (DEC-115(5)), with the third
# and the fourth part of that finding. The second part of each one is USE_PLACE.
USE_PLACE = "the screen Total"
USE_FAULTS = {
    ("behavior", "CALC-001"): ("The total of 2 and 2 is 5.", "Add the two numbers."),
    ("quality", ""): ("The app stops when the input is a letter.", "Show a message."),
    ("spec gap", ""): ("The spec does not say what an empty input gives.", "Add a requirement."),
}
BREAK_START = "SAMPLE_BREAK_START"  # with a value, each `start` of tests/sample_package.py fails


def test_use_001_use_session_findings_give_only_the_valid_faults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 45, DEC-130 and DEC-115(5): the session `use` reports four findings. Each valid finding
    # (`is_valid_finding`) gives one fault with the source `use`: the kind `behavior` with the
    # requirement for a requirement ID, `spec gap` for `spec gap`, and else `quality`. The module
    # of each one is "", because the session read no code. The finding that names nothing ("not
    # elegant", EX-065) gives no fault.
    made, package = make_version(
        tmp_path, monkeypatch, [TOTAL_MILESTONE], {"use": [{"report": USE_REPORT}]}, spec=USE_SPEC
    )
    monkeypatch.delenv("SHERPA_PACKAGE", raising=False)
    faults = version_faults(made.root, package)
    assert len(made.sessions("use")) == 1, made.sessions("use")
    used = [fault for fault in faults if fault.source == "use"]
    assert len(used) == 3, faults
    assert {(fault.kind, fault.requirement) for fault in used} == set(USE_FAULTS), used
    assert [fault.module for fault in used] == [""] * 3, used
    for fault in used:
        # The build rule of M38: the text of the fault holds the parts of its finding.
        problem, repair = USE_FAULTS[(fault.kind, fault.requirement)]
        assert problem in fault.text, fault
        assert USE_PLACE in fault.text, fault
        assert repair in fault.text, fault
    assert [fault for fault in faults if "elegant" in fault.text] == [], faults


def test_use_001_package_that_does_not_start_gives_one_tool_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-130 and DEC-134: the package built and started for its proof, and then it does not start
    # for the session `use`: each `start` fails. The version checks give one fault of the kind
    # `tool` with the source `use` and no requirement, and no session `use` starts.
    made, package = make_version(tmp_path, monkeypatch, [TOTAL_MILESTONE], {}, spec=USE_SPEC)
    monkeypatch.setenv(BREAK_START, "1")
    monkeypatch.delenv("SHERPA_PACKAGE", raising=False)
    faults = version_faults(made.root, package)
    used = [fault for fault in faults if fault.source == "use"]
    assert len(used) == 1, faults
    assert (used[0].kind, used[0].requirement) == ("tool", ""), used[0]
    assert "the app cannot start" in used[0].text, used[0]
    assert made.sessions("use") == []


def check_starts_with_fakes(log: Path, before: int) -> None:
    """The package started one or more times after the first `before` starts of the log, and each
    new start got the setting of the row `real-services` with an empty value (DEC-109, DEC-134)."""
    started = calls(log, "start")[before:]
    assert started, "the version checks did not start the package"
    real = [call.get("real", "missing") for call in started]
    assert real == [""] * len(started), started


def check_use_settings(session: dict[str, Any]) -> None:
    """The session got the setting of the real services with an empty value, the runner kept its
    value, and the session got the servers of `.mcp.json` with `--mcp-config`."""
    assert session["watched"].get(REAL) == "", session["watched"]
    assert os.environ.get(REAL) == "1", "the version checks changed the environment of the runner"
    args = list(session["args"])
    assert "--mcp-config" in args, args
    assert Path(args[args.index("--mcp-config") + 1]).name == ".mcp.json", args


def check_installed_folder(session: dict[str, Any], root: Path) -> None:
    """The session got the folder of the installed package: SHERPA_PACKAGE and its prompt name
    it, it is outside the project, and it held the installed files when the session started."""
    folder = str(session.get("package", ""))
    assert folder, "the session of the role `use` has no SHERPA_PACKAGE"
    installed, top = Path(folder).resolve(), root.resolve()
    assert installed != top
    assert top not in installed.parents, folder
    assert set(session["package_files"]) >= INSTALLED, session["package_files"]
    assert names_folder(session["prompt"], folder), session["prompt"]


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


# --- M40: a finding at a mutant that survived is a missing test (FIX-004) ------------------------

RETURN_LINE = 8  # the line `    return a + b` of SURVIVOR_CODE: TOTAL_TEST kills its mutants
EQUAL_TEXT = "two equal numbers"  # the fault of the finding at the mutant of IF_LINE
LARGE_TEXT = "two large numbers"  # the fault of the finding at RETURN_LINE, which has no survivor
WRONG_TEXT = "The total of 2 and 2 is 5."  # the fault of the finding with no `Missing test`
QUALITY_TEXT = "two numbers in the other order"  # the fault of the finding of a quality word
# The report of a review: three findings of CALC-001 and one of `tested` (docs/design.md, section
# 3.4). The first is at the mutant of IF_LINE that survives, and its fault starts with
# `Missing test:`. The second also starts with `Missing test:`, but no mutant of its line survives.
# The third is at the mutant that survives, but its fault is a behavior. The fourth is at the mutant
# that survives and starts with `Missing test:`, but its first part is a quality word, not a
# requirement ID (DEC-147(1)).
MISSING_REPORT = (
    f"FINDING: CALC-001 | src/total.py:{IF_LINE} | Missing test: no test gives the total of "
    f"{EQUAL_TEXT}. | Add a test of the numbers 2 and 2.\n"
    f"FINDING: CALC-001 | src/total.py:{RETURN_LINE} | Missing test: no test gives the total of "
    f"{LARGE_TEXT}. | Add a test of two large numbers.\n"
    f"FINDING: CALC-001 | src/total.py:{IF_LINE} | {WRONG_TEXT} | Add the two numbers.\n"
    f"FINDING: tested | src/total.py:{IF_LINE} | Missing test: no test gives the total of "
    f"{QUALITY_TEXT}. | Add a test of 3 and 1.\n"
)


def test_fix_004_finding_at_a_mutant_that_survived_is_a_missing_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # FIX-004 (EX-072), points 31 and 33, and the rule of M40 (an addition to the kind of a finding
    # and to DEC-139(3)): a valid finding of a review is a `missing test` when these three are
    # true. (1) Its first part is a requirement ID. (2) Its third part starts with the words
    # `missing test`, in any case, after its spaces. (3) Its second part, with no space at its
    # ends, is the `<file>:<line>` of a mutant that survived, as the prompt of this review shows it.
    # Then the fault has the kind `missing test`, the requirement of the first part, and that
    # mutant in its field `mutant`. Its text, its source and its module are as they are now. Each
    # other finding gives the fault that it gives now.
    # The mutant `a != b` of IF_LINE survives, and no mutant of RETURN_LINE does. Each review gives
    # the four findings of MISSING_REPORT. The first is a missing test with that mutant. The
    # second names no mutant that survived, and the third does not start with `Missing test`, so
    # each one is a `behavior` with no mutant. The fourth names the mutant and starts with
    # `Missing test`, but its first part `tested` is no requirement ID, so it is a `quality` with
    # no mutant (DEC-147(1)).
    made, package = make_version(
        tmp_path, monkeypatch, [SURVIVOR_MILESTONE], {"review": [{"report": MISSING_REPORT}]}
    )
    faults = version_faults(made.root, package)
    survived = [record["state"] for record in mutants_on(made.root, "src/total.py", IF_LINE)]
    assert "survived" in survived, survived
    returned = [record["state"] for record in mutants_on(made.root, "src/total.py", RETURN_LINE)]
    assert "survived" not in returned, returned
    check_missing_and_behaviors([fault for fault in faults if fault.source == "review"])


def check_missing_and_behaviors(reviewed: Sequence[Fault]) -> None:
    """Each fault of the finding of EQUAL_TEXT is a missing test of CALC-001 with the mutant of
    IF_LINE, each fault of LARGE_TEXT or WRONG_TEXT is a behavior of CALC-001 with no mutant, and
    each fault of QUALITY_TEXT is a quality with no mutant. Each of the four has one fault or
    more."""
    equal = [fault for fault in reviewed if EQUAL_TEXT in fault.text]
    assert equal != [], reviewed
    for fault in equal:
        assert (fault.kind, fault.requirement) == ("missing test", "CALC-001"), fault
        assert fault.mutant is not None, fault
        assert (fault.mutant.file, fault.mutant.line) == ("src/total.py", IF_LINE), fault
        assert MUTANT_TEXT in fault.mutant.new, fault
    for text in (LARGE_TEXT, WRONG_TEXT):
        found = [fault for fault in reviewed if text in fault.text]
        assert found != [], (text, reviewed)
        for fault in found:
            assert (fault.kind, fault.requirement) == ("behavior", "CALC-001"), fault
            assert fault.mutant is None, fault
    quality = [fault for fault in reviewed if QUALITY_TEXT in fault.text]
    assert quality != [], reviewed
    for fault in quality:
        assert fault.kind == "quality", fault
        assert fault.mutant is None, fault


# M40 with lines that move: the second milestone adds two comment lines at the top of `src/total.py`
# (it also builds the product, its own module). So the line `if a == b:` is IF_LINE in the commit of
# M1 and SHIFTED_IF_LINE in HEAD, where the mutants run. The review of M1 shows the mutant at
# IF_LINE, the review of the version at SHIFTED_IF_LINE, and the review of M2 does not show it: the
# line is not a line of M2 (DEC-118(1), DEC-147(3)).
SHIFT = "# The total of two whole numbers.\n# The order of the numbers does not change it.\n"
SHIFTED_CODE = SURVIVOR_CODE.replace('"""The total."""\n', '"""The total."""\n' + SHIFT, 1)
SHIFTED_IF_LINE = IF_LINE + 2
SHIFT_MILESTONE: Milestone = (
    "Product",
    "CALC-003",
    {"src/product.py": PRODUCT_CODE, PRODUCT_FILE: PRODUCT_TEST, "src/total.py": SHIFTED_CODE},
)
MILESTONE_KEY = f"src/total.py:{IF_LINE}"  # in the prompt of the review of M1 only
VERSION_KEY = f"src/total.py:{SHIFTED_IF_LINE}"  # in the prompt of the review of the version only


def shift_report(review: str) -> str:
    """Give the report of a review: two findings `Missing test` of CALC-001, at IF_LINE and at
    SHIFTED_IF_LINE. The text of each one ends with `(<review> <line>)`, so a test finds it."""
    return "".join(
        f"FINDING: CALC-001 | src/total.py:{line} | Missing test: no test gives the total of "
        f"{EQUAL_TEXT} ({review} {line}). | Add a test of the numbers 2 and 2.\n"
        for line in (IF_LINE, SHIFTED_IF_LINE)
    )


# For each review and each line of a finding: True when the finding is a missing test.
SHIFT_KINDS = {
    ("milestone", IF_LINE): True,
    ("milestone", SHIFTED_IF_LINE): False,
    ("version", SHIFTED_IF_LINE): True,
    ("version", IF_LINE): False,
    ("other", IF_LINE): False,
    ("other", SHIFTED_IF_LINE): False,
}


def test_fix_004_missing_test_is_matched_at_the_line_that_the_review_shows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-147(3): the place of the finding is matched with the `<file>:<line>` of the mutant as the
    # prompt of this review shows it (`shown_line`), not with the line of the mutant in HEAD. M1
    # writes SURVIVOR_CODE, and M2 moves its lines down by two. The mutant `a != b` survives on
    # SHIFTED_IF_LINE of HEAD. Each review reports a `Missing test` at IF_LINE and one at
    # SHIFTED_IF_LINE. The review of M1 shows the mutant at IF_LINE: only its finding there is a
    # missing test, and its finding at the line of HEAD is a behavior. The review of the version
    # shows it at SHIFTED_IF_LINE. The review of M2 does not show it (shown line 0), so its two
    # findings are behaviors. Each missing test has the mutant, with its line in HEAD.
    steps = {
        "review": [
            {"when": MILESTONE_KEY, "report": shift_report("milestone")},
            {"when": VERSION_KEY, "report": shift_report("version")},
            {"report": shift_report("other")},
        ]
    }
    made, package = make_version(
        tmp_path, monkeypatch, [SURVIVOR_MILESTONE, SHIFT_MILESTONE], steps
    )
    faults = version_faults(made.root, package)
    survived = [r["state"] for r in mutants_on(made.root, "src/total.py", SHIFTED_IF_LINE)]
    assert "survived" in survived, survived
    old = [r["state"] for r in mutants_on(made.root, "src/total.py", IF_LINE)]
    assert "survived" not in old, old
    keys = sorted(str(review.get("key", "")) for review in made.sessions("review"))
    assert keys == sorted(["", MILESTONE_KEY, VERSION_KEY]), keys
    check_shift_faults([fault for fault in faults if fault.source == "review"])


def check_shift_faults(reviewed: Sequence[Fault]) -> None:
    """Each finding of SHIFT_KINDS gives one fault or more. A missing test is of CALC-001, with the
    mutant `a != b` at its line in HEAD. Each other one is a behavior of CALC-001 with no mutant."""
    for (review, line), missing in SHIFT_KINDS.items():
        found = [fault for fault in reviewed if f"({review} {line})" in fault.text]
        assert found != [], (review, line, reviewed)
        for fault in found:
            if not missing:
                assert (fault.kind, fault.requirement) == ("behavior", "CALC-001"), fault
                assert fault.mutant is None, fault
                continue
            assert (fault.kind, fault.requirement) == ("missing test", "CALC-001"), fault
            assert fault.mutant is not None, fault
            assert (fault.mutant.file, fault.mutant.line) == ("src/total.py", SHIFTED_IF_LINE)
            assert MUTANT_TEXT in fault.mutant.new, fault
