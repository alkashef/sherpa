"""The two lanes: one milestone from its tests to its merge (M16), and the run of a plan (M17).

M17: LANE-006 (EX-053) and LANE-007 (EX-054), points 20, 23 and 35, DEC-089(4) and DEC-097. A test
calls `lanes.run_milestones` on a sample project: the test lane and the build lane build each
milestone of its plan. A step of the fake can write a mark at its start, or wait for a mark, so the
order of two sessions in two lanes is the same in each run of the test.

LANE-001 to LANE-005 (EX-048 to EX-052), points 18, 23, 24, 25 and 35, DEC-004, DEC-023, DEC-088,
DEC-089, DEC-092, DEC-095 (a test session that did not finish gives no change) and DEC-096 (M34: a
milestone that stays again with the same reason adds no commit to the version). A sample
project of tests/helpers.py (`make_lane_project`) is a real git repository with the shipped
scripts, a spec of the version `v1`, a plan of two milestones, and a `unit` command that runs
tests/sample_runner.py. Its branch `version/v1` comes from `start_version`.

A test gives `build_milestone` the change of a test session (`ChangedTests`), as the test lane does.
The fake `claude` plays each session in the state `session-steps`: the n-th session of a role does
the n-th step of that role, and logs the files of its folder at its start. The new tests of a
change fail before the build because their module is missing, as the check of new tests needs.
"""

import json
import os
import re
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import check
import pytest
from helpers import (
    CALC,
    FAKE_CLAUDE,
    CheckProject,
    lane_plan,
    make_lane_project,
    path_without_real_tools,
    shim,
    without_error,
)

from sherpa import lanes
from sherpa.documents import Milestone, milestones, table
from sherpa.lanes import build_milestone, gate
from sherpa.new_tests import ChangedTests
from sherpa.records import read
from sherpa.repository import start_milestone, start_version

RUN = "run-m16"
VERSION = "version/v1"  # docs/design.md, section 3.6, with the name of the spec (DEC-088)
PENDING = Path(".claude/pending-tests")  # the tests that wait for the next run (DEC-088)
CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
FRESH = {"--resume", "-r", "--continue", "-c"}  # the options of `claude` that go on with a session
ID = re.compile(r"\b[A-Z]+-\d{3}\b")
ONE_REF = "CALC-001, EX-001"
TWO_REFS = "CALC-001, CALC-002, EX-001, EX-002"
THREE_REFS = "CALC-001, CALC-002, CALC-004, EX-001, EX-002, EX-004"
TOTAL_FILE = "tests/test_calc_001.py"
AVERAGE_FILE = "tests/test_calc_002.py"
DIFFERENCE_FILE = "tests/test_calc_004.py"
SHARED_FILE = "tests/test_total.py"  # the usual form: one test file for the module of M1
MOVING_FILE = "tests/test_numbers.py"  # one test file for the two requirements that move
FAKE_FILE = "tests/fake_store.py"  # a fake: a test file with no test in it
TOTAL_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    "    assert total(1, 3) == 4\n"
)
WRONG_TEST = TOTAL_TEST.replace("== 4", "== 5")  # EX-052: the test expects 5, the spec says 4
AVERAGE_TEST = (
    "from average import average\n\n\n"
    "def test_calc_002_average_of_two_numbers() -> None:\n"
    "    # EX-002: the numbers 1 and 3 give 2.\n"
    "    assert average(1, 3) == 2\n"
)
SHARED_TEST = (  # the tests of CALC-001 and of CALC-002 in one file
    "from average import average\n"
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    "    assert total(1, 3) == 4\n\n\n"
    "def test_calc_002_average_of_two_numbers() -> None:\n"
    "    # EX-002: the numbers 1 and 3 give 2.\n"
    "    assert average(1, 3) == 2\n"
)
DIFFERENCE_TEST = (
    "from difference import difference\n\n\n"
    "def test_calc_004_difference_of_two_numbers() -> None:\n"
    "    # EX-004: the numbers 3 and 1 give 2.\n"
    "    assert difference(3, 1) == 2\n"
)
MOVING_TEST = (  # the tests of CALC-002 and of CALC-004 in one file
    "from average import average\n"
    "from difference import difference\n\n\n"
    "def test_calc_002_average_of_two_numbers() -> None:\n"
    "    # EX-002: the numbers 1 and 3 give 2.\n"
    "    assert average(1, 3) == 2\n\n\n"
    "def test_calc_004_difference_of_two_numbers() -> None:\n"
    "    # EX-004: the numbers 3 and 1 give 2.\n"
    "    assert difference(3, 1) == 2\n"
)
SKIPPED_TEST = (
    "import unittest\n\n"
    "from average import average\n\n\n"
    "def test_calc_002_average_of_two_numbers() -> None:\n"
    "    # EX-002: the numbers 1 and 3 give 2.\n"
    '    raise unittest.SkipTest("not now")\n'
)
COMMENT_TEST = (  # CALC-002 is in the text only, not in the name of the test or of its file
    "from average import average\n\n\n"
    "def test_average_of_two_numbers() -> None:\n"
    "    # CALC-002 and EX-002: the numbers 1 and 3 give 2.\n"
    "    assert average(1, 3) == 2\n"
)
FAKE_STORE = (
    '"""A store in memory, in place of the store of a service."""\n\n\n'
    "class FakeStore:\n"
    '    """Keep the numbers in memory."""\n\n'
    "    def numbers(self) -> list[int]:\n"
    '        """Give the numbers."""\n'
    "        return [1, 3]\n"
)
TOTAL_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers."""\n'
    "    return a + b\n"
)
WRONG_CODE = TOTAL_CODE.replace("a + b", "a - b")
AVERAGE_CODE = (
    '"""The average."""\n\n\n'
    "def average(a: int, b: int) -> int:\n"
    '    """Give the average of the two numbers."""\n'
    "    return (a + b) // 2\n"
)
LEFTOVER = "def broken(:\n"  # a file of the code that does not compile
TESTFAULT = (
    "TESTFAULT: tests/test_calc_001.py::test_calc_001_total_of_two_numbers | CALC-001 | "
    "EX-001 of the spec gives 4, and the test expects 5"
)
CANNOT = "CANNOT: CALC-002 | the library of the average does not install"
TWO_CANNOT = f"{CANNOT}\nCANNOT: CALC-004 | the library of the difference does not install"
BROKEN_TEST = TOTAL_TEST.replace("== 4", "== = 4")  # EX-044: a new test with a syntax error
HALF_FILE = "tests/test_calc_001_half.py"  # a new file of a test session that did not finish
HALF_TEST = (  # the start of a test, with no body: the session ended before the end of the file
    "from total import total\n\n\ndef test_calc_001_total_of_one_and_three() -> None:\n"
)
STOPPED = "The work stops here."  # the report of a session that ends with the exit code 1
Step = dict[str, Any]
# M17: the product of M2 in the plan of `lane_plan`, and its test.
PRODUCT_FILE = "tests/test_calc_003.py"
PRODUCT_TEST = (
    "from product import product\n\n\n"
    "def test_calc_003_product_of_two_numbers() -> None:\n"
    "    # EX-003: the numbers 2 and 3 give 6.\n"
    "    assert product(2, 3) == 6\n"
)
PRODUCT_CODE = (
    '"""The product."""\n\n\n'
    "def product(a: int, b: int) -> int:\n"
    '    """Give the product of the two numbers."""\n'
    "    return a * b\n"
)
M2_TESTS = "m2-tests.mark"  # the file that the test session of M2 writes at its start
# One test file of M1 and M2 (M17). The test session of M1 writes the test of CALC-001 with a wrong
# value (EX-052). The test session of M2 adds a message to the line of that test, and adds its own
# test. The test session that decides on the fault of the test of M1 corrects the same line.
NUMBERS_FILE = "tests/test_numbers.py"
NUMBERS_OF_M1 = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    "    assert total(1, 3) == 5\n"
)
NUMBERS_OF_M2 = (
    "from product import product\n"
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    '    assert total(1, 3) == 5, "the total of EX-001"\n\n\n'
    "def test_calc_003_product_of_two_numbers() -> None:\n"
    "    # EX-003: the numbers 2 and 3 give 6.\n"
    '    assert product(2, 3) == 6, "the product of EX-003"\n'
)
NUMBERS_DECIDED = NUMBERS_OF_M1.replace("== 5", "== 4")
NUMBERS_JOINED = (
    "from product import product\n"
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    "    assert total(1, 3) == 4\n\n\n"
    "def test_calc_003_product_of_two_numbers() -> None:\n"
    "    # EX-003: the numbers 2 and 3 give 6.\n"
    "    assert product(2, 3) == 6\n"
)
NUMBERS_TESTFAULT = (
    "TESTFAULT: tests/test_numbers.py::test_calc_001_total_of_two_numbers | CALC-001 | "
    "EX-001 of the spec gives 4, and the test expects 5"
)
# EX-054: M2 depends on CALC-001 of M1, and M3 depends on nothing.
THREE_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Total | Total | sonnet | high | no | open |
| **M2** Average | Average | sonnet | high | no | open |
| **M3** Product | Product | sonnet | high | no | open |

## Milestones

### M1 — Total

- **Refs:** CALC-001, EX-001
- **Module:** `src/total.py`
- **Depends on:** none
- **Build:** Add the total of two numbers.

### M2 — Average

- **Refs:** CALC-002, EX-002
- **Module:** `src/average.py`
- **Depends on:** CALC-001
- **Build:** Add the average of two numbers.

### M3 — Product

- **Refs:** CALC-003, EX-003
- **Module:** `src/product.py`
- **Depends on:** none
- **Build:** Add the product of two numbers.
"""


def only[T](items: Iterable[T], what: str) -> T:
    """Return the one item, or fail with an AssertionError that says what is not there once.

    A missing behavior gives a wrong count, so the test fails on an assertion, not on an unpack.
    """
    found = list(items)
    assert len(found) == 1, f"{len(found)} {what}, not one: {found}"
    return found[0]


@dataclass
class Lane:
    """A sample project of the build lane, and the folder where the fake `claude` logs."""

    project: CheckProject
    logs: Path

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.project.root

    def sessions(self, role: str | None = None) -> list[dict[str, Any]]:
        """Return the record of each session of this role, or of each role with None, in order."""
        path = self.logs / "claude-sessions.jsonl"
        if not path.is_file():
            return []
        records = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
        return [record for record in records if role is None or record.get("role") == role]

    def session_commits(self) -> list[str]:
        """Return each commit that a session made, in order."""
        path = self.logs / "claude-commits.txt"
        return path.read_text("utf-8").split() if path.is_file() else []

    def in_version(self, name: str) -> str | None:
        """Return the text of a file in the branch of the version, or None if it is not there."""
        done = self.project.git_run("show", f"{VERSION}:{name}")
        return done.stdout if done.returncode == 0 else None

    def version_docs(self, folder: Path) -> Path:
        """Write the plan of the branch of the version into folder/docs, and return the folder."""
        text = self.in_version("docs/plan.md")
        assert text is not None, "the version has no plan"
        (folder / "docs").mkdir(parents=True)
        (folder / "docs" / "plan.md").write_text(text, encoding="utf-8")
        return folder

    def pending(self, number: int, name: str) -> bytes | None:
        """Return the bytes of a test that waits for the next run in milestone `number`, or None."""
        path = self.root / PENDING / f"M{number}" / name
        return path.read_bytes() if path.is_file() else None

    def waiting(self, number: int) -> set[str]:
        """Return the path of each test that waits for the next run in milestone `number`."""
        folder = self.root / PENDING / f"M{number}"
        return {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}

    def unit_runs(self) -> int:
        """Return how many times the `unit` command ran: tests/sample_runner.py logs each run."""
        return len(list((self.root.parent / "runner.log.d").glob("*.json")))


def path_without_claude() -> list[str]:
    """Return the PATH folders, minus each one that holds a real `claude`, `gh` or `conda`."""
    return [
        folder
        for folder in path_without_real_tools()
        if not any((Path(folder) / name).exists() for name in CLAUDE_NAMES)
    ]


def lane_variables(project: CheckProject, tmp_path: Path) -> dict[str, str]:
    """Give the variables of a test: the fake `claude` first on the PATH, git, the run, the temp.

    The temporary folder of the system (for the folder of a test session) is below tmp_path.
    """
    folders = [str(tmp_path / "bin"), str(Path(sys.executable).parent), *path_without_claude()]
    temp = str(tmp_path / "temp")
    return {
        "PATH": os.pathsep.join(folders),
        "GIT_CONFIG_GLOBAL": project.env["GIT_CONFIG_GLOBAL"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "FAKE_CLAUDE_LOG": str(tmp_path / "fake" / "claude.log"),
        "FAKE_CLAUDE_STATE": "session-steps",
        "SHERPA_RUN": RUN,
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMP": temp,
        "TEMP": temp,
        "TMPDIR": temp,
    }


def make_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refs: str = ONE_REF, plan: str = ""
) -> Lane:
    """Make a sample project with M1 of these refs, its branch of the version, and the fakes.

    `plan` is the text of the plan in place of the plan of the sample project.
    """
    project = make_lane_project(tmp_path, refs, plan)
    shim(tmp_path / "bin", "claude", FAKE_CLAUDE)
    (tmp_path / "fake").mkdir()
    (tmp_path / "temp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "temp"))
    for name, value in lane_variables(project, tmp_path).items():
        monkeypatch.setenv(name, value)
    start_version(project.root)
    return Lane(project, tmp_path / "fake")


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Lane:
    """A sample project whose M1 holds CALC-001 and EX-001, with its branch of the version."""
    return make_lane(tmp_path, monkeypatch)


def step(changes: dict[str, str | None], report: str = "Done.", code: int = 0) -> Step:
    """Give one step of a fake session: the files that it changes, its report, its exit code."""
    return {"changes": changes, "report": report, "code": code}


def use_steps(
    monkeypatch: pytest.MonkeyPatch, build: list[Step], test: list[Step] | None = None
) -> None:
    """Give the steps of the build sessions and of the test sessions to the fake `claude`."""
    monkeypatch.setenv("FAKE_CLAUDE_STEPS", json.dumps({"build": build, "test": test or []}))


def change_of(lane: Lane, texts: dict[str, str]) -> ChangedTests:
    """Give the change of the test session of M1: these test files, on the branch of the version."""
    files: dict[str, bytes | None] = {name: text.encode("utf-8") for name, text in texts.items()}
    return ChangedTests(milestone=1, base=lane.project.git("rev-parse", VERSION), files=files)


def milestone(lane: Lane, number: int) -> Milestone:
    """Give the milestone of the plan of the project with this number."""
    found = [each for each in milestones(lane.root) if each.id == number]
    return only(found, f"milestones M{number} in the plan")


def write_lf(root: Path, name: str, text: str) -> None:
    """Write a file of the project with LF line ends."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def test_lane_001_passed_milestone_is_in_the_version_and_not_in_the_plan(
    lane: Lane, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # EX-048: M1 passes its gate. The version has M1, its code and its tests, and the plan of the
    # version does not have M1. M2 is in that plan as before, and the branch of M1 is gone.
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE})])
    product = milestone(lane, 2)
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert milestones(lane.version_docs(tmp_path / "plan")) == [product]
    assert lane.project.git("branch", "--list", "milestone/*") == ""


def run_trailer(project: CheckProject, commit: str) -> str:
    """Return the value of the trailer `Sherpa-Run` of a commit, or ''."""
    return project.git("log", "-1", "--format=%(trailers:key=Sherpa-Run,valueonly)", commit)


def test_lane_001_session_commit_does_not_reach_the_version(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 18: a session does not commit, and the runner does the git work. Here the build session
    # commits its work with git, as a session that no guard stopped. Its commit is not in the
    # version, and each commit that the version gets has the trailer of the run (section 3.6).
    session = {**step({"src/total.py": TOTAL_CODE}), "commit": "Work of the session"}
    use_steps(monkeypatch, build=[session])
    before = lane.project.git("rev-parse", VERSION)
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    build_milestone(lane.root, milestone(lane, 1), change)

    made = only(lane.session_commits(), "commits of a session")
    assert lane.project.git("log", "-1", "--format=%s", made) == "Work of the session"
    done = lane.project.git_run("merge-base", "--is-ancestor", made, VERSION)
    assert done.returncode == 1, done.stdout + done.stderr
    commits = lane.project.git("rev-list", "--no-merges", f"{before}..{VERSION}").split()
    assert [run_trailer(lane.project, commit) for commit in commits] == [RUN] * len(commits)


def test_lane_002_second_try_starts_from_a_clean_branch(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The first build session leaves a wrong total, a file that does not compile and a change of
    # `src/calc.py`, so the gate fails. The second try is a fresh session on a clean branch of the
    # version: none of that work is there, and the tests of M1 are. It passes, and the version has
    # nothing of the first try.
    first: dict[str, str | None] = {
        "src/total.py": WRONG_CODE,
        "src/leftover.py": LEFTOVER,
        "src/calc.py": f"{CALC}X = 1\n",
    }
    use_steps(monkeypatch, build=[step(first), step({"src/total.py": TOTAL_CODE})])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    builds = lane.sessions("build")
    assert len(builds) == 2, builds
    second = builds[1]
    assert TOTAL_FILE in second["files"]
    assert {"src/total.py", "src/leftover.py"}.isdisjoint(second["files"]), second["files"]
    assert FRESH.isdisjoint(second["args"]), second["args"]
    assert lane.in_version("src/leftover.py") is None
    assert lane.in_version("src/calc.py") == CALC
    assert lane.in_version("src/total.py") == TOTAL_CODE


def check_kept(lane: Lane, folder: Path) -> None:
    """M1 stays in the plan of the version, with a reason and the status `stays`; M2 is there."""
    plan = lane.version_docs(folder)
    reasons = {each.id: each.stays for each in milestones(plan)}
    assert set(reasons) == {1, 2}
    assert reasons[1].strip(), "M1 stays with no reason"
    rows = table(plan, "plan", "Milestones at a glance")
    statuses = {row["Milestone"].split()[0]: row["Status"] for row in rows}
    assert statuses == {"**M1**": "stays", "**M2**": "open"}


@pytest.mark.parametrize("cause", ["session", "gate"])
def test_lane_002_second_failed_try_keeps_the_milestone_with_its_reason(
    cause: str, lane: Lane, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # EX-049: the build session of M1 fails two times. `session`: it ends with an error. `gate`: it
    # ends well, but its code fails the gate. M1 stays in the plan of the version with its reason,
    # and its code and its tests are not in the version. The tests wait for the next run in
    # `.claude/pending-tests/`, which git ignores (DEC-088). No step raises an exception.
    failure = step({"src/total.py": WRONG_CODE}, "The build cannot go on.", int(cause == "session"))
    use_steps(monkeypatch, build=[failure])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert (outcome.state, len(lane.sessions("build"))) == ("failed", 2)
    assert outcome.reason.strip(), "the outcome has no reason"
    assert lane.in_version("src/total.py") is None
    assert lane.in_version(TOTAL_FILE) is None
    check_kept(lane, tmp_path / "plan")
    assert lane.pending(1, TOTAL_FILE) == TOTAL_TEST.encode("utf-8")
    waiting = (PENDING / "M1" / TOTAL_FILE).as_posix()
    assert lane.project.git_run("check-ignore", "-q", waiting).returncode == 0, "git sees it"


def test_lane_002_milestone_that_stays_again_with_the_same_reason_gets_no_stop(
    lane: Lane, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # EX-049 in two runs (M34, DEC-096): each build session writes a wrong total and ends with the
    # exit code 1, so M1 stays in the first run. The second run reads M1 again from the plan, with
    # new tests, and M1 stays again with the same reason. The plan and the helpers do not change,
    # so the version gets no commit, and the run gets no record `stop`. The tests of the second run
    # wait for the next run, and the code of M1 is not in the version.
    use_steps(monkeypatch, build=[step({"src/total.py": WRONG_CODE}, STOPPED, 1)])
    first_change = change_of(lane, {TOTAL_FILE: WRONG_TEST})
    first = without_error(
        lambda: build_milestone(lane.root, milestone(lane, 1), first_change), "the first run"
    )
    kept = lane.project.git("rev-parse", VERSION)
    again = milestone(lane, 1)
    second_change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})
    second = without_error(
        lambda: build_milestone(lane.root, again, second_change), "the second run"
    )

    assert (first.state, second.state) == ("failed", "failed"), (first.reason, second.reason)
    assert second.reason == first.reason
    assert read(lane.root, "stop") == []
    assert lane.project.git("rev-parse", VERSION) == kept
    check_kept(lane, tmp_path / "plan")
    assert lane.pending(1, TOTAL_FILE) == TOTAL_TEST.encode("utf-8")
    assert lane.project.git("branch", "--list", "milestone/*") == ""
    assert lane.in_version("src/total.py") is None


def built_refs(project: CheckProject, before: str) -> list[str]:
    """Return the IDs of the trailers `Sherpa-Refs` of the commits of the version after `before`."""
    commits = project.git("rev-list", "--no-merges", f"{before}..{VERSION}").split()
    form = "--format=%(trailers:key=Sherpa-Refs,valueonly)"
    return ID.findall(" ".join(project.git("log", "-1", form, commit) for commit in commits))


def moved_alone(plan: list[Milestone], requirement: str, example: str) -> Milestone:
    """Give the new milestone of a requirement that moved, with no other requirement or example.

    The table Acceptance examples of the spec gives the example of the requirement (DEC-089(5)).
    """
    found = [each for each in plan if requirement in each.requirements]
    moved = only(found, f"milestones of {requirement} in the plan")
    assert (moved.requirements, moved.examples) == ((requirement,), (example,))
    assert moved.id not in (1, 2)
    return moved


def check_moved(lane: Lane, folder: Path, before: str) -> Milestone:
    """CALC-002 moved alone with EX-002 to a new milestone, and M1 built only CALC-001.

    The new milestone holds CALC-002 and its example EX-002, which the table Acceptance examples
    of the spec gives (DEC-089(5)). M1 left the plan of the version, and M2 is there. The commits
    that the version got after `before` build CALC-001, and name neither CALC-002 nor EX-002
    (`Sherpa-Refs`, DEC-089(2)). Return the new milestone.
    """
    plan = milestones(lane.version_docs(folder))
    moved = moved_alone(plan, "CALC-002", "EX-002")
    assert sorted(each.id for each in plan) == [2, moved.id]
    refs = built_refs(lane.project, before)
    assert "CALC-001" in refs, refs
    assert {"CALC-002", "EX-002"}.isdisjoint(refs), refs
    return moved


def test_lane_003_requirement_that_cannot_be_built_moves_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-050: the library of CALC-002 does not install. The build session builds CALC-001 and
    # reports that it cannot build CALC-002. M1 passes with CALC-001, which is in the version.
    # CALC-002 moves alone, with its example, to a new milestone of the plan, and its test waits for
    # the next run below the number of that milestone (DEC-088). That test is not in the version.
    lane = make_lane(tmp_path, monkeypatch, TWO_REFS)
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE}, CANNOT)])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST, AVERAGE_FILE: AVERAGE_TEST})
    before = lane.project.git("rev-parse", VERSION)

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert lane.in_version(AVERAGE_FILE) is None
    moved = check_moved(lane, tmp_path / "plan", before)
    assert lane.pending(moved.id, AVERAGE_FILE) == AVERAGE_TEST.encode("utf-8")


def test_lane_003_shared_test_file_keeps_the_tests_of_the_other_requirement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-050 in the usual form (review of M16): one test file for the module holds the tests of
    # CALC-001 and of CALC-002. The build session cannot build CALC-002. The file names CALC-001,
    # which stays, so it does not move whole: one test session gets it and puts the tests of
    # CALC-002 in their own file. Only that file waits below the new milestone. M1 passes with the
    # test of CALC-001, which is in the version.
    lane = make_lane(tmp_path, monkeypatch, TWO_REFS)
    split = step({SHARED_FILE: TOTAL_TEST, AVERAGE_FILE: AVERAGE_TEST})
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE}, CANNOT)], test=[split])
    change = change_of(lane, {SHARED_FILE: SHARED_TEST})
    before = lane.project.git("rev-parse", VERSION)

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert (lane.in_version(SHARED_FILE), lane.in_version(AVERAGE_FILE)) == (TOTAL_TEST, None)
    splitter = only(lane.sessions("test"), "test sessions")
    assert SHARED_FILE in splitter["files"], splitter["files"]
    assert "CALC-002" in splitter["prompt"]
    moved = check_moved(lane, tmp_path / "plan", before)
    assert lane.pending(moved.id, AVERAGE_FILE) == AVERAGE_TEST.encode("utf-8")


def check_two_moved(lane: Lane, folder: Path, before: str) -> None:
    """CALC-002 and CALC-004 moved, each one alone to a new milestone with only its own tests.

    M1 left the plan of the version, and M2 is there. The commits that the version got after
    `before` build CALC-001, and name no requirement that moved and no example of one. The tests of
    CALC-002 wait below its new milestone, and the tests of CALC-004 below its own (DEC-088).
    """
    plan = milestones(lane.version_docs(folder))
    average = moved_alone(plan, "CALC-002", "EX-002")
    difference = moved_alone(plan, "CALC-004", "EX-004")
    assert len({2, average.id, difference.id}) == 3
    assert sorted(each.id for each in plan) == sorted([2, average.id, difference.id])
    refs = built_refs(lane.project, before)
    assert "CALC-001" in refs, refs
    assert {"CALC-002", "EX-002", "CALC-004", "EX-004"}.isdisjoint(refs), refs
    assert lane.waiting(average.id) == {MOVING_FILE}
    assert lane.waiting(difference.id) == {DIFFERENCE_FILE}
    assert lane.pending(average.id, MOVING_FILE) == AVERAGE_TEST.encode("utf-8")
    assert lane.pending(difference.id, DIFFERENCE_FILE) == DIFFERENCE_TEST.encode("utf-8")


def test_lane_003_test_file_of_two_requirements_that_move_gives_each_its_own_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-050 with two requirements that move (review of M16): M1 holds CALC-001, CALC-002 and
    # CALC-004, and one test file holds the tests of CALC-002 and of CALC-004. The build session
    # builds CALC-001 and cannot build the other two. The file names two requirements that move, so
    # one test session gets it (DEC-092) and puts the tests of each one in a file of its own: here
    # the tests of CALC-002 stay in the file, and those of CALC-004 go to a new file. Each one
    # moves alone to a new milestone of its own, and only its own tests wait below that milestone.
    # M1 passes with CALC-001, and no test of a requirement that moved is in the version.
    lane = make_lane(tmp_path, monkeypatch, THREE_REFS)
    split = step({MOVING_FILE: AVERAGE_TEST, DIFFERENCE_FILE: DIFFERENCE_TEST})
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE}, TWO_CANNOT)], test=[split])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST, MOVING_FILE: MOVING_TEST})
    before = lane.project.git("rev-parse", VERSION)

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert (lane.in_version(MOVING_FILE), lane.in_version(DIFFERENCE_FILE)) == (None, None)
    splitter = only(lane.sessions("test"), "test sessions")
    assert MOVING_FILE in splitter["files"], splitter["files"]
    assert {"CALC-002", "CALC-004"} <= set(ID.findall(splitter["prompt"])), splitter["prompt"]
    check_two_moved(lane, tmp_path / "plan", before)


# The split session of each case of a file that stays whole: it finishes and changes nothing, or it
# writes the two files of a split and ends with the exit code 1.
SPLITS = {
    "no-change": step({}),
    "failed": step({MOVING_FILE: AVERAGE_TEST, DIFFERENCE_FILE: DIFFERENCE_TEST}, STOPPED, 1),
}


@pytest.mark.parametrize("split", list(SPLITS))
def test_lane_003_test_file_that_stays_whole_waits_below_each_requirement_that_moves(
    split: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-050 (review of M16, DEC-092, DEC-095): M1 holds CALC-001, CALC-002 and CALC-004, and one
    # test file holds the tests of CALC-002 and of CALC-004. The build session builds CALC-001 and
    # cannot build the other two. `no-change`: the split session finishes and changes nothing.
    # `failed`: it ends with the exit code 1, so its files do not count. In each case the file still
    # names the two requirements that move, so it waits whole below the new milestone of each one:
    # the files of each requirement are found before a file leaves the change. M1 passes with
    # CALC-001, and no test of a requirement that moved is in the version.
    lane = make_lane(tmp_path, monkeypatch, THREE_REFS)
    build = step({"src/total.py": TOTAL_CODE}, TWO_CANNOT)
    use_steps(monkeypatch, build=[build], test=[SPLITS[split]])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST, MOVING_FILE: MOVING_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert (lane.in_version(MOVING_FILE), lane.in_version(DIFFERENCE_FILE)) == (None, None)
    plan = milestones(lane.version_docs(tmp_path / "plan"))
    average = moved_alone(plan, "CALC-002", "EX-002")
    difference = moved_alone(plan, "CALC-004", "EX-004")
    assert average.id != difference.id
    for moved in (average, difference):
        assert lane.waiting(moved.id) == {MOVING_FILE}, f"M{moved.id}"
        assert lane.pending(moved.id, MOVING_FILE) == MOVING_TEST.encode("utf-8"), f"M{moved.id}"


# The test file of CALC-002 in each case of the gate, with its text.
GATE_TESTS = {
    "passed": (AVERAGE_FILE, AVERAGE_TEST),
    "skipped": (AVERAGE_FILE, SKIPPED_TEST),
    "comment": ("tests/test_average.py", COMMENT_TEST),
}


@pytest.mark.parametrize("batched", [False, True], ids=["one-command", "batches"])
@pytest.mark.parametrize("case", list(GATE_TESTS))
def test_lane_004_gate_refuses_an_id_with_no_passed_test(
    case: str, batched: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-051 (`skipped`): the test of CALC-002 is skipped. The gate fails, and its reason names
    # CALC-002. `comment`: CALC-002 is in the text of a test that passes, and not in its name
    # (DEC-004), so the gate fails too. `passed`: the test of CALC-002 passes, and the gate passes.
    # In each case, the code is there and the test of CALC-001 passes. `batches` (DEC-023, review
    # of M16): the limit of a command is so short that the `unit` command runs in more commands,
    # each one on a part of the files, and each one writes its report again. The cases of each
    # command count, so the tests of CALC-001 and of CALC-002 count, and the outcome is the same.
    lane = make_lane(tmp_path, monkeypatch, TWO_REFS)
    start_milestone(lane.root, 1)
    name, text = GATE_TESTS[case]
    code = {"src/total.py": TOTAL_CODE, "src/average.py": AVERAGE_CODE}
    for path, content in {**code, TOTAL_FILE: TOTAL_TEST, name: text}.items():
        write_lf(lane.root, path, content)
    if batched:
        monkeypatch.setattr(check, "COMMAND_CHARACTERS", 1)
    runs = lane.unit_runs()

    outcome = gate(lane.root, milestone(lane, 1))

    assert outcome.state == ("passed" if case == "passed" else "failed"), outcome.reason
    if case != "passed":
        assert "CALC-002" in outcome.reason
    if batched:
        assert lane.unit_runs() - runs > 1, "the `unit` command ran in one command"


HUMAN_STEPS = ("Open the page of the total.", "Press Total.", "The page shows 4.")


def plan_with_human_test(refs: str) -> str:
    """Give the plan of `lane_plan`, with a human test (three steps) in M1 and `yes` in its row."""
    plan = lane_plan(refs)
    row = "| **M1** Total | Total | sonnet | high | no | open |"
    assert row in plan, plan
    plan = plan.replace(row, row.replace("| no |", "| yes |"))
    build = "- **Build:** Add the total of two numbers."
    assert build in plan, plan
    nested = "\n".join(f"  - {text}" for text in HUMAN_STEPS)
    return plan.replace(build, f"{build}\n- **Human test:**\n{nested}", 1)


@pytest.mark.parametrize(
    ("refs", "built", "requirement"),
    [
        (ONE_REF, "", "CALC-001"),
        (TWO_REFS, CANNOT, "CALC-001"),
        ("none", "", "M1"),
    ],
    ids=["one-requirement", "one-requirement-moves", "no-requirement"],
)
def test_lane_001_passed_milestone_with_a_human_test_opens_it(
    *, refs: str, built: str, requirement: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-150(1): when a milestone with a human test passes, `finish` adds the record `human` with
    # the state `open`: the IDs of the requirements that stay in the milestone, joined with `, `
    # (the text `M<n>` when none stays), the steps one on each line, and no checksum. A
    # requirement that moves to another milestone (EX-050) is not in the record.
    lane = make_lane(tmp_path, monkeypatch, refs, plan_with_human_test(refs))
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE}, built)])
    files = {TOTAL_FILE: TOTAL_TEST} if refs != "none" else {}
    if refs == TWO_REFS:
        files[AVERAGE_FILE] = AVERAGE_TEST
    assert milestone(lane, 1).human_test == HUMAN_STEPS

    outcome = build_milestone(lane.root, milestone(lane, 1), change_of(lane, files))

    assert outcome.state == "passed", outcome.reason
    record = only(read(lane.root, "human"), "records human")
    assert record["state"] == "open"
    assert record["requirement"] == requirement
    assert record["steps"] == "\n".join(HUMAN_STEPS)
    assert not record["sha256"], record


def test_lane_001_passed_milestone_with_no_human_test_opens_none(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_steps(monkeypatch, build=[step({"src/total.py": TOTAL_CODE})])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert read(lane.root, "human") == []


def test_lane_002_failed_milestone_with_a_human_test_opens_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The human tests the code that is in the version: M1 stays, so nothing opens.
    lane = make_lane(tmp_path, monkeypatch, ONE_REF, plan_with_human_test(ONE_REF))
    use_steps(monkeypatch, build=[step({"src/total.py": WRONG_CODE})])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "failed", outcome.reason
    assert read(lane.root, "human") == []


def test_lane_002_fake_of_a_failed_milestone_stays_in_the_version(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 35: M1 fails two times, but the fake of its tests is in the version, because the tests
    # of another milestone can use it. A changed test file with no test in the JUnit report of the
    # gate is a helper or a fake (DEC-088). The test of M1 and its code are not in the version.
    use_steps(monkeypatch, build=[step({"src/total.py": WRONG_CODE})])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST, FAKE_FILE: FAKE_STORE})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "failed"
    assert lane.in_version(FAKE_FILE) == FAKE_STORE
    assert lane.in_version(TOTAL_FILE) is None
    assert lane.in_version("src/total.py") is None


def test_lane_005_first_test_fault_is_not_a_try(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-052: the test expects 5, and the spec says 4. The first build session reports the fault in
    # the test. One test session decides from the spec, with no code: it corrects the test. Then a
    # fresh build session continues. That first report is not a try (point 24): the next build
    # session fails the gate, and the one after it is the second try, which passes.
    builds = [
        step({"src/total.py": TOTAL_CODE}, TESTFAULT),
        step({"src/total.py": WRONG_CODE}),
        step({"src/total.py": TOTAL_CODE}),
    ]
    use_steps(monkeypatch, build=builds, test=[step({TOTAL_FILE: TOTAL_TEST})])
    change = change_of(lane, {TOTAL_FILE: WRONG_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert len(lane.sessions("build")) == 3
    decider = only(lane.sessions("test"), "test sessions")
    assert "test_calc_001_total_of_two_numbers" in decider["prompt"]
    assert "docs/spec.md" in decider["files"]
    assert [name for name in decider["files"] if name.startswith("src/")] == []
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert lane.in_version("src/total.py") == TOTAL_CODE


def milestone_tries(lane: Lane) -> int:
    """Return `tries` of the one record `milestone` of the run."""
    record = only(read(lane.root, "milestone"), "records milestone")
    tries: int = record["tries"]
    return tries


# The first test session of each case of a decision that did not finish: it changes nothing, or it
# first writes a new file. In each case, it ends with the exit code 1.
UNFINISHED = {
    "no-change": step({}, STOPPED, 1),
    "partial": step({HALF_FILE: HALF_TEST}, STOPPED, 1),
}


@pytest.mark.parametrize("first", list(UNFINISHED))
def test_lane_005_test_session_that_fails_decides_nothing(
    first: str, lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-052 (review of M16, DEC-095): the test expects 5, and the spec says 4. The first build
    # session reports the fault, and the test session that decides ends with the exit code 1. It
    # gives no change, so it decided nothing, and the TESTFAULT is a failed try. The second build
    # session reports the fault again, and a new test session decides: it corrects the test. The
    # third build session passes. The file of `partial` joins nothing: no later session sees it,
    # and the version does not have it.
    builds = [
        step({"src/total.py": TOTAL_CODE}, TESTFAULT),
        step({"src/total.py": TOTAL_CODE}, TESTFAULT),
        step({"src/total.py": TOTAL_CODE}),
    ]
    use_steps(monkeypatch, build=builds, test=[UNFINISHED[first], step({TOTAL_FILE: TOTAL_TEST})])
    change = change_of(lane, {TOTAL_FILE: WRONG_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert (len(lane.sessions("build")), len(lane.sessions("test"))) == (3, 2)
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert milestone_tries(lane) == 2
    sessions = lane.sessions()
    failed = next(i for i, record in enumerate(sessions) if record["role"] == "test")
    for later in sessions[failed + 1 :]:
        assert HALF_FILE not in later["files"], later["role"]
    assert lane.in_version(HALF_FILE) is None


def test_lane_002_test_session_that_fails_two_times_keeps_the_milestone(
    lane: Lane, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # EX-049 with a TESTFAULT (review of M16, DEC-095): each build session reports a fault in the
    # test, and each test session that decides ends with the exit code 1. Each one is a failed try,
    # so after the second one M1 stays in the plan, with a reason that names the test session. Its
    # test waits as it was, and its code is not in the version.
    use_steps(
        monkeypatch,
        build=[step({"src/total.py": TOTAL_CODE}, TESTFAULT)],
        test=[step({}, STOPPED, 1)],
    )
    change = change_of(lane, {TOTAL_FILE: WRONG_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "failed", outcome.reason
    assert (len(lane.sessions("build")), len(lane.sessions("test"))) == (2, 2)
    assert "test session" in outcome.reason, outcome.reason
    check_kept(lane, tmp_path / "plan")
    assert lane.pending(1, TOTAL_FILE) == WRONG_TEST.encode("utf-8")
    assert lane.in_version("src/total.py") is None


def test_lane_002_repair_session_that_fails_is_a_failed_try(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-089(4), DEC-095: the check of the tests refuses the change, because its test has a syntax
    # error (EX-044). The test session of the repair ends with the exit code 1: it repaired
    # nothing, and it is a failed try. A second test session repairs the test, and the build
    # session passes. That is the second try.
    use_steps(
        monkeypatch,
        build=[step({"src/total.py": TOTAL_CODE})],
        test=[step({}, STOPPED, 1), step({TOTAL_FILE: TOTAL_TEST})],
    )
    change = change_of(lane, {TOTAL_FILE: BROKEN_TEST})

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "passed", outcome.reason
    assert (len(lane.sessions("test")), len(lane.sessions("build"))) == (2, 1)
    assert milestone_tries(lane) == 2
    assert lane.in_version(TOTAL_FILE) == TOTAL_TEST


def plan_without_status() -> str:
    """Give the plan of M1 (CALC-001) and M2 with no column Status in Milestones at a glance."""
    lines = [
        line.rsplit(" |", 2)[0] + " |" if line.startswith("| ") else line
        for line in lane_plan(ONE_REF).splitlines()
    ]
    plan = "\n".join(lines) + "\n"
    assert "Status" not in plan, plan
    return plan


def test_lane_002_unexpected_error_stops_the_milestone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    # DEC-089(7): an error that nobody expects. The plan has no column Status, so `keep_milestone`
    # raises `ValueError` after the two failed tries of M1. The run gets a record `stop` with the
    # cause `unexpected-error`, with the traceback on the error output, and a record `milestone`
    # with the state `failed` and the two tries. The outcome fails. M1 does not stay: nothing
    # reaches the version, and no test waits.
    lane = make_lane(tmp_path, monkeypatch, plan=plan_without_status())
    use_steps(monkeypatch, build=[step({"src/total.py": WRONG_CODE})])
    change = change_of(lane, {TOTAL_FILE: TOTAL_TEST})
    before = lane.project.git("rev-parse", VERSION)

    outcome = build_milestone(lane.root, milestone(lane, 1), change)

    assert outcome.state == "failed", outcome.reason
    assert len(lane.sessions("build")) == 2
    assert [stop["cause"] for stop in read(lane.root, "stop")] == ["unexpected-error"]
    record = only(read(lane.root, "milestone"), "records milestone")
    assert (record["milestone"], record["state"], record["tries"]) == (1, "failed", 2), record
    assert "Traceback" in capfd.readouterr().err
    assert lane.project.git("rev-parse", VERSION) == before
    assert lane.pending(1, TOTAL_FILE) is None


# --- M17: the two lanes of a run ------------------------------------------------------------------


def run_lanes(lane: Lane) -> list[lanes.Outcome]:
    """Run the two lanes on the plan of the project, and give their outcomes.

    An exception fails the test with an AssertionError, also a name that `lanes` does not have yet.
    """
    return without_error(lambda: lanes.run_milestones(lane.root), "run_milestones")


def milestone_states(lane: Lane) -> dict[int, str]:
    """Return the state of the last record `milestone` of each milestone of the run."""
    return {record["milestone"]: record["state"] for record in read(lane.root, "milestone")}


def record_of(lane: Lane, number: int) -> dict[str, Any]:
    """Return the one record `milestone` of the milestone with this number."""
    found = [record for record in read(lane.root, "milestone") if record["milestone"] == number]
    return only(found, f"records milestone of M{number}")


def check_started_before_end(lane: Lane) -> None:
    """The log of the run has the start of the test session of M2 before the end of M1.

    The runner adds a record `step` when a session of a milestone starts (DEC-097), and a record
    `milestone` when the milestone ends.
    """
    records = read(lane.root, run=RUN)
    starts = [
        index
        for index, record in enumerate(records)
        if record["kind"] == "step" and (record["milestone"], record["step"]) == (2, "test")
    ]
    ends = [
        index
        for index, record in enumerate(records)
        if record["kind"] == "milestone" and record["milestone"] == 1
    ]
    assert starts, "the log has no record `step` of the test session of M2"
    assert ends, "the log has no record `milestone` of M1"
    assert starts[0] < ends[0], records


def test_lane_006_second_test_session_starts_before_the_first_build_ends(
    lane: Lane, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # EX-053: two milestones with no dependency. The test session of M2 writes a mark at its start,
    # and the build session of M1 waits for that mark before it writes the code. With one lane,
    # the test session of M2 starts only after the build of M1, so the build session of M1 ends
    # with no mark and the exit code 1, and M1 fails. With two lanes, M1 passes with one build
    # session, M2 passes after it, and the plan of the version has no milestone left.
    tests = [
        step({TOTAL_FILE: TOTAL_TEST}),
        {**step({PRODUCT_FILE: PRODUCT_TEST}), "mark": M2_TESTS},
    ]
    builds = [
        {**step({"src/total.py": TOTAL_CODE}), "after": M2_TESTS},
        step({"src/product.py": PRODUCT_CODE}),
    ]
    use_steps(monkeypatch, build=builds, test=tests)

    outcomes = run_lanes(lane)

    assert sorted(outcome.state for outcome in outcomes) == ["passed", "passed"], outcomes
    assert milestone_states(lane) == {1: "passed", 2: "passed"}
    assert len(lane.sessions("build")) == 2
    assert lane.in_version("src/total.py") == TOTAL_CODE
    assert lane.in_version(PRODUCT_FILE) == PRODUCT_TEST
    assert lane.in_version("src/product.py") == PRODUCT_CODE
    assert milestones(lane.version_docs(tmp_path / "plan")) == []
    check_started_before_end(lane)


def test_lane_006_tests_that_do_not_join_go_back_one_time(
    lane: Lane, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Points 20 and 23, DEC-089(4): M1 and M2 share one test file. The test session of M2 starts
    # while M1 builds, so its folder has the test of M1 as the test session of M1 wrote it, with
    # the wrong value 5. It adds a message to that line, and it adds its own test. Then the build
    # session of M1 reports the fault in the test, and a test session corrects the same line from
    # the spec. M1 passes. The change of M2 does not join that line, so the file goes back to one
    # test session one time: that session writes the two tests on the version, and M2 passes. The
    # test session of the file that goes back is not a try of M2.
    tests = [
        step({NUMBERS_FILE: NUMBERS_OF_M1}),
        {**step({NUMBERS_FILE: NUMBERS_OF_M2}), "mark": M2_TESTS},
        step({NUMBERS_FILE: NUMBERS_DECIDED}),
        step({NUMBERS_FILE: NUMBERS_JOINED}),
    ]
    builds = [
        {**step({"src/total.py": TOTAL_CODE}, NUMBERS_TESTFAULT), "after": M2_TESTS},
        step({"src/total.py": TOTAL_CODE}),
        step({"src/product.py": PRODUCT_CODE}),
    ]
    use_steps(monkeypatch, build=builds, test=tests)

    run_lanes(lane)

    assert milestone_states(lane) == {1: "passed", 2: "passed"}
    sessions = lane.sessions("test")
    assert len(sessions) == 4, [session["prompt"][:300] for session in sessions]
    assert NUMBERS_FILE in sessions[3]["prompt"], sessions[3]["prompt"]
    assert record_of(lane, 2)["tries"] == 1
    assert lane.in_version(NUMBERS_FILE) == NUMBERS_JOINED
    assert lane.in_version("src/product.py") == PRODUCT_CODE


def run_three(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Lane, list[lanes.Outcome]]:
    """Run the plan of EX-054: each build session of M1 fails its gate, and M3 passes.

    A test session acts by the requirement in its prompt (point 22), because the test lane can
    leave out the test session of M2. The step of CALC-002 comes first, so a prompt of M2 that
    also names CALC-001 as its dependency gets the step of M2.
    """
    lane = make_lane(tmp_path, monkeypatch, plan=THREE_PLAN)
    tests = [
        {**step({AVERAGE_FILE: AVERAGE_TEST}), "when": "CALC-002"},
        {**step({PRODUCT_FILE: PRODUCT_TEST}), "when": "CALC-003"},
        {**step({TOTAL_FILE: TOTAL_TEST}), "when": "CALC-001"},
    ]
    failure = step({"src/total.py": WRONG_CODE})
    builds = [failure, failure, step({"src/product.py": PRODUCT_CODE})]
    use_steps(monkeypatch, build=builds, test=tests)
    return lane, run_lanes(lane)


def test_lane_007_failed_milestone_stays_and_the_others_continue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-054: M1 fails two times, M2 depends on CALC-001 of M1, and M3 does not. M1 stays in the
    # plan of the version with its reason and the status `stays`, and its code is not in the
    # version. The run continues: M3 passes, and its code and its test are in the version.
    lane, outcomes = run_three(tmp_path, monkeypatch)

    assert sorted(outcome.state for outcome in outcomes) == ["failed", "passed", "waits"], outcomes
    states = milestone_states(lane)
    assert (states.get(1), states.get(3)) == ("failed", "passed"), states
    assert lane.in_version("src/product.py") == PRODUCT_CODE
    assert lane.in_version(PRODUCT_FILE) == PRODUCT_TEST
    assert lane.in_version("src/total.py") is None
    plan = lane.version_docs(tmp_path / "plan")
    reasons = {each.id: each.stays for each in milestones(plan)}
    assert set(reasons) == {1, 2}, reasons
    assert reasons[1].strip(), "M1 stays with no reason"
    rows = table(plan, "plan", "Milestones at a glance")
    statuses = {row["Milestone"].split()[0]: row["Status"] for row in rows}
    assert statuses.get("**M1**") == "stays", statuses


def test_lane_007_dependent_milestone_waits_with_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-054 and PLAN-002 (EX-023): M2 depends on CALC-001, and M1 of CALC-001 stays. M2 waits: its
    # outcome and its record `milestone` have the state `waits` and a reason that names CALC-001.
    # M2 gets no build session (the build sessions are the two tries of M1 and the one of M3), its
    # code and its test are not in the version, and it is still in the plan of the version.
    lane, outcomes = run_three(tmp_path, monkeypatch)

    waiting = only([each for each in outcomes if each.state == "waits"], "outcomes that wait")
    assert "CALC-001" in waiting.reason, waiting
    record = record_of(lane, 2)
    assert record["state"] == "waits", record
    assert "CALC-001" in record["reason"], record
    assert len(lane.sessions("build")) == 3
    assert lane.in_version("src/average.py") is None
    assert lane.in_version(AVERAGE_FILE) is None
    assert 2 in {each.id for each in milestones(lane.version_docs(tmp_path / "plan"))}
