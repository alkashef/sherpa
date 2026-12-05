"""scripts/milestones-runner.py, as a new project gets it: its parts, and whole runs.

The whole runs use a fake `claude` (tests/fake_claude.py) that plays the test session, the build
session, the review sessions and the repair session of each milestone, and finishes, blocks, or
skips it, in a project set up by init_project.py, with the real git hooks.
"""

import csv
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from helpers import Sandbox, build, logged_calls, run, shim

FAKE_CLAUDE = Path(__file__).resolve().with_name("fake_claude.py")
DENIED_TO_TEST = ["Read(./src/**)", "Edit(./docs/spec.md)"]
DENIED_TO_BUILD = ["Edit(./tests/**)", "Edit(./docs/spec.md)"]
DENIED_TO_REVIEW = ["Edit", "Write", "NotebookEdit"]
M1_TEST = "from src.m1 import value\n\n\ndef test_m1_value() -> None:\n    assert value() == 1\n"
M1_SESSIONS = ["test M1", "build M1", "review M1"]
M2_SESSIONS = ["test M2", "build M2", "review M2"]
M1_FINDINGS = [  # what the fake review reports in the state "findings"
    "FINDING: medium | src/m1.py:1 | Comments | Say what the module is for.",
    "FINDING: low | src/m1.py:5 | Dead Code | Delete the name that nothing uses.",
]
PLAN = """# Plan — project-init

**Next milestone number: M3**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** First | Does one thing | sonnet | low | no | open |
| **M2** Second | Does another | haiku | medium | no | open |

## Milestones

### M1 — First

- **Refs:** R1.
- **Owner:** `src/m1.py`.

### M2 — Second

- **Refs:** R2.
- **Owner:** `src/m2.py`.
"""
HUMAN_TEST = "- **Human test:** Start the app and open the first page.\n  The page shows 1."
NO_MILESTONES = PLAN[: PLAN.index("| **M1**")] + "\n## Milestones\n\nNone planned.\n"
LIVE_APPROVAL = "\n## Live checks\n\n- **Approval:** Run them.\n- **Budget ceiling:** 1 USD\n"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def load_runner(project: Path) -> ModuleType:
    """Import the runner a built project got."""
    path = project / "scripts" / "milestones-runner.py"
    spec = importlib.util.spec_from_file_location("milestones_runner", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["milestones_runner"] = module  # dataclasses look their module up while defined
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def built(tmp_path: Path) -> Path:
    """A project built with the python module, named my-app."""
    build(tmp_path / "my-app", "--with", "python")
    return tmp_path / "my-app"


def commit_plan(sandbox: Sandbox, plan: str, message: str) -> None:
    """Write docs/plan.md, commit every change with the message, and push."""
    (sandbox.folder / "docs" / "plan.md").write_text(plan, encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", message)
    sandbox.git("push")


@pytest.fixture
def planned(sandbox: Sandbox) -> Sandbox:
    """A pushed project named after this repository's environment, with two planned milestones.

    The runner refuses to start outside the project's environment; the tests run in this
    repository's environment, `sherpa`, so the project takes that name.
    """
    result = sandbox.init("--name", "sherpa", "--with", "python", "--no-conda")
    assert result.returncode == 0, result.stderr
    shim(sandbox.fake_bin, "claude", FAKE_CLAUDE)
    root = sandbox.folder.parent
    sandbox.env.update(
        {
            "FAKE_CLAUDE_LOG": str(root / "claude.log"),
            # The pre-commit hook finds Python through the active environment.
            "CONDA_DEFAULT_ENV": "sherpa",
            "CONDA_PREFIX": sys.prefix,
        }
    )
    commit_plan(sandbox, PLAN, "Plan M1 and M2")
    return sandbox


def run_runner(sandbox: Sandbox, *options: str, typed: str = "") -> tuple[int, str]:
    """Run the project's milestone runner and return its exit code and output.

    `typed` is what the user types; the default is no input at all.
    """
    command = [sys.executable, "scripts/milestones-runner.py", *options]
    result = run(command, sandbox.folder, sandbox.env, stdin=typed)
    return result.returncode, result.stdout + result.stderr


def sessions(sandbox: Sandbox) -> list[dict[str, Any]]:
    """Return the kind, the milestone, the prompt and the folder of each session of the fake."""
    log = sandbox.folder.parent / "claude-sessions.jsonl"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()]


def kinds(sandbox: Sandbox) -> list[str]:
    """Return every session the fake claude played, in order, such as "build M1"."""
    return [f"{session['kind']} M{session['milestone']}" for session in sessions(sandbox)]


def denied_tools(call: list[str]) -> list[str]:
    """Return the tools that one call of claude was denied."""
    return call[call.index("--disallowedTools") + 1 :]


def row_cells(line: str) -> list[str]:
    """Return the cells of one row of the table of the run."""
    return [cell.strip() for cell in line.strip("│").split("│")]


def table_cells(output: str, milestone: str) -> list[str]:
    """Return the cells of the last table row of a milestone that the runner printed."""
    rows = [line for line in output.splitlines() if line.startswith(f"│ {milestone} ")]
    return row_cells(rows[-1])


def step_lines(output: str) -> list[list[str]]:
    """Return the name, the time and the state of each step line that the runner printed.

    A step line has no ID and a name. The Total row has no ID and no name.
    """
    rows = [row_cells(line) for line in output.splitlines() if line.startswith("│    │")]
    return [[row[1], row[4], row[7]] for row in rows if row[1]]


def step_states(output: str) -> list[str]:
    """Return the state of each of the five steps in the last table that the runner printed."""
    return [state for _, _, state in step_lines(output)[-5:]]


def subjects(sandbox: Sandbox, *revision: str) -> list[str]:
    """Return the first line of each commit message, the newest first."""
    return sandbox.git("log", "--format=%s", *revision).splitlines()


def branches(sandbox: Sandbox) -> list[str]:
    """Return the names of the local branches."""
    return sandbox.git("branch", "--format=%(refname:short)").splitlines()


def plan_rows(runner: ModuleType, project: Path) -> list[object]:
    """Return the rows of the project's plan table, as the runner reads them."""
    lines = (project / "docs" / "plan.md").read_text(encoding="utf-8").splitlines()
    rows: list[object] = runner.parse_plan_rows(lines)
    return rows


def test_new_plan_has_the_table_the_runner_reads(built: Path) -> None:
    runner = load_runner(built)
    assert "## Milestones at a glance" in (built / "docs" / "plan.md").read_text("utf-8")
    assert plan_rows(runner, built) == []


def test_workflow_row_template_is_a_row_the_runner_reads(built: Path) -> None:
    runner = load_runner(built)
    workflow = (built / "docs" / "workflow.md").read_text(encoding="utf-8")
    [template] = [line for line in workflow.splitlines() if line.startswith("| **M<n>**")]
    filled = template.replace("<n>", "7").replace("<title>", "Login")
    filled = filled.replace("<model>", "sonnet").replace("<effort>", "high")
    filled = filled.replace("<yes or no>", "yes")
    assert runner.parse_row(filled) == runner.Row(7, "Login", "sonnet", "high", "open", "yes")


def test_a_row_has_six_cells(built: Path) -> None:
    runner = load_runner(built)
    row = runner.parse_row("| **M4** Pay | Takes a payment | Opus | Max | No | Approved |")
    assert row == runner.Row(4, "Pay", "opus", "max", "approved", "no")
    # A row of the old table, with no Human test cell, is not a milestone row.
    assert runner.parse_row("| **M4** Pay | Takes a payment | opus | max | open |") is None
    assert [row.human_test for row in runner.parse_plan_rows(PLAN.splitlines())] == ["no", "no"]


def test_new_gitignore_has_the_runner_entries(built: Path) -> None:
    runner = load_runner(built)
    lines = (built / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert runner.missing_ignore_entries(lines) == []


def test_runner_checks_the_project_environment(built: Path) -> None:
    runner = load_runner(built)
    assert runner.in_project_env("C:/miniconda3/envs/my-app")
    assert not runner.in_project_env("C:/miniconda3/envs/other")


def test_unusable_model_or_effort_is_named(built: Path) -> None:
    runner = load_runner(built)
    assert "Model 'gpt'" in runner.row_problem(runner.Row(1, "A", "gpt", "low", "open"))
    assert "Effort 'huge'" in runner.row_problem(runner.Row(1, "A", "opus", "huge", "open"))
    assert runner.row_problem(runner.Row(1, "A", "opus", "max", "open")) is None


def test_prompt_names_the_milestone_and_its_commit(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    prompt = runner.build_prompt(row, False)
    assert "milestone M3 (Login) from docs/plan.md" in prompt
    assert "`M3: Login`" in prompt
    assert "Approval entry" in prompt
    assert "change no file in tests/" in prompt
    assert "the loop in docs/workflow.md (steps 4 to 6)" in prompt
    assert "read the sections of docs/design.md that the Refs of the block name" in prompt
    assert "<n>" not in prompt
    assert "A previous session" not in prompt
    assert "A previous session" in runner.build_prompt(row, True)
    # An approved milestone continues from its partial work: its Blocked entry has an answer.
    assert "a Blocked entry and no Approval entry answers it" in runner.build_prompt(row, True)


def test_the_build_session_does_not_push_and_keeps_the_work_of_a_blocked_milestone(
    built: Path,
) -> None:
    runner = load_runner(built)
    prompt = runner.build_prompt(runner.Row(3, "Login", "sonnet", "low", "open"))
    assert "do not push and do not merge: the runner does that" in prompt
    assert "change nothing else and commit nothing. Do not undo your work" in prompt
    assert "a fake only for an external service" in prompt
    assert "No milestone session runs the tests in tests/live/" in prompt
    for old in ("run git push", "undo your other changes", "`M3: blocked`"):
        assert old not in prompt, old


def test_a_decision_never_keeps_an_older_test_against_a_new_requirement(built: Path) -> None:
    # RUN-70: in unison M16 a build session added a Proposed decision so that an older test
    # passed against a new requirement, and the review then dropped the fault because of it.
    runner = load_runner(built)
    prompt = runner.build_prompt(runner.Row(3, "Login", "sonnet", "low", "open"))
    assert "An older test that fails because of a new requirement is a test fault too." in prompt
    assert "A decision never makes a test pass against docs/spec.md: that test is a test" in prompt


def test_test_prompt_starts_the_test_skill_and_keeps_out_of_the_code(built: Path) -> None:
    runner = load_runner(built)
    prompt = runner.build_test_prompt(runner.Row(3, "Login", "sonnet", "low", "open"))
    assert "Run /write-tests for milestone M3 (Login) of docs/plan.md" in prompt
    assert "read the code in src/" in prompt
    assert "commit nothing, also not to block the milestone" in prompt
    assert "change nothing else and commit nothing. Do not undo your work" in prompt
    assert "a fake only for an external service" in prompt
    assert "goes to tests/live/: write it, but do not run it" in prompt
    assert "<n>" not in prompt
    for old in ("git push", "delete the files you added", "`M3: blocked`"):
        assert old not in prompt, old


def test_review_prompt_names_the_diff_and_the_two_reviews(built: Path) -> None:
    runner = load_runner(built)
    prompt = runner.review_prompt(runner.Row(3, "Login", "sonnet", "low", "open"), "main")
    assert "Review milestone M3 (Login): the diff `git diff main...HEAD`" in prompt
    assert prompt.index("/code-review skill") < prompt.index("/code-review-sherpa")
    assert "`BUILT-IN REVIEW: not available`" in prompt
    assert "Change no file and commit nothing." in prompt
    assert "nobody can answer" in prompt
    assert "`FINDING: <high|medium|low> | <file>:<line> | <rule or smell> | <remedy>`" in prompt
    assert "Wrong behavior against a requirement is high, never low" in prompt
    assert "`NO FINDINGS`" in prompt


def test_repair_prompt_gives_the_findings_and_the_rules(built: Path) -> None:
    runner = load_runner(built)
    findings = ["FINDING: low | src/a.py:3 | Dead Code | Delete it.", "FINDING: high | b | c | d"]
    prompt = runner.repair_prompt(runner.Row(3, "Login", "sonnet", "low", "open"), findings)
    assert "Repair the findings of the review of milestone M3 (Login)." in prompt
    assert set(findings) < set(prompt.splitlines())
    assert "the smallest change" in prompt
    assert "do not change behavior that docs/spec.md states" in prompt
    assert "change no file in tests/, and never edit docs/spec.md" in prompt
    assert "`REJECTED: <finding> | <why>`" in prompt
    assert "`python scripts/check.py` must pass" in prompt
    assert "`M3: review repairs`; do not push" in prompt


def test_the_sessions_that_commit_run_the_full_checks_once_in_the_background(built: Path) -> None:
    # RUN-56: in a real run, a check in the foreground reached the 10-minute limit of a tool call,
    # and the waits, polls and kills that followed cost about 54 minutes.
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    for prompt in (
        runner.build_prompt(row),
        runner.rebuild_prompt(row),
        runner.repair_prompt(row, []),
    ):
        assert "`git commit` in the background (run_in_background)" in prompt
        assert "never kill them, and never wait on a process name;" in prompt
        # RUN-32: in real runs, one session ran the full checks up to 8 times.
        assert "run only the test files of this milestone and the tests that failed" in prompt
        assert "run `python scripts/check.py` one time, before the commit" in prompt
    assert "run_in_background" not in runner.review_prompt(row, "main")


def test_a_retry_gets_the_reason_after_the_resume_note(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    why = "git status is not clean."
    prompts = {
        runner.RESUME_NOTE: runner.build_prompt(row, True, why),
        runner.TEST_RESUME_NOTE: runner.build_test_prompt(row, True, why),
        runner.REVIEW_RESUME_NOTE: runner.review_prompt(row, "main", True, why),
        runner.REPAIR_RESUME_NOTE: runner.repair_prompt(row, [], True, why),
    }
    for note, prompt in prompts.items():
        assert f"{note} The earlier try did not count: {why}" in prompt, note
    # A run that starts with --resume has no failed try yet, so it has no reason.
    assert "The earlier try did not count" not in runner.build_prompt(row, True)
    assert "The earlier try did not count" not in runner.build_prompt(row, False)


def test_each_session_is_denied_the_tools_of_its_kind(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    denied = {kind: denied_tools(runner.session_command(row, kind)) for kind in runner.DENIED_TOOLS}
    assert denied == {
        runner.SESSION_TEST: DENIED_TO_TEST,
        runner.SESSION_BUILD: DENIED_TO_BUILD,
        runner.SESSION_REVIEW: DENIED_TO_REVIEW,
        runner.SESSION_REPAIR: DENIED_TO_BUILD,
        runner.SESSION_REVIEW_LAST: DENIED_TO_REVIEW,
        runner.SESSION_TEST_FIX: DENIED_TO_TEST,
        runner.SESSION_REVIEW_TESTS: DENIED_TO_TEST,
        runner.SESSION_REBUILD: DENIED_TO_BUILD,
        runner.SESSION_RETEST: DENIED_TO_TEST,
        runner.SESSION_TEST_FAULT: DENIED_TO_TEST,
    }


def test_each_claude_session_loads_only_the_settings_of_the_project(built: Path) -> None:
    # The sixth real run: a plugin hook of the user's own settings sent findings to a session.
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    for kind in runner.DENIED_TOOLS:
        command = runner.session_command(row, kind)
        index = command.index("--setting-sources")
        assert command[index + 1] == "project,local", kind
        assert index < command.index("--disallowedTools"), kind
        # RUN-16: no MCP server of the user's account, such as a mail or chat connector.
        assert command.index("--strict-mcp-config") < command.index("--disallowedTools"), kind


# A parent that starts a child, which keeps the output of the parent open for 120 seconds.
TREE_SCRIPT = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
print(child.pid, flush=True)
time.sleep(120)
"""


def test_a_command_over_its_time_limit_is_stopped_with_its_children(
    built: Path, tmp_path: Path
) -> None:
    # The M30 session of a real run went on for 139 minutes after its limit of 90: on Windows,
    # killing claude left its children, which held its output open.
    runner = load_runner(built)
    launch = runner.Launch([sys.executable, "-c", TREE_SCRIPT], tmp_path, "")
    started = time.monotonic()
    done = runner.run_bounded(launch, 3, merge=True)
    assert time.monotonic() - started < runner.KILL_WAIT_SECONDS
    assert done.timed_out
    assert done.returncode == runner.TIMEOUT_EXIT_CODE
    child = int(done.stdout.split()[0])
    time.sleep(1)
    assert not process_lives(child)
    # A command that ends in time gives its output and its exit code.
    quick = runner.run_bounded(runner.Launch([sys.executable, "-c", "print(1)"], tmp_path, ""), 30)
    assert (quick.stdout.strip(), quick.returncode, quick.timed_out) == ("1", 0, False)


def process_lives(pid: int) -> bool:
    """Tell whether a process with this ID still runs (tasklist on Windows, signal 0 elsewhere)."""
    if os.name == "nt":
        tasklist = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "tasklist.exe"
        found = subprocess.run(
            [str(tasklist), "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in found.stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_the_report_and_the_tokens_come_from_the_json_result(built: Path) -> None:
    runner = load_runner(built)
    result = {
        "type": "result",
        "result": "Done.\nTLDR: ok",
        "usage": {"input_tokens": 1, "cache_read_input_tokens": 3, "output_tokens": 4},
    }
    lines, tokens = runner.report_and_tokens(["a warning", json.dumps(result)])
    assert lines == ["a warning", "Done.", "TLDR: ok"]
    assert tokens == runner.Tokens(1, 0, 3, 4)
    # modelUsage counts every model of the session, with its subagents: it comes first.
    models = {
        "claude-sonnet-5-5": {"inputTokens": 5, "cacheReadInputTokens": 7, "outputTokens": 9},
        "claude-haiku-5-5": {"inputTokens": 1, "cacheCreationInputTokens": 2, "outputTokens": 3},
    }
    _, counted = runner.report_and_tokens([json.dumps({**result, "modelUsage": models})])
    assert counted == runner.Tokens(6, 2, 7, 12)
    # Output with no JSON result, as from another test writer, stays as it is, with no tokens.
    assert runner.report_and_tokens(["plain", "{not json"]) == (["plain", "{not json"], None)
    command = runner.session_command(runner.Row(3, "Login", "sonnet", "low", "open"), "build")
    output = command.index("--output-format")
    assert command[output + 1] == "json"
    assert output < command.index("--disallowedTools")


def test_a_session_loads_the_mcp_servers_of_its_folder_only(built: Path, tmp_path: Path) -> None:
    runner = load_runner(built)
    command = runner.session_command(runner.Row(3, "Login", "sonnet", "low", "open"), "build")
    assert runner.with_project_mcp(command, tmp_path) == command
    (tmp_path / ".mcp.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    loaded = runner.with_project_mcp(command, tmp_path)
    strict = loaded.index("--strict-mcp-config")
    assert loaded[strict + 1 : strict + 3] == ["--mcp-config", str(tmp_path / ".mcp.json")]
    assert loaded.index("--mcp-config") < loaded.index("--disallowedTools")
    # The command of another test writer has no --strict-mcp-config, and stays as it is.
    other = ["codex", "exec", "-"]
    assert runner.with_project_mcp(other, tmp_path) == other


def test_each_session_kind_has_its_log(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    names = [runner.log_file_name(row, kind, 1) for kind in runner.DENIED_TOOLS]
    assert names == [
        "M3-test.log",
        "M3.log",
        "M3-review.log",
        "M3-repair.log",
        "M3-review-last.log",
        "M3-test-fix.log",
        "M3-review-tests.log",
        "M3-rebuild.log",
        "M3-retest.log",
        "M3-test-fault.log",
    ]
    assert runner.log_file_name(row, runner.SESSION_BUILD, 2) == "M3-2.log"
    assert runner.log_file_name(row, runner.SESSION_REVIEW_LAST, 2) == "M3-review-last-2.log"


def test_a_new_run_keeps_the_log_of_the_earlier_run(built: Path, tmp_path: Path) -> None:
    # RUN-72: unison M16 ran three times, and each run wrote over the logs of the run before.
    runner = load_runner(built)
    paths = runner.Paths(tmp_path)
    for text in ("first", "second", "third"):
        runner.write_log(paths, "M16-review.log", [text])
    assert (paths.log_dir / "M16-review.log").read_text(encoding="utf-8") == "third\n"
    earlier = paths.log_dir / "earlier"
    assert (earlier / "M16-review.1.log").read_text(encoding="utf-8") == "first\n"
    assert (earlier / "M16-review.2.log").read_text(encoding="utf-8") == "second\n"
    # The readers of the logs (the dashboard, the findings of --review-only) see the last run only.
    assert sorted(path.name for path in paths.log_dir.glob("M*.log")) == ["M16-review.log"]


def test_no_prompt_names_another_projects_files(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    prompts = runner.build_prompt(row, True) + runner.build_test_prompt(row, True)
    prompts += runner.review_prompt(row, "main", True) + runner.repair_prompt(row, [], True)
    assert "docs/spec.md" in prompts
    assert "DEC-NNN" in prompts
    for word in ("specs.md", "docs/ui", "Ollama", "embedding", "D-NN"):
        assert word not in prompts, word


def test_milestone_block_ends_at_the_next_heading(built: Path) -> None:
    runner = load_runner(built)
    block = runner.milestone_block(PLAN.splitlines(), 1)
    assert block[0] == "### M1 — First"
    assert "- **Refs:** R1." in block
    assert "### M2 — Second" not in block


def test_a_block_entry_is_read_with_its_continuation_lines(built: Path) -> None:
    runner = load_runner(built)
    block = [
        "### M1 — First",
        "",
        "- **Gate:** the checks pass.",
        "- **Human test:** Start the app.",
        "  1. Open the first page.",
        "  2. The page shows 1.",
        "- **Blocked:** a question.",
    ]
    steps = ["Start the app.", "  1. Open the first page.", "  2. The page shows 1."]
    assert runner.block_entry(block, "Human test") == steps
    assert runner.block_entry(block, "Gate") == ["the checks pass."]
    assert runner.block_entry(block, "Approval") == []
    assert runner.block_entry(["- **Human test:**", "", "- **Gate:** x"], "Human test") == []


def test_timings_keep_the_reason_of_a_stop(built: Path, tmp_path: Path) -> None:
    # USER-35a: the dashboard shows each stop with its cause.
    runner = load_runner(built)
    path = tmp_path / "timings.csv"
    stop = "the build session ran over the time limit.\nMore lines."
    first = runner.Result(1, "A", "opus", "high", "t", 9.0, "failed", 0)
    runner.append_timing(path, first)
    second = runner.Result(2, "B", "opus", "high", "t", 9.0, "failed", 0, 0, stop)
    runner.append_timing(path, second)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "id,model,effort,start,seconds,result,reason"
    assert lines[1:] == [
        "M1,opus,high,t,9.0,failed,",
        "M2,opus,high,t,9.0,failed,the build session ran over the time limit.",
    ]
    # A file of an older runner gets the new header, and its rows an empty reason.
    old = tmp_path / "old.csv"
    old.write_text("id,model,effort,start,seconds,result\nM1,opus,high,t,9.0,done\n", "utf-8")
    runner.append_timing(old, runner.Result(2, "B", "opus", "high", "t", 9.0, "blocked", 0, 0, "Q"))
    assert old.read_text(encoding="utf-8").splitlines() == [
        "id,model,effort,start,seconds,result,reason",
        "M1,opus,high,t,9.0,done,",
        "M2,opus,high,t,9.0,blocked,Q",
    ]


def test_gitignore_entries_start_on_a_new_line(built: Path, tmp_path: Path) -> None:
    runner = load_runner(built)
    gitignore = tmp_path / ".gitignore"
    gitignore.write_text("node_modules/", encoding="utf-8")
    assert runner.add_ignore_entries(gitignore)
    lines = gitignore.read_text(encoding="utf-8").splitlines()
    assert lines == ["node_modules/", ".claude/logs/"]
    assert not runner.add_ignore_entries(gitignore)


def assert_sessions_recorded(logs: Path) -> None:
    """Check the logs after the run of M1 (sonnet, low) and M2 (haiku, medium)."""
    assert len((logs / "timings.csv").read_text("utf-8").splitlines()) == 3
    assert {"M1-test.log", "M1.log", "M1-review.log", "M1-tests.json"} <= {
        p.name for p in logs.iterdir()
    }
    # One row for each session, with the tokens of its JSON result (the fake's FAKE_USAGE).
    sessions = (logs / "sessions.csv").read_text("utf-8").splitlines()
    assert (
        sessions[0] == "id,kind,try,model,effort,start,seconds,input,cache_write,cache_read,output"
    )
    assert [row.split(",")[:5] for row in sessions[1:]] == [
        [f"M{n}", kind, "1", model, effort]
        for n, model, effort in ((1, "sonnet", "low"), (2, "haiku", "medium"))
        for kind in ("test", "build", "review")
    ]
    assert all(row.endswith(",10,200,3000,40") for row in sessions[1:])
    # The log holds the report of the session, not its JSON.
    report = (logs / "M1.log").read_text("utf-8")
    assert "- **TLDR: M1 is done.**" in report
    assert '"type": "result"' not in report


def test_runner_finishes_every_open_milestone(planned: Sandbox) -> None:
    code, output = run_runner(planned)
    assert code == 0, output
    assert "Milestones M1 to M2 in docs/plan.md are done." in output
    assert "Keep the lid open: a closed lid still makes the machine sleep." in output  # RUN-55
    assert subjects(planned, "-2") == ["M2: Second", "M1: First"]
    calls = logged_calls(planned.folder.parent / "claude.log")
    models = [(call[call.index("--model") + 1], call[call.index("--effort") + 1]) for call in calls]
    # Three sessions for each milestone: the test session, the build session, the review session.
    assert kinds(planned) == M1_SESSIONS + M2_SESSIONS
    assert models == [("sonnet", "low")] * 3 + [("haiku", "medium")] * 3
    assert [denied_tools(call) for call in calls] == [
        DENIED_TO_TEST,
        DENIED_TO_BUILD,
        DENIED_TO_REVIEW,
    ] * 2
    assert_sessions_recorded(planned.folder / ".claude" / "logs")
    assert "tests/unit/test_m1.py" in planned.git("show", "--name-only", "--format=", "HEAD~1")
    # The table counts the DECISION line of each build session, and no finding.
    assert table_cells(output, "M1")[5:] == ["1", "0", "done"]
    # A finished milestone has one line: only a milestone that runs or stopped shows its steps.
    assert step_lines(output) == []
    # The project has no live check, and the run still ends with 0.
    assert "Live checks: not run (no test in tests/live/)." in output


def test_each_milestone_is_merged_from_its_branch_and_pushed_by_the_runner(
    planned: Sandbox,
) -> None:
    code, output = run_runner(planned)
    assert code == 0, output
    # The fake sessions never push, so the runner pushed the base branch.
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    # A fast-forward makes no merge commit, and the milestone branches are deleted.
    assert planned.git("log", "--merges", "--format=%s") == ""
    assert branches(planned) == ["main"]
    assert planned.git("config", "--get-regexp", "^branch\\.main\\.") != ""
    assert "milestone/" not in planned.git("config", "--list")
    assert_session_folders(planned)


def assert_session_folders(planned: Sandbox) -> None:
    """Check that the build session worked in the branch of its milestone, the test session in a
    folder without the code, and the review in a worktree of the branch."""
    for session in sessions(planned):
        branch = f"You work in the branch milestone/M{session['milestone']}"
        if session["kind"] == "build":
            assert branch in session["prompt"]
            assert session["folder"] == str(planned.folder)
        elif session["kind"] == "test":
            assert "This folder holds no src/ and no .git" in session["prompt"]
            assert (session["src"], session["git"]) == (False, False)
        else:
            assert "`git diff main...HEAD`" in session["prompt"]
            assert session["folder"] != str(planned.folder)


def approve(sandbox: Sandbox, decision: str) -> None:
    """Do what the user does: add an Approval entry to M1, set it to approved, and commit."""
    plan = sandbox.folder / "docs" / "plan.md"
    text = plan.read_text(encoding="utf-8").replace("| blocked |", "| approved |")
    text = text.replace("which database?", f"which database?\n- **Approval:** {decision}")
    plan.write_text(text, encoding="utf-8")
    sandbox.git("commit", "-am", "Approve M1")


def test_blocked_milestone_is_committed_and_stops_the_run(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked"
    code, output = run_runner(planned)
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert "### M1 — First" in output
    assert "which database?" in output
    # The session committed nothing: the runner committed the plan on the base branch, and pushed.
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert subjects(planned, "-1") == ["M1: blocked"]
    assert planned.git("show", "--name-only", "--format=", "HEAD") == "docs/plan.md"
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert planned.git("status", "--porcelain") == ""
    # The test session changed only the plan, so its branch has no partial work.
    assert subjects(planned, "-1", "milestone/M1") == ["Plan M1 and M2"]
    # The test session blocked it, so no build session ran.
    assert kinds(planned) == ["test M1"]
    assert table_cells(output, "M1")[-1] == "blocked"
    assert step_states(output) == ["blocked", "-", "-", "-", "-"]


def test_the_runner_keeps_the_machine_awake(
    planned: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # RUN-55: in a real run, the machine slept about 102 of the 210 minutes of a milestone.
    runner = load_runner(planned.folder)
    flags: list[int] = []
    kernel32 = SimpleNamespace(SetThreadExecutionState=flags.append)
    monkeypatch.setattr(runner.ctypes, "windll", SimpleNamespace(kernel32=kernel32), raising=False)
    monkeypatch.setattr(runner.sys, "platform", "win32")
    runner.keep_awake(on=True)
    runner.keep_awake(on=False)
    assert flags == [0x80000001, 0x80000000]  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED, then the reset
    check = runner.check_module(planned.folder)
    monkeypatch.setattr(check, "power_source", lambda: "battery")
    assert runner.power_warnings(planned.folder) == [runner.BATTERY_WARNING]
    monkeypatch.setattr(check, "power_source", lambda: "mains")
    assert runner.power_warnings(planned.folder) == []


def test_runner_waits_at_a_blocked_row(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked"
    run_runner(planned)
    code, output = run_runner(planned)
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert "which database?" in output
    assert kinds(planned) == ["test M1"]


def test_approved_milestone_runs_again_and_the_run_goes_on(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked"
    run_runner(planned)
    approve(planned, "Use SQLite.")
    planned.env["FAKE_CLAUDE_STATE"] = ""
    code, output = run_runner(planned)
    assert code == 0, output
    assert subjects(planned, "-3") == ["M2: Second", "M1: First", "Approve M1"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert branches(planned) == ["main"]
    # Its branch had no work of its own, so the milestone ran from its start.
    assert kinds(planned) == ["test M1", *M1_SESSIONS, *M2_SESSIONS]


def assert_lock_was_held(planned: Sandbox) -> None:
    """Check RUN-25 after a run that stopped at a blocked build.

    The build session ran while the lock held the runner's process ID, which the session got too,
    so that it may edit; the run deleted the lock when it stopped.
    """
    [build] = [session for session in sessions(planned) if session["kind"] == "build"]
    assert build["lock"] == build["runner"] != ""
    assert not (planned.folder / ".claude" / "logs" / "runner.lock").exists()


def test_a_blocked_milestone_keeps_its_work_in_its_branch(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked-build"
    code, output = run_runner(planned)
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert kinds(planned) == ["test M1", "build M1"]
    assert_lock_was_held(planned)
    # The base branch got the blocked plan alone, and it is pushed.
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert subjects(planned, "-2") == ["M1: blocked", "Plan M1 and M2"]
    assert planned.git("show", "--name-only", "--format=", "HEAD") == "docs/plan.md"
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    # The milestone branch got the other changes, and not the plan.
    assert subjects(planned, "-2", "milestone/M1") == ["M1: partial work", "Plan M1 and M2"]
    kept = planned.git("show", "--name-only", "--format=", "milestone/M1").splitlines()
    assert kept == ["src/__init__.py", "src/m1.py", "tests/unit/test_m1.py"]
    assert not (planned.folder / "src" / "m1.py").exists()


def test_a_refused_commit_of_the_blocked_plan_says_how_to_finish(planned: Sandbox) -> None:
    # A Blocked entry that is hard to read makes the pre-commit hook refuse the blocked plan.
    planned.env["FAKE_CLAUDE_STATE"] = "blocked-build-hard"
    code, output = run_runner(planned)
    assert code == 1
    for line in [
        "ERROR: milestone M1 in docs/plan.md is blocked, but `git commit` failed on main.",
        "The work of M1 is safe in the branch milestone/M1.",
        "docs/plan.md with the blocked row is staged and not committed on main.",
        'Then run: git commit -m "M1: blocked", and then: git push',
        "failed   plain docs",  # the output of the hook
    ]:
        assert line in output
    # The plan waits on the base branch, and the work is in the milestone branch.
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert subjects(planned, "-1") == ["Plan M1 and M2"]
    assert planned.git("status", "--porcelain") == "M  docs/plan.md"
    assert subjects(planned, "-1", "milestone/M1") == ["M1: partial work"]


def test_an_approved_milestone_continues_from_its_partial_work(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked-build"
    run_runner(planned)
    approve(planned, "Use SQLite.")
    planned.env["FAKE_CLAUDE_STATE"] = ""
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    # The test session had finished. A test session got the decision first (RUN-12), and it
    # changed nothing, because the decision asks for no change of a test.
    assert kinds(planned) == ["test M1", "build M1", "retest M1", "build M1", "review M1"]
    assert "The decision:\nUse SQLite.\nRules:" in sessions(planned)[2]["prompt"]
    assert "A previous session worked on this milestone" in sessions(planned)[3]["prompt"]
    # The partial work went into the commit of the milestone, on top of the approval.
    assert subjects(planned, "-3") == ["M1: First", "Approve M1", "M1: blocked"]
    assert "M1: partial work" not in subjects(planned)
    changed = planned.git("show", "--name-only", "--format=", "HEAD").splitlines()
    assert {"src/m1.py", "tests/unit/test_m1.py", "docs/plan.md"} <= set(changed)
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert branches(planned) == ["main"]


def test_an_approved_build_block_about_a_test_changes_the_test_first(planned: Sandbox) -> None:
    # RUN-12: in the fifth real run the build session found a wrong test and blocked. After the
    # approval only a build session ran, and it may not change a test, so it stopped again.
    planned.env["FAKE_CLAUDE_STATE"] = "blocked-build"
    run_runner(planned)
    approve(planned, "Add the type test.")
    planned.env["FAKE_CLAUDE_STATE"] = ""
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "build M1", "retest M1", "build M1", "review M1"]
    tests = planned.git("show", "HEAD:tests/unit/test_m1.py")
    assert "test_m1_value_is_an_int" in tests
    assert branches(planned) == ["main"]


def test_the_retest_prompt_changes_a_test_only_as_the_decision_says(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "approved")
    prompt = runner.retest_prompt(row, ["Use SQLite."])
    assert prompt.startswith("Change the tests of milestone M3 (Login) as the user decided.")
    assert "When the decision asks for no change of a test,\nchange nothing." not in prompt
    assert "When the decision asks for no change of a test, change nothing." in prompt
    assert "The decision:\nUse SQLite.\nRules:" in prompt
    assert "`NO CHANGE`" in prompt
    assert "Never read the code in src/" in prompt
    assert "<n>" not in prompt


def test_runner_stops_when_a_milestone_does_not_finish(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "idle"
    code, output = run_runner(planned)
    assert code == 1
    # The writer ends with 0 and writes nothing: only the runner's own checks judge it.
    assert (
        "M1 in docs/plan.md stopped: the runner's checks of the tests failed: The test session"
        in output
    )
    assert "run again with --resume" in output
    # The test session and its round of repair, then one retry of both.
    assert kinds(planned) == ["test M1", "test-fix M1"] * 2
    # The run stops on the branch of the milestone, and git knows its base branch.
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "milestone/M1"
    assert planned.git("config", "branch.milestone/M1.base") == "main"
    assert subjects(planned, "-1", "main") == ["Plan M1 and M2"]


def test_a_session_that_did_not_finish_is_tried_again_with_the_reason(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "retry"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert subjects(planned, "-1") == ["M1: First"]
    assert (planned.folder / ".claude" / "logs" / "M1-2.log").is_file()
    assert kinds(planned) == ["test M1", "build M1", "build M1", "review M1"]
    first, retry = (session["prompt"] for session in sessions(planned)[1:3])
    reason = "The earlier try did not count: its row is still in the plan table and not blocked"
    assert reason not in first
    assert reason in retry
    assert retry.index("A previous session worked on this milestone") < retry.index(reason)


def test_a_probe_file_in_tests_is_deleted_before_a_retry(planned: Sandbox) -> None:
    # RUN-65: in unison M13 a probe file in tests/ failed a build and its retry (151 minutes):
    # the deny rules stopped the session from deleting it.
    planned.env["FAKE_CLAUDE_STATE"] = "probe"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "build M1", "build M1", "review M1"]
    line = "[runner] Deleted tests/unit/probe_m1.py before the retry: no test session wrote it."
    assert line in output
    assert line in (planned.folder / ".claude" / "logs" / "M1.log").read_text("utf-8")
    # The test of the test session stays and is merged; the ignored file stays too.
    unit = planned.folder / "tests" / "unit"
    assert not (unit / "probe_m1.py").exists()
    assert (unit / "__pycache__" / "probe.pyc").is_file()
    committed = planned.git("show", "--name-only", "--format=", "HEAD").splitlines()
    assert "tests/unit/test_m1.py" in committed
    assert "tests/unit/probe_m1.py" not in committed


def test_a_test_fault_of_the_build_goes_to_a_test_session_then_the_build(
    planned: Sandbox,
) -> None:
    # RUN-21: in the real runs, most blocks were a wrong test that the user then let a session
    # repair; now a test session gets the TESTFAULT lines, and the build goes on.
    planned.env["FAKE_CLAUDE_STATE"] = "test-fault"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "build M1", "test-fault M1", "build M1", "review M1"]
    prompt = sessions(planned)[2]["prompt"]
    assert "TESTFAULT: tests/unit/test_m1.py::test_m1_value | R1 |" in prompt
    assert "DISAGREE: <test>" in prompt
    assert subjects(planned, "-1") == ["M1: First"]
    assert "value_is_an_int" in (planned.folder / "tests/unit/test_m1.py").read_text("utf-8")


def test_a_test_fault_that_the_test_session_rejects_blocks_the_milestone(
    planned: Sandbox,
) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "test-fault-disagree"
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert kinds(planned) == ["test M1", "build M1", "test-fault M1"]
    plan = (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert "- **Blocked:** A session found a test that looks wrong" in plan
    assert "  - TESTFAULT: tests/unit/test_m1.py::test_m1_value | R1 |" in plan
    assert "1. Keep the test as it is: the code must pass it." in plan
    # The code that the build wrote is kept in the milestone branch.
    assert subjects(planned, "-1", "milestone/M1") == ["M1: partial work"]


def commit_failing_old_test(planned: Sandbox) -> None:
    """Commit and push an older test that fails, past the pre-commit hook."""
    old = planned.folder / "tests" / "unit" / "test_old.py"
    old.write_text("def test_old() -> None:\n    assert 1 == 2\n", encoding="utf-8")
    planned.git("add", "-A")
    planned.git("commit", "--no-verify", "-m", "An older test that fails")
    planned.git("push", "--no-verify")


def test_an_older_test_that_fails_on_the_base_branch_stops_the_run(planned: Sandbox) -> None:
    # RUN-47: the checks of the base branch find it before the first session.
    commit_failing_old_test(planned)
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "python scripts/check.py fails on the base branch main" in output
    assert "test_old" in output
    assert kinds(planned) == []


def test_an_older_test_that_fails_before_the_milestone_stops_the_run(planned: Sandbox) -> None:
    # RUN-23: in a real run, an older test that already failed on the commit before the
    # milestone was blamed on the milestone, which ran 3.6 hours and failed. When the check of
    # the base branch does not run (--resume on a dirty tree), the checks of the new tests find
    # it on the commit before the session.
    commit_failing_old_test(planned)
    runner = load_runner(planned.folder)
    with pytest.raises(runner.RunStoppedError) as stop:
        runner.old_test_problems(planned.folder, [], "HEAD")
    message = stop.value.message
    assert "an older test fails on HEAD too, before this milestone changed anything" in message
    assert "a failure from before. Plan a fix milestone for it with /write-plan" in message


SLOW_TEST = (
    "import time\n\nimport pytest\n\n\n"
    "@pytest.mark.timed\ndef test_nfr_003_search_is_fast() -> None:\n"
    "    assert time.perf_counter() < 0\n"
)
BASE_CODE = '"""Base."""\n\n\ndef one() -> int:\n    """Return 1."""\n    return 1\n'
BASE_TEST = "from src.base import one\n\n\ndef test_one() -> None:\n    assert one() == 1\n"


def commit_slow_test(planned: Sandbox) -> None:
    """Commit and push a timed test that always fails, beside covered code that passes."""
    (planned.folder / "src" / "__init__.py").write_text('"""Source."""\n', encoding="utf-8")
    (planned.folder / "src" / "base.py").write_text(BASE_CODE, encoding="utf-8")
    unit = planned.folder / "tests" / "unit"
    (unit / "test_base.py").write_text(BASE_TEST, encoding="utf-8")
    (unit / "test_slow.py").write_text(SLOW_TEST, encoding="utf-8")
    planned.git("add", "-A")
    planned.git("commit", "--no-verify", "-m", "A timed test that fails")
    planned.git("push", "--no-verify")


def test_a_timed_test_that_fails_is_a_known_bug_and_not_a_stop(planned: Sandbox) -> None:
    # RUN-54: a time limit fails on a slow or busy machine. The run goes on, and the runner
    # writes the failure into docs/bugs.md, for a fix milestone.
    commit_slow_test(planned)
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert "WARNING: the timed test tests.unit.test_slow::test_nfr_003_search_is_fast" in output
    assert "It is a known bug in docs/bugs.md now." in output
    assert "M1: known bugs" in subjects(planned)
    rows = [
        line
        for line in (planned.folder / "docs" / "bugs.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("| B")
    ]
    assert len(rows) == 1  # the base branch and the milestone found it: it is one bug
    assert rows[0].startswith(
        "| B1 | NFR-003 | `tests.unit.test_slow::test_nfr_003_search_is_fast`"
    )
    logs = planned.folder / ".claude" / "logs"
    assert not (logs / "timed.csv").exists()
    assert "WARNING: the timed test" in (logs / "M1-bugs.log").read_text(encoding="utf-8")


def test_a_known_bug_gets_a_new_date_and_a_new_bug_the_next_id(planned: Sandbox) -> None:
    runner = load_runner(planned.folder)
    lines = [
        *runner.EMPTY_BUGS,
        "| B1 | FR-001 | `a::test_a` | 2.10 s on mains | 2026-11-01 | 2026-11-02 |",
    ]
    found = [
        {
            "date": "2026-12-01",
            "test": "a::test_a",
            "requirement": "FR-001",
            "seconds": "3.00",
            "power": "battery",
        },
        {
            "date": "2026-12-01",
            "test": "b::test_b",
            "requirement": "",
            "seconds": "1.50",
            "power": "mains",
        },
    ]
    assert runner.bugs_with(lines, found)[2:] == [
        "| ID | Requirement | What fails | Evidence | First seen | Last seen |",
        "| --- | --- | --- | --- | --- | --- |",
        "| B1 | FR-001 | `a::test_a` | 2.10 s on mains | 2026-11-01 | 2026-12-01 |",
        "| B2 | none | `b::test_b` | 1.50 s on mains, a timed test | 2026-12-01 | 2026-12-01 |",
    ]


def test_a_network_outage_does_not_use_up_the_retries(planned: Sandbox) -> None:
    # RUN-27: in a real run, a network outage ended the build session with an API error, and
    # that used up its one retry.
    planned.env["FAKE_CLAUDE_STATE"] = "outage"
    planned.env["SHERPA_OUTAGE_WAITS"] = "0"
    code, output = run_runner(planned, "--retries", "0", "--end", "1")
    assert code == 0, output
    assert "API Error: Connection refused (ECONNREFUSED) The same try runs again" in output
    assert "it does not count as a retry" in output
    assert kinds(planned) == ["test M1", "build M1", "build M1", "review M1"]
    again = sessions(planned)[2]["prompt"]
    assert "the session ended with an API error (API Error: Connection refused" in again


def test_resume_continues_with_the_build_session(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "retry"
    code, output = run_runner(planned, "--retries", "0", "--end", "1")
    assert code == 1
    assert "Milestone M1 in docs/plan.md stopped" in output
    # The test session left its test in the tree, so a plain run refuses to start.
    assert (planned.folder / "tests" / "unit" / "test_m1.py").read_text("utf-8") == M1_TEST
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "git status is not clean" in output
    code, output = run_runner(planned, "--end", "1", "--resume")
    assert code == 0, output
    assert subjects(planned, "-1") == ["M1: First"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert branches(planned) == ["main"]
    # The first run: a test session and a build session. The resumed run: no test session.
    assert kinds(planned) == ["test M1", "build M1", "build M1", "review M1"]


def test_the_next_milestone_comes_from_the_plan_of_the_base_branch(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "review-error"
    code, output = run_runner(planned, "--retries", "0")
    assert code == 1
    assert (
        "Milestone M1 in docs/plan.md stopped: the review session ended with exit code 1." in output
    )
    # The run stopped in the branch of M1, where the build commit deleted the row of M1.
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "milestone/M1"
    assert "**M1**" not in (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert subjects(planned, "-1", "main") == ["Plan M1 and M2"]
    planned.env["FAKE_CLAUDE_STATE"] = ""
    code, output = run_runner(planned)
    assert code == 0, output
    # The build commit of M1 exists: only its review and its merge ran, then M2 from its start.
    assert kinds(planned) == [*M1_SESSIONS, "review M1", *M2_SESSIONS]
    assert subjects(planned, "-2") == ["M2: Second", "M1: First"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert branches(planned) == ["main"]


def commit_file(sandbox: Sandbox, path: str, text: str, message: str) -> None:
    """Do what a user does by hand: write a file and commit it, without the checks of the hook."""
    (sandbox.folder / path).write_text(text, encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "--no-verify", "-m", message)


def test_a_base_branch_that_moved_stops_the_merge_and_says_what_to_do(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "review-error"
    run_runner(planned, "--retries", "0", "--end", "1")
    planned.git("checkout", "main")
    commit_file(planned, "notes.md", "A note.\n", "Add a note")
    planned.env["FAKE_CLAUDE_STATE"] = ""
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    merge = "git merge --ff-only milestone/M1 failed."
    assert f"ERROR: milestone M1 in docs/plan.md is not merged: {merge}" in output
    assert "Run: git rebase main milestone/M1" in output
    # The user does what the message says, and the next run merges the milestone.
    planned.git("rebase", "main", "milestone/M1")
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert subjects(planned, "-2") == ["M1: First", "Add a note"]
    assert branches(planned) == ["main"]


def test_partial_work_that_does_not_apply_stops_the_run(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocked-build"
    run_runner(planned)
    approve(planned, "Use SQLite.")
    # The user also commits a file that the partial work adds, with another text.
    commit_file(planned, "src/m1.py", '"""Another start."""\n', "Start m1 by hand")
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert (
        "ERROR: the partial work of milestone M1 in docs/plan.md does not apply on main." in output
    )
    assert "git rebase main milestone/M1" in output
    # The rebase is aborted: the branch still holds the partial work, and no session ran.
    assert planned.git("status", "--porcelain") == ""
    assert subjects(planned, "-1", "milestone/M1") == ["M1: partial work"]
    assert kinds(planned) == ["test M1", "build M1"]


def test_a_session_that_leaves_the_milestone_branch_does_not_count(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "wanders"
    code, output = run_runner(planned, "--retries", "0", "--end", "1")
    assert code == 1
    assert (
        "Milestone M1 in docs/plan.md stopped: the session left the branch milestone/M1." in output
    )
    assert kinds(planned) == ["test M1", "build M1"]


def test_a_milestone_branch_with_no_recorded_base_is_refused(planned: Sandbox) -> None:
    planned.git("checkout", "-b", "milestone/M7")
    code, output = run_runner(planned)
    assert code == 1
    assert "HEAD is on milestone/M7, and git does not know its base branch." in output
    assert logged_calls(planned.folder.parent / "claude.log") == []


def test_a_build_session_that_changes_a_test_does_not_count(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "tamper"
    code, output = run_runner(planned, "--retries", "0")
    assert code == 1
    assert "the build session changed files in tests/: tests/unit/test_m1.py" in output
    assert kinds(planned) == ["test M1", "build M1"]
    assert subjects(planned, "-1", "main") == ["Plan M1 and M2"]


def test_a_milestone_that_changes_the_spec_does_not_count(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "spec"
    code, output = run_runner(planned, "--retries", "0")
    assert code == 1
    assert "a session changed the spec: docs/spec.md" in output
    assert kinds(planned) == ["test M1", "build M1"]
    # USER-35c: each refusal of a change to the spec is an event of the log, for the dashboard.
    events = (planned.folder / ".claude" / "logs" / "events.csv").read_text(encoding="utf-8")
    rows = list(csv.DictReader(events.splitlines()))
    assert [(row["id"], row["event"], row["detail"]) for row in rows] == [
        ("M1", "spec-refused", "a session changed the spec: docs/spec.md.")
    ]


def test_a_merged_fix_milestone_records_the_milestone_that_it_fixes(
    built: Path, tmp_path: Path
) -> None:
    # USER-35c: the Fixes entry of a fix milestone gives the escaped defects and the failure rate.
    runner = load_runner(built)
    assert runner.fixed_milestones(["### M9 - Fix", "", "- **Fixes:** M3, M5."]) == ["M3", "M5"]
    assert runner.fixed_milestones(["### M9 - New", "", "- **Refs:** PAY-001."]) == []
    path = tmp_path / "events.csv"
    runner.append_event(path, "M9", "fixes", "M3")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "start,id,event,detail"
    assert lines[1].endswith(",M9,fixes,M3")


def decide_the_stack(sandbox: Sandbox) -> str:
    """Do what /write-design does when the user confirms DEC-001: set it Decided, commit, push.

    Returns:
        The row of DEC-001.
    """
    design = sandbox.folder / "docs" / "design.md"
    text = design.read_text("utf-8").replace("| DEC-001 | Proposed |", "| DEC-001 | Decided |")
    design.write_text(text, encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", "Decide the stack")
    sandbox.git("push")
    [row] = [line for line in text.splitlines() if line.startswith("| DEC-001 | Decided |")]
    return row


def test_a_session_that_changes_a_decided_decision_is_tried_again(planned: Sandbox) -> None:
    row = decide_the_stack(planned)
    planned.env["FAKE_CLAUDE_STATE"] = "decided"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "build M1", "build M1", "review M1"]
    retry = sessions(planned)[2]["prompt"]
    assert "a session changed what the user decided in docs/design.md: DEC-001." in retry
    assert "set its Status to Superseded, change nothing else in its row" in retry
    assert row in (planned.folder / "docs" / "design.md").read_text("utf-8").splitlines()


DESIGN_BEFORE = (
    "| ID | Status | Decision | Why |",
    "| --- | --- | --- | --- |",
    "| DEC-001 | Decided | `urllib.request` | The standard library is enough |",
    "| DEC-002 | Proposed | JSON | TBD |",
)
DEC_001 = DESIGN_BEFORE[2]
DEC_002 = DESIGN_BEFORE[3]
NEW_ROW = "| DEC-003 | Proposed | `http.client` | auto-decided in M2, review |"


@pytest.mark.parametrize(
    ("rows", "changed"),
    [
        ((DEC_001, DEC_002), []),
        ((DEC_001.replace("| DEC-001 | Decided |", "|  DEC-001  |  `Decided`  |"), DEC_002), []),
        ((DEC_001.replace("Decided", "Superseded"), DEC_002, NEW_ROW), []),
        ((DEC_001, DEC_002.replace("JSON", "YAML")), []),
        ((DEC_001.replace("urllib.request", "http.client"), DEC_002), ["DEC-001"]),
        (
            (DEC_001.replace("Decided", "Superseded").replace("urllib", "http"), DEC_002),
            ["DEC-001"],
        ),
        ((DEC_001.replace("Decided", "Proposed"), DEC_002), ["DEC-001"]),
        ((DEC_002,), ["DEC-001"]),
        ((DEC_001, DEC_002.replace("Proposed", "Decided")), ["DEC-002"]),
        ((DEC_001, DEC_002, NEW_ROW.replace("Proposed", "Decided")), ["DEC-003"]),
    ],
)
def test_only_the_user_makes_or_changes_a_decided_decision(
    built: Path, rows: tuple[str, ...], changed: list[str]
) -> None:
    runner = load_runner(built)
    assert runner.changed_decisions(DESIGN_BEFORE, [*DESIGN_BEFORE[:2], *rows]) == changed


LIBRARIES = [
    "## 2. Architecture",
    "",
    "### 2.5 Libraries",
    "",
    "| Library | Why | How it is used |",
    "| --- | --- | --- |",
    "| Flask | A small web server | Serves the pages |",
    "",
    "### 2.6 External services",
    "",
    "| Service | Data it gets | Cost |",
    "| --- | --- | --- |",
    "",
    "## 3. Data model",
]


@pytest.mark.parametrize(
    ("after", "changed"),
    [
        (LIBRARIES, []),
        ([line.replace("Serves the pages", "Serves the pages") + " " for line in LIBRARIES], []),
        (
            [*LIBRARIES[:7], "| SQLAlchemy | Safe queries | The store |", *LIBRARIES[7:]],
            ["Libraries"],
        ),
        ([line.replace("Flask", "Django") for line in LIBRARIES], ["Libraries"]),
        ([*LIBRARIES[:6], *LIBRARIES[7:]], ["Libraries"]),
        (
            [*LIBRARIES[:12], "| A map service | The address | 5 USD |", *LIBRARIES[12:]],
            ["External services"],
        ),
        ([line.replace("### 2.5 Libraries", "### Libraries") for line in LIBRARIES], []),
    ],
)
def test_no_session_changes_a_row_of_the_approved_tables(
    built: Path, after: list[str], changed: list[str]
) -> None:
    # A row of the tables Libraries and External services is the user's approval (USER-25).
    runner = load_runner(built)
    assert runner.changed_tables(LIBRARIES, after) == changed


def test_the_repair_and_rebuild_prompts_keep_the_decided_decisions(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    rule = "A Decided decision is the user's: in its row, change only the Status"
    tables = "A row of the tables Libraries and External services of docs/design.md"
    for prompt in (runner.repair_prompt(row, []), runner.rebuild_prompt(row)):
        assert rule in prompt
        assert tables in prompt


def test_runner_refuses_a_milestone_whose_refs_name_a_proposed_decision(
    planned: Sandbox,
) -> None:
    # The design of a new project holds DEC-001 with the Status Proposed.
    plan = PLAN.replace("- **Refs:** R2.", "- **Refs:** R2, DEC-001.")
    commit_plan(planned, plan, "Name a Proposed decision")
    code, output = run_runner(planned)
    assert code == 1
    assert "python scripts/spec_coverage.py --consistency failed" in output
    assert "names DEC-001 in the Refs of milestone M2, but DEC-001 is Proposed" in output
    assert "The user must confirm it as Decided with /write-design first." in output
    assert logged_calls(planned.folder.parent / "claude.log") == []


def design_with_libraries(*rows: str, text: str = "") -> list[str]:
    """Return the lines of a design with a table Libraries of these rows, then the text."""
    header = ["### 2.5 Libraries", "", "| Library | Why | How it is used |", "| --- | --- | --- |"]
    return [*header, *rows, "", "### 2.6 External services", "", text]


def test_a_library_that_is_not_installed_stops_the_run(built: Path) -> None:
    # RUN-47: installs caused 5 of the 6 blocks of a real run of an older runner.
    runner = load_runner(built)
    (built / "node_modules" / "left-pad").mkdir(parents=True)
    (built / "node_modules" / "left-pad" / "package.json").write_text("{}", encoding="utf-8")
    rows = [
        "| `pytest`, `pytest-cov==7.1.0` | Tests | Runs them |",
        "| `left-pad` | Padding | Pads |",
        "| `no-such-package-of-sherpa[extra]` | Nothing | Nothing |",
    ]
    missing = "names a library that is not installed"
    with pytest.raises(runner.RunStoppedError, match=missing) as stop:
        runner.check_libraries(built, design_with_libraries(*rows))
    assert stop.value.details == (
        "no-such-package-of-sherpa: `pip install no-such-package-of-sherpa`, then pin it in "
        "requirements.txt",
    )
    # A row with no install name in backticks gets a warning, and the run starts.
    unnamed = design_with_libraries(*rows[:2], "| Requests | x | y |")
    warnings = runner.check_libraries(built, unnamed)
    assert warnings == [
        "WARNING: the row 'Requests' of the table Libraries of docs/design.md names no install "
        "name in backticks, so the runner cannot make sure that it is installed."
    ]
    assert runner.install_command(built, "@playwright/test").startswith("`npm install")


FAKE_PLAYWRIGHT = '''"""A stand-in for Playwright: WebKit is not installed."""

import contextlib
from collections.abc import Iterator


class Browser:
    def close(self) -> None:
        pass


class BrowserType:
    def __init__(self, name: str) -> None:
        self.name = name

    def launch(self, headless: bool = True) -> Browser:
        if self.name == "webkit":
            raise RuntimeError("Executable doesn't exist at webkit-2140/Playwright.exe")
        return Browser()


class Playwright:
    def __getattr__(self, name: str) -> BrowserType:
        return BrowserType(name)


@contextlib.contextmanager
def sync_playwright() -> Iterator[Playwright]:
    yield Playwright()
'''


def test_a_browser_that_does_not_start_stops_the_run(
    built: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # RUN-47: in a real run, a missing WebKit made a test wait for 27 minutes.
    runner = load_runner(built)
    fake = tmp_path / "fake" / "playwright"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text("", encoding="utf-8")
    (fake / "sync_api.py").write_text(FAKE_PLAYWRIGHT, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(fake.parent))
    row = "| `pytest-playwright` | Browser tests | Drives the page |"
    design = design_with_libraries(row, text="The ui tests run in Chromium and in WebKit.")
    refused = "a browser of the ui tests does not start"
    with pytest.raises(runner.RunStoppedError, match=refused) as stop:
        runner.check_browsers(built, design)
    assert stop.value.details == (
        "webkit (Python): RuntimeError: Executable doesn't exist at webkit-2140/Playwright.exe. "
        "Install it: `python -m playwright install webkit`",
    )
    runner.check_browsers(built, design_with_libraries(row, text="The ui tests run in Firefox."))
    assert runner.browsers_to_start(design_with_libraries(row)) == ["chromium"]
    # With no Playwright in the table, no browser starts.
    runner.check_browsers(built, design_with_libraries(text="WebKit"))


def test_runner_refuses_a_base_branch_whose_checks_fail(planned: Sandbox) -> None:
    # RUN-47: a failure from before the run must not count against the first milestone.
    (planned.folder / "src" / "bad.py").write_text("import os\n", encoding="utf-8")
    planned.git("add", "-A")
    planned.git("commit", "--no-verify", "-m", "A lint error")
    planned.git("push")
    code, output = run_runner(planned)
    assert code == 1
    assert "python scripts/check.py fails on the base branch main" in output
    assert "bad.py" in output
    assert logged_calls(planned.folder.parent / "claude.log") == []
    logs = planned.folder / ".claude" / "logs" / "checks.csv"
    assert logs.read_text("utf-8").splitlines()[-1].split(",")[2:4] == ["failed", "runner"]


def test_runner_refuses_a_dirty_tree(planned: Sandbox) -> None:
    (planned.folder / "notes.txt").write_text("x", encoding="utf-8")
    code, output = run_runner(planned)
    assert code == 1
    assert "git status is not clean" in output
    assert logged_calls(planned.folder.parent / "claude.log") == []


def test_runner_refuses_documents_that_do_not_agree(planned: Sandbox) -> None:
    commit_plan(planned, PLAN.replace("R1.", "PAY-001."), "Name a requirement the spec lacks")
    code, output = run_runner(planned)
    assert code == 1
    assert "python scripts/spec_coverage.py --consistency failed" in output
    assert "docs/plan.md names PAY-001, which is not a requirement row of docs/spec.md." in output
    assert logged_calls(planned.folder.parent / "claude.log") == []
    assert branches(planned) == ["main"]


def test_findings_are_repaired_and_the_last_review_counts_what_stays(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "findings"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == [*M1_SESSIONS, "repair M1", "review M1"]
    calls = logged_calls(planned.folder.parent / "claude.log")
    assert [denied_tools(call) for call in calls[2:]] == [
        DENIED_TO_REVIEW,
        DENIED_TO_BUILD,
        DENIED_TO_REVIEW,
    ]
    assert {call[call.index("--model") + 1] for call in calls} == {"sonnet"}
    # The repair session got the two findings of the first review.
    repair = sessions(planned)[3]["prompt"].splitlines()
    assert [line for line in repair if line.startswith("FINDING:")] == M1_FINDINGS
    # The last review kept one finding: the table counts it, and the milestone still finished.
    assert table_cells(output, "M1")[5:] == ["1", "1", "done"]
    assert subjects(planned, "-2") == ["M1: review repairs", "M1: First"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert branches(planned) == ["main"]
    logs = {p.name for p in (planned.folder / ".claude" / "logs").iterdir()}
    assert {"M1-review.log", "M1-repair.log", "M1-review-last.log"} <= logs


def test_a_repair_that_rejects_every_finding_commits_nothing(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "rejected"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == [*M1_SESSIONS, "repair M1", "review M1"]
    assert subjects(planned, "-2") == ["M1: First", "Plan M1 and M2"]
    assert table_cells(output, "M1")[5:] == ["1", "2", "done"]
    repair_log = planned.folder / ".claude" / "logs" / "M1-repair.log"
    assert repair_log.read_text("utf-8").count("REJECTED: FINDING:") == 2


def test_a_review_that_changes_a_file_cannot_change_the_branch(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "review-edits"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    # The review ran in a worktree that the runner deleted: the change did not reach the branch.
    assert kinds(planned) == M1_SESSIONS
    assert "# reviewed" not in (planned.folder / "src" / "m1.py").read_text("utf-8")
    log = (planned.folder / ".claude" / "logs" / "M1-review.log").read_text("utf-8")
    assert "WARNING: the review changed its worktree" in log
    assert subjects(planned, "-1") == ["M1: First"]
    assert planned.git("worktree", "list").count("\n") == 0


def test_a_repair_session_that_changes_a_test_does_not_count(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "repair-tamper"
    code, output = run_runner(planned, "--retries", "0", "--end", "1")
    assert code == 1
    assert "the repair session changed files in tests/: tests/unit/test_m1.py" in output
    assert kinds(planned) == [*M1_SESSIONS, "repair M1"]
    assert subjects(planned, "-1", "main") == ["Plan M1 and M2"]
    # The table shows the step of the stop. Check & commit has a time, because the commit hook
    # of the build session ran check.py, which recorded its start.
    assert step_states(output) == ["done", "done", "done", "failed", "-"]
    name, duration, _ = step_lines(output)[-3]
    assert name.startswith("Check &")  # the title column is cut when the terminal is narrow
    assert duration != "-"


def test_a_failed_push_keeps_the_branch_and_says_what_to_do(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "no-remote"
    code, output = run_runner(planned)
    assert code == 1
    assert "ERROR: milestone M1 in docs/plan.md is merged, but git push failed." in output
    assert "git branch -d milestone/M1" in output
    assert planned.git("rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert subjects(planned, "-1") == ["M1: First"]
    assert "milestone/M1" in branches(planned)
    assert kinds(planned) == M1_SESSIONS
    assert table_cells(output, "M1")[-1] == "failed"
    assert step_states(output) == ["done", "done", "done", "done", "failed"]


def human_plan() -> str:
    """Return the plan with a human test for M1, in its row and in its block."""
    plan = PLAN.replace("sonnet | low | no |", "sonnet | low | yes |")
    return plan.replace("- **Refs:** R1.", f"- **Refs:** R1.\n{HUMAN_TEST}")


def test_a_confirmed_human_test_lets_the_run_go_on(planned: Sandbox) -> None:
    commit_plan(planned, human_plan(), "Give M1 a human test")
    code, output = run_runner(planned, typed="  YES \n")
    assert code == 0, output
    assert "Milestone M1 in docs/plan.md is merged and pushed. Do its human test now:" in output
    assert "Start the app and open the first page.\n  The page shows 1.\n" in output
    assert "Milestones M1 to M2 in docs/plan.md are done." in output
    assert kinds(planned) == M1_SESSIONS + M2_SESSIONS


@pytest.mark.parametrize("typed", ["no\n", ""])
def test_a_human_test_that_is_not_confirmed_stops_the_run(planned: Sandbox, typed: str) -> None:
    commit_plan(planned, human_plan(), "Give M1 a human test")
    code, output = run_runner(planned, typed=typed)
    assert code == 1
    assert "The human test of milestone M1 in docs/plan.md is not confirmed." in output
    assert "/sherpa: it becomes a fix milestone" in output
    assert "Run the runner again to continue with the next milestone." in output
    # The question comes after the merge and the push, and the next milestone did not start.
    assert subjects(planned, "-1") == ["M1: First"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert kinds(planned) == M1_SESSIONS
    assert table_cells(output, "M1")[-1] == "done"


def human_test_session(runner: ModuleType, project: Path, answers: list[str | None]) -> object:
    """Return a session whose console takes the next of the answers for each question."""
    console = runner.Console(use_color=False, ask=lambda: answers.pop(0))
    state = runner.RunState(total=1, stopwatch=runner.Stopwatch(lambda: 0.0))
    options = runner.Options(None, None, 1, False, 90)
    return runner.Session(runner.Paths(project), console, state, 1, 1, options, "main")


def test_the_question_of_a_human_test_takes_an_injected_answer(
    built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = load_runner(built)
    row = runner.Row(1, "First", "sonnet", "low", "open", "yes")
    block = ["### M1 — First", "", *HUMAN_TEST.splitlines()]
    running = runner.Running(row, runner.Stopwatch(), saved=runner.SavedTests(block, {}))
    runner.ask_human_test(human_test_session(runner, built, [" Yes "]), running)
    assert "Type yes when the test passed" in capsys.readouterr().out
    for answer in ("y", None):
        with pytest.raises(runner.RunStoppedError) as stop:
            runner.ask_human_test(human_test_session(runner, built, [answer]), running)
        assert stop.value.color == "yellow"
    # A milestone with no Human test entry asks nothing: no answer is taken.
    plain = runner.Running(row, runner.Stopwatch(), saved=runner.SavedTests(block[:1], {}))
    runner.ask_human_test(human_test_session(runner, built, []), plain)


def add_live_check(sandbox: Sandbox, ceiling: str, plan: str) -> None:
    """Give the project a plan with no milestone, and one live check.

    The live check passes when the budget ceiling that it gets is `ceiling`.
    """
    live = sandbox.folder / "tests" / "live"
    live.mkdir()
    check = f'assert os.environ["LIVE_BUDGET_CEILING"] == "{ceiling}"'
    test = f"import os\n\n\ndef test_live_service() -> None:\n    {check}\n"
    (live / "test_live_service.py").write_text(test, encoding="utf-8")
    commit_plan(sandbox, plan, "Add a live check")


def test_the_live_checks_run_when_the_range_is_done(planned: Sandbox) -> None:
    add_live_check(planned, "1", NO_MILESTONES + LIVE_APPROVAL)
    code, output = run_runner(planned)
    assert code == 0, output
    assert output.strip().splitlines()[-2:] == [
        "Milestones M0 to M0 in docs/plan.md are done.",
        "Live checks: passed.",
    ]


def test_live_checks_without_an_approval_are_not_run(planned: Sandbox) -> None:
    add_live_check(planned, "1", NO_MILESTONES)
    code, output = run_runner(planned)
    assert code == 0, output
    assert "Live checks: not run (docs/plan.md has no approval with a budget ceiling)." in output


def test_failed_live_checks_end_the_run_with_an_error(planned: Sandbox) -> None:
    add_live_check(planned, "2", NO_MILESTONES + LIVE_APPROVAL)
    code, output = run_runner(planned)
    assert code == 1
    assert "Milestones M0 to M0 in docs/plan.md are done." in output
    assert "Live checks: failed." in output
    assert "test_live_service" in output


def test_a_pinned_model_id_is_accepted(built: Path) -> None:
    runner = load_runner(built)
    for model in ("sonnet", "claude-sonnet-5-5", "claude-opus-4-1-20250805"):
        assert runner.row_problem(runner.Row(1, "A", model, "low", "open")) is None, model
    for model in ("claude-gpt-4", "claude-sonnet", "sonnet-5-5", "claude-sonnet-5 5"):
        assert "Model" in runner.row_problem(runner.Row(1, "A", model, "low", "open")), model


def test_the_table_shows_each_milestone_and_the_total(built: Path) -> None:
    runner = load_runner(built)
    state = runner.RunState(total=2, stopwatch=runner.Stopwatch(lambda: 0.0))
    state.results.append(runner.Result(1, "First", "sonnet", "low", "", 65.0, "done", 2, 3))
    state.running = runner.Running(runner.Row(2, "Second", "opus", "max", "open"), state.stopwatch)
    lines = runner.table_lines(state, runner.Console(use_color=False), 100)
    header = [cell.strip() for cell in lines[1].strip("│").split("│")]
    assert header[5:] == ["Decisions", "Findings", "Result"]
    cells = [cell.strip() for cell in lines[3].strip("│").split("│")]
    assert cells == ["M1", "First", "sonnet", "low", "01:05", "2", "3", "done"]
    assert "running" in lines[4]
    assert row_cells(lines[-4]) == ["", "", "", "Total", "00:00", "", "", ""]
    assert lines[-2].rstrip("│ ").endswith("50%  1/2")
    assert len({len(line) for line in lines}) == 1


def test_the_planned_milestones_are_grey_rows_and_the_bar_counts_the_done_ones(
    built: Path,
) -> None:
    runner = load_runner(built)
    rows = [runner.Row(n, f"Step {n}", "sonnet", "low", "open") for n in (1, 2, 3, 4)]
    state = runner.RunState(total=4, stopwatch=runner.Stopwatch(lambda: 0.0), planned=rows)
    state.results.append(runner.Result(1, "Step 1", "sonnet", "low", "", 5.0, "done", 0))
    state.running = runner.Running(rows[1], state.stopwatch)
    plain = runner.table_lines(state, runner.Console(use_color=False), 120)
    planned = [line for line in plain if "planned" in line]
    assert [line.split("│")[1].strip() for line in planned] == ["M3", "M4"]
    assert [cell.strip() for cell in planned[0].strip("│").split("│")][4:] == [
        "-",
        "-",
        "-",
        "planned",
    ]
    bar = plain[-2]
    assert bar.endswith(" 25%  1/4 │")
    assert bar.count("█") * 3 == pytest.approx(bar.count("░"), abs=2)
    colored = runner.table_lines(state, runner.Console(use_color=True), 120)
    assert sum("\x1b[38;5;238m" in line and "planned" in line for line in colored) == 2


def test_a_long_title_is_cut_to_fit_the_terminal(built: Path) -> None:
    runner = load_runner(built)
    state = runner.RunState(total=1, stopwatch=runner.Stopwatch(lambda: 0.0))
    state.results.append(runner.Result(1, "T" * 80, "sonnet", "low", "", 1.0, "done", 0))
    lines = runner.table_lines(state, runner.Console(use_color=False), 90)
    assert max(len(line) for line in lines) <= 90
    assert "…" in lines[3]


def steps_of(
    runner: ModuleType, entered: dict[int, float], now: float, checked: float | None = None
) -> Any:
    """Return the steps of a milestone that entered each step at its time, read at `now`.

    `checked` is the time at which check.py recorded the start of its last full run.
    """
    clock = [0.0]
    steps = runner.Steps(clock=lambda: clock[0], check_started=lambda: checked)
    for step, time_entered in entered.items():
        clock[0] = time_entered
        steps.enter(step)
    clock[0] = now
    return steps


def test_the_milestone_that_runs_shows_its_five_steps(built: Path) -> None:
    runner = load_runner(built)
    steps = steps_of(runner, {runner.STEP_TESTS: 0.0, runner.STEP_CODE: 100.0}, 190.0, 130.0)
    state = runner.RunState(total=2, stopwatch=runner.Stopwatch(lambda: 0.0))
    state.results.append(runner.Result(1, "First", "sonnet", "low", "", 65.0, "done", 2, 3))
    row = runner.Row(2, "Second", "opus", "max", "open")
    state.running = runner.Running(row, state.stopwatch, steps=steps)
    lines = runner.table_lines(state, runner.Console(use_color=False), 100)
    # A finished milestone has one line. The five steps are under the milestone that runs.
    assert [row_cells(line)[0] for line in lines[3:5]] == ["M1", "M2"]
    assert [row_cells(line) for line in lines[5:10]] == [
        ["", "Tests first", "", "", "01:40", "", "", "done"],
        ["", "Code", "", "", "00:30", "", "", "done"],
        ["", "Check & commit", "", "", "01:00", "", "", "running"],
        ["", "Review", "", "", "-", "", "", "-"],
        ["", "Merge & push", "", "", "-", "", "", "-"],
    ]
    assert lines[5].split("│")[2].startswith("   Tests first")  # under the title, 2 spaces in
    assert row_cells(lines[-4])[3] == "Total"
    assert len({len(line) for line in lines}) == 1
    colored = runner.table_lines(state, runner.Console(use_color=True), 100)
    colors = [line[: line.index("m") + 1] for line in colored[5:10]]
    assert colors == ["\x1b[32m", "\x1b[32m", "\x1b[33m", "\x1b[38;5;238m", "\x1b[38;5;238m"]


@pytest.mark.parametrize(
    ("checked", "code", "check"),
    [
        (None, ["Code", "01:30", "running"], ["Check & commit", "-", "-"]),
        # A full run from before the Code step, such as the start check of the runner.
        (50.0, ["Code", "01:30", "running"], ["Check & commit", "-", "-"]),
        (130.0, ["Code", "00:30", "done"], ["Check & commit", "01:00", "running"]),
    ],
)
def test_check_and_commit_starts_at_the_full_run_of_check_py_in_the_code_step(
    built: Path, checked: float | None, code: list[str], check: list[str]
) -> None:
    runner = load_runner(built)
    steps = steps_of(runner, {runner.STEP_TESTS: 0.0, runner.STEP_CODE: 100.0}, 190.0, checked)
    cells = [[row[1].strip(), row[4], row[7]] for row in runner.step_cells(steps, "running")]
    assert cells[1:3] == [code, check]


def test_a_later_step_keeps_the_start_of_check_and_commit(built: Path) -> None:
    runner = load_runner(built)
    clock, record = [0.0], [130.0]
    steps = runner.Steps(clock=lambda: clock[0], check_started=lambda: record[0])
    for step, time_entered in ((runner.STEP_TESTS, 0.0), (runner.STEP_CODE, 100.0)):
        clock[0] = time_entered
        steps.enter(step)
    clock[0] = 250.0
    steps.enter(runner.STEP_REVIEW)
    # A repair session of the review runs check.py at 300: the Code step ended before it.
    clock[0], record[0] = 310.0, 300.0
    cells = [[row[4], row[7]] for row in runner.step_cells(steps, "running")]
    assert cells == [
        ["01:40", "done"],
        ["00:30", "done"],
        ["02:00", "done"],
        ["01:00", "running"],
        ["-", "-"],
    ]


def test_a_step_that_an_earlier_run_did_is_done_with_no_time(built: Path) -> None:
    runner = load_runner(built)
    steps = steps_of(runner, {runner.STEP_TESTS: 0.0, runner.STEP_REVIEW: 5.0}, 65.0)
    cells = [[row[4], row[7]] for row in runner.step_cells(steps, "running")]
    assert cells == [
        ["00:05", "done"],
        ["-", "done"],
        ["-", "done"],
        ["01:00", "running"],
        ["-", "-"],
    ]


def stopped_in_code(runner: ModuleType) -> tuple[tuple[str, ...], ...]:
    """Return the step lines of a milestone that failed at 160, 60 seconds into Code."""
    clock = [0.0]
    steps = runner.Steps(clock=lambda: clock[0])
    steps.enter(runner.STEP_TESTS)
    clock[0] = 100.0
    steps.enter(runner.STEP_CODE)
    clock[0] = 160.0
    steps.stop()
    clock[0] = 500.0  # the times of a stopped milestone do not go on
    return tuple(runner.step_cells(steps, "failed"))


def test_the_steps_of_a_stopped_milestone_end_at_the_stop(built: Path) -> None:
    runner = load_runner(built)
    assert [[row[4], row[7]] for row in stopped_in_code(runner)] == [
        ["01:40", "done"],
        ["01:00", "failed"],
        ["-", "-"],
        ["-", "-"],
        ["-", "-"],
    ]


def test_a_stopped_milestone_keeps_its_step_lines(built: Path) -> None:
    runner = load_runner(built)
    stopped = stopped_in_code(runner)
    rows = [runner.Row(n, f"Step {n}", "sonnet", "low", "open") for n in (1, 2)]
    state = runner.RunState(total=2, stopwatch=runner.Stopwatch(lambda: 0.0), planned=rows)
    state.results.append(
        runner.Result(1, "Step 1", "sonnet", "low", "", 160.0, "failed", 0, steps=stopped)
    )
    lines = runner.table_lines(state, runner.Console(use_color=True), 100)
    assert "\x1b[31m" in lines[3]
    assert "M1" in lines[3]
    assert [("Code" in line, "\x1b[31m" in line) for line in lines[4:9]] == [
        (False, False),
        (True, True),
        (False, False),
        (False, False),
        (False, False),
    ]
    assert "planned" in lines[9]


def test_the_merge_shows_its_step_in_the_live_table(
    built: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    runner = load_runner(built)
    console = runner.Console(use_color=True)
    state = runner.RunState(total=1, stopwatch=runner.Stopwatch(lambda: 0.0))
    options = runner.Options(None, None, 1, False, 90)
    session = runner.Session(runner.Paths(built), console, state, 1, 1, options, "main")
    row = runner.Row(1, "First", "sonnet", "low", "open")
    state.running = runner.Running(row, runner.Stopwatch(lambda: 0.0))
    merged = []
    monkeypatch.setattr(runner, "merge_milestone", lambda *_: merged.append(True))
    runner.merge_step(session, state.running)
    assert merged == [True]
    # The title column, with the step names, is cut when the terminal is narrow.
    shown = [line for line in capsys.readouterr().out.splitlines() if "  Merge &" in line]
    assert shown
    assert "running" in shown[0]


def test_decision_lines_are_counted(built: Path) -> None:
    runner = load_runner(built)
    report = ["Done.", "DECISION: a | b | DEC-007", "- **DECISION: c | d | none**", "No decision."]
    assert len(runner.decision_lines(report)) == 2


def test_finding_lines_are_counted(built: Path) -> None:
    runner = load_runner(built)
    review = [
        "BUILT-IN REVIEW: not available",
        "FINDING: high | src/a.py:3 | Dead Code | Delete it.",
        "- **FINDING: low | src/b.py:9 | Comments | Delete the comment.**",
        "No finding in the tests.",
    ]
    assert len(runner.finding_lines(review)) == 2
    assert runner.finding_lines(["NO FINDINGS"]) == []


def test_changed_tests_lists_edited_added_and_removed_files(built: Path) -> None:
    runner = load_runner(built)
    before = {"tests/a.py": "1", "tests/b.py": "2", "tests/c.py": "3"}
    after = {"tests/a.py": "1", "tests/b.py": "9", "tests/d.py": "4"}
    assert runner.changed_tests(before, after) == ["tests/b.py", "tests/c.py", "tests/d.py"]


def test_a_test_file_is_hashed_with_lf_line_ends(built: Path) -> None:
    runner = load_runner(built)
    test = built / "tests" / "unit" / "test_a.py"
    test.write_bytes(b"def test_a() -> None:\r\n    assert True\r\n")
    before = runner.snapshot_tests(built)
    assert "tests/unit/test_a.py" in before
    # Git checks the file out again with LF, as after a blocked milestone: it did not change.
    test.write_bytes(b"def test_a() -> None:\n    assert True\n")
    assert runner.changed_tests(before, runner.snapshot_tests(built)) == []
    test.write_bytes(b"def test_a() -> None:\n    assert 1\n")
    assert runner.changed_tests(before, runner.snapshot_tests(built)) == ["tests/unit/test_a.py"]


def test_runner_checks_the_requirement_ids_of_the_block(built: Path) -> None:
    runner = load_runner(built)
    spec = built / "docs" / "spec.md"
    spec.write_text(spec.read_text("utf-8") + "\n| PAY-001 | The system shall pay. |\n", "utf-8")
    block = ["### M1 — Pay", "", "- **Refs:** PAY-001, DEC-002.", "- **Tests first:** unit: x."]
    problem = runner.coverage_problem(built, 1, block)
    assert "spec_coverage.py M1 failed" in problem
    assert "no test and no Manual entry for PAY-001" in problem
    test = built / "tests" / "unit" / "test_pay.py"
    test.write_text("def test_pay_001_pays() -> None:\n    assert True\n", encoding="utf-8")
    assert runner.coverage_problem(built, 1, block) is None


def test_a_milestone_may_not_change_the_spec(built: Path) -> None:
    runner = load_runner(built)
    assert runner.LOCKED_PATHS == ("docs/spec.md",)
    assert runner.Paths(built).settings.is_file()


def plan_guide(project: Path) -> str:
    """Return the text of the milestone guide that /write-plan reads."""
    guide = project / ".claude" / "skills" / "write-plan" / "references" / "milestone-guide.md"
    return guide.read_text(encoding="utf-8")


def test_the_write_plan_example_is_a_row_and_block_the_runner_reads(built: Path) -> None:
    runner = load_runner(built)
    lines = plan_guide(built).splitlines()
    [row_line] = [line for line in lines if line.startswith("| **M3**")]
    row = runner.parse_row(row_line)
    assert (row.id, row.title, row.model, row.effort, row.status) == (
        3,
        "Record a payment",
        "sonnet",
        "medium",
        "open",
    )
    assert row.human_test in {"yes", "no"}
    assert runner.row_problem(row) is None
    block = runner.milestone_block(lines, 3)
    assert block[0] == "### M3 — Record a payment"
    # The row says whether the block has a Human test entry for the runner to print.
    assert bool(runner.block_entry(block, "Human test")) == (row.human_test == "yes")


def test_the_write_plan_guide_names_every_model_and_effort(built: Path) -> None:
    runner = load_runner(built)
    guide = plan_guide(built)
    values = [*runner.VALID_MODELS, *runner.VALID_EFFORTS]
    assert [value for value in values if f"`{value}`" not in guide] == []


def test_a_plan_with_a_row_of_five_cells_is_refused(built: Path) -> None:
    # A plan from before the column Human test. Without this check the runner reads no row and
    # reports an empty range as done.
    runner = load_runner(built)
    old = "| **M4** Pay | Takes a payment | opus | max | open |"
    new = "| **M5** Refund | Gives it back | opus | max | no | open |"
    assert runner.unread_rows(["## Milestones at a glance", old, new]) == [old]
    runner.check_rows([new])
    with pytest.raises(runner.RunStoppedError, match="six cells"):
        runner.check_rows([old, new])


# --- the test writer, its folder and its checks (USER-17, rank 15) -------------------------------


def test_the_test_session_runs_in_a_folder_without_the_code(planned: Sandbox) -> None:
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    [test] = [session for session in sessions(planned) if session["kind"] == "test"]
    assert test["folder"] != str(planned.folder)
    assert (test["src"], test["git"], test["agents"]) == (False, False, False)
    # The folder is deleted after the session, and the test came back to the project.
    assert not Path(test["folder"]).exists()
    assert "tests/unit/test_m1.py" in planned.git("show", "--name-only", "--format=", "HEAD")


def test_a_test_that_fails_for_a_wrong_reason_gets_one_round_of_repair(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "bad-test"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "test-fix M1", "build M1", "review M1"]
    fix = sessions(planned)[1]["prompt"]
    assert "ModuleNotFoundError: No module named 'tests.unit.helpers_m1'" in fix
    assert "Each problem gives the type and the message of an error, and no line of the code" in fix
    assert (planned.folder / "tests" / "unit" / "test_m1.py").read_text("utf-8") == M1_TEST


def test_a_test_that_stays_wrong_stops_the_milestone(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "bad-test-stays"
    code, output = run_runner(planned, "--end", "1", "--retries", "0")
    assert code == 1
    assert (
        "Milestone M1 in docs/plan.md stopped: the runner's checks of the tests failed:" in output
    )
    assert "No module named 'tests.unit.helpers_m1'" in output
    assert kinds(planned) == ["test M1", "test-fix M1"]


def test_another_test_writer_gets_agents_md_and_its_own_command(planned: Sandbox) -> None:
    shim(planned.fake_bin, "codex", FAKE_CLAUDE)
    code, output = run_runner(planned, "--end", "1", "--test-writer", "codex")
    assert code == 0, output
    [test] = [session for session in sessions(planned) if session["kind"] == "test"]
    assert test["agents"] is True
    assert (
        "Write the failing tests of milestone M1 (First) of docs/plan.md, as AGENTS.md"
        in (test["prompt"])
    )
    calls = logged_calls(planned.folder.parent / "claude.log")
    codex = [call for call in calls if call[:1] == ["exec"]]
    # The start check, then the test session; the build and the review stay with claude.
    assert len(codex) == 2
    assert {"--sandbox", "workspace-write", "--skip-git-repo-check", "-"} <= set(codex[1])
    assert kinds(planned) == M1_SESSIONS


def test_the_writer_recorded_in_the_config_is_used(planned: Sandbox) -> None:
    shim(planned.fake_bin, "agy", FAKE_CLAUDE)
    writer = {"writer": "antigravity", "model": "gemini-4-neon-high", "effort": "high"}
    config = {"test_writer": writer, "test_processes": 4}
    commit_file(planned, "config/sherpa.json", json.dumps(config), "Choose Antigravity")
    planned.git("push")
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    calls = logged_calls(planned.folder.parent / "claude.log")
    agy = [call for call in calls if "--dangerously-skip-permissions" in call]
    assert len(agy) == 2
    assert agy[1][agy[1].index("--model") + 1] == "gemini-4-neon-high"


def test_review_findings_about_tests_go_to_a_test_session(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "review-tests"
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned) == [*M1_SESSIONS, "review-tests M1", "rebuild M1", "review M1"]
    review_tests = sessions(planned)[3]
    assert "FINDING: medium | tests/unit/test_m1.py:4 | Weak Test" in review_tests["prompt"]
    assert review_tests["src"] is False
    assert subjects(planned, "-2") == ["M1: test repairs", "M1: First"]
    assert "test_m1_value_is_an_int" in planned.git("show", "HEAD:tests/unit/test_m1.py")


def approve_review_block(sandbox: Sandbox, decision: str) -> None:
    """Do what the user does after a review blocked M1: approve the last block, and commit."""
    plan = sandbox.folder / "docs" / "plan.md"
    text = plan.read_text(encoding="utf-8").replace("| blocked |", "| approved |")
    head, last, tail = text.rpartition("    2. Repair it in this way: <your instruction>.")
    plan.write_text(f"{head}{last}\n- **Approval:** {decision}{tail}", encoding="utf-8")
    sandbox.git("commit", "-am", "Approve M1")


def test_a_high_finding_of_the_last_review_blocks_the_merge(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocking"
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert "FINDING: high | src/m1.py:7 | Error Handling" in output
    # RUN-20: the blocking finding of the last review went to one more repair and one more last
    # review first; that review still found it, so the milestone waits for the user.
    repairs = ["repair M1", "review M1"] * 2
    assert kinds(planned) == [*M1_SESSIONS, *repairs]
    # The base branch got the blocked plan; the branch keeps the build and its repairs.
    assert subjects(planned, "-1") == ["M1: blocked"]
    assert planned.remote_head() == planned.git("rev-parse", "HEAD")
    assert subjects(planned, "-3", "milestone/M1") == [
        "M1: review repairs",
        "M1: review repairs",
        "M1: First",
    ]
    plan = (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert "| **M1** First | Does one thing | sonnet | low | no | blocked |" in plan


def test_an_approved_review_block_is_merged_on_the_next_run(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "blocking"
    run_runner(planned, "--end", "1")
    approve_review_block(planned, "Merge it as it is.")
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    # The build exists: the runner rebased the branch on the approval, and gave the decision and
    # the finding of the block to a repair session. No new review ran (RUN-08).
    assert kinds(planned)[7:] == ["repair M1"]
    repair = sessions(planned)[7]["prompt"]
    assert "The user's decision on an earlier review: Merge it as it is." in repair
    assert "FINDING: high | src/m1.py:7 | Error Handling | Raise on a bad value." in repair
    # The repair changed nothing, so it made no commit, and the code the user saw merged.
    assert subjects(planned, "-4") == [
        "M1: review repairs",
        "M1: review repairs",
        "M1: First",
        "Approve M1",
    ]
    plan = (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert "**M1**" not in plan
    assert "### M1" not in plan
    assert branches(planned) == ["main"]


def block_m1_twice(planned: Sandbox) -> str:
    """Let the last review block M1, approve a repair, and run again; return the output."""
    planned.env["FAKE_CLAUDE_STATE"] = "blocking-repair"
    run_runner(planned, "--end", "1")
    approve_review_block(planned, "Repair it in this way: raise on a bad value.")
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    return output


def test_a_repair_after_an_approval_gets_a_last_review_that_can_block_again(
    planned: Sandbox,
) -> None:
    output = block_m1_twice(planned)
    # The repair changed the code after the approval, so the last review checked the change, and
    # its high finding blocked the milestone again.
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    # The first run: the repair and the one more repair (RUN-20) rejected the finding, so it
    # blocked; after the approval, a repair and the last review, with no repair once more.
    assert kinds(planned)[3:6] == ["repair M1", "review M1", "repair M1"]
    assert kinds(planned)[6:] == ["repair M1", "review M1"]
    assert subjects(planned, "-1", "milestone/M1") == ["M1: review repairs"]
    plan = (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert plan.count("- **Blocked:**") == 2


def test_the_next_approval_answers_the_last_block(planned: Sandbox) -> None:
    block_m1_twice(planned)
    approve_review_block(planned, "Merge it as it is.")
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    assert kinds(planned)[8:] == ["repair M1"]
    repair = sessions(planned)[8]["prompt"]
    assert "The user's decision on an earlier review: Merge it as it is." in repair
    assert "Repair it in this way" not in repair
    assert branches(planned) == ["main"]


def test_the_last_entry_of_a_block_is_read(built: Path) -> None:
    runner = load_runner(built)
    block = [
        "### M1 — First",
        "- **Blocked:** one",
        "- **Approval:** first",
        "- **Blocked:** two",
        "  - FINDING: high | src/a.py:1 | Dead Code | Delete it.",
        "- **Approval:** second",
    ]
    assert runner.last_block_entry(block, "Blocked") == [
        "two",
        "  - FINDING: high | src/a.py:1 | Dead Code | Delete it.",
    ]
    assert runner.last_block_entry(block, "Approval") == ["second"]
    assert runner.last_block_entry(block, "Human test") == []


def test_after_an_approved_wrong_test_the_last_review_blocks_as_usual(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "wrong-test"
    run_runner(planned, "--end", "1")
    approve_review_block(planned, "Keep the test.")
    planned.env["FAKE_CLAUDE_STATE"] = "blocking"
    code, output = run_runner(planned, "--end", "1")
    # The approval answered a question about a test, not a finding of the review (RUN-08).
    assert code == 1
    assert "Milestone M1 in docs/plan.md waits for your approval." in output
    assert "FINDING: high | src/m1.py:7 | Error Handling" in output
    assert kinds(planned)[5:] == [
        "retest M1",
        "build M1",
        "review M1",
        "repair M1",
        "review M1",
        "repair M1",
        "review M1",
    ]


@pytest.mark.parametrize(
    ("finding", "blocks"),
    [
        ("FINDING: high | src/a.py:3 | Dead Code | Delete it.", True),
        ("FINDING: medium | src/a.py:3 | PAY-001 | Refuse the refund.", True),
        ("- **FINDING: medium | tests/a.py:9 | NFR-002 | Add the test.**", True),
        ("- **FINDING: low | tests/a.py:9 | NFR-002 | Add the test.**", False),
        ("FINDING: low | src/a.py:3 | SLUG-005 | Name the case.", False),
        ("FINDING: medium | src/a.py:3 | DEC-004 | Follow the decision.", False),
        ("FINDING: medium | src/a.py:3 | Comments | Say why.", False),
        ("FINDING: low | src/a.py:3 | Comments | Delete the comment.", False),
    ],
)
def test_a_finding_blocks_when_it_is_high_or_medium_on_a_requirement(
    built: Path, finding: str, blocks: bool
) -> None:
    runner = load_runner(built)
    assert runner.blocks_merge(finding) is blocks


def test_a_finding_goes_to_the_session_of_the_file_it_names(built: Path) -> None:
    runner = load_runner(built)
    assert runner.is_test_finding("FINDING: low | tests/unit/test_a.py:3 | Weak Test | x")
    assert runner.is_test_finding("FINDING: low | tests\\unit\\test_a.py:3 | Weak Test | x")
    assert not runner.is_test_finding("FINDING: low | src/a.py:3 | Dead Code | x")


def test_the_blocked_entry_of_a_review_names_the_kind_and_the_file(built: Path) -> None:
    runner = load_runner(built)
    finding = "FINDING: medium | src/a.py:3 | PAY-001 | Refuse the refund."
    plan = runner.plan_with_block(PLAN.splitlines(), 1, runner.review_block_entry([finding]))
    block = runner.milestone_block(plan, 1)
    blocked = runner.block_entry(block, "Blocked")
    assert f"  - {finding} (requirement PAY-001 in docs/spec.md)" in blocked
    assert runner.parse_plan_rows(plan)[0].status == "blocked"
    assert runner.milestone_block(plan, 2) == runner.milestone_block(PLAN.splitlines(), 2)


def test_a_plan_without_a_milestone_keeps_the_others(built: Path) -> None:
    runner = load_runner(built)
    plan = runner.plan_without_milestone(PLAN.splitlines(), 1)
    assert [row.id for row in runner.parse_plan_rows(plan)] == [2]
    assert runner.milestone_block(plan, 1) == []
    assert runner.milestone_block(plan, 2)[0] == "### M2 — Second"


@pytest.mark.parametrize(
    "case",
    [
        ("t::a", "assert 1 == 2", "tests\\unit\\test_a.py:5: AssertionError", True),
        ("t", "collection failure", "E   ModuleNotFoundError: No module named 'src.m1'", True),
        ("t", "collection failure", "E   ImportError: cannot import name 'f' from 'src.m1'", True),
        ("t::a", "KeyError: 'x'", "src\\m1.py:9: KeyError", True),
        ("t", "collection failure", "E   ModuleNotFoundError: No module named 'tests.help'", False),
        ("t::a", "failed on setup with \"fixture 'db' not found\"", "", False),
        ("t::a", "NameError", "E   NameError: name 'x' is not defined", False),
        (
            "t::a",
            "TypeError",
            "E   TypeError: f() takes 1 argument\ntests/a.py:3: TypeError",
            False,
        ),
        ("t", "collection failure", "E   SyntaxError: '(' was never closed", False),
    ],
)
def test_a_new_test_may_fail_only_because_the_behavior_is_missing(
    built: Path, case: tuple[str, str, str, bool]
) -> None:
    runner = load_runner(built)
    test, message, text, valid = case
    failure = runner._failure(test, message, text)
    problem = runner.failure_problem(failure, ["src.m1"])
    assert (problem is None) is valid, problem


def test_the_owner_entry_gives_the_modules_of_the_milestone(built: Path) -> None:
    runner = load_runner(built)
    block = ["### M1 — Pay", "- **Owner:** `src/store/` and `src/pay.py`, `main.py`."]
    assert runner.owner_modules(block) == ["main", "src.pay", "src.store"]
    assert runner.owned("src.store.files", ["src.store"])
    assert runner.owned("src", ["src.store"])
    assert not runner.owned("src.other", ["src.store"])


def test_the_runner_reads_the_failures_of_a_junit_report(built: Path, tmp_path: Path) -> None:
    runner = load_runner(built)
    report = tmp_path / "report.xml"
    report.write_text(
        '<testsuites><testsuite><testcase classname="tests.unit.test_a" name="test_x">'
        '<failure message="assert 1 == 2">tests/unit/test_a.py:5: AssertionError</failure>'
        '</testcase><testcase classname="" name="tests.unit.test_b">'
        "<error message=\"collection failure\">E   NameError: name 'y' is not defined</error>"
        "</testcase></testsuite></testsuites>",
        encoding="utf-8",
    )
    failures = runner.read_failures(report)
    assert [(f.test, f.kind) for f in failures] == [
        ("tests.unit.test_a::test_x", "AssertionError"),
        ("tests.unit.test_b", "NameError"),
    ]


# --- RUN-30: the runner checks JavaScript tests too ----------------------------------------------

JS_EXISTS = (
    'export function boom() {\n  throw new RangeError("bad range");\n}\n\n'
    "export function two() {\n  return 3;\n}\n"
)
JS_HEAD = 'import { test } from "node:test";\nimport assert from "node:assert/strict";\n'


@needs_node
@pytest.mark.parametrize(
    ("body", "valid"),
    [
        # A wrong value, and an error that src/ raised.
        (
            'import { two } from "../../src/exists.js";\ntest("t", () => assert.equal(two(), 2));',
            True,
        ),
        ('import { boom } from "../../src/exists.js";\ntest("t", () => boom());', True),
        # A missing file or export of an Owner module: that code does not exist yet.
        ('import { save } from "../../src/store.js";\ntest("t", () => save());', True),
        ('import { gone } from "../../src/exists.js";\ntest("t", () => gone());', True),
        ('test("t", async () => (await import("../../src/store.js")).save());', True),
        # Faults of the test: a missing helper, another module, a typo, a syntax error.
        ('import { h } from "../helpers/h.js";\ntest("t", () => h());', False),
        ('import { o } from "../../src/other.js";\ntest("t", () => o());', False),
        ('test("t", () => undefinedName());', False),
        ('test("t", () => { let = ; });', False),
    ],
)
def test_a_new_javascript_test_may_fail_only_because_the_behavior_is_missing(
    built: Path, body: str, valid: bool
) -> None:
    runner = load_runner(built)
    (built / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")
    (built / "src" / "exists.js").write_text(JS_EXISTS, encoding="utf-8")
    test_file = built / "tests" / "unit" / "m1.test.js"
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(f"{JS_HEAD}{body}\n", encoding="utf-8")
    owners = ["src.exists", "src.store"]
    problems = runner.js_new_test_problems(built, ["tests/unit/m1.test.js"], owners)
    assert (problems == []) is valid, problems


LINTED = ["tests/unit/m1.test.js", "tests/unit/test_m1.py"]  # what a test session changed


def write_linted(project: Path) -> None:
    """Write the changed files of LINTED, empty."""
    (project / "tests" / "unit").mkdir(parents=True, exist_ok=True)
    for name in LINTED:
        (project / name).write_text("\n", encoding="utf-8")


def test_eslint_runs_only_on_changed_javascript_with_its_config(built: Path) -> None:
    runner = load_runner(built)
    write_linted(built)
    # A project with no eslint.config.js, or no JavaScript file changed: no check runs.
    assert runner.js_lint_problems(built, LINTED) == []
    (built / "eslint.config.js").write_text("export default [];\n", encoding="utf-8")
    assert runner.js_lint_problems(built, LINTED[1:]) == []
    # The tools are missing: no session can install them, so the run stops.
    with pytest.raises(runner.RunStoppedError, match="Run `npm install`"):
        runner.js_lint_problems(built, LINTED)


def test_eslint_and_prettier_check_the_javascript_files_of_tests(
    built: Path, tmp_path: Path
) -> None:
    runner = load_runner(built)
    write_linted(built)
    (built / "eslint.config.js").write_text("export default [];\n", encoding="utf-8")
    fake = tmp_path / "fake_linter.py"
    fake.write_text(
        "import sys\nprint('linted', *sys.argv[1:])\nsys.exit(sys.argv[1] != 'prettier')\n",
        encoding="utf-8",
    )
    tools = built / "node_modules" / ".bin"
    tools.mkdir(parents=True)
    shim(tools, "eslint", fake)
    (tools / "prettier.cmd").write_text(
        f'@"{sys.executable}" "{fake}" prettier %*\n', encoding="utf-8"
    )
    problems = runner.js_lint_problems(built, LINTED)
    # ESLint failed on the one JavaScript file; Prettier passed.
    assert problems == ["eslint tests failed:", "linted tests/unit/m1.test.js"]


TSC_OUTPUT = [  # what tsc printed: errors in the changed test, in another file, and in the code
    "tests/unit/m1.test.js(4,20): error TS2345: Argument of type 'unknown' is not assignable.",
    "tests/unit/m1.test.js(1,23): error TS2307: Cannot find module '../../src/m1.js'.",
    "tests/unit/m1.test.js(2,10): error TS2305: Module '../../src/a.js' has no exported member.",
    "tests/unit/m1.test.js(2,14): error TS2724: '../../src/a.js' has no exported member 'b'.",
    "tests/unit/m1.test.js(2,18): error TS2614: Module '../../src/a.js' has no exported member.",
    "tests/unit/old.test.js(9,1): error TS2322: Type 'string' is not assignable.",
    "src/web/app.js(3,7): error TS2322: Type 'string' is not assignable.",
]


def test_tsc_errors_of_a_changed_javascript_test_go_back_to_the_writer(
    built: Path, tmp_path: Path
) -> None:
    # RUN-68: in unison M15 a TS2345 in a written test stopped the build: 97 minutes and an
    # approval. The errors of the missing code (a module or an export) do not count.
    runner = load_runner(built)
    write_linted(built)
    assert runner.js_type_problems(built, LINTED) == []  # no tsconfig.json: no type check
    (built / "tsconfig.json").write_text("{}\n", encoding="utf-8")
    fake = tmp_path / "fake_tsc.py"
    fake.write_text(
        f"import sys\nprint({chr(10).join(TSC_OUTPUT)!r})\nsys.exit(2)\n", encoding="utf-8"
    )
    (built / "node_modules" / ".bin").mkdir(parents=True)
    shim(built / "node_modules" / ".bin", "tsc", fake)
    problems = runner.js_type_problems(built, LINTED)
    assert problems == ["tsc failed on the tests:", TSC_OUTPUT[0]]
    row = runner.Row(1, "First", "sonnet", "low", "open")
    assert TSC_OUTPUT[0] in runner.fix_tests_prompt(row, problems)
    # Only the dropped codes in the changed test: nothing goes back to the writer.
    fake.write_text(
        f"import sys\nprint({chr(10).join(TSC_OUTPUT[1:5])!r})\nsys.exit(2)\n", encoding="utf-8"
    )
    assert runner.js_type_problems(built, LINTED) == []


@needs_node
def test_an_older_javascript_test_that_fails_before_the_milestone_stops_the_run(
    planned: Sandbox,
) -> None:
    # RUN-30: the runner ran only the older Python tests, so an older JavaScript test that
    # failed reached the build session.
    old = planned.folder / "tests" / "unit" / "old.test.js"
    old.write_text(
        f'{JS_HEAD}\ntest("old", () => {{\n  assert.equal(1, 2);\n}});\n', encoding="utf-8"
    )
    planned.git("add", "-A")
    planned.git("commit", "--no-verify", "-m", "An older JavaScript test that fails")
    planned.git("push", "--no-verify")
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "an older test fails on main too, before this milestone changed anything" in output
    assert kinds(planned) == ["test M1"]


@pytest.mark.parametrize("writer", ["claude", "codex", "antigravity", "copilot"])
def test_each_writer_runs_with_its_prompts_off(built: Path, writer: str) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    command, stdin = runner.writer_command(
        runner.Writer(writer, "model-x", "high"), row, runner.SESSION_TEST, "the prompt"
    )
    expected = {
        "claude": ["--permission-mode", "bypassPermissions"],
        "codex": ["--sandbox", "workspace-write"],
        "antigravity": ["--dangerously-skip-permissions"],
        "copilot": ["--allow-all-tools", "--no-ask-user"],
    }[writer]
    assert all(option in command for option in expected)
    assert command[command.index("--model") + 1] == "model-x"
    # Claude and Codex read the prompt on standard input; the others take it as an argument.
    assert (stdin == "the prompt") is (writer in {"claude", "codex"})
    assert ("the prompt" in command) is (writer in {"antigravity", "copilot"})


def test_agents_md_holds_the_rules_of_the_project(built: Path) -> None:
    runner = load_runner(built)
    text = runner.agents_text(built)
    assert text.startswith("# AGENTS.md\n")
    assert "## CLAUDE.md" in text
    assert "## .claude/rules/python.md" in text
    assert "## .claude/skills/write-tests/SKILL.md" in text
    assert "a missing module that the Owner entry" not in text  # that is the fix prompt
    assert "Put every import at the top of a test file." in text
    assert "paths:" not in text  # the frontmatter of the rules files is left out


def test_an_unknown_test_writer_is_refused(built: Path) -> None:
    runner = load_runner(built)
    assert runner.load_writer(built, "") == runner.Writer("claude", "", "")
    config = built / "config" / "sherpa.json"
    config.write_text('{"test_writer": {"writer": "gpt"}}', encoding="utf-8")
    with pytest.raises(runner.RunStoppedError, match="not one of"):
        runner.load_writer(built, "")
    assert runner.load_writer(built, "codex") == runner.Writer("codex")


def test_the_sessions_get_the_folders_of_the_environment_first(built: Path) -> None:
    runner = load_runner(built)
    environment = runner.session_environment()
    first = environment["PATH"].split(os.pathsep)[0]
    assert Path(first) == runner.environment_folders(Path(sys.prefix))[0]
    runner.check_session_python(environment)
    # RUN-53: check.py names the runner as the caller in .claude/logs/checks.csv.
    assert environment["SHERPA_CALLER"] == "runner"
    assert environment["SHERPA_RUNNER"] == str(os.getpid())


# --- one step in chat (C2) ------------------------------------------------------------------------


def test_tests_only_writes_the_tests_of_one_milestone_in_chat(planned: Sandbox) -> None:
    planned.git("switch", "-c", "milestone/M1")
    code, output = run_runner(planned, "--tests-only", "M1")
    assert code == 0, output
    assert "The tests of milestone M1 in docs/plan.md are written and pass the checks." in output
    assert (planned.folder / "tests" / "unit" / "test_m1.py").read_text("utf-8") == M1_TEST
    assert subjects(planned, "-1") == ["Plan M1 and M2"]
    assert kinds(planned) == ["test M1"]


def test_review_only_reviews_in_a_worktree_and_routes_test_findings(planned: Sandbox) -> None:
    planned.git("switch", "-c", "milestone/M1")
    run_runner(planned, "--tests-only", "M1")
    m1_code = '"""M1."""\n\n\ndef value() -> int:\n    """1."""\n    return 1\n'
    commit_file(planned, "src/m1.py", m1_code, "M1: First")
    planned.env["FAKE_CLAUDE_STATE"] = "review-tests"
    code, output = run_runner(planned, "--review-only", "M1")
    assert code == 0, output
    assert "FINDING: medium | tests/unit/test_m1.py:4 | Weak Test" in output
    assert "--tests-only M1 --review-findings" in output
    code, output = run_runner(planned, "--tests-only", "M1", "--review-findings")
    assert code == 0, output
    assert kinds(planned) == ["test M1", "review M1", "review-tests M1"]
    assert "test_m1_value_is_an_int" in (
        planned.folder / "tests" / "unit" / "test_m1.py"
    ).read_text("utf-8")


def test_a_session_after_the_review_that_finds_a_wrong_test_blocks_the_milestone(
    planned: Sandbox,
) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "wrong-test"
    code, output = run_runner(planned, "--end", "1")
    assert code == 1
    assert "A session found a test that looks wrong" in output
    assert "BLOCKED: tests/unit/test_m1.py | the type check looks wrong | Keep the test?" in output
    assert kinds(planned) == [*M1_SESSIONS, "review-tests M1", "rebuild M1"]
    # The rebuild left its work uncommitted: the runner kept it as partial work in the branch.
    assert subjects(planned, "-2", "milestone/M1") == ["M1: partial work", "M1: First"]
    assert subjects(planned, "-1") == ["M1: blocked"]


def test_an_approved_wrong_test_goes_to_a_test_session_then_the_build(planned: Sandbox) -> None:
    planned.env["FAKE_CLAUDE_STATE"] = "wrong-test"
    run_runner(planned, "--end", "1")
    approve_review_block(planned, "Keep the test.")
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    # The decision went to a test session first, then the build went on from the partial work.
    assert kinds(planned)[5:] == ["retest M1", "build M1", "review M1"]
    assert "The decision:\nKeep the test.\nRules:" in sessions(planned)[5]["prompt"]
    assert subjects(planned, "-2") == ["M1: First", "Approve M1"]
    assert "**M1**" not in (planned.folder / "docs" / "plan.md").read_text("utf-8")
    assert branches(planned) == ["main"]


@pytest.mark.parametrize(
    ("decision", "after"),
    [
        ("Keep the test.", ["retest M1", "review M1"]),
        ("Add the sign test.", ["retest M1", "rebuild M1", "review M1"]),
    ],
)
def test_an_approved_block_with_a_clean_tree_goes_to_a_test_session(
    planned: Sandbox, decision: str, after: list[str]
) -> None:
    # RUN-69: in unison M16 a rebuild blocked with a clean tree, so the branch held the build
    # commit and no partial work. After the approval the runner skipped the test session.
    planned.env["FAKE_CLAUDE_STATE"] = "wrong-test-clean"
    run_runner(planned, "--end", "1")
    assert subjects(planned, "-2", "milestone/M1") == ["M1: test repairs", "M1: First"]
    approve_review_block(planned, decision)
    code, output = run_runner(planned, "--end", "1")
    assert code == 0, output
    # The decision went to a test session; a changed test went to a rebuild, then the review.
    assert kinds(planned)[5:] == after
    assert f"The decision:\n{decision}\nRules:" in sessions(planned)[5]["prompt"]
    changed = "test_m1_value_is_positive" in planned.git("show", "HEAD:tests/unit/test_m1.py")
    assert changed == (decision == "Add the sign test.")
    assert planned.git("status", "--porcelain") == ""
    assert branches(planned) == ["main"]


def test_a_repair_or_rebuild_session_reports_a_wrong_test_as_a_blocked_line(built: Path) -> None:
    runner = load_runner(built)
    row = runner.Row(3, "Login", "sonnet", "low", "open")
    line = "`BLOCKED: <the test> | <why it looks wrong> | <the question for the user>`"
    assert line in runner.repair_prompt(row, [])
    assert line in runner.rebuild_prompt(row)
    assert runner.blocked_lines(["Done.", "- **BLOCKED: a | b | c**", "BLOCKED: d | e | f"]) == [
        "- **BLOCKED: a | b | c**",
        "BLOCKED: d | e | f",
    ]
