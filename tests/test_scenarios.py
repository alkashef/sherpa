"""The hidden scenarios of a version (M21).

SCEN-001 (EX-066) and SCEN-002 (EX-067), point 37, DEC-128, DEC-129 and DEC-132. The level is
`e2e`, with real git and the fake `claude` (docs/design.md, section 5.2).

A sample project is a real git repository on the branch of the version, with the shipped scripts,
the spec of the build lane (CALC-001 to CALC-004), a plan of two milestones (M1: CALC-001, M2:
CALC-003) and the package tool of tests/sample_package.py. The app of the package has the files
`app/total.txt` and `app/product.txt`. A scenario is a file `tests/e2e_*.py`, which the row `e2e`
selects: its line `NEEDS` names a file of the installed app, and its line `HOLDS` a text of that
file. The row `e2e` gives a file the case `test_<stem of the file>`, such as
`test_e2e_calc_001_total`, so the name holds the ID of its requirement (DEC-004).

Each test sets USERPROFILE and HOME to a folder of `tmp_path`, so the scenarios go to
`<home>/.sherpa/<project>-<8 characters of the hash of its path>/scenarios/` (plan of M21). The fake
`claude` plays each session in the state `session-steps`. The first session of the role `test`
writes the scenarios (`write_scenarios`). The next one compares a failed scenario with the spec
(`scenario_faults`): it leaves a right scenario, or corrects a wrong one with the step key `edit`,
which finds the scenario in its folder by its text.

The review of M22 adds a run (DEC-131, DEC-140(7)): the runner of a sample project of a whole run
with a package (`make_run_project`, as in tests/test_package.py) writes the scenarios before the
first session, runs them after the last milestone, and gives their faults to the round of fixes.
Two tests of DEC-142 call `write_scenarios` a second time: in a second run of the same version,
the hidden folder keeps the scenarios of the earlier run, and a new name of the version clears it.
"""

import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    CALC,
    LANE_SPEC,
    TEST_CALC,
    WINDOWS,
    CheckProject,
    lane_plan,
    make_check_project,
    make_run_project,
    run,
    without_error,
)
from test_guard import reason_of
from test_lanes import PRODUCT_FILE as PRODUCT_TEST_FILE
from test_lanes import PRODUCT_TEST, TOTAL_TEST
from test_lanes import TOTAL_FILE as TOTAL_TEST_FILE
from test_package import FULL, calls, package_design, write_app
from test_runner import PRODUCT_BUILD, TOTAL_BUILD, VERSION, Run, Step, use_fakes

from sherpa.documents import approve, milestones
from sherpa.faults import Fault
from sherpa.package import Package, build_package
from sherpa.records import read
from sherpa.scenarios import scenario_faults, write_scenarios

RUN_ID = "run-m21"
GUARD = Path("scripts/sherpa/guard.py")  # the hook in a project: a copy of S/sherpa/guard.py
MANIFEST = FULL + "app/total.txt\napp/product.txt\n"  # the files of the package
RIGHT_APP = {"app/total.txt": "total 4\n", "app/product.txt": "product 6\n"}
WRONG_TOTAL = {**RIGHT_APP, "app/total.txt": "total 2\n"}  # the code of CALC-001 is wrong
WRONG_PRODUCT = {**RIGHT_APP, "app/product.txt": "product 5\n"}  # the code of CALC-003 is wrong

# The scenario of CALC-001 (EX-001: the numbers 1 and 3 give 4). The mark is a text that only the
# scenario holds, so a test can look for it in a fault, a commit or a file.
TOTAL_FILE = "tests/e2e_calc_001_total.py"
TOTAL_CASE = "test_e2e_calc_001_total"
TOTAL_MARK = "Hidden scenario 7Q4"
TOTAL_SCENARIO = (
    f"# {TOTAL_MARK}: the user gives the numbers 1 and 3, and the app shows their total.\n"
    'NEEDS = "app/total.txt"\n'
    'HOLDS = "total 4"\n'
)
# A wrong scenario of CALC-001: it expects 5, and the spec says 4.
WRONG_HOLDS = 'HOLDS = "total 5"'
WRONG_TOTAL_SCENARIO = TOTAL_SCENARIO.replace('HOLDS = "total 4"', WRONG_HOLDS)
# The scenario of CALC-003 (EX-003: the numbers 2 and 3 give 6).
PRODUCT_FILE = "tests/e2e_calc_003_product.py"
PRODUCT_CASE = "test_e2e_calc_003_product"
PRODUCT_MARK = "Hidden scenario 9K2"
PRODUCT_SCENARIO = (
    f"# {PRODUCT_MARK}: the user gives the numbers 2 and 3, and the app shows their product.\n"
    'NEEDS = "app/product.txt"\n'
    'HOLDS = "product 6"\n'
)
# The second scenario of CALC-001, which the session of the comparison writes (point 37).
SECOND_FILE = "tests/e2e_calc_001_second.py"
SECOND_MARK = "Hidden scenario 3M8"
SECOND_SCENARIO = (
    f"# {SECOND_MARK}: the user gives the numbers 1 and 3 two times, and the total stays 4.\n"
    'NEEDS = "app/total.txt"\n'
    'HOLDS = "total 4"\n'
)
MARKS = (TOTAL_MARK, PRODUCT_MARK, SECOND_MARK)
SYMPTOM = "the package has no app/total.txt"  # the message of the failed case of the row `e2e`

# The steps of the sessions of the role `test`: the n-th session does the n-th step.
WRITE: Step = {"changes": {TOTAL_FILE: TOTAL_SCENARIO, PRODUCT_FILE: PRODUCT_SCENARIO}}
WRITE_WRONG: Step = {"changes": {TOTAL_FILE: WRONG_TOTAL_SCENARIO, PRODUCT_FILE: PRODUCT_SCENARIO}}
KEEP: Step = {"report": "The scenario follows CALC-001 and EX-001 of the spec."}  # it is right
CORRECT: Step = {"edit": {WRONG_HOLDS: 'HOLDS = "total 4"'}}  # it was wrong: the spec says 4
SECOND: Step = {"changes": {SECOND_FILE: SECOND_SCENARIO}}  # right, and a second scenario
# A session that writes the scenarios and does not finish: it ends with an error (DEC-132).
FAILED_WRITE: Step = {"changes": {}, "report": "The work stops here.", "code": 1}
# A session that finishes and writes only a file that no row `e2e` or `ui` selects (DEC-129(7)).
NO_SCENARIO: Step = {"changes": {"notes.md": "The scenarios of CALC-001 and CALC-003.\n"}}

EMPTY_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
"""
# The plan after a run in which M1 passed and M2 (CALC-003) stays (docs/design.md, section 3.3).
STAYING_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M2** Product | Product | sonnet | high | no | stays |

## Milestones

### M2 — Product

- **Refs:** CALC-003, EX-003
- **Module:** `src/product.py`
- **Depends on:** none
- **Build:** Add the product of two numbers.
- **Stays:** The gate of the product failed two times.
"""


@dataclass(frozen=True)
class Version:
    """A sample project of a version, its home folder, and the log of its package tool."""

    made: Run
    home: Path
    log: Path

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.made.root


def make_version(tmp_path: Path, patch: pytest.MonkeyPatch, steps: list[Step]) -> Version:
    """Make a committed sample project on the branch of the version, with the plan of M1 and M2.

    Set USERPROFILE and HOME to a new folder, put the fakes in place, with these steps of the role
    `test`, and set the run.
    """
    home = tmp_path / "home"
    home.mkdir()
    for name in ("USERPROFILE", "HOME"):
        patch.setenv(name, str(home))
    project = make_check_project(tmp_path)
    log = tmp_path / "package.log.d"
    texts = {
        "docs/design.md": package_design(project, tmp_path / "runner.log.d", log),
        "docs/spec.md": LANE_SPEC,
        "docs/plan.md": lane_plan("CALC-001, EX-001"),
        ".gitignore": ".claude/logs/\n.reports/\n__pycache__/\ndist/\n",
        ".claude/settings.json": "{}\n",
        "src/calc.py": CALC,
        "tests/test_calc.py": TEST_CALC,
        **RIGHT_APP,
    }
    for name, text in texts.items():
        project.write(name, text)
    write_app(project, MANIFEST, "ok")
    project.commit("Start")
    project.git("switch", "-c", VERSION)
    use_fakes(tmp_path, project, patch, {"test": steps})
    patch.setenv("SHERPA_RUN", RUN_ID)
    return Version(Run(project, tmp_path / "fake"), home, log)


def write_hidden(version: Version) -> None:
    """Write the scenarios of M1 and M2, as at the start of a run (SCEN-001).

    One session of the role `test` writes them from the spec: its prompt names the requirements of
    the milestones, and its folder holds no code (point 37).
    """
    root = version.root
    planned = milestones(root)
    assert [milestone.id for milestone in planned] == [1, 2]
    without_error(lambda: write_scenarios(root, planned), "write_scenarios")
    writers = version.made.sessions("test")
    assert len(writers) == 1, writers
    for requirement in ("CALC-001", "CALC-003"):
        assert requirement in writers[0]["prompt"], requirement
    code = [name for name in writers[0]["files"] if name.startswith(("src/", "app/"))]
    assert code == [], f"the folder of the scenarios holds code: {code}"


def finish_version(version: Version, plan: str, app: Mapping[str, str]) -> Package:
    """Commit the plan and the app at the end of the milestones, and build the package."""
    project = version.made.project
    for name, text in {"docs/plan.md": plan, **app}.items():
        project.write(name, text)
    project.commit("The milestones of the version")
    package = build_package(version.root)
    assert isinstance(package, Package), package
    return package


def hidden_folders(home: Path) -> list[Path]:
    """Return each folder of the hidden scenarios below the home folder."""
    return sorted(path for path in (home / ".sherpa").glob("*/scenarios") if path.is_dir())


def hidden_texts(home: Path) -> dict[str, str]:
    """Return each file of the hidden folders, by its path below its folder, with LF line ends."""
    texts: dict[str, str] = {}
    for folder in hidden_folders(home):
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                text = path.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
                texts[path.relative_to(folder).as_posix()] = text
    return texts


def case_states(version: Version, case: str) -> list[str]:
    """Return the state of the case in each run of the row `e2e` or `ui`, in order."""
    return [
        str(call["results"][case])
        for call in calls(version.log, "check")
        if call.get("label") in ("e2e", "ui") and case in call.get("results", {})
    ]


def comparisons(version: Version) -> list[dict[str, Any]]:
    """Return each session of the role `test` after the one that wrote the scenarios."""
    return version.made.sessions("test")[1:]


def fault_texts(fault: Fault) -> str:
    """Return each text field of the fault, on one line each."""
    return "\n".join((fault.kind, fault.text, fault.source, fault.requirement, fault.module))


def scenario_lines(*scenarios: str) -> list[str]:
    """Return each line of the scenarios, with the spaces at its ends cut, and no empty line."""
    return [line.strip() for text in scenarios for line in text.splitlines() if line.strip()]


# --- SCEN-001: the folder of the scenarios, and the guard -----------------------------------------


def ask_guard(version: Version, role: str, tool: str, data: Mapping[str, Any]) -> str:
    """Run the hook of the project before one tool call; give the reason of its refusal, or ''."""
    root = version.root
    env = {key: value for key, value in os.environ.items() if not key.startswith("SHERPA_")}
    env.update(
        CLAUDE_PROJECT_DIR=str(root),
        CLAUDE_CONFIG_DIR=str(version.home.parent / "config"),
        SHERPA_ROLE=role,
        SHERPA_RUN=RUN_ID,
    )
    call = {
        "session_id": "scenario-test",
        "hook_event_name": "PreToolUse",
        "cwd": str(root),
        "tool_name": tool,
        "tool_input": dict(data),
    }
    assert (root / GUARD).is_file(), "the project has no scripts/sherpa/guard.py"
    done = run([sys.executable, str(root / GUARD)], root, env, stdin=json.dumps(call))
    return reason_of(done, (tool, data))


def reads_of_the_folder(folder: Path, scenario: Path) -> list[tuple[str, dict[str, Any]]]:
    """Return tool calls that name the folder of the scenarios or a scenario in it."""
    reads: list[tuple[str, dict[str, Any]]] = [
        ("Read", {"file_path": str(scenario)}),
        ("Grep", {"pattern": "total", "path": str(folder)}),
        ("Glob", {"pattern": "**/*.py", "path": str(folder)}),
        ("Bash", {"command": f'cat "{scenario.as_posix()}"'}),
        ("Bash", {"command": f'ls -R "{folder.as_posix()}"'}),
        ("PowerShell", {"command": f'Get-Content "{scenario}"'}),
        ("PowerShell", {"command": f'Get-ChildItem -Recurse "{folder}"'}),
    ]
    if WINDOWS:  # on Windows, a path matches with no case (DEC-056)
        reads.append(("PowerShell", {"command": f'Get-Content "{str(scenario).upper()}"'}))
    return reads


def below(path: Path, folder: Path) -> bool:
    """Tell if the path is the folder or a path below it."""
    resolved, top = path.resolve(), folder.resolve()
    return resolved == top or top in resolved.parents


def the_hidden_folder(version: Version, temp: Path) -> Path:
    """Return the one folder of the hidden scenarios of the project.

    Its parent is `<project>-<8 hexadecimal digits>` below `<home>/.sherpa/` (DEC-128), and it is
    outside the project and the temporary folder.
    """
    folders = hidden_folders(version.home)
    assert len(folders) == 1, folders
    folder = folders[0]
    pattern = rf"{re.escape(version.root.name)}-[0-9a-f]{{8}}"
    assert re.fullmatch(pattern, folder.parent.name), folder
    assert not below(folder, version.root)
    assert not below(folder, temp)
    return folder


def file_with(folder: Path, mark: str) -> Path:
    """Return the file below the folder that holds the mark. Fail the test if none does."""
    found = [
        path for path in folder.rglob("*") if path.is_file() and mark in path.read_text("utf-8")
    ]
    assert len(found) == 1, (mark, found)
    return found[0]


def test_scen_001_build_session_cannot_read_a_scenario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-066: a build session reads the folder of the scenarios, and the guard refuses it. The
    # folder is `<home>/.sherpa/<project>-<8 characters of the hash of its path>/scenarios/`,
    # outside the project and the temporary folder (DEC-128). The guard refuses each tool call of
    # the role `build` that names the folder or a scenario in it: a path of the tool, and a shell
    # command in Bash or in PowerShell. A call that names no such path is still permitted.
    version = make_version(tmp_path, monkeypatch, [WRITE])
    write_hidden(version)
    folder = the_hidden_folder(version, tmp_path / "temp")
    assert TOTAL_SCENARIO in hidden_texts(version.home).values()
    scenario = file_with(folder, TOTAL_MARK)
    permitted = [
        (tool, data)
        for tool, data in reads_of_the_folder(folder, scenario)
        if not ask_guard(version, "build", tool, data)
    ]
    assert permitted == []
    others = (
        ("Bash", {"command": "git status"}),
        ("Read", {"file_path": str(version.root / "app" / "main.txt")}),
    )
    refused = [
        (tool, data, reason)
        for tool, data in others
        if (reason := ask_guard(version, "build", tool, data))
    ]
    assert refused == []


def test_scen_001_write_session_that_fails_two_times_gives_one_tool_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-132: the scenarios of an earlier version are in the hidden folder. Then the session that
    # writes the scenarios ends with an error, and its one more try too (point 35). The hidden
    # folder of the earlier version is still removed, so no old scenario runs on the new version,
    # and `write_scenarios` gives one fault of the kind `tool` with the source `scenarios`.
    version = make_version(tmp_path, monkeypatch, [WRITE, FAILED_WRITE, FAILED_WRITE])
    write_hidden(version)
    assert TOTAL_SCENARIO in hidden_texts(version.home).values()
    root = version.root
    planned = milestones(root)
    faults = without_error(lambda: write_scenarios(root, planned), "write_scenarios")
    assert len(version.made.sessions("test")) == 3, version.made.sessions("test")
    assert hidden_texts(version.home) == {}
    assert [(fault.kind, fault.source) for fault in faults] == [("tool", "scenarios")], faults


def test_scen_001_write_session_that_writes_no_scenario_gives_one_tool_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-129(7) and DEC-132: the scenarios of an earlier version are in the hidden folder. Then
    # the session that writes the scenarios finishes, and writes only a file that no row `e2e` or
    # `ui` selects. It gets no second try, because it finished. The hidden folder of the earlier
    # version is still removed, and `write_scenarios` gives one fault of the kind `tool` with the
    # source `scenarios`, so the version does not go on with no hidden scenario and no fault.
    version = make_version(tmp_path, monkeypatch, [WRITE, NO_SCENARIO])
    write_hidden(version)
    assert TOTAL_SCENARIO in hidden_texts(version.home).values()
    root = version.root
    planned = milestones(root)
    faults = without_error(lambda: write_scenarios(root, planned), "write_scenarios")
    assert [(fault.kind, fault.source) for fault in faults] == [("tool", "scenarios")], faults
    assert hidden_texts(version.home) == {}
    assert len(version.made.sessions("test")) == 2, version.made.sessions("test")


# A new text of the scenario of CALC-003, which a later session writes at the same path (DEC-142).
NEW_PRODUCT_MARK = "Hidden scenario 5P1"
NEW_PRODUCT_SCENARIO = (
    f"# {NEW_PRODUCT_MARK}: the user gives the numbers 3 and 2, and the app shows their product.\n"
    'NEEDS = "app/product.txt"\n'
    'HOLDS = "product 6"\n'
)
WRITE_PRODUCT: Step = {"changes": {PRODUCT_FILE: NEW_PRODUCT_SCENARIO}}


def write_again(version: Version, numbers: tuple[int, ...]) -> list[Fault]:
    """Write the scenarios of the milestones of the plan with these numbers, as at the start of a
    later run, and give the faults of `write_scenarios`."""
    root = version.root
    planned = [milestone for milestone in milestones(root) if milestone.id in numbers]
    assert [milestone.id for milestone in planned] == list(numbers), milestones(root)
    return without_error(lambda: write_scenarios(root, planned), "write_scenarios")


def test_scen_001_second_run_of_the_version_keeps_the_earlier_scenarios(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-142 (review of M22): the first run of the version `v1` writes the scenarios of M1 and M2.
    # A second run of the same version gets only M2, and its session writes a new text of the
    # scenario of CALC-003. The hidden folder keeps the scenario of CALC-001 of the earlier run,
    # and the new text goes over the file with the same path. No fault comes.
    version = make_version(tmp_path, monkeypatch, [WRITE, WRITE_PRODUCT])
    write_hidden(version)
    folder = the_hidden_folder(version, tmp_path / "temp")

    faults = write_again(version, (2,))

    assert faults == []
    assert len(version.made.sessions("test")) == 2, version.made.sessions("test")
    assert the_hidden_folder(version, tmp_path / "temp") == folder
    texts = hidden_texts(version.home)
    assert texts.get(TOTAL_FILE) == TOTAL_SCENARIO, texts
    assert texts.get(PRODUCT_FILE) == NEW_PRODUCT_SCENARIO, texts


def test_scen_001_new_version_name_clears_the_earlier_scenarios(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-142 (review of M22): the run of the version `v1` writes the scenarios of M1 and M2. Then
    # the spec names the version `v2`, and the session of the next run writes only the scenario of
    # CALC-003. The hidden folder of `v1` is removed first, so it holds only the new scenario, and
    # no scenario of the earlier version runs on the new one.
    version = make_version(tmp_path, monkeypatch, [WRITE, WRITE_PRODUCT])
    write_hidden(version)
    spec = LANE_SPEC.replace("- **Name:** v1", "- **Name:** v2")
    assert spec != LANE_SPEC
    version.made.project.write("docs/spec.md", spec)
    version.made.project.commit("The spec of v2")

    faults = write_again(version, (1, 2))

    assert faults == []
    assert len(version.made.sessions("test")) == 2, version.made.sessions("test")
    texts = hidden_texts(version.home)
    assert texts.get(TOTAL_FILE) is None, texts
    assert texts.get(PRODUCT_FILE) == NEW_PRODUCT_SCENARIO, texts


def test_scen_001_scenario_of_a_staying_requirement_does_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 37: a scenario does not run while one of its requirements stays in the plan. M2
    # (CALC-003) stays, and its code is wrong, so its scenario would fail. It does not run, it
    # gives no fault and no session compares it. The scenario of CALC-001 runs and passes.
    version = make_version(tmp_path, monkeypatch, [WRITE, KEEP])
    write_hidden(version)
    package = finish_version(version, STAYING_PLAN, WRONG_PRODUCT)
    assert [(item.id, bool(item.stays)) for item in milestones(version.root)] == [(2, True)]
    faults = without_error(lambda: scenario_faults(version.root, package), "scenario_faults")
    assert case_states(version, PRODUCT_CASE) == []
    assert "passed" in case_states(version, TOTAL_CASE)
    assert [fault for fault in faults if fault.requirement == "CALC-003"] == []
    assert comparisons(version) == []


def test_scen_001_scenario_is_not_in_a_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # SCEN-001: no build session reads a scenario, so no scenario gets into the repository or into
    # a folder that a build session can read. After the scenarios are written, run, compared and
    # given a second one, no commit, no reflog and no unreachable object of git holds a scenario,
    # git has one worktree, and no file below the root or below the temporary folder holds one.
    # The hidden folder still holds them.
    version = make_version(tmp_path, monkeypatch, [WRITE, SECOND])
    write_hidden(version)
    package = finish_version(version, EMPTY_PLAN, WRONG_TOTAL)
    without_error(lambda: scenario_faults(version.root, package), "scenario_faults")
    assert git_leaks(version.made.project) == []
    worktrees = version.made.project.git("worktree", "list", "--porcelain")
    assert len(re.findall(r"^worktree ", worktrees, re.M)) == 1, worktrees
    assert files_with_marks(version.root) == []
    assert files_with_marks(tmp_path / "temp") == []
    texts = "\n".join(hidden_texts(version.home).values())
    assert [mark for mark in MARKS if mark not in texts] == []


def git_leaks(project: CheckProject) -> list[str]:
    """Return each mark of a scenario in the history or the reflogs of git, and each unreachable
    object of git that holds a mark."""
    history = project.git("log", "--all", "--reflog", "-p")
    leaks = [mark for mark in MARKS if mark in history]
    found = project.git_run("fsck", "--unreachable", "--no-reflogs")
    objects = re.findall(r"^(?:unreachable|dangling) \w+ ([0-9a-f]{40,64})$", found.stdout, re.M)
    leaks += [
        name
        for name in objects
        if any(mark in project.git("cat-file", "-p", name) for mark in MARKS)
    ]
    return leaks


def files_with_marks(folder: Path) -> list[Path]:
    """Return each file below the folder that holds a mark of a scenario, also in `.git`."""
    if not folder.is_dir():
        return []
    return [
        path
        for path in folder.rglob("*")
        if path.is_file() and any(mark.encode() in path.read_bytes() for mark in MARKS)
    ]


# --- SCEN-002: a failed scenario and the comparison with the spec --------------------------------


def test_scen_002_fault_does_not_hold_the_scenario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-067: the scenario is right, and the code is wrong. The scenario of CALC-001 fails, one
    # session of the role `test` compares it with the spec, and leaves it. The result is a fault of
    # the kind `behavior` with the ID and the symptom (the message of the failed case, DEC-129),
    # with no text of the scenario. The scenario of CALC-003 passes and gives no fault.
    version = make_version(tmp_path, monkeypatch, [WRITE, KEEP])
    write_hidden(version)
    package = finish_version(version, EMPTY_PLAN, WRONG_TOTAL)
    faults = without_error(lambda: scenario_faults(version.root, package), "scenario_faults")
    assert "failed" in case_states(version, TOTAL_CASE)
    assert len(comparisons(version)) == 1, comparisons(version)
    assert "CALC-001" in comparisons(version)[0]["prompt"]
    total = [fault for fault in faults if fault.requirement == "CALC-001"]
    assert len(total) == 1, faults
    assert total[0].kind == "behavior"
    assert SYMPTOM in total[0].text
    assert [fault for fault in faults if fault.requirement == "CALC-003"] == []
    lines = scenario_lines(TOTAL_SCENARIO, PRODUCT_SCENARIO)
    leaks = [(fault, line) for fault in faults for line in lines if line in fault_texts(fault)]
    assert leaks == []


def test_scen_002_wrong_scenario_is_corrected_and_runs_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 37: the scenario is wrong. The scenario of CALC-001 expects 5, and the spec and the code
    # give 4. It fails, one session compares it with the spec and corrects it, and it runs again and
    # passes. So no fault comes, and the hidden folder holds the corrected scenario.
    version = make_version(tmp_path, monkeypatch, [WRITE_WRONG, CORRECT])
    write_hidden(version)
    assert WRONG_TOTAL_SCENARIO in hidden_texts(version.home).values()
    package = finish_version(version, EMPTY_PLAN, RIGHT_APP)
    faults = without_error(lambda: scenario_faults(version.root, package), "scenario_faults")
    assert case_states(version, TOTAL_CASE) == ["failed", "passed"]
    assert len(comparisons(version)) == 1, comparisons(version)
    assert faults == []
    texts = hidden_texts(version.home).values()
    assert TOTAL_SCENARIO in texts
    assert [text for text in texts if WRONG_HOLDS in text] == []


def test_scen_002_second_scenario_is_written_for_a_real_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point 37: when the scenario is right, the session of the comparison writes a second hidden
    # scenario for the same requirement. The hidden folder keeps the first scenario as it was and
    # gets the second one. The run gives one fault of CALC-001.
    version = make_version(tmp_path, monkeypatch, [WRITE, SECOND])
    write_hidden(version)
    package = finish_version(version, EMPTY_PLAN, WRONG_TOTAL)
    faults = without_error(lambda: scenario_faults(version.root, package), "scenario_faults")
    assert len(comparisons(version)) == 1, comparisons(version)
    assert len([fault for fault in faults if fault.requirement == "CALC-001"]) == 1, faults
    texts = hidden_texts(version.home).values()
    assert TOTAL_SCENARIO in texts
    assert SECOND_SCENARIO in texts


# --- M22: the runner calls the scenarios, and their faults go to the round -----------------------

STAYS = (True, "true")  # the value `stays` of a record `fault` that stays after the round
# The steps of the role `test` in a whole run. The session that writes the scenarios names CALC-001
# and CALC-003, so its key is CALC-001, the first `when` of the list, and it does the first step of
# that key: the scenario of CALC-001. The test session of M1 does the second step. Each later
# session of that key (the comparison, and the test session of the round) changes nothing, so the
# scenario is right and the fix milestone of the round gets no test (DEC-140(1)).
RUN_TESTS: list[Step] = [
    {"changes": {TOTAL_FILE: TOTAL_SCENARIO}, "when": "CALC-001"},
    {"changes": {TOTAL_TEST_FILE: TOTAL_TEST}, "when": "CALC-001"},
    {**KEEP, "when": "CALC-001"},
    {"changes": {PRODUCT_TEST_FILE: PRODUCT_TEST}, "when": "CALC-003"},
]


@dataclass(frozen=True)
class ScenarioRun:
    """A whole run with a package, the log of its package tool, and the end of its runner."""

    made: Run
    log: Path
    output: str


def run_with_scenarios(tmp_path: Path, patch: pytest.MonkeyPatch) -> ScenarioRun:
    """Make a sample project of a whole run with a package whose app has no `app/total.txt`.

    Approve its documents, and run its runner until it ends. The home folder is `tmp_path/home`
    (`use_fakes`), so the hidden scenarios go below it.
    """
    project = make_run_project(tmp_path)
    steps: dict[str, list[Step]] = {"test": RUN_TESTS, "build": [TOTAL_BUILD, PRODUCT_BUILD]}
    use_fakes(tmp_path, project, patch, steps)
    log = tmp_path / "package.log.d"
    project.write("docs/design.md", package_design(project, tmp_path / "runner.log.d", log))
    ignored = (project.root / ".gitignore").read_text(encoding="utf-8")
    project.write(".gitignore", f"{ignored.rstrip()}\ndist/\n")
    write_app(project, FULL, "ok")
    project.commit("The package of the app")
    approve(project.root, "spec")
    approve(project.root, "design")
    made = Run(project, tmp_path / "fake")
    done = made.start()
    return ScenarioRun(made, log, done.stdout + done.stderr)


def check_written_first(ran: ScenarioRun, home: Path) -> None:
    """The first session of the run wrote the scenarios: a session of the role `test` whose prompt
    names CALC-001 and CALC-003, in a folder with no code. The hidden folder holds the scenario,
    and the version does not."""
    first = ran.made.sessions()[0]
    assert (first["role"], first["key"]) == ("test", "CALC-001"), first
    for requirement in ("CALC-001", "CALC-003"):
        assert requirement in first["prompt"], first["prompt"]
    code = [name for name in first["files"] if name.startswith(("src/", "app/"))]
    assert code == [], f"the folder of the scenarios holds code: {code}"
    assert hidden_texts(home).get(TOTAL_FILE) == TOTAL_SCENARIO, hidden_texts(home)
    assert ran.made.in_version(TOTAL_FILE) is None


def check_ran_after_the_milestones(ran: ScenarioRun) -> int:
    """The scenario ran on the installed package and failed, and the session that compared it with
    the spec came after the build sessions of M1 and M2. Give the index of that session."""
    states = [
        (call["results"][TOTAL_CASE], bool(call["package"]))
        for call in calls(ran.log, "check")
        if TOTAL_CASE in call.get("results", {})
    ]
    assert states[:1] == [("failed", True)], f"{states}\n{ran.output}"
    sessions = ran.made.sessions()
    builds = [index for index, session in enumerate(sessions) if session["role"] == "build"]
    compared = [
        index
        for index, session in enumerate(sessions)
        if session["role"] == "test" and TOTAL_FILE in session["files"]
    ]
    assert len(builds) >= 2, [session["role"] for session in sessions]
    assert compared, "no session compared the scenario with the spec"
    assert compared[0] > builds[1], [session["role"] for session in sessions]
    return compared[0]


def test_scen_002_runner_gives_the_faults_of_the_scenarios_to_the_round(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review of M22 (DEC-131, DEC-140(7)): the runner calls `write_scenarios` before the first
    # session, so the first session writes the scenario of CALC-001 into the hidden folder. M1 and
    # M2 pass. After the last milestone, `scenario_faults` runs the scenario on the installed
    # package, which has no `app/total.txt`, so it fails, and one session compares it with the spec
    # and leaves it. Its fault goes to the round: the test session of the fix milestone of CALC-001
    # gets the symptom, in a folder with no scenario. That session writes no test, so the fault is
    # left, as one record `fault` of the source `scenarios` that stays.
    ran = run_with_scenarios(tmp_path, monkeypatch)

    errors = [
        record
        for record in read(ran.made.root, "stop")
        if record.get("cause") == "unexpected-error"
    ]
    assert errors == [], ran.output
    assert ran.made.ended()[:2] == [(1, "passed"), (2, "passed")], ran.output
    check_written_first(ran, tmp_path / "home")
    compared = check_ran_after_the_milestones(ran)
    fixes = [
        session
        for session in ran.made.sessions()[compared + 1 :]
        if session["role"] == "test" and TOTAL_FILE not in session["files"]
    ]
    assert fixes, f"the round started no test session\n{ran.output}"
    assert SYMPTOM in fixes[0]["prompt"], fixes[0]["prompt"]
    assert "CALC-001" in fixes[0]["prompt"], fixes[0]["prompt"]
    left = [
        record
        for record in read(ran.made.root, "fault")
        if record.get("source") == "scenarios" and record.get("stays") in STAYS
    ]
    assert left, read(ran.made.root, "fault")
    assert SYMPTOM in str(left[0].get("text")), left
