"""Tests of sherpa/sessions.py: one session with its role, its report lines and its waits.

SES-001, SES-002, SES-003 and CMD-001 (M10), with the fake `claude` (DEC-007, DEC-008, DEC-045,
DEC-046 and DEC-047). No test calls the real `claude`: the PATH of a test has no folder with it.
"""

import json
import os
import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import (
    ASSETS,
    FAKE_CLAUDE,
    IDENTITY,
    PLUGIN,
    child_of,
    git_path,
    logged_calls,
    run,
    shim,
)

from sherpa import sessions
from sherpa.documents import Milestone
from sherpa.measures import CAUSE_KEYS
from sherpa.records import read
from sherpa.sessions import SessionReport, run_session

RUN = "run-m10"
ROLES = ("test", "build", "review", "use", "questions")  # docs/design.md, section 3.6
ROLE_SKILLS = {  # the project skills of each role, docs/design.md, section 3.6
    "test": {"write-tests", "write-scenarios"},
    "build": set(),
    "review": {"code-review-sherpa"},
    "use": {"use-software"},
    "questions": set(),
}
PROJECT_SKILLS = ("write-spec", "write-plan", *sorted(set().union(*ROLE_SKILLS.values())))
SKILLS = Path(".claude/skills")
BUILD_SKILLS = {"systematic-debugging", "verification-before-completion"}
SKILL_RULE = re.compile(r"Skill\(\s*/?([\w.-]+)")  # a rule `Skill(<name>)` or `Skill(<name>:*)`
CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
SIX_HOURS = 6 * 60 * 60  # seconds
LIMIT = 3.0  # seconds: the time limit of a session in the test of CMD-001
NEVER = 30  # seconds: the sleep of the fake session that the limit must stop
DECISION = ("keep the value in a function", "the simplest way", "one more call later")
DECISION_FORM = re.compile(r"DECISION:[^|\n]+\|[^|\n]+\|[^|\n]+")  # section 3.4: three parts
NOT = r"(?:do(?:es)?\s+not|don't|never|must\s+not)"
PROMPT_RULES = {  # the rules of a run that the prompt of each session holds (DEC-049)
    "the session does not ask": re.compile(rf"\b{NOT}\s+ask\b", re.IGNORECASE),
    "the session uses no other skill": re.compile(
        rf"\b(?:uses?\s+no\s+(?:other\s+)?skills?"
        rf"|{NOT}\s+use\s+(?:any\s+|a\s+)?(?:other\s+)?skills?)\b",
        re.IGNORECASE,
    ),
    "a rule of the prompt is stronger than a skill": re.compile(
        r"\bprompt\b[\s\S]{0,80}?\b(?:(?:is|are)\s+stronger\s+than|overrides?"
        r"|takes?\s+precedence\s+over|wins?\s+over)\b[\s\S]{0,80}?\bskills?\b",
        re.IGNORECASE,
    ),
}
SIGNS = "R&D^1"  # a folder name that cmd.exe splits or changes when a path is not quoted
MILESTONE = Milestone(
    id=10,
    title="Sessions",
    model="sonnet",
    effort="high",
    requirements=("SES-001",),
    examples=("EX-029",),
    module="scripts/sherpa/sessions.py",
    depends_on=(),
    build=("Start one session.",),
    human_test=(),
    fixes=(),
    stays="",
)


@dataclass
class Project:
    """A project for one session, and the folder where the fake `claude` logs its calls."""

    root: Path
    logs: Path

    def calls(self) -> list[list[str]]:
        """Return the arguments of each start of the fake `claude`, in order."""
        return logged_calls(self.logs / "claude.log")

    def sessions(self) -> list[dict[str, Any]]:
        """Return what the fake saw at each start: the prompt, the folder, the role and the run."""
        path = self.logs / "claude-sessions.jsonl"
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text("utf-8").splitlines()]

    def records(self, kind: str) -> list[dict[str, Any]]:
        """Return the records of this kind that the run of the test added to run.jsonl."""
        return read(self.root, kind=kind, run=RUN)


def path_without_claude() -> list[str]:
    """Return the PATH folders, minus each one that holds a real `claude`."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return [f for f in folders if f and not any((Path(f) / n).exists() for n in CLAUDE_NAMES)]


def write_skills(root: Path) -> None:
    """Write the project skills, as the installer gives them, and each one of PROJECT_SKILLS."""
    if (ASSETS / SKILLS).is_dir():
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ASSETS / SKILLS, root / SKILLS, ignore=ignore)
    for name in PROJECT_SKILLS:
        skill = root / SKILLS / name / "SKILL.md"
        if not skill.is_file():
            skill.parent.mkdir(parents=True, exist_ok=True)
            text = f"---\nname: {name}\ndescription: The skill {name}.\n---\n\nDo {name}.\n"
            skill.write_text(text, encoding="utf-8")


def write_project(root: Path) -> None:
    """Write a spec, the project skills and the plugin of the role build, and commit them."""
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    write_skills(root)
    if (ASSETS / PLUGIN).is_dir():
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(ASSETS / PLUGIN, root / PLUGIN, ignore=ignore)
    for args in (["init", "-b", "main"], ["add", "-A"], ["commit", "-m", "Start"]):
        done = run([git_path(), *args], root)
        assert done.returncode == 0, done.stderr


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A project with a spec, the plugin of the role build, git, and the fake `claude` on PATH."""
    root, logs = tmp_path / "project", tmp_path / "fake"
    logs.mkdir()
    (tmp_path / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    write_project(root)
    shim(tmp_path / "bin", "claude", FAKE_CLAUDE)
    monkeypatch.setenv("PATH", os.pathsep.join([str(tmp_path / "bin"), *path_without_claude()]))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(logs / "claude.log"))
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session")
    monkeypatch.setenv("SHERPA_RUN", RUN)
    return Project(root, logs)


def option_values(args: list[str], option: str) -> list[str]:
    """Return each value of an option in the arguments, as `--option value` or `--option=value`."""
    values = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg == option]
    return values + [arg.split("=", 1)[1] for arg in args if arg.startswith(f"{option}=")]


def denied_skills(args: list[str]) -> set[str]:
    """Return the skills that the deny rules of the command name, as `Skill(<name>)`.

    The option takes one or more values: the rules in one value, split by commas or spaces, or
    the values up to the next option.
    """
    options = ("--disallowedTools", "--disallowed-tools")
    rules = [arg.split("=", 1)[1] for arg in args if arg.startswith(options) and "=" in arg]
    taking = False
    for arg in args:
        if arg in options:
            taking = True
        elif arg.startswith("-"):
            taking = False
        elif taking:
            rules.append(arg)
    return {name for rule in rules for name in SKILL_RULE.findall(rule)}


def report_of(project: Project, monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> SessionReport:
    """Run one build session whose report has these lines among other text."""
    text = "\n".join(["I built the sample.", *lines, "Some text: not a line of data.", ""])
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", text)
    report = run_session(project.root, "build", "Build the sample.", MILESTONE)
    assert report.state == "finished"
    return report


def check_default_waits() -> None:
    """DEC-008 and DEC-047: 1, 5 and 15 minutes, then each 15 minutes, up to six hours."""
    waits = tuple(sessions.WAITS)
    assert waits[:3] == (60, 300, 900)
    assert set(waits[3:]) <= {900}
    assert sum(waits) <= SIX_HOURS < sum(waits) + 900


def check_plugin(plugin: Path) -> None:
    """The plugin of the role build has the two skills of superpowers, a license and a manifest."""
    assert plugin.is_dir(), "the project has no plugin of the role build"
    assert {path.parent.name for path in plugin.rglob("SKILL.md")} == BUILD_SKILLS
    assert list(plugin.rglob("plugin.json")), "the plugin has no plugin.json"
    assert [path for path in plugin.rglob("*") if path.name.upper().startswith("LICENSE")]


def check_whole_path(args: list[str], option: str, path: Path) -> None:
    """The option has one value: the path, with the signs of cmd.exe kept."""
    values = option_values(args, option)
    assert len(values) == 1, (option, args)
    assert SIGNS in values[0], (option, args)
    assert Path(values[0]).exists(), (option, args)
    assert Path(values[0]).samefile(path), (option, args)


def session_with_a_child(project: Project) -> SessionReport:
    """Run a build session in a thread, and check that its child is gone when it returns."""
    reports: list[SessionReport] = []

    def work() -> None:
        reports.append(run_session(project.root, "build", "Build the sample.", MILESTONE))

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    with child_of(project.logs / "child.pid", worker) as child:
        worker.join(timeout=NEVER / 2)
        assert not worker.is_alive(), "run_session did not return at the time limit"
        assert child.ended(seconds=1.0), "the child process exists after the time limit"
    [report] = reports
    return report


def test_ses_001_usage_limit_waits_and_is_not_a_try(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-029: the usage limit ends the first start; the second start finishes, in one try."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-usage-limit-once")
    monkeypatch.setattr(sessions, "WAITS", (0.05, 0.05))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "finished"
    first, second = project.sessions()
    assert (first["prompt"], first["role"]) == (second["prompt"], second["role"])
    assert len(project.calls()) == 2
    [wait] = project.records("wait")
    assert wait["cause"] == "usage-limit"
    assert wait["seconds"] == pytest.approx(0.05)
    assert wait["reason"]
    [session] = project.records("session")
    assert (session["state"], session["role"], session["milestone"]) == ("finished", "build", 10)


def test_ses_001_outage_waits_and_is_not_a_try(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An outage (`API Error:`) ends the first start; the second start finishes, in one try."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-outage-once")
    monkeypatch.setattr(sessions, "WAITS", (0.05, 0.05))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "finished"
    first, second = project.sessions()
    assert (first["prompt"], first["role"]) == (second["prompt"], second["role"])
    assert len(project.calls()) == 2
    [wait] = project.records("wait")
    assert wait["cause"] == "outage"
    assert wait["seconds"] == pytest.approx(0.05)
    assert "API Error" in wait["reason"]
    [session] = project.records("session")
    assert (session["state"], session["role"], session["milestone"]) == ("finished", "build", 10)


def test_ses_001_six_hours_of_waits_end_the_session_as_failed(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each wait is a record. After the last wait, a usage limit ends the session as failed."""
    check_default_waits()
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-usage-limit")
    monkeypatch.setattr(sessions, "WAITS", (0.01, 0.02, 0.03))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "failed"
    assert len(project.calls()) == 4  # the first start, and one start after each wait
    waits = project.records("wait")
    assert [wait["seconds"] for wait in waits] == pytest.approx([0.01, 0.02, 0.03])
    assert {wait["cause"] for wait in waits} == {"usage-limit"}
    [session] = project.records("session")
    assert session["state"] == "failed"


def test_ses_001_session_that_ends_after_its_waits_gives_a_stop_with_a_cause(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-008, DEC-156(3), MEAS-002 and EX-079: the waits end and the usage limit stays.

    The run ends as a stop (DEC-008): the runner writes one record `stop` with the cause
    `usage-limit`, a key of CAUSE_KEYS, so that two such runs get the mark "change to Sherpa". A
    session that a wait lets finish gives no stop.
    """
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-usage-limit")
    monkeypatch.setattr(sessions, "WAITS", (0.01, 0.02))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "failed"
    stops = project.records("stop")
    assert len(stops) == 1, stops
    stop = stops[0]
    assert stop["cause"] == "usage-limit"
    assert stop["cause"] in CAUSE_KEYS[:-1]  # a key of its own, not `other`
    assert str(stop["reason"]).strip()
    assert float(stop["seconds"]) >= 0


def test_ses_001_outage_that_stays_after_its_waits_gives_a_stop_with_a_cause(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-008: after the waits of an outage the run ends as a stop, with a key of CAUSE_KEYS."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-outage")
    monkeypatch.setattr(sessions, "WAITS", (0.01, 0.02))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "failed"
    stops = project.records("stop")
    assert len(stops) == 1, stops
    stop = stops[0]
    assert stop["cause"] in CAUSE_KEYS[:-1]  # a key of its own, not `other`
    assert str(stop["reason"]).strip()


def test_ses_001_session_that_a_wait_lets_finish_gives_no_stop(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wait is not a stop: the second start finishes, and the log has no record `stop`."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-usage-limit-once")
    monkeypatch.setattr(sessions, "WAITS", (0.01, 0.01))

    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "finished"
    assert project.records("stop") == []


def test_ses_002_session_gets_only_the_skills_of_its_role(project: Project) -> None:
    """EX-030: of the sessions of the five roles, only the build session gets the plugin."""
    plugin = project.root / PLUGIN
    check_plugin(plugin)

    for role in ROLES:
        report = run_session(project.root, role, f"Work as the role {role}.", MILESTONE)
        assert report.state == "finished", role

    calls = project.calls()
    assert len(calls) == len(ROLES)
    for role, args in zip(ROLES, calls, strict=True):
        folders = option_values(args, "--plugin-dir")
        if role == "build":
            assert len(folders) == 1, args
            assert Path(folders[0]).samefile(plugin)
        else:
            assert folders == [], (role, args)


def test_ses_002_build_session_gets_whole_paths_in_a_folder_with_cmd_signs(
    project: Project,
) -> None:
    """A root with `&` and `^`: cmd.exe starts `claude.cmd`, and the paths must reach it whole.

    The build session gets the one plugin folder and the `.mcp.json` of the project (DEC-046,
    DEC-049), not a part cut at `&` or a path without its `^`.
    """
    root = project.root.parent / SIGNS / "app"
    write_project(root)
    (root / ".mcp.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    check_plugin(root / PLUGIN)
    signs = Project(root, project.logs)

    report = run_session(root, "build", "Build the sample.", MILESTONE)

    assert report.state == "finished"
    [args] = signs.calls()
    check_whole_path(args, "--plugin-dir", root / PLUGIN)
    check_whole_path(args, "--mcp-config", root / ".mcp.json")
    [session] = signs.sessions()
    assert session["role"] == "build"
    assert Path(session["folder"]).samefile(root)
    assert "Build the sample." in session["prompt"]


def test_ses_002_session_cannot_use_the_project_skills_of_other_roles(project: Project) -> None:
    """Each session is denied each project skill that is not in its row of section 3.6.

    With `--setting-sources project`, a session loads every skill of `.claude/skills/`, so the
    command must deny the others: a `build` or `questions` session cannot use `/write-tests`.
    """
    skills = {path.parent.name for path in (project.root / SKILLS).glob("*/SKILL.md")}
    assert set(PROJECT_SKILLS) <= skills

    for role in ROLES:
        report = run_session(project.root, role, f"Work as the role {role}.", MILESTONE)
        assert report.state == "finished", role

    calls = project.calls()
    assert len(calls) == len(ROLES)
    for role, args in zip(ROLES, calls, strict=True):
        denied = denied_skills(args)
        assert skills - ROLE_SKILLS[role] <= denied, (role, args)
        assert not denied & ROLE_SKILLS[role], (role, args)
        if role == "build":
            assert not denied & BUILD_SKILLS, args


def test_ses_002_session_loads_only_the_settings_of_the_project(project: Project) -> None:
    """A session loads the settings of the project and none of the user, and it gets its role."""
    roles = ("build", "review")
    for role in roles:
        assert run_session(project.root, role, "Work.", MILESTONE).state == "finished", role

    seen = zip(roles, project.calls(), project.sessions(), strict=True)
    for role, args, session in seen:
        assert option_values(args, "--setting-sources") == ["project"], args
        assert session["role"] == role
        assert Path(session["folder"]).samefile(project.root)


def test_ses_003_decision_line_becomes_a_record(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-031: a report with one DECISION line gives one record with the three parts."""
    report = report_of(project, monkeypatch, ["DECISION: " + " | ".join(DECISION)])

    assert report.lines["DECISION"] == [DECISION]
    assert {word for word, found in report.lines.items() if found} == {"DECISION"}
    [record] = project.records("decision")
    parts = (record["decision"], record["reason"], record["cost"])
    assert (record["milestone"], parts) == (10, DECISION)
    assert project.records("broken") == []


MARKS = " *`_"  # the marks of Markdown that a report may put around a line or its word


@pytest.mark.parametrize(
    "line",
    [
        "**DECISION:** " + " | ".join(DECISION),
        "`DECISION: " + " | ".join(DECISION) + "`",
    ],
    ids=["bold-with-colon", "backticks"],
)
def test_ses_003_decision_line_with_marks_becomes_a_record(
    project: Project, monkeypatch: pytest.MonkeyPatch, line: str
) -> None:
    """DEC-053: a DECISION line in bold or in backticks is a record, not lost with no trace.

    The form with a mark between the word and the colon, `**DECISION**:`, has its own test.
    """
    report = report_of(project, monkeypatch, [line])

    found_lines = report.lines.get("DECISION", [])
    assert len(found_lines) == 1, (line, report.lines)
    found = found_lines[0]
    assert tuple(part.strip(MARKS) for part in found) == DECISION, found
    records = project.records("decision")
    assert len(records) == 1, records
    record = records[0]
    parts = (record["decision"], record["reason"], record["cost"])
    assert tuple(part.strip(MARKS) for part in parts) == DECISION, record
    assert record["milestone"] == 10
    assert project.records("broken") == []


def test_ses_003_decision_with_a_mark_before_the_colon_is_recorded(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-053: `**DECISION**: a | b | c` gives a record `decision`, as the other two forms do."""
    report = report_of(project, monkeypatch, ["**DECISION**: " + " | ".join(DECISION)])

    found_lines = report.lines.get("DECISION", [])
    assert len(found_lines) == 1, report.lines
    assert tuple(part.strip(MARKS) for part in found_lines[0]) == DECISION, found_lines
    records = project.records("decision")
    assert len(records) == 1, records
    record = records[0]
    parts = (record["decision"], record["reason"], record["cost"])
    assert tuple(part.strip(MARKS) for part in parts) == DECISION, record
    assert record["milestone"] == 10
    assert project.records("broken") == []


def test_ses_002_relative_root_gives_full_paths_to_claude(
    project: Project, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """DEC-053: the session runs in its folder, so a relative path would name another file."""
    folder = tmp_path / "wt"
    folder.mkdir()
    (folder / ".mcp.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    check_plugin(project.root / PLUGIN)
    monkeypatch.chdir(tmp_path)

    report = run_session(Path("project"), "build", "Build the sample.", MILESTONE, Path("wt"))

    assert report.state == "finished"
    [args] = project.calls()
    expected = (("--plugin-dir", project.root / PLUGIN), ("--mcp-config", folder / ".mcp.json"))
    for option, path in expected:
        [value] = option_values(args, option)
        assert Path(value).is_absolute(), (option, value)
        assert Path(value).samefile(path), (option, value)
    [session] = project.sessions()
    assert Path(session["folder"]).samefile(folder)


def test_ses_002_percent_in_a_path_is_refused(
    project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEC-053, DEC-054: cmd.exe changes `%NAME%` in a path, even in quotes, so it is refused.

    DEC-054 adds the refusal of a folder with `%`.

    A root with `%` and a folder outside the root with `%` each give `ValueError` with the path
    in its message, and the fake `claude` logs no call. Each case has its own check, so a
    failure names the case that is not refused.
    """
    monkeypatch.chdir(tmp_path)
    cent_root = tmp_path / "100%done" / "app"
    write_project(cent_root)
    cent_folder = tmp_path / "50%off"
    cent_folder.mkdir()
    (cent_folder / ".mcp.json").write_text('{"mcpServers": {}}\n', encoding="utf-8")
    cases = [
        ("root with %", cent_root, (), "100%done"),
        ("absolute folder with %", project.root, (cent_folder,), "50%off"),
        ("relative folder with %", project.root, (Path("50%off"),), "50%off"),
    ]
    for number, (label, root, folder, text) in enumerate(cases):
        log = tmp_path / f"case-{number}.log"  # its own log, so no other case can fill it
        monkeypatch.setenv("FAKE_CLAUDE_LOG", str(log))
        with pytest.raises(ValueError, match=re.escape(text)):
            run_session(root, "build", "Build the sample.", MILESTONE, *folder)
        assert not log.exists() or logged_calls(log) == [], label
    assert project.calls() == []


def test_ses_003_prompt_holds_the_rules_of_a_run(project: Project) -> None:
    """DEC-049: the text of the caller comes first, then the rules of a run and the decision line.

    The session does not ask, uses no other skill, and a rule of the prompt is stronger than a
    rule of a skill. Each rule is checked alone, so a prompt without one of them fails.
    """
    report = run_session(project.root, "build", "Build the sample.", MILESTONE)

    assert report.state == "finished"
    [session] = project.sessions()
    prompt = session["prompt"]
    assert prompt.lstrip().startswith("Build the sample."), prompt
    caller_end = prompt.index("Build the sample.") + len("Build the sample.")
    for rule, pattern in PROMPT_RULES.items():
        found = pattern.search(prompt, caller_end)
        assert found is not None, f"the prompt lacks the rule: {rule}\n{prompt}"
    assert DECISION_FORM.search(prompt, caller_end), prompt


def test_ses_003_line_with_too_few_parts_is_recorded_as_broken(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A DECISION line with two parts and a CANNOT line with one part are broken, not data."""
    lines = ["DECISION: keep the value in a function | the simplest way", "CANNOT: SES-001"]

    report = report_of(project, monkeypatch, lines)

    assert report.lines.get("DECISION", []) == []
    assert report.lines.get("CANNOT", []) == []
    broken = project.records("broken")
    assert sorted(record["text"] for record in broken) == sorted(lines)
    assert {record["milestone"] for record in broken} == {10}
    assert project.records("decision") == []


def test_cmd_001_session_over_its_time_limit_is_timed_out(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-005: a session starts a child that never ends, and the child is gone after the limit."""
    monkeypatch.setenv("FAKE_CLAUDE_STATE", "session-hang")
    monkeypatch.setattr(sessions, "TIME_LIMIT", LIMIT)

    report = session_with_a_child(project)

    assert report.state == "timed out"
    assert LIMIT * 0.9 <= report.seconds < NEVER / 2
    assert len(project.calls()) == 1  # a time limit is a try, not a wait
    [session] = project.records("session")
    assert session["state"] == "timed out"
