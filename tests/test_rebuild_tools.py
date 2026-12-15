"""The tools of the rebuild in scripts/: the check of the plan, and the parts of the runner copy."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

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
    assert sum(left.after(LIMIT)) == 6 * 60 * 60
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
