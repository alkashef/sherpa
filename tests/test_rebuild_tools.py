"""The tools of the rebuild in scripts/: the check of the plan, and the parts of the runner copy."""

import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from helpers import REPO

SPEC = "| LOG-001 | A requirement |\n| LOG-002 | Another one |\n| EX-001 | LOG-001 |\n"
DESIGN = "| ID | Status |\n| --- | --- |\n| DEC-001 | Decided |\n| DEC-002 | Proposed |\n"
ROW = "| **M{0}** A title | One line | opus | high | no | open |\n"
BLOCK = """
### M{0} — A title

- **Refs:** LOG-00{0}; DEC-001
- **Owner:** `S/sherpa/records.py` and `P/build_instance.py`
- **Tests first:** in `tests/test_records.py`
  - `test_log_00{0}_number`: one line.
- **Build:** the module.
- **Gate:** the checks pass.
"""
LIMIT = "You've hit your 5-hour limit · resets 2:40pm"


def load(name: str) -> ModuleType:
    """Import a script of scripts/ by its path: the shipped scripts have the same names."""
    module_name = f"rebuild_{Path(name).stem.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, REPO / "scripts" / name)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


check = load("check.py")
coverage = load("spec_coverage.py")
runner = load("milestones-runner.py")


def project(root: Path, plan: str) -> Path:
    """Write the three documents below root, with the given plan."""
    (root / "docs").mkdir()
    for name, text in (("spec", SPEC), ("design", DESIGN), ("plan", plan)):
        (root / "docs" / f"{name}.md").write_text(text, encoding="utf-8")
    return root


def plan_of(*numbers: int) -> str:
    """Return a plan with one row and one block for each number."""
    rows = "".join(ROW.format(number) for number in numbers)
    return f"## Milestones at a glance\n\n{rows}" + "".join(BLOCK.format(n) for n in numbers)


def test_a_correct_plan_has_no_problem(tmp_path: Path) -> None:
    assert coverage.consistency_problems(project(tmp_path, plan_of(1, 2))) == []


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        (ROW.format(2), "", "M2: a block, but no row in the table."),
        (BLOCK.format(2), "", "M2: the table has a row, but no block."),
        ("LOG-002; DEC-001", "LOG-002, LOG-099; DEC-001", "LOG-099, which no document has"),
        ("LOG-002; DEC-001", "EX-001; DEC-001", "EX-001, which no document has"),
        ("LOG-002; DEC-001", "LOG-001, LOG-002; DEC-001", "M2: no test has the ID LOG-001."),
        ("LOG-002; DEC-001", "LOG-001; DEC-001", "M2: a test has the ID LOG-002, not in Refs."),
        ("LOG-002; DEC-001", "DEC-001", "M2: Refs names no requirement."),
        ("DEC-001", "DEC-002", "DEC-002, which no document has"),
        ("- **Build:** the module.\n", "", "no entry Build"),
        ("`test_log_002_number`", "`test_log_001_number`", "test_log_001_number: two milestones"),
        ("`test_log_002_number`", "a test", "M2: no test has the ID LOG-002."),
    ],
)
def test_each_fault_of_the_plan_is_named(tmp_path: Path, old: str, new: str, problem: str) -> None:
    plan = plan_of(1, 2)
    assert old in plan
    found = coverage.consistency_problems(project(tmp_path, plan.replace(old, new)))
    assert any(problem in line for line in found)


def test_a_milestone_needs_each_test_that_it_names(tmp_path: Path) -> None:
    root = project(tmp_path, plan_of(1))
    (root / "tests").mkdir()
    assert coverage.missing_tests(root, 1) == ["M1: no test has the name test_log_001_number."]
    text = "def test_log_001_number() -> None:\n    assert True\n"
    (root / "tests" / "test_records.py").write_text(text, encoding="utf-8")
    assert coverage.missing_tests(root, 1) == []


def test_the_owner_names_the_modules_that_a_test_imports() -> None:
    owners = runner.owner_modules(BLOCK.format(1).splitlines())
    assert owners == ["build_instance", "sherpa.records"]


def test_the_usage_limit_is_an_outage_with_its_own_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(runner.OUTAGE_WAITS_VARIABLE, raising=False)
    assert runner.outage_line(["Some text", LIMIT, ""]) == LIMIT
    assert runner.outage_line(["A report that is complete."]) is None
    left = runner.Waits()
    assert sum(left.after(LIMIT)) == 24 * 60 * 60
    assert left.after("API Error: 529 Overloaded") is left.outage


def test_each_session_gets_the_rules_of_the_run() -> None:
    row = runner.Row(1, "A title", "opus", "high", "open")
    command = runner.session_command(row, runner.SESSION_BUILD)
    assert command[command.index("--settings") + 1] == runner.SETTINGS_FILE
    denied = json.loads((REPO / runner.SETTINGS_FILE).read_text("utf-8"))["permissions"]["deny"]
    shells = {rule for rule in denied if rule.startswith("Bash(")}
    assert {rule.replace("Bash(", "PowerShell(", 1) for rule in shells} <= set(denied)
    assert {"Bash(git push *)", "Edit(./scripts/check.py)"} <= set(denied)


def test_the_folder_of_a_test_session_has_no_code() -> None:
    folder = runner.make_test_folder(REPO, runner.Writer("claude", "", ""))
    try:
        assert (folder / "tests" / "helpers.py").is_file()
        assert (folder / runner.SETTINGS_FILE).is_file()
        assert (folder / "docs" / "references" / "sherpa-design" / "design-choices.md").is_file()
        assert not (folder / "skills").exists()
        assert not (folder / ".git").exists()
    finally:
        runner.shutil.rmtree(folder)


def test_a_test_does_not_see_the_run_that_builds_sherpa(tmp_path: Path) -> None:
    (tmp_path / "test_probe.py").write_text(
        "import os\n\n\ndef test_probe() -> None:\n"
        "    assert not [name for name in os.environ if name.startswith('SHERPA_')]\n",
        encoding="utf-8",
    )
    shutil.copy(REPO / "tests" / "conftest.py", tmp_path)
    folders = [REPO / "tests", REPO / "skills" / "project-init" / "scripts"]
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp_path)],
        cwd=tmp_path,
        env={
            **os.environ,
            "SHERPA_CALLER": "runner",
            "PYTHONPATH": os.pathsep.join(str(folder) for folder in folders),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout


DONE = runner.Verdict(runner.OUTCOME_DONE, "")
BLOCKED = runner.Verdict(runner.OUTCOME_BLOCKED, "a wrong test")


def milestone_after_its_review(root: Path) -> tuple[SimpleNamespace, SimpleNamespace]:
    """Return a run and its milestone, whose repair session calls a test wrong."""
    paths = SimpleNamespace(root=root, tests_file=lambda number: root / f"M{number}.json")
    running = SimpleNamespace(
        row=runner.Row(1, "A title", "opus", "high", "open"),
        blocking=["BLOCKED: test_one | it returns Any | Change it?"],
        test_faults_sent=False,
        saved=None,
        block=[],
    )
    return SimpleNamespace(paths=paths, base="rebuild"), running


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Put fakes in place of the sessions. The list gets the kind of each one that starts."""
    kinds: list[str] = []

    def run_claude(_session: object, _running: object, job: Any, resume: bool = False) -> Any:
        kinds.append(job.kind)
        return runner.ClaudeRun([], 0), DONE if resume else BLOCKED

    def run_writer(*_: object) -> Any:
        kinds.append("test-fault")
        return runner.ClaudeRun([], 0), DONE

    monkeypatch.setattr(runner, "run_claude_session", run_claude)
    monkeypatch.setattr(runner, "run_attempts", run_writer)
    return kinds


@pytest.mark.parametrize(
    ("kind", "changed", "after"),
    [
        ("rebuild", True, ["rebuild"]),
        ("repair", True, ["rebuild", "repair"]),
        ("rebuild", False, []),
    ],
)
def test_a_test_that_a_repair_calls_wrong_goes_to_a_test_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    started: list[str],
    *,
    kind: str,
    changed: bool,
    after: list[str],
) -> None:
    session, running = milestone_after_its_review(tmp_path)
    hashes = iter([{"a": "1"}, {"a": "2" if changed else "1"}, {"a": "2"}])
    monkeypatch.setattr(runner, "snapshot_tests", lambda _root: next(hashes))
    job = runner.Job(kind, lambda *_: "", lambda _run: DONE)
    verdict = runner.run_repair(session, running, job)[1]
    assert started == [kind, "test-fault", *after]
    assert verdict == (DONE if changed else BLOCKED)
    assert bool(running.blocking) is not changed


def test_check_prints_a_failure_that_the_console_cannot_encode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tool output with a character outside the code page of the console does not stop check.py.

    A Windows console can use cp1252, which has no Arabic-Indic digit.
    """
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)

    passed = check.report("ruff check", 1, "tests/a.py: `\N{ARABIC-INDIC DIGIT ONE}`")

    console.flush()
    printed = console.buffer.getvalue().decode("cp1252")
    assert passed is False
    assert "failed   ruff check" in printed
    assert "tests/a.py: `\\u0661`" in printed


BLOCKED_PLAN = """**Next milestone number: M3**

## Milestones at a glance

| **M1** A title | One line | opus | high | no | blocked |

## Milestones

### M1 — A title

- **Refs:** LOG-001
- **Blocked:** A question.
"""


def git_project(root: Path, plan: str) -> Path:
    """Make a git repository with docs/plan.md and one commit."""
    (root / "docs").mkdir()
    (root / "docs" / "plan.md").write_text(plan, encoding="utf-8", newline="\n")
    git = shutil.which("git")
    assert git is not None
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(
            [git, "-c", "user.name=t", "-c", "user.email=t@t", *command],
            cwd=root,
            check=True,
        )
    return root


def test_a_row_may_name_the_model_of_the_decider() -> None:
    decider = runner.Row(1, "A title", runner.DECIDER_MODEL, "high", "open")
    assert runner.row_problem(decider) is None
    assert runner.row_problem(runner.Row(1, "A title", "fable", "high", "open")) is None


def test_the_decider_approves_the_row_and_changes_only_the_documents(tmp_path: Path) -> None:
    root = git_project(tmp_path, BLOCKED_PLAN)
    row = runner.Row(1, "A title", "opus", "high", "blocked")
    plan = root / "docs" / "plan.md"
    assert "not `approved`" in str(runner.decision_problem(root, row, 0))
    approved = BLOCKED_PLAN.replace("| blocked |", "| approved |")
    plan.write_text(approved, encoding="utf-8")
    assert "no new Approval entry" in str(runner.decision_problem(root, row, 0))
    plan.write_text(approved + "- **Approval:** 1. Merge it as it is.\n", encoding="utf-8")
    assert runner.decision_problem(root, row, 0) is None
    (root / "skills").mkdir()
    (root / "skills" / "a.py").write_text("x = 1\n", encoding="utf-8")
    assert "skills/a.py" in str(runner.decision_problem(root, row, 0))


def test_a_fix_milestone_of_the_decider_raises_the_next_number(tmp_path: Path) -> None:
    root = git_project(tmp_path, BLOCKED_PLAN)
    assert runner.next_number(BLOCKED_PLAN.splitlines()) == 3
    assert "no row M3" in str(runner.fix_plan_problem(root, 3))
    fixed = (
        BLOCKED_PLAN.replace("M3**", "M4**")
        .replace("## Milestones\n", "## Milestones\n\n### M3 — Fix\n\n- **Fixes:** M1\n", 1)
        .replace(
            "| blocked |\n", "| blocked |\n| **M3** Fix | One line | opus | high | no | open |\n"
        )
    )
    (root / "docs" / "plan.md").write_text(fixed, encoding="utf-8")
    assert runner.fix_plan_problem(root, 3) is None


def test_a_human_test_with_no_pass_line_fails() -> None:
    assert runner.human_test_failure(["All good.", "HUMAN TEST: PASS"]) == []
    fail = "HUMAN TEST: FAIL | step 2 | 0 stops | 1 stop"
    assert runner.human_test_failure(["HUMAN TEST: PASS", fail]) == [fail]
    assert runner.human_test_failure(["It ran."])[0].startswith(runner.HUMAN_TEST_NO)


def test_a_failed_milestone_runs_again_the_last_time_with_the_decider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    models: list[str] = []

    def fail(_session: object, row: Any) -> None:
        models.append(row.model)
        raise runner.MilestoneFailedError("M1 stopped")

    monkeypatch.setattr(runner, "run_milestone", fail)
    options = SimpleNamespace(auto_decide=True)
    session = SimpleNamespace(options=options, console=runner.Console(use_color=False))
    row = runner.Row(1, "A title", "sonnet", "high", "open")
    failures: dict[int, int] = {}
    runner.run_again(session, row, failures)
    runner.run_again(session, row, failures)
    with pytest.raises(runner.MilestoneFailedError):
        runner.run_again(session, row, failures)
    assert models == ["sonnet", "sonnet", runner.DECIDER_MODEL]


def test_a_blocked_milestone_goes_to_the_decider_and_the_run_goes_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(runner, "block_after_review", lambda *_: calls.append("review"))
    monkeypatch.setattr(runner, "block_milestone", lambda *_: calls.append("session"))
    monkeypatch.setattr(runner, "ask_human_test", lambda *_: calls.append("human test"))
    running = SimpleNamespace(row=runner.Row(1, "A title", "opus", "high", "open"), blocking=[])
    blocked = runner.Verdict(runner.OUTCOME_BLOCKED, "")
    runner.finish_milestone(SimpleNamespace(), running, runner.ClaudeRun([], 0), blocked)
    running.blocking = ["FINDING: high | a.py:1 | LOG-001 | repair it"]
    runner.finish_milestone(SimpleNamespace(), running, runner.ClaudeRun([], 0), blocked)
    assert calls == ["session", "review"]


def test_a_fix_milestone_above_the_last_number_is_in_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = plan_of(11, 29).splitlines()
    monkeypatch.setattr(runner, "base_plan_lines", lambda *_: plan)
    paths = SimpleNamespace(root=REPO)
    session = SimpleNamespace(paths=paths, base="rebuild", first=11, last=26)
    session.options = SimpleNamespace(end=None)
    assert [row.id for row in runner._range_rows(session)] == [11, 29]
    session.options = SimpleNamespace(end=26)
    assert [row.id for row in runner._range_rows(session)] == [11]


@pytest.mark.parametrize(
    ("planned", "plan", "shown"),
    [
        pytest.param([7, 8, 9], [7, 10, 8, 9], [7, 10, 8, 9], id="below the milestone it fixes"),
        pytest.param([8, 9], [10, 8, 9], [10, 8, 9], id="first, for a failed human test"),
        pytest.param([8, 9], [8, 9, 10], [8, 9, 10], id="after the last row"),
        pytest.param([7, 8, 9], [10, 8, 9], [7, 10, 8, 9], id="after a milestone that left"),
    ],
)
def test_a_fix_milestone_shows_in_the_table_where_it_runs(
    planned: list[int], plan: list[int], shown: list[int]
) -> None:
    def row(number: int) -> Any:
        return runner.Row(number, f"Title {number}", "opus", "high", "open")

    state = runner.RunState(total=len(planned), stopwatch=runner.Stopwatch())
    state.planned = [row(number) for number in planned]
    runner.add_new_rows(state, [row(number) for number in plan])
    assert state.total == len(shown)
    lines = runner.table_lines(state, runner.Console(use_color=False), 120)
    assert [int(match[1]) for line in lines if (match := re.search(r"│ M(\d+) ", line))] == shown
