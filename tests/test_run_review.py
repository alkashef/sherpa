"""The run review (M37: LEARN-001 to LEARN-005, point 51).

After the run report, `sherpa/run_review.py` gives the records of the run, with their numbers, and
the cause keys of `sherpa/measures.py` to one session of the role `run-review` (DEC-123, DEC-124).
The script, not the model, reads the `CAUSE` lines of its report and writes one line for each key
into the section "Causes from the runs" of `docs/unapproved-ideas.md` (DEC-125, DEC-163). The runner
starts the review at the end of each run, and `milestones-runner.py --review-run RUN` starts it for
the run `RUN` only (DEC-126).

The tests of LEARN-002 and LEARN-003 call `add_causes` on a file in `tmp_path` (section 5.2: real
files). The other tests use a project with git, the shipped scripts, a log of fake runs that `add`
writes, and the fake `claude` (as tests/test_questions.py has it). The tests of LEARN-005 also start
a whole run of the sample of tests/test_runner.py, whose run review fails: with an error, or at the
usage limit or an outage after all its waits (DEC-164(2)). For the waits, a small driver makes
`sessions.WAITS` short and then runs the runner, as the drivers of tests/test_runner.py do. A run
whose root cannot go back to the branch of the version at its end still starts its run review and
says its last line, with the exit code and the stops of the same run with no such error, and its
review does not commit the cause list on the branch of the milestone (M44, DEC-167).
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
from helpers import FAKE_CLAUDE, IDENTITY, SHIPPED, git_path, run, shim
from test_runner import (
    PRODUCT_BUILD,
    TEST_STEPS,
    TOTAL_BUILD,
    VERSION,
    Run,
    make_run,
    without_errors,
)

from sherpa import sessions
from sherpa.measures import CAUSE_KEYS
from sherpa.records import add, read
from sherpa.run_review import Cause, add_causes, causes_of, run_review

Fields = dict[str, str | int | float]
Records = list[tuple[str, Fields]]  # the kind and the fields of each record of a run

IDEAS_FILE = Path("docs") / "unapproved-ideas.md"
LOG_FILE = Path(".claude") / "logs" / "run.jsonl"  # DEC-007
RUNNER = Path("scripts") / "milestones-runner.py"
DOCUMENTS = ("docs/spec.md", "docs/design.md", "docs/plan.md")
CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
RUN_A = "run-alpha"  # no digit in a run ID, so each number of a line is a count or a record
RUN_B = "run-bravo"
DAY = "2026-12-21"
OLD_DAY = "2026-12-10"
# The fifth part of a CAUSE line: the requirement that should prevent the cause (DEC-123, DEC-163).
PROPOSAL = "When a milestone passes its gate, Sherpa shall start the last review before the merge"
LIMIT_REASON = "The usage limit ended the build session of M1."
BLOCK_TEXT = "The last review found a wrong total after the gate of M1 passed."
FIRST_REASON = "The first run stopped at the usage limit."
SECOND_REASON = "The second run stopped at the usage limit."
START: Fields = {"event": "start", "sherpa": "unreleased", "plugin": "7.0.2", "models": "sonnet"}
END: Fields = {**START, "event": "end"}
SESSION: Fields = {
    "milestone": 1,
    "role": "build",
    "state": "failed",
    "seconds": 40,
    "tokens": 900,
    "model": "sonnet",
}
PASSED: Fields = {"milestone": 1, "state": "passed", "tries": 1, "seconds": 60, "reason": ""}
BLOCK: Fields = {
    "fault": "behavior",
    "text": BLOCK_TEXT,
    "source": "review",
    "requirement": "CALC-001",
    "module": "src/total.py",
    "stays": True,
}
# EX-082: a run with one stop at the usage limit and one block by the last review (a finding that
# stays after the round). The stop is the line 3 of the log, and the block the line 5.
BLOCKED_RUN: Records = [
    ("run", START),
    ("session", SESSION),
    ("stop", {"cause": "usage-limit", "reason": LIMIT_REASON, "seconds": 3}),
    ("milestone", PASSED),
    ("fault", BLOCK),
    ("run", END),
]
IDEAS = """# Unapproved ideas

Ideas that nobody approved. Sherpa and its sessions never
design, plan, test or build from this file.

## Ideas

- A dark mode for the dashboard.

## Causes from the runs

One line for each key, in the form `- <key> (count <n>): last case <YYYY-MM-DD>, runs <run IDs>.
<the cause>. Prevented by: <requirement IDs, or none>. Change: <one requirement or one check, or
none yet>.`

{causes}
## Rejected ideas

- A second log of the run.
"""
HEADING = re.compile(r"(?m)^(#+)[ \t]+Causes from the runs[ \t]*$")
CAUSE_LINE = re.compile(r"^- ([\w-]+) \(count (\d+)\)")
NUMBER = re.compile(r"(?<![\w.-])\d+(?![\w.-])")  # a whole number, not a part of a date or an ID


def cause_line(key: str, count: int, runs: str, cause: str, *, change: str = "none yet") -> str:
    """Give one line of the cause list in the form of DEC-125 and DEC-163, with its line end."""
    return (
        f"- {key} (count {count}): last case {OLD_DAY}, runs {runs}. {cause}. "
        f"Prevented by: none. Change: {change}.\n"
    )


OLD_BLOCK = cause_line(
    "review-block", 1, f"{RUN_A} (records 9)", "The last review found a fault after the gate"
)
LIMIT_TWICE = cause_line(
    "usage-limit",
    2,
    f"{RUN_A} (records 4), {RUN_B} (records 7)",
    "The usage limit ended a build session",
    change="When the usage limit ends a session, Sherpa shall wait and start it again",
)
FAILED_ONCE = cause_line(
    "session-failed", 1, f"{RUN_A} (records 11)", "A test session ended with an error"
)


# --- the cause list ------------------------------------------------------------------------------


def write_ideas(root: Path, causes: str = "") -> Path:
    """Write `docs/unapproved-ideas.md` with these lines in its cause list, and give its path."""
    path = root / IDEAS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(IDEAS.format(causes=causes), encoding="utf-8")
    return path


def split_section(text: str) -> tuple[str, str, str]:
    """Give the text before the section of the cause list, the section, and the text after it.

    The section ends at the next heading of the same level or a higher one.
    """
    found = HEADING.search(text)
    assert found is not None, f"the file has no section 'Causes from the runs':\n{text}"
    following = re.compile(rf"(?m)^#{{1,{len(found[1])}}}[ \t]").search(text, found.end())
    end = following.start() if following else len(text)
    return text[: found.start()], text[found.start() : end], text[end:]


def cause_lines(root: Path) -> dict[str, list[tuple[int, str]]]:
    """Give the lines of the cause list by key: the count and the text of each line."""
    path = root / IDEAS_FILE
    assert path.is_file(), path
    return cause_lines_of(path.read_text(encoding="utf-8"))


def cause_lines_of(text: str) -> dict[str, list[tuple[int, str]]]:
    """Give the lines of the cause list of this text of the file by key, as cause_lines does."""
    lines: dict[str, list[tuple[int, str]]] = {}
    for line in split_section(text)[1].splitlines():
        found = CAUSE_LINE.match(line)
        if found is not None:
            lines.setdefault(found[1], []).append((int(found[2]), line))
    return lines


def one_line(lines: dict[str, list[tuple[int, str]]], key: str) -> tuple[int, str]:
    """Give the count and the text of the one line of the key. Fail with none or with two."""
    found = lines.get(key, [])
    assert len(found) == 1, f"{len(found)} lines of the key {key!r}: {lines}"
    return found[0]


def numbers_after_count(line: str) -> list[str]:
    """Give each whole number of the line after its count, such as the numbers of its records."""
    found = CAUSE_LINE.match(line)
    assert found is not None, line
    return NUMBER.findall(line[found.end() :])


def change_of(line: str) -> str:
    """Give the change that the line proposes: its text after `Change:`, with no end mark."""
    assert "Change:" in line, line
    return line.split("Change:", 1)[1].strip().rstrip(".").strip()


# --- LEARN-001: one line for each key ------------------------------------------------------------


def plain_cause(key: str, record: int, text: str) -> Cause:
    """Give a cause of one record, with no requirement that should prevent it."""
    return Cause(key=key, records=(record,), text=text, prevented_by="none")


def test_learn_001_known_key_raises_its_count_and_adds_no_line(tmp_path: Path) -> None:
    # DEC-123, DEC-125, DEC-163(3): a key that the list has gets a higher count on its own line.
    # Two causes of a new key in one review give one line with the count 2. The line of another
    # key, and the text outside the section, stay as they are.
    path = write_ideas(tmp_path, LIMIT_TWICE + FAILED_ONCE)
    before = split_section(path.read_text(encoding="utf-8"))
    found = [
        plain_cause("usage-limit", 6, "The usage limit ended a session"),
        plain_cause("missing-test", 8, "A test that an approval named is missing"),
        plain_cause("missing-test", 9, "A second test that an approval named is missing"),
    ]

    add_causes(tmp_path, found, RUN_B, DAY)

    lines = cause_lines(tmp_path)
    assert sorted(lines) == ["missing-test", "session-failed", "usage-limit"], lines
    assert one_line(lines, "usage-limit")[0] == 3
    assert one_line(lines, "missing-test")[0] == 2
    assert one_line(lines, "session-failed")[1] == FAILED_ONCE.strip()
    after = split_section(path.read_text(encoding="utf-8"))
    assert (after[0], after[2]) == (before[0], before[2])


def test_learn_001_key_that_is_not_in_the_list_counts_as_other(tmp_path: Path) -> None:
    # DEC-123: the model picks a key that is not in the fixed list. The script counts it as
    # `other`, and the cause list gets no line of the unknown key.
    assert "disk-full" not in CAUSE_KEYS
    assert CAUSE_KEYS[-1] == "other"
    write_ideas(tmp_path)
    report = "\n".join(
        [
            "I read each record of the run.",
            "CAUSE | disk-full | 5 | The disk of the machine was full. | none",
            "Done.",
        ]
    )

    add_causes(tmp_path, causes_of(report), RUN_A, DAY)

    lines = cause_lines(tmp_path)
    assert list(lines) == ["other"], lines
    count, line = one_line(lines, "other")
    assert count == 1, line
    assert "5" in numbers_after_count(line), line


# --- LEARN-002 and LEARN-003: the change of a line -----------------------------------------------


def test_learn_002_line_with_the_count_1_proposes_no_change(tmp_path: Path) -> None:
    # EX-083: the first run that stops at the usage limit. The line of `usage-limit` has the count
    # 1 and the change "none yet", also when the session named a requirement that should prevent it.
    write_ideas(tmp_path)
    cause = Cause(
        key="usage-limit",
        records=(4,),
        text="The usage limit ended a build session",
        prevented_by=PROPOSAL,
    )

    add_causes(tmp_path, [cause], RUN_A, DAY)

    count, line = one_line(cause_lines(tmp_path), "usage-limit")
    assert count == 1, line
    assert change_of(line) == "none yet", line
    assert f"last case {DAY}" in line, line
    assert RUN_A in line, line


def test_learn_003_line_with_the_count_2_proposes_one_change(tmp_path: Path) -> None:
    # EX-084: the cause list has `review-block` with the count 1, and the run has one more block.
    # The same line has the count 2, the day of the last case, the two runs, and one proposed
    # requirement: the one that the session named (DEC-163(5)).
    write_ideas(tmp_path, OLD_BLOCK)
    cause = Cause(
        key="review-block",
        records=(4,),
        text="The last review found a second fault after the gate",
        prevented_by=PROPOSAL,
    )

    add_causes(tmp_path, [cause], RUN_B, DAY)

    count, line = one_line(cause_lines(tmp_path), "review-block")
    assert count == 2, line
    change = change_of(line)
    assert change != "none yet", line
    assert change.count(PROPOSAL) == 1, line
    assert f"last case {DAY}" in line, line
    assert RUN_A in line, line
    assert RUN_B in line, line


# --- a project with git, the shipped scripts and the fake `claude` -------------------------------

EMPTY_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones
"""


@dataclass
class Project:
    """A project with the documents, the cause list, the shipped scripts, git and the fake."""

    root: Path
    logs: Path

    def sessions(self) -> list[dict[str, Any]]:
        """Give what the fake saw at each start: the prompt, the folder and the role."""
        path = self.logs / "claude-sessions.jsonl"
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text("utf-8").splitlines()]

    def git(self, *args: str) -> str:
        """Run git in the project and give its output. Fail the test if git fails."""
        done = run([git_path(), *args], self.root)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def commit(self, message: str) -> str:
        """Commit each file of the project, and give the commit."""
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def documents(self) -> dict[str, bytes]:
        """Give the bytes of the spec, the design and the plan."""
        return {name: (self.root / name).read_bytes() for name in DOCUMENTS}

    def review_run(self, run_id: str) -> subprocess.CompletedProcess[str]:
        """Run `scripts/milestones-runner.py --review-run RUN` in the project, as a person does."""
        script = self.root / RUNNER
        assert script.is_file(), "the project has no scripts/milestones-runner.py"
        return run([sys.executable, str(script), "--review-run", run_id], self.root)


def path_without_claude() -> list[str]:
    """Give the PATH folders, minus each one that holds a real `claude`."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return [f for f in folders if f and not any((Path(f) / n).exists() for n in CLAUDE_NAMES)]


def write_documents(root: Path) -> None:
    """Write the three documents, the cause list, a `.gitignore` and the shipped scripts."""
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (root / "docs" / "design.md").write_text("# Design\n", encoding="utf-8")
    (root / "docs" / "plan.md").write_text(EMPTY_PLAN, encoding="utf-8")
    write_ideas(root)
    (root / ".gitignore").write_text(".claude/logs/\n__pycache__/\n", encoding="utf-8")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, root / "scripts", ignore=ignore)


def use_fake_claude(folder: Path, logs: Path, patch: pytest.MonkeyPatch) -> None:
    """Put the fake `claude` first on PATH, give git an identity, and let each session finish."""
    (folder / "gitconfig").write_text(IDENTITY, encoding="utf-8")
    patch.setenv("GIT_CONFIG_GLOBAL", str(folder / "gitconfig"))
    patch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    patch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    shim(folder / "bin", "claude", FAKE_CLAUDE)
    patch.setenv("PATH", os.pathsep.join([str(folder / "bin"), *path_without_claude()]))
    patch.setenv("FAKE_CLAUDE_LOG", str(logs / "claude.log"))
    patch.setenv("FAKE_CLAUDE_STATE", "session")
    patch.delenv("SHERPA_RUN", raising=False)


def make_project(folder: Path, patch: pytest.MonkeyPatch) -> Project:
    """Make a committed project below the folder, on the branch `main`, with the fake `claude`."""
    root, logs = folder / "project", folder / "fake"
    logs.mkdir(parents=True)
    write_documents(root)
    use_fake_claude(folder, logs, patch)
    made = Project(root, logs)
    made.git("init", "-b", "main")
    made.commit("Start")
    return made


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A committed project with an empty cause list and the fake `claude`."""
    return make_project(tmp_path, monkeypatch)


def write_log(root: Path, patch: pytest.MonkeyPatch, run_id: str, records: Records) -> None:
    """Add each record of the list to the log of the project, as the run `run_id` writes it."""
    for kind, fields in records:
        patch.setenv("SHERPA_RUN", run_id)
        add(root, kind, **fields)
    patch.delenv("SHERPA_RUN")


def line_of(root: Path, text: str) -> int:
    """Give the number of the one line of `run.jsonl` that holds the text, from 1 (DEC-163(1))."""
    path = root / LOG_FILE
    assert path.is_file(), path
    lines = path.read_text(encoding="utf-8").splitlines()
    found = [number for number, line in enumerate(lines, start=1) if text in line]
    assert len(found) == 1, f"{len(found)} records hold {text!r}"
    return found[0]


def stopped_run(reason: str) -> Records:
    """Give the records of a run that stopped one time at the usage limit, for this reason."""
    return [
        ("run", START),
        ("stop", {"cause": "usage-limit", "reason": reason, "seconds": 3}),
        ("run", END),
    ]


def cause_report(*causes: str) -> str:
    """Give the report of a session of the run review: prose, and the CAUSE lines."""
    return "\n".join(["I read each record of the run.", *causes, "Done."])


def limit_cause(number: int) -> str:
    """Give the CAUSE line of the stop at the usage limit in the record of this number."""
    return f"CAUSE | usage-limit | {number} | The usage limit ended a build session. | none"


def block_cause(number: int) -> str:
    """Give the CAUSE line of the block by the last review in the record of this number."""
    return f"CAUSE | review-block | {number} | The last review found a fault late. | {PROPOSAL}"


def check_review_session(made: Project, texts: tuple[str, ...]) -> None:
    """The one session has the role `run-review`. Its prompt names each cause key and the form of
    a CAUSE line, and it gives each record with the text on one line, with its number first."""
    [session] = made.sessions()
    assert session["role"] == "run-review", session
    prompt = str(session["prompt"])
    assert "CAUSE" in prompt, prompt
    assert [key for key in CAUSE_KEYS if key not in prompt] == [], prompt
    for text in texts:
        number = line_of(made.root, text)
        line = rf"(?m)^\W*{number}(?!\d)[^\n]*{re.escape(text)}"
        assert re.search(line, prompt) is not None, f"no line {number} with {text!r}:\n{prompt}"


def test_learn_001_stop_and_block_give_two_lines_with_the_count_1(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-082: a run with one stop at the usage limit and one block by the last review. The cause
    # list gets two lines, each with its key, the numbers of its records and the count 1.
    write_log(project.root, monkeypatch, RUN_A, BLOCKED_RUN)
    stop, block = line_of(project.root, LIMIT_REASON), line_of(project.root, BLOCK_TEXT)
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", cause_report(limit_cause(stop), block_cause(block)))
    monkeypatch.setenv("SHERPA_RUN", RUN_A)

    assert run_review(project.root, RUN_A) is True

    lines = cause_lines(project.root)
    assert sorted(lines) == ["review-block", "usage-limit"], lines
    for key, number in (("usage-limit", stop), ("review-block", block)):
        count, line = one_line(lines, key)
        assert count == 1, line
        assert str(number) in numbers_after_count(line), line
    check_review_session(project, (LIMIT_REASON, BLOCK_TEXT))
    assert [r for r in read(project.root, "fault") if r.get("source") == "run-review"] == []


def test_learn_001_run_with_no_stop_and_no_block_adds_no_cause(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-165(4): a run with no record `stop` and no record `fault` has no cause. The session
    # gives a CAUSE line of a record of the run all the same: the cause list, the commits and the
    # log of the faults stay as they were.
    clean: Records = [("run", START), ("milestone", PASSED), ("run", END)]
    write_log(project.root, monkeypatch, RUN_A, clean)
    record = line_of(project.root, '"passed"')
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", cause_report(limit_cause(record)))
    monkeypatch.setenv("SHERPA_RUN", RUN_A)
    ideas = (project.root / IDEAS_FILE).read_bytes()
    head = project.git("rev-parse", "HEAD")

    assert run_review(project.root, RUN_A) is True

    assert (project.root / IDEAS_FILE).read_bytes() == ideas
    assert project.git("rev-parse", "HEAD") == head
    assert [r for r in read(project.root, "fault") if r.get("source") == "run-review"] == []


def test_learn_001_review_run_option_reviews_only_the_named_run(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-126: `--review-run RUN` starts the run review of the run RUN only, here the first of two
    # runs. It builds no milestone and starts no run.
    write_log(project.root, monkeypatch, RUN_A, stopped_run(FIRST_REASON))
    write_log(project.root, monkeypatch, RUN_B, stopped_run(SECOND_REASON))
    stop = line_of(project.root, FIRST_REASON)
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", cause_report(limit_cause(stop)))
    before = len(read(project.root))

    done = project.review_run(RUN_A)

    assert done.returncode == 0, done.stdout + done.stderr
    check_review_session(project, (FIRST_REASON,))
    assert SECOND_REASON not in project.sessions()[0]["prompt"]
    count, line = one_line(cause_lines(project.root), "usage-limit")
    assert (count, RUN_A in line, RUN_B in line) == (1, True, False), line
    assert str(stop) in numbers_after_count(line), line
    added = [record.get("kind") for record in read(project.root)[before:]]
    assert [kind for kind in added if kind in ("run", "milestone", "stop")] == [], added


UNEXPECTED = "unexpected-error"
# The runner of a project, run in this process, whose `lanes.gate` raises a `KeyError` at its first
# call: an error that nobody expects in the milestone M1, which gives the record `stop` with the
# cause `unexpected-error` (DEC-089(7)). No real local part of a whole run raises there. The later
# calls are the real gate. The arguments are the runner and the mark, which the raise writes.
GATE_ERROR = """import runpy
import sys
from pathlib import Path

RUNNER, MARK = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

from sherpa import lanes

ORIGINAL = lanes.gate


def gate(*args, **named):
    if MARK.is_file():
        return ORIGINAL(*args, **named)
    MARK.write_text("gate\\n", encoding="utf-8")
    raise KeyError("the gate lost its milestone")


for name, module in list(sys.modules.items()):
    if name == "sherpa" or name.startswith("sherpa."):
        for key, value in list(vars(module).items()):
            if value is ORIGINAL:
                setattr(module, key, gate)
runpy.run_path(str(RUNNER), run_name="__main__")
"""
# The step of the session of the run review: one CAUSE line of the key `unexpected-error`, with the
# number of the first record of its prompt that names the cause (the key `cite` of the fake).
UNEXPECTED_REVIEW: dict[str, Any] = {
    "report": cause_report(
        f"CAUSE | {UNEXPECTED} | {{record}} | An error that nobody expects stopped M1. | none"
    ),
    "cite": UNEXPECTED,
}


def log_lines_with(root: Path, text: str) -> set[str]:
    """Give the number of each line of `run.jsonl` that holds the text, from 1 (DEC-163(1))."""
    path = root / LOG_FILE
    assert path.is_file(), path
    lines = path.read_text(encoding="utf-8").splitlines()
    return {str(number) for number, line in enumerate(lines, start=1) if text in line}


def start_with_gate_error(
    made: Run,
    folder: Path,
    patch: pytest.MonkeyPatch,
    *,
    driver_text: str = GATE_ERROR,
    extra: tuple[str, ...] = (),
) -> subprocess.CompletedProcess[str]:
    """Give the session of the run review the step UNEXPECTED_REVIEW, run the runner with the
    driver (GATE_ERROR, or another driver whose gate raises in the same way, with the extra
    arguments after the runner and the mark) until it ends, and give the ended process. Fail if
    the gate did not raise."""
    steps = {"test": TEST_STEPS, "build": [TOTAL_BUILD, PRODUCT_BUILD]}
    patch.setenv("FAKE_CLAUDE_STEPS", json.dumps({**steps, "run-review": [UNEXPECTED_REVIEW]}))
    folder.mkdir(parents=True, exist_ok=True)
    driver, mark = folder / "gate_error.py", folder / "raised.mark"
    driver.write_text(driver_text, encoding="utf-8")
    done = run([sys.executable, str(driver), str(made.script()), str(mark), *extra], made.root)
    shown = without_errors(done.stdout + done.stderr)  # the KeyError of the run is no test error
    assert mark.is_file(), f"the gate did not run\n{shown}"
    return done


def check_version_line(made: Run, run_id: str, output: str) -> None:
    """The cause list of the branch of the version has one line of `unexpected-error`, with the
    count 1, the run and the number of a record of the log that names the cause."""
    text = made.in_version(IDEAS_FILE.as_posix())
    assert text is not None, f"the version has no {IDEAS_FILE.as_posix()}\n{output}"
    count, line = one_line(cause_lines_of(text), UNEXPECTED)
    assert (count, run_id in line) == (1, True), f"{line}\n{output}"
    cited = set(numbers_after_count(line)) & log_lines_with(made.root, UNEXPECTED)
    assert cited, f"no record of the cause in {line!r}\n{output}"


def test_learn_001_run_that_stops_on_an_unexpected_error_commits_its_line_to_the_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # LEARN-001, DEC-126 and DEC-165(5) and (8): a whole run whose milestone M1 stops on an error
    # that nobody expects (DEC-089(7)). The runner still starts the run review at the end of the
    # run, and the review commits the cause list, so the branch of the version holds one line of
    # `unexpected-error` with the count 1, the ID of the run and the number of a record of the run
    # that names the cause. The review gives no record `fault`.
    assert UNEXPECTED in CAUSE_KEYS  # DEC-124: the keys of a stop
    made = make_run(tmp_path / "run", monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])

    done = start_with_gate_error(made, tmp_path, monkeypatch)

    output = done.stdout + done.stderr
    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert causes.count(UNEXPECTED) == 1, f"{causes}\n{output}"
    reviews = made.sessions("run-review")
    assert len(reviews) == 1, f"{[s.get('role') for s in made.sessions()]}\n{output}"
    check_version_line(made, str(reviews[0]["run"]), output)
    faults = [record for record in read(made.root, "fault") if record.get("source") == "run-review"]
    assert faults == [], f"{faults}\n{output}"


# The errors of the way back to the branch of the version (M44, DEC-167): `ValueError`, `OSError`,
# or `CheckError` of the module `check` beside the package `sherpa`, and the text of the error.
VERSION_ERRORS = ("ValueError", "OSError", "CheckError")  # DEC-167
VERSION_LOST = "the test took the name of the version away"  # the text of the error
# A gate that raises the `KeyError` at each call and never calls the real gate, plus no way back to
# the branch of the version in `recover` alone (M44, DEC-009 and DEC-167). So M1 and M2 stop, each
# on its branch, and the root is on `milestone/M2` at the end of the run. At its first call, the
# gate writes the mark and, when argv[3] names an error, puts a wrapper in the place of `recover` in
# each module of `sherpa` and in the runner. The wrapper runs the real `recover` with a
# `version_name` that raises the error of argv[3] in each of those modules, and then gives back the
# real `version_name`. So only `recover` raises the error at the end of the run: the other steps of
# the run read the name of the version as in the run with no argv[3], and give its stops. The run
# with no argv[3] has no error of the way back: it is the run to compare.
RECOVER_ERROR = f"""import builtins
import runpy
import sys
from pathlib import Path

RUNNER, MARK = Path(sys.argv[1]), Path(sys.argv[2])
NAME = "".join(sys.argv[3:4])
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

import check
from sherpa import lanes

ERROR = getattr(builtins, NAME, None) or getattr(check, NAME, None)
ORIGINAL = lanes.gate


def version_name(*args, **named):
    raise ERROR({VERSION_LOST!r})


def sherpa_modules():
    for name, module in list(sys.modules.items()):
        if module is not None and (name == "sherpa" or name.startswith("sherpa.")):
            yield module


def run_modules():
    yield from sherpa_modules()
    main = sys.modules.get("__main__")  # the globals of the runner while runpy runs it
    if main is not None:
        yield main


def swap(name, value):
    taken = []
    for module in run_modules():
        if name in vars(module):
            taken.append((module, vars(module)[name]))
            setattr(module, name, value)
    return taken


def without_the_version(real):
    def recover(*args, **named):
        taken = swap("version_name", version_name)
        try:
            return real(*args, **named)
        finally:
            for module, value in reversed(taken):
                setattr(module, "version_name", value)

    return recover


def gate(*args, **named):
    if not MARK.is_file():
        MARK.write_text("gate\\n", encoding="utf-8")
        if ERROR is not None:
            for module in run_modules():
                real = vars(module).get("recover")
                if callable(real):
                    setattr(module, "recover", without_the_version(real))
    raise KeyError("the gate lost its milestone")


for module in sherpa_modules():
    for key, value in list(vars(module).items()):
        if value is ORIGINAL:
            setattr(module, key, gate)
runpy.run_path(str(RUNNER), run_name="__main__")
"""


def start_with_version_error(
    folder: Path, patch: pytest.MonkeyPatch, error: str
) -> tuple[Run, subprocess.CompletedProcess[str], str]:
    """Make a whole run below the folder, run it with the driver RECOVER_ERROR and the error of
    this name until it ends, and give the run, the ended process and its output with no line of an
    error (the error of the run, made on purpose, is no error of the test: TEST-003)."""
    made = make_run(folder / "run", patch, [TOTAL_BUILD, PRODUCT_BUILD])
    done = start_with_gate_error(made, folder, patch, driver_text=RECOVER_ERROR, extra=(error,))
    return made, done, without_errors(done.stdout + done.stderr)


def review_run_id(made: Run, shown: str) -> str:
    """Give the run of the one session of the run review. Fail with no session or with two."""
    reviews = made.sessions("run-review")
    roles = [session.get("role") for session in made.sessions()]
    assert len(reviews) == 1, f"{shown}\nthe sessions of the run: {roles}"
    return str(reviews[0]["run"])


@pytest.mark.parametrize("error", VERSION_ERRORS)
def test_learn_001_run_review_runs_when_the_root_cannot_go_back_to_the_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: str
) -> None:
    # LEARN-001, DEC-009 and DEC-126 (M44): an error of the way back to the version does not end
    # the run before its run review. In `run_started`, an error `check.CheckError`, `ValueError` or
    # `OSError` of `recover(root)` does not end the run. The runner says one line,
    # `The root cannot go back to the branch of the version: <the error on one line>`. Then it
    # starts the run review and says the last line of the run, as it does with no error. The error
    # gives no record, and the count of the stops and the exit code do not change (DEC-167).
    # Here M1 and M2 stop on an error that nobody expects, the root is on `milestone/M2` at the end
    # of the run, and `recover` alone raises `error` there (RECOVER_ERROR): the other steps that
    # read the name of the version work, so they give the stops of the same run with no error of
    # the way back. That run (RECOVER_ERROR with no error) gives the exit code and the count of the
    # stops to compare. Each record `stop` writes a traceback on the error output, so the test
    # asserts nothing about a traceback.
    same = make_run(tmp_path / "same" / "run", monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])
    expected = start_with_gate_error(
        same, tmp_path / "same", monkeypatch, driver_text=RECOVER_ERROR
    )
    stops = len(read(same.root, "stop"))

    made, done, shown = start_with_version_error(tmp_path / "lost", monkeypatch, error)

    review_run_id(made, shown)
    lines = (done.stdout + done.stderr).splitlines()
    assert any("The run ended:" in line for line in lines), f"{shown}\nno last line of the run"
    said = [line for line in lines if "cannot go back to the branch of the version:" in line]
    assert len(said) == 1, f"{shown}\nno one line on the way back to the version"
    assert VERSION_LOST in said[0], f"{shown}\nthe line does not hold the error"
    assert done.returncode == expected.returncode, f"{shown}\nexit code {done.returncode}"
    assert len(read(made.root, "stop")) == stops, f"{shown}\n{read(made.root, 'stop')}"
    named = [
        record
        for record in read(made.root)
        if VERSION_LOST in json.dumps(record) and record.get("source") != "run-review"
    ]
    assert named == [], f"{shown}\nthe error of the way back gave records: {named}"


def test_learn_001_cause_list_is_not_lost_on_the_milestone_branch_when_the_root_cannot_go_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # LEARN-001, DEC-165(8) and DEC-167 (M44): the root cannot go back to the branch of the version
    # at the end of the run, so it stays on `milestone/M2`. The run review must not commit the cause
    # list there: no commit that the branch of the version lacks changes the cause list, since
    # such a commit is lost with the branch of the milestone. The cause of the run is not lost with
    # no word either: the branch of the version holds its line, or the log has the record `fault`
    # of the run review in the run (DEC-165(4), as when git refuses the commit).
    made, _, shown = start_with_version_error(tmp_path, monkeypatch, "ValueError")

    run_id = review_run_id(made, shown)
    ideas = IDEAS_FILE.as_posix()
    outside = made.project.git("log", "--all", "--not", VERSION, "--format=%h %s", "--", ideas)
    assert outside == "", f"{shown}\ncommits of the cause list outside {VERSION}:\n{outside}"
    text = made.in_version(ideas)
    listed = text is not None and HEADING.search(text) is not None
    kept = listed and UNEXPECTED in cause_lines_of(str(text))
    faults = [
        record
        for record in read(made.root, "fault")
        if record.get("source") == "run-review" and record.get("run") == run_id
    ]
    assert kept or len(faults) == 1, f"{shown}\nthe cause is lost: no line in {VERSION}, {faults}"


# --- LEARN-004: no change of the spec, the design or the plan ------------------------------------


def changed_files(made: Project, commit: str) -> set[str]:
    """Give each file that differs from the commit, committed or not, and each new file."""
    changed = made.git("diff", "--name-only", commit).splitlines()
    new = made.git("ls-files", "--others", "--exclude-standard").splitlines()
    return {name.strip() for name in [*changed, *new] if name.strip()}


def test_learn_004_run_review_changes_no_spec_design_or_plan(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-085: a run review that proposes a change. The cause list has `review-block` with the count
    # 1, and the run has one more block, so its line proposes a requirement. `docs/spec.md`,
    # `docs/design.md` and `docs/plan.md` do not change, and the cause list is the one file that
    # changes.
    write_ideas(project.root, OLD_BLOCK)
    head = project.commit("A cause of an earlier run")
    write_log(project.root, monkeypatch, RUN_B, BLOCKED_RUN)
    block = line_of(project.root, BLOCK_TEXT)
    monkeypatch.setenv("FAKE_CLAUDE_REPORT", cause_report(block_cause(block)))
    monkeypatch.setenv("SHERPA_RUN", RUN_B)
    documents = project.documents()

    assert run_review(project.root, RUN_B) is True

    count, line = one_line(cause_lines(project.root), "review-block")
    assert (count, PROPOSAL in change_of(line)) == (2, True), line
    assert project.documents() == documents
    assert changed_files(project, head) == {IDEAS_FILE.as_posix()}


# --- LEARN-005: a run review that fails ----------------------------------------------------------

FAILURE = "The session cannot go on: the fake `claude` fails on purpose."
FAILED_REVIEW: dict[str, list[dict[str, Any]]] = {"run-review": [{"code": 1, "report": FAILURE}]}
# The two causes that make a session wait and start again (DEC-008), and the short waits of a test.
LIMITS = ("usage-limit", "outage")
SHORT_WAITS = (0.01, 0.01)
# Make the waits of the runner short (DEC-047: `run_session` reads `sessions.WAITS` at each call),
# then run the runner of argv[1] as `python scripts/milestones-runner.py` does.
WAITS_DRIVER = f"""import runpy
import sys
from pathlib import Path

RUNNER = Path(sys.argv[1])
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

from sherpa import sessions

sessions.WAITS = {SHORT_WAITS!r}
runpy.run_path(str(RUNNER), run_name="__main__")
"""


def check_failure_record(root: Path, output: str) -> None:
    """The log has one record `fault` of the run review, in the run, and no record `stop`."""
    starts = [record for record in read(root, "run") if record.get("event") == "start"]
    assert len(starts) == 1, output
    faults = [record for record in read(root, "fault") if record.get("source") == "run-review"]
    assert [record.get("run") for record in faults] == [starts[0].get("run")], output
    assert read(root, "stop") == [], output


def check_all_waits(root: Path, cause: str, roles: list[Any]) -> None:
    """The log has one record `wait` of the cause for each wait of SHORT_WAITS, and the roles of
    the sessions end with one start of the run review, and one more after each wait."""
    waits = [record for record in read(root, "wait") if record.get("cause") == cause]
    assert len(waits) == len(SHORT_WAITS), waits
    starts = len(SHORT_WAITS) + 1
    assert roles.count("run-review") == starts, roles
    assert roles[-starts:] == ["run-review"] * starts, roles


def fail_each_start(patch: pytest.MonkeyPatch, cause: str) -> None:
    """Make each start of the fake fail, with an error or with the cause, and the waits short, in
    the run RUN_A."""
    patch.setenv("FAKE_CLAUDE_STATE", f"session-{cause}" if cause else "session-fails")
    patch.setattr(sessions, "WAITS", SHORT_WAITS)
    patch.setenv("SHERPA_RUN", RUN_A)


def check_review_that_fails(folder: Path, patch: pytest.MonkeyPatch, cause: str = "") -> None:
    """`run_review` gives False for a session that fails, records the failure in the log of the
    run, adds no record `stop`, and leaves the cause list as it was.

    With no cause, the session ends with an error. With a cause of LIMITS, each start of the
    session ends at the usage limit or with an outage, so the session ends as `failed` after all
    its waits, which is a stop in the other roles (DEC-008, DEC-164(2)).
    """
    made = make_project(folder, patch)
    write_log(made.root, patch, RUN_A, BLOCKED_RUN)
    ideas = (made.root / IDEAS_FILE).read_text(encoding="utf-8")
    stops = read(made.root, "stop")
    assert len(stops) == 1, stops  # the stop of BLOCKED_RUN
    fail_each_start(patch, cause)

    assert run_review(made.root, RUN_A) is False

    faults = [record for record in read(made.root, "fault") if record.get("source") == "run-review"]
    assert [record.get("run") for record in faults] == [RUN_A], faults
    assert read(made.root, "stop") == stops  # no new stop
    assert (made.root / IDEAS_FILE).read_text(encoding="utf-8") == ideas
    if cause:
        check_all_waits(made.root, cause, [session.get("role") for session in made.sessions()])


def test_learn_005_failed_session_gives_a_fault_record_and_no_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-086: the session of the run review ends with an error. The log has a record of the
    # failure, and the run ends with no stop, as it would with no run review (DEC-126). The run
    # review is the last session of the run, and a failure is not started again.
    made = make_run(tmp_path / "run", monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])
    steps = {"test": TEST_STEPS, "build": [TOTAL_BUILD, PRODUCT_BUILD], **FAILED_REVIEW}
    monkeypatch.setenv("FAKE_CLAUDE_STEPS", json.dumps(steps))

    done = made.start()

    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert made.ended() == [(1, "passed"), (2, "passed")], output
    roles = [session.get("role") for session in made.sessions()]
    assert (roles.count("run-review"), roles[-1:]) == (1, ["run-review"]), roles
    check_failure_record(made.root, output)
    assert re.search(r"\b0 stops\b", done.stdout, re.IGNORECASE), output
    check_review_that_fails(tmp_path / "direct", monkeypatch)


@pytest.mark.parametrize("cause", LIMITS)
def test_learn_005_review_that_waits_to_the_end_gives_a_fault_record_and_no_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cause: str
) -> None:
    # EX-086 and DEC-164(2): each start of the session of the run review ends at the usage limit
    # (or with an outage). The session waits and starts again until the waits end. In another role
    # that is a stop (DEC-008), but the run review gives no record `stop`: the log has one record
    # `fault` of the run review, and the run ends with 0 stops, as it would with no run review.
    made = make_run(tmp_path / "run", monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])
    builds = [TOTAL_BUILD, PRODUCT_BUILD]
    steps = {"test": TEST_STEPS, "build": builds, "run-review": [{"ends": cause}]}
    monkeypatch.setenv("FAKE_CLAUDE_STEPS", json.dumps(steps))
    driver = tmp_path / "short_waits.py"
    driver.write_text(WAITS_DRIVER, encoding="utf-8")

    done = run([sys.executable, str(driver), str(made.script())], made.root)

    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert made.ended() == [(1, "passed"), (2, "passed")], output
    check_all_waits(made.root, cause, [session.get("role") for session in made.sessions()])
    check_failure_record(made.root, output)
    assert re.search(r"\b0 stops\b", done.stdout, re.IGNORECASE), output
    check_review_that_fails(tmp_path / "direct", monkeypatch, cause)
