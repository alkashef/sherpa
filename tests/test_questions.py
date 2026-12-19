"""Tests of the question gate: `milestones-runner.py --questions` and `ask_questions` (M12).

GATE-001 (EX-036), DEC-010, DEC-046, DEC-053 and DEC-067, with the fake `claude`. No test calls the
real `claude`: the PATH of a test has no folder with it. The runner of a project has only the option
`--questions`. It starts one session of the role `questions` and prints its `QUESTION` lines.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import ASSETS, FAKE_CLAUDE, IDENTITY, SHIPPED, git_path, logged_calls, run, shim

from sherpa.documents import Milestone, add_milestone
from sherpa.records import read
from sherpa.sessions import ask_questions

CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
RUNNER = Path("scripts") / "milestones-runner.py"
EMPTY_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones
"""
# docs/design.md, section 3.4: the form of a QUESTION line has four parts.
QUESTIONS = (
    "QUESTION: What occurs when the file to import is empty? | spec IMP-001 | "
    "the build session stops at an empty file | Import no row and say so",
    "QUESTION: Which time zone does the report use? | design DEC-004 | "
    "a session picks a time zone alone | Use UTC",
)
# The session writes other text too: prose, a line of another word, a line that holds the word but
# does not start with it. Only the two QUESTION lines are data that the runner prints.
REPORT = "\n".join(
    [
        "I read the spec, the design and the plan.",
        QUESTIONS[0],
        "Some text: not a line of data.",
        "DECISION: read each file in full | the files are short | none",
        "I write each QUESTION: below, one for each stop.",
        QUESTIONS[1],
        "FINDING: a fault | src/importer.py:3 | a bad count | Count each row",
        "Done.",
    ]
)
NEW = Milestone(
    id=1,
    title="Import a file",
    model="sonnet",
    effort="high",
    requirements=("IMP-001",),
    examples=("EX-001",),
    module="src/importer.py",
    depends_on=(),
    build=("Add `import_file`, which reads each row of a file.",),
    human_test=(),
    fixes=(),
    stays="",
)
FIX_A = Milestone(
    id=8,
    title="Fix the count",
    model="sonnet",
    effort="medium",
    requirements=("IMP-001",),
    examples=(),
    module="src/importer.py",
    depends_on=(),
    build=("Count each row one time.",),
    human_test=(),
    fixes=(3,),
    stays="",
)
FIX_B = Milestone(
    id=9,
    title="Fix the report",
    model="sonnet",
    effort="medium",
    requirements=("IMP-002",),
    examples=(),
    module="src/report.py",
    depends_on=(),
    build=("Show the date in the report.",),
    human_test=(),
    fixes=(5,),
    stays="",
)
FRESH_OPTIONS = ("--resume", "-r", "--continue", "-c")  # a fresh session resumes no other session


@dataclass
class Project:
    """A project with the three documents, the shipped scripts, git, and the fake `claude`."""

    root: Path
    logs: Path

    def calls(self) -> list[list[str]]:
        """Return the arguments of each start of the fake `claude`, in order."""
        return logged_calls(self.logs / "claude.log")

    def sessions(self) -> list[dict[str, Any]]:
        """Return what the fake saw at each start: the prompt, the folder and the role."""
        path = self.logs / "claude-sessions.jsonl"
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text("utf-8").splitlines()]

    def git(self, *args: str) -> None:
        """Run git in the project. Fail the test if git fails."""
        done = run([git_path(), *args], self.root)
        assert done.returncode == 0, done.stderr

    def write_plan(self, *milestones: Milestone) -> None:
        """Write the plan with these milestones, and commit it."""
        (self.root / "docs" / "plan.md").write_text(EMPTY_PLAN, encoding="utf-8")
        for milestone in milestones:
            assert add_milestone(self.root, milestone) == milestone.id
        self.git("add", "-A")
        self.git("commit", "-m", "Write the plan")

    def questions(self) -> subprocess.CompletedProcess[str]:
        """Run `scripts/milestones-runner.py --questions` in the project, as a person does."""
        script = self.root / RUNNER
        assert script.is_file(), "the project has no scripts/milestones-runner.py"
        return run([sys.executable, str(script), "--questions"], self.root)


def path_without_claude() -> list[str]:
    """Return the PATH folders, minus each one that holds a real `claude`."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return [f for f in folders if f and not any((Path(f) / n).exists() for n in CLAUDE_NAMES)]


def shown(output: str) -> list[str]:
    """Return the lines of an output that have text, with no space at their ends."""
    return [line.strip() for line in output.splitlines() if line.strip()]


def parts_of(line: str) -> str:
    """Return a QUESTION line without its word, so that two forms of one line compare equal."""
    return line.strip().removeprefix("QUESTION:").strip()


def check_fresh_session(project: Project) -> None:
    """The one session of the runner is fresh, has the role `questions`, and reads the documents."""
    [args] = project.calls()
    assert not set(FRESH_OPTIONS) & set(args), args
    assert not [arg for arg in args if arg.startswith("--resume=")], args
    [session] = project.sessions()
    assert session["role"] == "questions"
    assert Path(session["folder"]).samefile(project.root)
    for name in ("spec.md", "design.md", "plan.md"):
        assert name in session["prompt"], name
    assert "QUESTION:" in session["prompt"]


def write_files(root: Path) -> None:
    """Write the three documents, a `.gitignore` and a copy of the shipped scripts."""
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (root / "docs" / "design.md").write_text("# Design\n", encoding="utf-8")
    (root / "docs" / "plan.md").write_text(EMPTY_PLAN, encoding="utf-8")
    (root / ".gitignore").write_text(".claude/logs/\n__pycache__/\n", encoding="utf-8")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, root / "scripts", ignore=ignore)


def use_fake_claude(tmp_path: Path, logs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Put the fake `claude` first on PATH, give git an identity, and set the state of the fake."""
    (tmp_path / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    shim(tmp_path / "bin", "claude", FAKE_CLAUDE)
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp_path / "bin"), *path_without_claude()]))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(logs / "claude.log"))
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session")
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", REPORT)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A project with a spec, a design, a plan, the shipped scripts and git, and the fake `claude`.

    The fake is first on PATH. Its session finishes with the report in FAKE_CLAUDE_REPORT.
    """
    root, logs = tmp_path / "project", tmp_path / "fake"
    logs.mkdir()
    write_files(root)
    use_fake_claude(tmp_path, logs, monkeypatch)
    made = Project(root, logs)
    made.git("init", "-b", "main")
    made.write_plan(NEW)
    return made


def test_gate_001_questions_prints_only_question_lines(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-036: the fake session also writes other text. The runner prints its QUESTION lines only.

    The session is fresh, with the role `questions`. It starts in the root of the project, and its
    prompt names the three documents and the form of a QUESTION line. A session with no QUESTION
    line gives no output.
    """
    done = project.questions()

    assert done.returncode == 0, done.stderr
    assert [parts_of(line) for line in shown(done.stdout)] == [parts_of(q) for q in QUESTIONS]
    assert all(line.startswith("QUESTION:") for line in shown(done.stdout)), done.stdout
    check_fresh_session(project)

    monkeypatch.setenv("FAKE_CLAUDE_REPORT", "I read the three documents.\nNothing can stop.\n")
    done = project.questions()

    assert done.returncode == 0, done.stderr
    assert shown(done.stdout) == []
    assert len(project.calls()) == 2


def test_gate_001_version_of_fixes_needs_no_question_gate(project: Project) -> None:
    """DEC-010, DEC-067: a version of fix milestones only starts no session and prints nothing.

    A version with one new requirement among its fix milestones needs the gate.
    """
    project.write_plan(FIX_A, FIX_B)

    done = project.questions()

    assert done.returncode == 0, done.stderr
    assert shown(done.stdout) == []
    assert project.calls() == []
    assert project.sessions() == []

    project.write_plan(FIX_A, NEW, FIX_B)
    done = project.questions()

    assert done.returncode == 0, done.stderr
    assert [parts_of(line) for line in shown(done.stdout)] == [parts_of(q) for q in QUESTIONS]
    assert len(project.calls()) == 1


def test_gate_001_ask_questions_gives_the_question_lines(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`ask_questions` gives the QUESTION lines of a fresh `questions` session, and no other."""
    monkeypatch.setenv("SHERPA_RUN", "run-m12")

    lines = ask_questions(project.root)

    assert [parts_of(line) for line in lines] == [parts_of(q) for q in QUESTIONS]
    [session] = project.sessions()
    assert session["role"] == "questions"
    status = run([git_path(), "status", "--porcelain"], project.root)
    assert status.stdout.strip() == "", "the session changed a file"


def test_dec_069_ask_questions_raises_for_a_session_that_did_not_finish(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-069: a session that fails is no gate with nothing to ask: `ask_questions` raises."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-fails")
    monkeypatch.setenv("SHERPA_RUN", "run-m12")

    with pytest.raises(RuntimeError):
        ask_questions(project.root)

    assert len(project.calls()) == 1  # a failure is not a wait: the session is not started again


def test_dec_069_questions_with_a_failed_session_gives_exit_1_and_a_message(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-069: the message goes to the error output, with exit code 1 and nothing on stdout.

    A runner that hid the failure would end with exit code 0 and no output, as for a gate with
    nothing to ask.
    """
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-fails")

    done = project.questions()

    assert done.returncode == 1, (done.stdout, done.stderr)
    assert shown(done.stdout) == []
    assert shown(done.stderr) != []
    assert "Traceback" not in done.stderr, done.stderr  # the message, not an unhandled exception
    assert len(project.calls()) == 1


@pytest.mark.parametrize("plan", [None, b"\xff\xfe\x00\xc3("], ids=["missing", "not text"])
def test_dec_069_questions_with_an_unreadable_plan_gives_exit_1(
    project: Project, plan: bytes | None
) -> None:
    """DEC-069: a plan that cannot be read gives exit code 1, a message and no session."""
    path = project.root / "docs" / "plan.md"
    if plan is None:
        path.unlink()
    else:
        path.write_bytes(plan)

    done = project.questions()

    assert done.returncode == 1, (done.stdout, done.stderr)
    assert shown(done.stdout) == []
    assert shown(done.stderr) != []
    assert project.calls() == []


def test_dec_069_runner_with_no_option_gives_exit_2(project: Project) -> None:
    """DEC-069: `milestones-runner.py` with no option says that the run is not built yet."""
    done = run([sys.executable, str(project.root / RUNNER)], project.root)

    assert done.returncode == 2, (done.stdout, done.stderr)
    assert shown(done.stdout + done.stderr) != []
    assert project.calls() == []


def test_dec_047_question_line_with_too_few_parts_is_not_data_and_not_hidden(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A QUESTION line with three parts is no question. It is recorded as `broken`, not hidden.

    Two complete QUESTION lines come with it, and they do not make the gate whole: a question that
    the session meant to ask is lost, so the gate must run again. `ask_questions` raises
    `RuntimeError`, and the message holds the broken line in full. The runner ends with exit code
    1, prints no line on the standard output, and writes the broken line in full to the error
    output, with no `Traceback`.
    """
    broken = "QUESTION: Which time zone does the report use? | design DEC-004 | a stop"
    report = "\n".join([QUESTIONS[0], broken, QUESTIONS[1]])
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", report)
    monkeypatch.setenv("SHERPA_RUN", "run-m12")

    with pytest.raises(RuntimeError) as raised:
        ask_questions(project.root)

    assert broken in str(raised.value), str(raised.value)
    records = read(project.root, kind="broken", run="run-m12")
    assert [record["text"].strip() for record in records] == [broken]

    done = project.questions()

    assert done.returncode == 1, (done.stdout, done.stderr)
    assert shown(done.stdout) == [], done.stdout  # no question is printed, valid or not
    assert broken in done.stderr, done.stderr
    assert "Traceback" not in done.stderr, done.stderr


def test_dec_047_report_with_only_broken_question_lines_is_not_a_silent_empty_gate(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GATE-001: a report whose QUESTION lines are all broken must not look like "nothing to ask".

    A gate with nothing to ask ends with exit code 0 and no output. Here the session did ask, but
    each line has too few parts, so the failure must be visible: a message on the error output, or
    exit code 1. The broken lines are not printed as questions, and they are recorded as `broken`.
    """
    broken = (
        "QUESTION: Which time zone does the report use? | design DEC-004 | a stop",
        "QUESTION: What occurs when the file to import is empty?",
    )
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", "\n".join(["I read the documents.", *broken, "Done."]))
    monkeypatch.setenv("SHERPA_RUN", "run-m12")

    done = project.questions()

    assert shown(done.stdout) == [], done.stdout  # a broken line is not data: it is not printed
    visible = done.returncode == 1 or shown(done.stderr) != []
    assert visible, "all QUESTION lines are broken, but the run ended as a silent empty gate"
    assert "Traceback" not in done.stderr, done.stderr
    assert len(project.calls()) == 1
    records = read(project.root, kind="broken", run="run-m12")
    assert sorted(record["text"].strip() for record in records) == sorted(broken)


def test_gate_001_plan_skill_runs_the_gate_and_shows_the_questions_at_one_time() -> None:
    """The skill `/write-plan` runs the gate, shows the questions together and writes answers."""
    path = ASSETS / ".claude" / "skills" / "write-plan" / "SKILL.md"
    assert path.is_file(), path
    text = " ".join(path.read_text(encoding="utf-8").split())

    assert "scripts/milestones-runner.py --questions" in text
    assert re.search(r"\b(?:one time|at one time|at once|in one list|together)\b", text, re.I)
    assert re.search(r"\banswers?\b[^.]*\b(?:spec|design)\b", text, re.I)
    # The session can run for hours and a shell call has a time limit of minutes. Read the section
    # alone: the section `## Commit` names `--background` for the dashboard.
    gate = skill_section(path, "## Run the question gate")
    assert re.search(r"\bbackground\b", gate, re.I), gate


def skill_section(path: Path, heading: str) -> str:
    """Return a section of a skill file: from its `## ` heading to the next `## ` heading."""
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == heading]
    assert starts, f"{path.name} has no section {heading!r}"
    body: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith("## "):
            break
        body.append(line)
    return "\n".join(body)


def test_way_001_plan_skill_keeps_an_earlier_approval_of_the_spec() -> None:
    """DEC-042: an answer of the gate changes the spec, and the spec keeps its earlier approval.

    When `is_approved` prints `False`, the skill reads `docs/approvals.json`. A row for the spec
    there is an earlier approval: the skill goes on.
    """
    path = ASSETS / ".claude" / "skills" / "write-plan" / "SKILL.md"
    assert path.is_file(), path

    baseline = skill_section(path, "## Establish the baseline")

    assert "approvals.json" in baseline, baseline
    assert re.search(r"\bearlier\b", baseline, re.I), baseline
