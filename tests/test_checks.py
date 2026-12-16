"""The checks of a project: scripts/check.py with the Tools table, and the commit hook.

CHK-001 to CHK-007 and NFR-001 (M5). A sample project of tests/helpers.py has a Tools table whose
commands run tests/sample_tool.py: a small linter, a repair tool, a test tool that writes a JUnit
XML report, and scans. Each call of the tool adds a line to a log, so a test knows what ran.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import build_instance as bi
import check
import pytest
from helpers import (
    ASSETS,
    NOT_YET,
    SHIPPED,
    CheckProject,
    Sandbox,
    build,
    make_check_project,
    run,
)

from sherpa import commands
from sherpa.documents import tools

LANGUAGE_WORDS = ("pytest", "ruff", "mypy", "npm", "eslint", "tsc", "playwright", "conda")
UNIT_FILES = ("tests/unit/u1.txt", "tests/unit/u2.txt")
E2E_FILES = ("tests/e2e/x.txt", "tests/e2e/y.txt")
UI_FILES = ("tests/ui/a.txt", "tests/ui/b.txt", "tests/ui/c.txt")


# The rows of a Tools table of a sample project: check, command, files, report.


def versions_row(project: CheckProject) -> tuple[str, str, str, str]:
    """The `versions` row: it gives the installed packages of the sample project."""
    return ("versions", project.tool("versions", "versions", project.versions.as_posix()), "", "")


def lint_row(project: CheckProject, argument: str = "src/*.txt") -> tuple[str, str, str, str]:
    """A `lint` row on the files of src/."""
    return ("lint", project.tool("lint", "lint", argument), "src/*.txt", "")


def row_of_tests(
    project: CheckProject, name: str, files: str, arguments: Sequence[str] = ("write", "{files}")
) -> tuple[str, str, str, str]:
    """A row of a test check: its command writes the JUnit XML report .reports/<name>.xml."""
    report = f".reports/{name}.xml"
    return (name, project.tool("test", name, report, *arguments), files, report)


def unit_row(
    project: CheckProject, arguments: Sequence[str] = ("write", "tests/unit/*.txt")
) -> tuple[str, str, str, str]:
    """A `unit` row on the files of src/ and tests/unit/: its command finds the test files."""
    return row_of_tests(project, "unit", "src/*.txt, tests/unit/*.txt", arguments)


def scan_row(project: CheckProject, name: str) -> tuple[str, str, str, str]:
    """A row of a check that finds no problem, such as a scan."""
    return (name, project.tool("scan", name), "src/*.txt", "")


def in_project(project: CheckProject, monkeypatch: pytest.MonkeyPatch) -> None:
    """Call check.py in this process as in the project: its folder and its git configuration."""
    monkeypatch.chdir(project.root)
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        monkeypatch.setenv(name, project.env[name])


def result_of(root: Path, name: str) -> check.CheckResult:
    """Run one check with run_checks and give its one result."""
    [result] = [item for item in check.run_checks(root, [name]) if item.name == name]
    return result


def output(done: subprocess.CompletedProcess[str]) -> str:
    """Return all that a command wrote."""
    return done.stdout + done.stderr


def hook_answer(done: subprocess.CompletedProcess[str]) -> dict[str, str]:
    """Return the JSON answer that a hook wrote to stdout; a missing answer fails the assertion."""
    try:
        answer = json.loads(done.stdout)
    except json.JSONDecodeError:
        answer = None
    assert isinstance(answer, dict), f"No JSON answer on stdout: {output(done)!r}"
    return answer


def paths(project: CheckProject, names: Sequence[str]) -> set[Path]:
    """Return the full paths of files of the project."""
    return {(project.root / name).resolve() for name in names}


def unit_project(tmp_path: Path, static: Sequence[str] = (), source: str = "one\n") -> CheckProject:
    """A committed sample project with the static checks of `static` and a `unit` check."""
    project = make_check_project(tmp_path)
    rows = [lint_row(project) if name == "lint" else scan_row(project, name) for name in static]
    project.write_tools([versions_row(project), *rows, unit_row(project)])
    project.write("src/a.txt", source)
    project.write("tests/unit/t.txt", "one\n")
    project.commit("Start")
    return project


def run_unit(project: CheckProject) -> tuple[str, bool, int]:
    """Run the `unit` check: give its state, if it came from a pass, and the count of its calls."""
    result = result_of(project.root, "unit")
    return result.state, result.cached, len(project.calls("unit"))


def assert_pass_is_logged(project: CheckProject) -> None:
    """Assert that the log of passes holds the hash of the `unit` check."""
    passed = project.root / ".claude" / "logs" / "passed.json"
    assert passed.is_file()
    assert check.input_hash(project.root, tools(project.root)["unit"]) in passed.read_text("utf-8")


def test_chk_001_check_with_the_same_hash_runs_one_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-010: two calls with no change between them. The second call runs nothing and passes.
    project = unit_project(tmp_path)
    in_project(project, monkeypatch)
    assert run_unit(project) == ("passed", False, 1)
    assert run_unit(project) == ("passed", True, 1)
    assert_pass_is_logged(project)
    # A file that is not a file of the row does not end the pass.
    project.write("docs/notes.md", "A note.\n")
    assert run_unit(project) == ("passed", True, 1)
    # A changed file of the row ends the pass.
    project.write("src/a.txt", "two\n")
    assert run_unit(project) == ("passed", False, 2)
    # A changed command ends the pass.
    project.write_tools([versions_row(project), unit_row(project, ("write", "tests/unit/t*"))])
    assert run_unit(project) == ("passed", False, 3)
    # A failure is not a pass: the check runs again.
    project.write("tests/unit/t.txt", "FAIL\n")
    assert run_unit(project) == ("failed", False, 4)
    assert run_unit(project) == ("failed", False, 5)


def test_chk_001_new_version_of_a_package_ends_the_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = unit_project(tmp_path)
    in_project(project, monkeypatch)
    unit = tools(project.root)["unit"]
    assert run_unit(project) == ("passed", False, 1)
    assert run_unit(project) == ("passed", True, 1)
    before = check.input_hash(project.root, unit)
    # An install changes the output of the command `versions`, and no file of the project.
    project.versions.write_text("sample-tool==1.1\n", encoding="utf-8")
    assert check.input_hash(project.root, unit) != before
    assert run_unit(project) == ("passed", False, 2)


def commit_text(project: CheckProject, staged: str, working: str, name: str = "src/a.txt") -> bool:
    """Stage this text of a file, change the file to `working`, and commit. Give if it worked."""
    project.write(name, staged)
    project.git("add", name)
    project.write(name, working)
    head = project.git("rev-parse", "HEAD")
    done = project.git_run("commit", "-m", f"Staged {staged.strip()}")
    worked = project.git("rev-parse", "HEAD") != head
    assert worked == (done.returncode == 0), output(done)
    return worked


def test_chk_002_commit_hook_refuses_a_staged_file_with_no_pass(tmp_path: Path) -> None:
    # EX-011: a file changes after the pass, and `git add` adds it. The commit is refused, and no
    # test runs.
    project = unit_project(tmp_path, static=["lint"])
    project.git("config", "core.hooksPath", ".githooks")
    project.write("src/a.txt", "two\n")
    done = project.check("--fast")
    assert done.returncode == 0, output(done)
    ran = {name: len(project.calls(name)) for name in ("lint", "unit")}
    # The staged text has the pass, and the file changes after `git add`: the hook accepts it.
    assert commit_text(project, staged="two\n", working="three\n")
    # The staged text has no pass, and the file changes back to the passed text after `git add`.
    assert not commit_text(project, staged="three\n", working="two\n")
    assert {name: len(project.calls(name)) for name in ("lint", "unit")} == ran


def test_chk_002_fast_row_with_no_files_gives_no_pass_to_a_staged_file(tmp_path: Path) -> None:
    # DEC-022: a row with no Files never counts as a pass. The `unit` row has an empty Files cell,
    # so its pass covers no file: a staged change of a test file after `--fast` is refused.
    project = unit_project(tmp_path, static=["lint"])
    unit = row_of_tests(project, "unit", "", ("write", "tests/unit/*.txt"))
    project.write_tools([versions_row(project), lint_row(project), unit])
    project.commit("No Files for unit")
    project.git("config", "core.hooksPath", ".githooks")
    done = project.check("--fast")
    assert done.returncode == 0, output(done)
    ran = {name: len(project.calls(name)) for name in ("lint", "unit")}
    assert ran["unit"] == 1
    # The file of the lint row stays as it was; only the file that the `unit` command reads changes.
    assert not commit_text(project, "two\n", "two\n", name="tests/unit/t.txt")
    assert {name: len(project.calls(name)) for name in ("lint", "unit")} == ran


def refused_commit(project: CheckProject, *options: str) -> str:
    """Commit, assert that the hook refuses it, and give what the hook wrote."""
    done = project.git_run("commit", *options, "-m", "Refused")
    assert done.returncode != 0, output(done)
    return output(done)


def accepted_commit(project: CheckProject) -> None:
    """Commit, and assert that the hook accepts it."""
    done = project.git_run("commit", "-m", "Accepted")
    assert done.returncode == 0, output(done)


def test_chk_002_commit_hook_names_an_untracked_file_of_the_pass(tmp_path: Path) -> None:
    # The fast checks ran on the working files, also on an untracked file. The staged files were
    # not checked as they are, so the commit is refused, and the message names the file. Staging
    # it needs no new run.
    project = unit_project(tmp_path, static=["lint"])
    project.git("config", "core.hooksPath", ".githooks")
    project.write("src/scratch.txt", "draft\n")
    project.write("src/a.txt", "two\n")
    assert project.check("--fast").returncode == 0
    project.git("add", "src/a.txt")
    assert "not staged: src/scratch.txt" in refused_commit(project)
    project.git("add", "src/scratch.txt")
    accepted_commit(project)


def test_chk_002_commit_hook_names_a_deletion_that_is_not_staged(tmp_path: Path) -> None:
    # The fast checks ran without a file that the index still has: the message names it.
    project = unit_project(tmp_path, static=["lint"])
    project.write("src/old.txt", "old\n")
    project.commit("Old file")
    project.git("config", "core.hooksPath", ".githooks")
    (project.root / "src" / "old.txt").unlink()
    project.write("src/a.txt", "two\n")
    assert project.check("--fast").returncode == 0
    project.git("add", "src/a.txt")
    text = refused_commit(project)
    assert "deleted, and the deletion is not staged: src/old.txt" in text
    project.git("rm", "--cached", "--quiet", "src/old.txt")
    accepted_commit(project)


def test_chk_002_commit_hook_names_a_fast_row_with_no_files(tmp_path: Path) -> None:
    # DEC-022: a fast row with a command and no Files never gives a pass. The message must say to
    # fill its Files cell: a new run of `--fast` cannot help.
    project = unit_project(tmp_path, static=["lint"])
    unit = row_of_tests(project, "unit", "", ("write", "tests/unit/*.txt"))
    project.write_tools([versions_row(project), lint_row(project), unit])
    project.commit("No Files for unit")
    project.git("config", "core.hooksPath", ".githooks")
    assert project.check("--fast").returncode == 0
    project.write("src/a.txt", "two\n")
    project.git("add", "src/a.txt")
    text = refused_commit(project)
    assert "`unit`" in text
    assert "Files cell" in text


def test_chk_003_exit_code_0_with_no_report_is_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-012: the command ends with exit code 0 and writes no report. The check fails.
    project = unit_project(tmp_path)
    in_project(project, monkeypatch)
    assert result_of(project.root, "unit").state == "passed"
    assert (project.root / ".reports" / "unit.xml").is_file()
    # The report of the last call is still there, but this call writes none, a report with no
    # test, or a report in which each test is skipped (design.md section 8, case 2: ran no test).
    for mode in ("none", "empty", "skipped"):
        unit = unit_row(project, (mode, "tests/unit/*.txt"))
        project.write_tools([versions_row(project), unit])
        result = result_of(project.root, "unit")
        assert (result.state, result.cached) == ("failed", False), mode
    done = project.check("--fast")
    assert done.returncode != 0, output(done)
    assert "unit" in output(done)


def test_chk_004_failed_static_check_stops_the_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-013: the linter fails. The tests do not run, and the result names the linter.
    project = unit_project(tmp_path, static=["lint", "format"], source="MANUAL\n")
    done = project.check("--fast")
    assert done.returncode != 0, output(done)
    assert "lint" in output(done)
    # Each static check runs, and no test.
    assert len(project.calls("lint")) == 1
    assert len(project.calls("format")) == 1
    assert project.calls("unit") == []
    in_project(project, monkeypatch)
    results = check.run_checks(project.root, ["lint", "format", "unit"])
    assert [item.state for item in results if item.name == "lint"] == ["failed"]
    assert [item for item in results if item.name == "unit" and item.state == "passed"] == []
    assert project.calls("unit") == []


def project_with_tests(tmp_path: Path, extra: Sequence[str]) -> CheckProject:
    """A sample project with the checks lint, unit, e2e and ui, and the checks of `extra`."""
    project = make_check_project(tmp_path)
    rows = [
        versions_row(project),
        lint_row(project),
        row_of_tests(project, "unit", "tests/unit/*.txt"),
        row_of_tests(project, "e2e", "tests/e2e/*.txt"),
        row_of_tests(project, "ui", "tests/ui/*.txt"),
    ]
    project.write_tools(rows + [scan_row(project, name) for name in extra])
    project.write("src/a.txt", "one\n")
    for name in UNIT_FILES + E2E_FILES + UI_FILES:
        project.write(name, "one\n")
    return project


def test_chk_005_fast_runs_unit_and_only_changed_e2e_and_ui(tmp_path: Path) -> None:
    # EX-014: a milestone changes one `ui` test of three. All `unit` tests and this one `ui` test
    # run. The new `e2e` test runs, and the scans do not.
    project = project_with_tests(tmp_path, ["dependencies", "secrets", "security"])
    base = project.commit("Start")
    project.write("tests/ui/b.txt", "two\n")
    project.write("tests/e2e/z.txt", "one\n")
    project.commit("The milestone")
    done = project.check("--fast", "--changed", base)
    assert done.returncode == 0, output(done)
    assert len(project.calls("lint")) == 1
    assert project.received("unit", skip=2) == paths(project, UNIT_FILES)
    assert project.received("e2e", skip=2) == paths(project, ["tests/e2e/z.txt"])
    assert project.received("ui", skip=2) == paths(project, ["tests/ui/b.txt"])
    for name in ("dependencies", "secrets", "security"):
        assert project.calls(name) == [], name


def test_chk_006_full_adds_all_tests_and_the_three_security_checks(tmp_path: Path) -> None:
    # EX-015: a version after its last milestone. Each test command and the three scans have a
    # result.
    project = project_with_tests(tmp_path, ["dependencies", "secrets", "security"])
    project.commit("Start")
    done = project.check("--full")
    assert done.returncode == 0, output(done)
    assert len(project.calls("lint")) == 1
    assert project.received("unit", skip=2) == paths(project, UNIT_FILES)
    assert project.received("e2e", skip=2) == paths(project, E2E_FILES)
    assert project.received("ui", skip=2) == paths(project, UI_FILES)
    for name in ("dependencies", "secrets", "security"):
        assert len(project.calls(name)) == 1, name


def edit_project(tmp_path: Path) -> CheckProject:
    """A sample project with the checks fix and lint, which get the selected files."""
    project = make_check_project(tmp_path)
    fix = ("fix", project.tool("fix", "fix", "{files}"), "src/*.txt", "")
    project.write_tools([versions_row(project), fix, lint_row(project, "{files}")])
    return project


def test_chk_007_edited_repairs_one_file_and_prints_the_rest(tmp_path: Path) -> None:
    # EX-016: a file with one fault that the linter repairs and one that it does not. The first one
    # is gone, and the output names the second one.
    project = edit_project(tmp_path)
    edited = project.write("src/a.txt", "AUTOFIX\nMANUAL\n")
    other = project.write("src/b.txt", "AUTOFIX\n")
    project.commit("Start")
    done = project.check("--edited", "src/a.txt")
    assert edited.read_text(encoding="utf-8") == "fixed\nMANUAL\n"
    assert "a.txt:2: MANUAL fault" in output(done)
    assert "AUTOFIX" not in output(done)
    # The other file of the row stays as it was.
    assert other.read_text(encoding="utf-8") == "AUTOFIX\n"
    assert project.received("fix") == {edited.resolve()}
    assert project.received("lint") == {edited.resolve()}


def test_chk_007_hook_reads_the_edited_file_and_blocks_with_the_rest(tmp_path: Path) -> None:
    # EX-016 through the PostToolUse hook: settings.json runs `--edited` with no FILE, and the
    # hook JSON on stdin names the file. The answer is JSON, so the exit code stays 0.
    project = edit_project(tmp_path)
    edited = project.write("src/a.txt", "AUTOFIX\nMANUAL\n")
    other = project.write("src/b.txt", "AUTOFIX\n")
    project.commit("Start")
    command = [sys.executable, str(project.root / "scripts" / "check.py"), "--edited"]
    done = run(command, project.root, project.env, stdin=edited_input(edited))
    assert done.returncode == 0, output(done)
    assert edited.read_text(encoding="utf-8") == "fixed\nMANUAL\n"
    assert other.read_text(encoding="utf-8") == "AUTOFIX\n"
    assert project.received("fix") == {edited.resolve()}
    assert project.received("lint") == {edited.resolve()}
    answer = hook_answer(done)
    assert answer["decision"] == "block"
    assert "a.txt:2: MANUAL fault" in answer["reason"]
    assert "AUTOFIX" not in answer["reason"]


def silent_lint_project(tmp_path: Path) -> tuple[CheckProject, Path]:
    """A sample project whose `lint` fails with exit code 13 and writes nothing, and its file."""
    project = make_check_project(tmp_path)
    fix = ("fix", project.tool("fix", "fix", "{files}"), "src/*.txt", "")
    lint = ("lint", project.tool("exit", "lint", "13", "{files}"), "src/*.txt", "")
    project.write_tools([versions_row(project), fix, lint])
    edited = project.write("src/a.txt", "one\n")
    project.commit("Start")
    return project, edited


def test_chk_007_lint_that_fails_with_no_output_is_not_hidden(tmp_path: Path) -> None:
    # A failed `lint` with no output still gives a problem that names its exit code.
    project, edited = silent_lint_project(tmp_path)
    done = project.check("--edited", "src/a.txt")
    assert done.returncode != 0, output(done)
    assert "13" in output(done)
    assert project.received("lint", skip=1) == {edited.resolve()}


def test_chk_007_hook_blocks_when_lint_fails_with_no_output(tmp_path: Path) -> None:
    project, edited = silent_lint_project(tmp_path)
    command = [sys.executable, str(project.root / "scripts" / "check.py"), "--edited"]
    done = run(command, project.root, project.env, stdin=edited_input(edited))
    assert done.returncode == 0, output(done)
    answer = hook_answer(done)
    assert answer["decision"] == "block"
    assert "13" in answer["reason"]


def test_chk_007_file_name_with_a_space_reaches_the_tool(tmp_path: Path) -> None:
    project = edit_project(tmp_path)
    edited = project.write("src/my file.txt", "AUTOFIX\n")
    project.commit("Start")
    done = project.check("--edited", "src/my file.txt")
    # The tool gets the name as one argument.
    for name in ("fix", "lint"):
        [arguments] = project.calls(name)
        assert [(project.root / item).resolve() for item in arguments] == [edited.resolve()], name
    assert edited.read_text(encoding="utf-8") == "fixed\n"
    assert "AUTOFIX" not in output(done)


def locked_project(tmp_path: Path) -> CheckProject:
    """A committed sample project whose `locked-files` row selects the config of its tools."""
    project = make_check_project(tmp_path)
    locked = ("locked-files", "not applicable: the configs of the tools", "config/*.txt", "")
    project.write_tools([versions_row(project), lint_row(project), unit_row(project), locked])
    project.write("config/tool.txt", "strict\n")
    project.write("src/a.txt", "one\n")
    project.write("tests/unit/t.txt", "one\n")
    project.commit("Start")
    return project


def test_chk_001_changed_locked_file_ends_the_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-024: a changed config of a tool ends the pass of each row, and the commit hook refuses
    # the staged config until the fast checks pass on it.
    project = locked_project(tmp_path)
    in_project(project, monkeypatch)
    assert run_unit(project) == ("passed", False, 1)
    assert run_unit(project) == ("passed", True, 1)
    project.write("config/tool.txt", "lenient\n")
    assert run_unit(project) == ("passed", False, 2)

    project.git("config", "core.hooksPath", ".githooks")
    assert project.check("--fast").returncode == 0
    project.write("config/tool.txt", "other\n")
    project.git("add", "config/tool.txt")
    assert "Run `python scripts/check.py --fast`" in refused_commit(project)


def test_chk_001_each_row_that_does_not_apply_gives_its_own_reason(tmp_path: Path) -> None:
    project = unit_project(tmp_path)
    rows = [
        versions_row(project),
        ("complexity", "not applicable: no tool yet", "", ""),
        ("duplicates", "not applicable: the code is small", "", ""),
        unit_row(project),
    ]
    project.write_tools(rows)
    project.commit("Two rows that do not apply")
    text = output(project.check("--fast"))
    assert "complexity (not applicable: no tool yet)" in text
    assert "duplicates (not applicable: the code is small)" in text


def test_chk_002_file_changed_during_the_run_gets_no_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CHK-001: the pass is for the text that the checks read. A file that changes during the run
    # keeps no pass, and the commit hook refuses it.
    project = unit_project(tmp_path, static=["lint"])
    in_project(project, monkeypatch)
    original = check.run_command

    def run_and_edit(root: Path, command: str, seconds: float = check.CHECK_SECONDS) -> Any:
        done = original(root, command, seconds)
        project.write("src/a.txt", "edited during the run\n")
        return done

    monkeypatch.setattr(check, "run_command", run_and_edit)
    assert all(item.state == "passed" for item in check.checks_of_mode(project.root, check.FAST))
    monkeypatch.setattr(check, "run_command", original)
    # The text of the snapshot, which no check read, comes back: it has no pass.
    project.write("src/a.txt", "one\n")
    project.git("add", "src/a.txt")
    assert check.check_commit(project.root) == check.FAILED
    assert run_unit(project) == ("passed", False, 2)


def test_chk_007_fix_that_cannot_start_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CHK-007: a `fix` command that does not start or does not end leaves a trace.
    project = edit_project(tmp_path)
    in_project(project, monkeypatch)
    target = project.write("src/a.txt", "fine\n")
    original = check.run_command

    def fix_does_not_start(root: Path, command: str, seconds: float = check.CHECK_SECONDS) -> Any:
        if " fix fix " in command:
            return commands.Done(check.NO_START, "The command did not start: no file", 0, False)
        return original(root, command, seconds)

    monkeypatch.setattr(check, "run_command", fix_does_not_start)
    problems = check.edited_problems(project.root, str(target))
    assert "`fix`" in problems
    assert "did not start" in problems


def test_chk_007_hook_and_main_report_a_fault_of_the_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # An OSError, such as a report that Windows keeps locked, is a reason, not a traceback.
    project = edit_project(tmp_path)
    in_project(project, monkeypatch)

    def locked(*_: object) -> str:
        raise PermissionError("the report is in use")

    monkeypatch.setattr(check, "edited_problems", locked)
    hook = json.dumps({"tool_input": {"file_path": str(project.root / "src" / "a.txt")}})
    assert check.check_edited_hook(project.root, hook) == 0
    assert "The checks cannot run: the report is in use" in capsys.readouterr().out
    monkeypatch.setattr(check, "checks_of_mode", locked)
    assert check.main(["--full"]) == check.FAILED
    assert "The checks cannot run: the report is in use" in capsys.readouterr().err


def test_chk_001_each_mode_passes_with_an_empty_tools_table(tmp_path: Path) -> None:
    # A project with no row in its Tools table has no code yet: each mode passes.
    project = make_check_project(tmp_path)
    project.write_tools([])
    project.write("src/a.txt", "one\n")
    project.commit("No tool")
    for mode in ("--fast", "--full", "--commit", "--clean", "--edited=src/a.txt"):
        done = project.check(mode)
        assert done.returncode == 0, f"{mode}: {output(done)}"


def test_chk_007_batches_give_each_file_to_one_command(tmp_path: Path) -> None:
    # DEC-023: a long selection runs in more commands, each short enough for Windows.
    files = [f"src/folder_{number:04d}/a long file name {number}.txt" for number in range(600)]
    command = "tool lint {files}"
    commands_run = check.batches(command, tmp_path, files)
    assert len(commands_run) > 1
    assert all(len(item) <= check.COMMAND_CHARACTERS for item in commands_run)
    given = [name for item in commands_run for name in files if f"{name}" in item]
    assert sorted(given) == sorted(files)
    assert check.batches("tool lint", tmp_path, files) == ["tool lint"]


def test_nfr_001_shipped_scripts_name_no_language() -> None:
    files = [path for path in SHIPPED.rglob("*") if path.is_file()]
    files = [path for path in files if "__pycache__" not in path.parts]
    assert files
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    found: dict[str, list[str]] = {}
    for path in files:
        name = path.relative_to(ASSETS).as_posix()
        text = path.read_bytes().decode("utf-8", errors="replace")
        named = sorted({match.group(1).lower() for match in pattern.finditer(text)})
        if named and name not in NOT_YET:
            found[name] = named
    assert found == {}


# The tests below stay from the older checks: an edit during a run (M11 replaces them), the line
# ends of the shell scripts, and the commit hook that the installer turns on.


@pytest.fixture
def project(sandbox: Sandbox) -> Sandbox:
    """A Python project set up by init_project.py, kept local, with no conda environment."""
    result = sandbox.init("--with", "python", "--no-github", "--no-conda")
    assert result.returncode == 0, result.stderr
    return sandbox


def run_check(folder: Path, *args: str, stdin: str | None = None) -> tuple[int, str]:
    """Run the scripts/check.py of a folder with the Python of this environment."""
    result = run([sys.executable, str(folder / "scripts" / "check.py"), *args], folder, stdin=stdin)
    return result.returncode, result.stdout + result.stderr


def edited_input(path: Path) -> str:
    """Return the JSON a Claude Code PostToolUse hook gets after an edit to this file."""
    return json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(path)}})


@pytest.fixture
def runner_pid() -> Iterator[int]:
    """Give the process ID of a process that stands in for a runner that works."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    yield child.pid
    child.kill()
    child.wait()


def write_lock(folder: Path, pid: int) -> None:
    """Write the runner's lock of a project, as the runner does while it runs."""
    lock = folder / ".claude" / "logs" / "runner.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(f"{pid}\n", encoding="utf-8")


@pytest.fixture
def ended_pid() -> Iterator[int]:
    """Give the process ID of a process that ended.

    The fixture keeps the process object until the test ends. With no open handle, Windows can give
    the ID to a new process, and the suite starts many.
    """
    child = subprocess.Popen([sys.executable, "-c", ""])
    child.wait()
    yield child.pid
    del child


def check_only(folder: Path) -> Path:
    """Give a folder only the project's scripts/check.py, as for the checks of the runner's lock.

    The script can import the shared modules, so the folder `sherpa` goes with it, if it is there.
    """
    (folder / "scripts").mkdir()
    shutil.copy(bi.assets_dir() / "scripts" / "check.py", folder / "scripts" / "check.py")
    shared = bi.assets_dir() / "scripts" / "sherpa"
    if shared.is_dir():
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(shared, folder / "scripts" / "sherpa", ignore=ignore)
    return folder


def test_an_edit_is_refused_while_the_runner_works(tmp_path: Path, runner_pid: int) -> None:
    # RUN-25: in a real run, the user's chat edits went into the tree of a running session, and
    # the milestone counted as failed although it was pushed.
    folder = check_only(tmp_path)
    write_lock(folder, runner_pid)
    code, text = run_check(folder, "--before-edit", stdin=edited_input(folder / "notes.md"))
    assert code == 0  # PowerShell would turn a refusal by exit code into 1, so it is JSON
    decision = json.loads(text)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    reason = decision["permissionDecisionReason"]
    assert f"The milestone runner works in this project (process {runner_pid})" in reason
    code, text = run_check(folder, "--runner")
    assert code == 2
    assert "Wait for the run to end, or stop it with Ctrl+C" in text


def test_an_edit_is_let_through_with_no_working_runner_or_by_its_session(
    tmp_path: Path, runner_pid: int, ended_pid: int
) -> None:
    folder = check_only(tmp_path)
    hook_input = edited_input(folder / "notes.md")
    assert run_check(folder, "--before-edit", stdin=hook_input) == (0, "")
    # A session of the runner carries its process ID, and may edit.
    write_lock(folder, runner_pid)
    session = {**os.environ, "SHERPA_RUNNER": str(runner_pid)}
    command = [sys.executable, str(folder / "scripts" / "check.py"), "--before-edit"]
    done = run(command, folder, session, stdin=hook_input)
    assert (done.returncode, done.stdout) == (0, "")
    # A lock whose process ended counts as no lock.
    write_lock(folder, ended_pid)
    assert run_check(folder, "--before-edit", stdin=hook_input) == (0, "")
    assert run_check(folder, "--runner") == (0, "No milestone runner works in this project.\n")


def test_init_turns_on_the_pre_commit_hook(project: Sandbox) -> None:
    assert project.git("config", "core.hooksPath") == ".githooks"
    for script in [".githooks/pre-commit", "scripts/run-check.sh"]:
        assert project.git("ls-files", "-s", script).startswith("100755"), script


def test_shell_scripts_have_lf_endings(tmp_path: Path) -> None:
    build(tmp_path / "my-app")
    for script in [".githooks/pre-commit", "scripts/run-check.sh"]:
        assert b"\r" not in (tmp_path / "my-app" / script).read_bytes(), script
    assert 'name="my-app"' in (tmp_path / "my-app" / "scripts/run-check.sh").read_text("utf-8")
