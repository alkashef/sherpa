"""A stand-in for `claude -p`, used by the milestone runner tests. It never calls a model.

`claude.cmd` (written by the tests, first on PATH) runs this file, and so can `codex.cmd`,
`agy.cmd` and `copilot.cmd`: the fake also plays the other test writers. It reads the runner's
prompt on stdin, or after `-p` when that is not an option, finds the session (test, test-fix,
build, review, repair, review-tests, rebuild or retest), the milestone number and the title, and
acts by
FAKE_CLAUDE_STATE. It answers the start check of a test writer with `ok`. No session pushes. A
test session works in the folder of the test writer, which has no git.

    (unset)          the test session writes a failing test of the milestone and commits nothing;
                     the build session writes the code, deletes the milestone's row and block
                     from docs/plan.md and commits everything; the review session reports
                     `NO FINDINGS` and changes nothing
    "blocked"        the test session blocks the milestone, unless its block has an Approval
                     entry: it sets its Status to `blocked`, adds a Blocked entry to its block,
                     and commits nothing
    "blocked-build"  the build session writes the code, then blocks the milestone in the same way
    "blocked-build-hard" as "blocked-build", but its Blocked entry is hard to read, so the lint of
                     the docs refuses the commit of the blocked plan
    "idle"           does nothing
    "bad-test"       the test session writes a test that imports a test helper that does not
                     exist;
                     the test-fix session writes the right test
    "bad-test-stays" as "bad-test", but the test-fix session does nothing
    "review-tests"   the first review reports a finding about the test of the milestone; the
                     review-tests session adds a second test; the rebuild session commits
                     `M<n>: test repairs`; a later review reports no finding
    "blocking"       each review reports one high finding about the code; the repair session
                     changes the code and commits `M<n>: review repairs`
    "blocking-repair" each review reports one high finding about the code; a repair session
                     changes the code and commits `M<n>: review repairs` only when the user's
                     decision asks for a repair; any other repair session rejects the finding
    "wrong-test"     as "review-tests", but the first rebuild session finds the new test wrong:
                     it changes the code, commits nothing, and reports a `BLOCKED:` line; the
                     retest session after the approval changes nothing
    "wrong-test-clean" as "wrong-test", but the first rebuild session commits `M<n>: test
                     repairs` before its `BLOCKED:` line, so the tree is clean (RUN-69)
    "retry"          the first build session of a milestone does nothing; a later one finishes it
    "probe"          as "retry", but the first build session leaves a probe file in tests/unit/
                     and an ignored file in tests/unit/__pycache__/ (RUN-65)
    "test-fault"     the first build session of a milestone writes the code, reports a TESTFAULT
                     line and commits nothing; the test-fault session adds a second test; a
                     later build session finishes the milestone
    "test-fault-disagree" as "test-fault", but the test-fault session disagrees and changes
                     nothing
    "outage"         the first build session of a milestone ends with an API error and exit code
                     1, as claude does when the network is down; a later one finishes it
    "tamper"         the build session also changes the test that the test session wrote
    "spec"           the build session also changes docs/spec.md
    "decided"        the first build session of a milestone also changes the Decision of the
                     Decided DEC-001 in docs/design.md; a later one puts the design back as
                     `main` has it
    "no-remote"      the build session also points `origin` at a folder that does not exist, so
                     a later push fails
    "wanders"        the build session also checks out `main` when its commit is made
    "findings"       the first review of a milestone reports two findings; the repair session
                     changes the code and commits `M<n>: review repairs`; a later review reports
                     one finding
    "rejected"       each review reports two findings; the repair session rejects them and
                     commits nothing
    "repair-tamper"  as "findings", but the repair session also changes the test
    "review-edits"   the review session changes a file of the code (in its worktree)
    "review-error"   the review session ends with exit code 1

The states that start with `session` play one session of `run_session` (M10). They act on any
prompt, and they log each call to `claude-sessions.jsonl` with the kind `session`, the milestone 0,
the arguments, the prompt, the folder, and the values of SHERPA_ROLE and SHERPA_RUN.

    "session"        the session finishes with the report in FAKE_CLAUDE_REPORT, or `Done.`
    "session-usage-limit" each start ends at the usage limit: exit code 1 and, with
                     `--output-format`, the JSON of docs/design.md, section 2.7
    "session-usage-limit-once" the first start ends at the usage limit; a later one is as
                     "session"
    "session-outage-once" the first start ends with an outage: exit code 1, the text
                     `API Error: ...` and, with `--output-format`, `"terminal_reason": "api_error"`
                     in its JSON; a later one is as "session"
    "session-outage" each start ends with an outage, as "session-outage-once" does at its first
                     start (M25: the outage stays after each wait)
    "session-fails"  each start ends with exit code 1 and an error that is no usage limit and no
                     outage, so the session ends as `failed` with no wait (M12)
    "session-hang"   the session starts a child that never ends, writes the ID of the child to
                     `child.pid` in the folder of the log, and never ends either
    "session-changes" as "session", but first the session changes the files of its folder as
                     through the shell, with no hook: FAKE_CLAUDE_CHANGES is a JSON object of
                     paths (relative to the folder, with `/`) and their new text, or null to
                     delete the file (M11)
    "session-changes-usage-limit" as "session-changes", but then each start ends at the usage
                     limit, as "session-usage-limit" (M11)
    "session-steps"  each session acts by the steps of its role (SHERPA_ROLE) in FAKE_CLAUDE_STEPS,
                     a JSON object that gives each role a list of steps (M16). The n-th session of
                     a role does the n-th step, and the last step again after the end of the list.
                     A step is a JSON object: `changes` (as FAKE_CLAUDE_CHANGES), `report`
                     (default `Done.`), `code` (the exit code, default 0) and `commit` (a message:
                     the session commits each change of its folder with git, as a session that no
                     guard stopped, and the commit goes to `claude-commits.txt` next to the log).
                     A role with no list finishes with `Done.`. Its record also has `files`: each
                     file below the folder at the start of the session, with `/`, and no file of
                     `.git`.
                     M17 adds four optional keys of a step. `when` (a text, such as `CALC-001`):
                     the step is only for a session whose prompt holds this text as a whole ID.
                     The key of a session is the `when` of the first step of its role that its
                     prompt holds, or `""`, and the n-th session of a role with a key does the
                     n-th step of that key. A list with no `when` acts as before. `mark` (a file
                     name): at its start, the session writes this empty file next to the log.
                     `after` (a file name): then the session waits for this file next to the
                     log, at most `within` seconds (default STEP_WAIT); when it does not come,
                     the session ends with the exit code 1 and changes nothing. The record also
                     has `key` and `pid`, the process ID of the fake.
                     M20 adds the optional key `gather` (a number): the session waits until this
                     number of sessions of the fake run at the same time, at most `within`
                     seconds (default STEP_WAIT), or until an earlier session saw that number.
                     Then it stays a short time (GATHER_HOLD) and writes the most sessions that it
                     saw at the same time to `gathered/<pid>.json` next to the log, with its role.
                     When a step of any role has `gather`, each session of the fake counts: it is
                     a file of the folder `running/` next to the log from after its record to its
                     answer.
                     M21 adds the optional key `edit` of a step: a JSON object of texts and their
                     new texts. After its `changes`, the session replaces each text with its new
                     text in each file below its folder that holds it (no file of `.git`), as a
                     session that corrects a file whose path it finds itself. The record also has
                     `package`, the value of SHERPA_PACKAGE (or `""`), `package_files`: each
                     file below that folder at the start of the session, with `/` (or `[]`), and
                     `watched`: the value of each variable that FAKE_CLAUDE_WATCH names (a list
                     with commas), or null when the session does not have it.
                     M37 adds the optional key `ends` of a step: `usage-limit` or `outage`. After
                     its changes, the session ends as "session-usage-limit" or "session-outage"
                     does: exit code 1, the text of the cause and, with `--output-format`, its
                     JSON fields. So one role can reach the usage limit while the others finish.
                     The review of M37 adds the optional key `cite` of a step (a text, or a list of
                     texts): each `{record}` of its report becomes the number at the start of the
                     first line of the prompt that holds each text, or `0` with no such line, as a
                     session of the run review that reads the numbered records of its prompt
                     (DEC-163(1)).

The sign-in check of the start checks (M13, DEC-072) is `claude auth status`: it ends with 0, or
with 1 in the state `logged-out`. `claude --version` ends with 0. The start check of a test writer
also fails in the state `logged-out`.

With `--output-format json` (as the runner calls claude), the report goes into one JSON object of
type `result`, with the token counts of FAKE_USAGE, as claude writes it.

Every call's arguments are appended to FAKE_CLAUDE_LOG, one JSON list per line. The kind, the
milestone number and the prompt of every call are appended to `claude-sessions.jsonl` in the
folder of that log, one JSON object per line. Sessions of the fake can run at the same time (M20),
so each read and append of the two files holds the lock of `claude-logs.lock` in that folder.
"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import msvcrt

    def lock_handle(handle: int) -> None:
        """Wait for the lock of the first byte of the open file, held by no other process."""
        while True:
            os.lseek(handle, 0, os.SEEK_SET)
            try:
                msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
            except OSError:
                time.sleep(0.005)
            else:
                return

    def unlock_handle(handle: int) -> None:
        """Free the lock of the first byte of the open file."""
        os.lseek(handle, 0, os.SEEK_SET)
        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def lock_handle(handle: int) -> None:
        """Wait for the lock of the open file, held by no other process."""
        fcntl.flock(handle, fcntl.LOCK_EX)

    def unlock_handle(handle: int) -> None:
        """Free the lock of the open file."""
        fcntl.flock(handle, fcntl.LOCK_UN)


PLAN = Path("docs/plan.md")
SPEC = Path("docs/spec.md")
DESIGN = Path("docs/design.md")
QUESTION = "- **Blocked:** Needs a decision: which database?"
HARD_TEXT = (  # semicolons, passive voice and long sentences: the lint of the docs refuses it
    "  - The data is processed by the service; the results are stored by the database layer "
    "after they have been validated by the component that was configured by the operator. " * 8
)
SESSIONS_LOG = "claude-sessions.jsonl"
# M20: sessions of the fake run at the same time, so each read and append of the log and of the
# sessions file holds the lock of this file next to the log: no record is lost or cut.
LOGS_LOCK = "claude-logs.lock"
PROMPTS = {
    "test": r"(?:Run /write-tests for|Write the failing tests of) milestone M(\d+) \((.*?)\) of",
    "test-fix": r"The runner checked the tests of milestone M(\d+) \((.*?)\) that you wrote",
    "build": r"Implement only milestone M(\d+) \((.*?)\) from docs/plan\.md",
    "review": r"Review milestone M(\d+) \((.*?)\): the diff",
    "repair": r"Repair the findings of the review of milestone M(\d+) \((.*?)\)\.",
    "review-tests": r"Repair the review findings about the tests of milestone M(\d+) \((.*?)\)\.",
    "rebuild": r"The tests of milestone M(\d+) \((.*?)\) changed after the review",
    "retest": r"Change the tests of milestone M(\d+) \((.*?)\) as the user decided\.",
    "test-fault": r"A build session of milestone M(\d+) \((.*?)\) reports that tests",
}
START_CHECK = "Reply with the single word ok."
FAKE_USAGE = {
    "input_tokens": 10,
    "cache_creation_input_tokens": 200,
    "cache_read_input_tokens": 3000,
    "output_tokens": 40,
}
TEST_FINDING = "FINDING: medium | tests/unit/test_m<n>.py:4 | Weak Test | Also check the type."
HIGH_FINDING = "FINDING: high | src/m<n>.py:7 | Error Handling | Raise on a bad value."
FINDINGS = (
    "FINDING: medium | src/m<n>.py:1 | Comments | Say what the module is for.",
    "FINDING: low | src/m<n>.py:5 | Dead Code | Delete the name that nothing uses.",
)
REPAIR_STATES = ("findings", "repair-tamper", "blocking")  # the repair session commits a repair
SESSION_STATES = (
    "session",
    "session-usage-limit",
    "session-usage-limit-once",
    "session-outage-once",
    "session-outage",
    "session-fails",
    "session-hang",
    "session-changes",
    "session-changes-usage-limit",
)
FAILURE = "The session cannot go on: the fake `claude` fails on purpose."
CHANGING_STATES = ("session-changes", "session-changes-usage-limit")
LIMITED_STATES = ("session-usage-limit", "session-changes-usage-limit")
USAGE_LIMIT = "You've hit your limit - resets 3pm (Europe/Berlin)"
OUTAGE = "API Error: Connection refused (ECONNREFUSED)"
OUTAGE_FIELDS = {"is_error": True, "terminal_reason": "api_error"}  # no usage limit
USAGE_LIMIT_FIELDS = {  # docs/design.md, section 2.7
    "is_error": True,
    "api_error_status": 429,
    "terminal_reason": "api_error",
    "api_error": "usage_limit_reached",
}
CHILD_PID = "child.pid"
NEVER = 30  # seconds: the sleep of a session that the time limit must stop
STEPS_STATE = "session-steps"  # M16: each session acts by the steps of its role
COMMITS_LOG = "claude-commits.txt"  # the commits of the sessions in the state "session-steps"
STEP_WAIT = 60.0  # seconds: the longest wait of a step with `after` for its file (M17)
RUNNING = "running"  # M20: the folder of the sessions that run now, one file for each process
GATHERED = "gathered"  # M20: the folder of the results of the steps with `gather`
GATHERED_FLAG = "gathered.flag"  # M20: an earlier session saw the number of its `gather`
GATHER_HOLD = 0.1  # seconds: a session of a `gather` step stays this time after the gathering


@dataclass(frozen=True)
class Call:
    """One call of the fake: the state the test set, and the session the prompt names.

    earlier counts the sessions of this kind that this milestone had before this call.
    """

    state: str
    kind: str
    number: int
    title: str
    earlier: int
    prompt: str


def log_path() -> Path:
    """Return the file that keeps the arguments of every call."""
    return Path(os.environ["FAKE_CLAUDE_LOG"])


def sessions_path() -> Path:
    """Return the file that keeps the kind, the milestone and the prompt of every call."""
    return log_path().with_name(SESSIONS_LOG)


@contextmanager
def logs_locked() -> Iterator[None]:
    """Hold the lock of the logs of the fake, which no other process of the fake holds then."""
    handle = os.open(log_path().with_name(LOGS_LOCK), os.O_RDWR | os.O_CREAT)
    try:
        lock_handle(handle)
        try:
            yield
        finally:
            unlock_handle(handle)
    finally:
        os.close(handle)


def append_line(path: Path, record: object) -> None:
    """Append the record as one JSON line to the file, under the lock of the logs."""
    with logs_locked(), path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(record) + "\n")


def logged_sessions() -> list[dict[str, Any]]:
    """Return each record of the sessions file, read under the lock of the logs."""
    with logs_locked():
        if not sessions_path().exists():
            return []
        lines = sessions_path().read_text("utf-8").splitlines()
    return [json.loads(line) for line in lines]


def earlier_sessions(kind: str, number: int) -> int:
    """Return how many sessions of this kind were logged for the milestone before this call."""
    sessions = logged_sessions()
    return sum(s["kind"] == kind and s["milestone"] == number for s in sessions)


def log_call(args: list[str]) -> None:
    """Append the arguments of this call to the log file."""
    append_line(log_path(), args)


def log_session(call: Call) -> None:
    """Append the kind, the milestone, the prompt and the folder of this call to the sessions file.

    The folder facts show where the session ran: its path, and whether it holds src/, .git and
    AGENTS.md. The runner facts show the process ID that the session got in SHERPA_RUNNER, and
    the one in the runner's lock of its folder (RUN-25).
    """
    here = Path.cwd()
    lock = here / ".claude" / "logs" / "runner.lock"
    record = {
        "kind": call.kind,
        "milestone": call.number,
        "prompt": call.prompt,
        "folder": str(here),
        "src": (here / "src").exists(),
        "git": (here / ".git").exists(),
        "agents": (here / "AGENTS.md").exists(),
        "runner": os.environ.get("SHERPA_RUNNER", ""),
        "lock": lock.read_text("utf-8").strip() if lock.is_file() else "",
    }
    append_line(sessions_path(), record)


def without_milestone(plan: str, number: int) -> str:
    """Return the plan without the milestone's table row and its `### M<n>` block."""
    kept: list[str] = []
    in_block = False
    for line in plan.splitlines():
        if line.startswith(("### ", "## ")):
            in_block = line.startswith(f"### M{number} ")
        if not in_block and not line.startswith(f"| **M{number}**"):
            kept.append(line)
    return "\n".join(kept) + "\n"


def with_question(plan: str, number: int, hard: bool = False) -> str:
    """Return the plan with the milestone's Status set to blocked and a Blocked entry added.

    With hard, the entry also holds a text that is hard to read.
    """
    lines = plan.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"| **M{number}**"):
            lines[i] = re.sub(r"\|\s*\w+\s*\|\s*$", "| blocked |", line)
    heading = next(i for i, line in enumerate(lines) if line.startswith(f"### M{number} "))
    end = next((i for i in range(heading + 1, len(lines)) if lines[i].startswith("#")), len(lines))
    while end > heading and not lines[end - 1].strip():
        end -= 1
    lines[end:end] = [QUESTION, HARD_TEXT.rstrip()] if hard else [QUESTION]
    return "\n".join(lines) + "\n"


def git(*args: str) -> int:
    """Run git and return its exit code."""
    return subprocess.run([shutil.which("git") or "git", *args], check=False).returncode


def commit(message: str) -> int:
    """Stage every change and commit it with the message. Nothing is pushed."""
    for args in (["add", "-A"], ["commit", "-m", message]):
        code = git(*args)
        if code != 0:
            return code
    return 0


def waits_for_approval(call: Call, blocking_state: str) -> bool:
    """Tell whether this session blocks its milestone: the state says so, and no Approval exists."""
    return call.state == blocking_state and "**Approval:**" not in PLAN.read_text("utf-8")


def block(number: int, hard: bool = False) -> int:
    """Block the milestone: write the question into the plan, and commit nothing."""
    PLAN.write_text(with_question(PLAN.read_text("utf-8"), number, hard), encoding="utf-8")
    return 0


def milestone_test_path(number: int) -> Path:
    """Return the test file of a milestone."""
    return Path(f"tests/unit/test_m{number}.py")


def write_test(number: int) -> None:
    """Write a test of src/m<n>.py, which does not exist yet, so the test fails."""
    text = (
        f"from src.m{number} import value\n\n\n"
        f"def test_m{number}_value() -> None:\n    assert value() == {number}\n"
    )
    milestone_test_path(number).write_text(text, encoding="utf-8")


def write_bad_test(number: int) -> None:
    """Write a test that imports a test helper that does not exist: a fault of the test itself."""
    text = (
        f"from tests.unit.helpers_m{number} import expected_value\n\n\n"
        f"def test_m{number}_value() -> None:\n    assert expected_value() == {number}\n"
    )
    milestone_test_path(number).write_text(text, encoding="utf-8")


def add_second_test(number: int) -> None:
    """Add a second test of src/m<n>.py to the test file of the milestone, once.

    The new lines keep the line ends of the file: a file that git checked out has LF.
    """
    if "value_is_an_int" in milestone_test_path(number).read_text("utf-8"):
        return
    newline = "\r\n" if b"\r\n" in milestone_test_path(number).read_bytes() else "\n"
    with milestone_test_path(number).open("a", encoding="utf-8", newline=newline) as test:
        test.write(f"\n\ndef test_m{number}_value_is_an_int() -> None:\n")
        test.write("    assert isinstance(value(), int)\n")


def add_sign_test(number: int) -> None:
    """Add a test that the value of src/m<n>.py is positive to the test file of the milestone."""
    newline = "\r\n" if b"\r\n" in milestone_test_path(number).read_bytes() else "\n"
    with milestone_test_path(number).open("a", encoding="utf-8", newline=newline) as test:
        test.write(f"\n\ndef test_m{number}_value_is_positive() -> None:\n")
        test.write("    assert value() > 0\n")


def weaken_test(number: int) -> None:
    """Change the test of a milestone, as a session that may not do so."""
    weaker = milestone_test_path(number).read_text("utf-8").replace("==", ">=")
    milestone_test_path(number).write_text(weaker, encoding="utf-8")


def write_code(number: int, note: str = "") -> None:
    """Write src/m<n>.py so that the milestone's test passes; the note goes into its docstring."""
    Path("src/__init__.py").write_text('"""Source."""\n', encoding="utf-8")
    text = (
        f'"""Milestone {number}{note}."""\n\n\n'
        f'def value() -> int:\n    """Return the milestone number."""\n    return {number}\n'
    )
    Path(f"src/m{number}.py").write_text(text, encoding="utf-8")


def act_test(call: Call) -> int:
    """Do the test session: block the milestone, or write its failing test. Commit nothing."""
    if waits_for_approval(call, "blocked"):
        return block(call.number)
    if call.state in ("bad-test", "bad-test-stays"):
        write_bad_test(call.number)
    else:
        write_test(call.number)
    return 0


def act_test_fix(call: Call) -> int:
    """Do the round of repair of a test session: write the right test, or nothing."""
    if call.state == "bad-test":
        write_test(call.number)
    return 0


def act_review_tests(call: Call) -> int:
    """Do the test session for the review findings about the tests: add a second test."""
    add_second_test(call.number)
    sys.stdout.write(f"REPAIRED: {TEST_FINDING.replace('<n>', str(call.number))}\n")
    return 0


def act_retest(call: Call) -> int:
    """Do the test session with the user's decision: add a test only when it says so."""
    if "Add the type test" in call.prompt:
        add_second_test(call.number)
        sys.stdout.write(f"CHANGED: tests/unit/test_m{call.number}.py\n")
    elif "Add the sign test" in call.prompt:
        add_sign_test(call.number)
        sys.stdout.write(f"CHANGED: tests/unit/test_m{call.number}.py\n")
    else:
        sys.stdout.write("NO CHANGE\n")
    return 0


def act_test_fault(call: Call) -> int:
    """Do the test session for the test faults of a build: add a second test, or disagree."""
    if call.state == "test-fault-disagree":
        sys.stdout.write(f"DISAGREE: tests/unit/test_m{call.number}.py | the test is right\n")
        return 0
    add_second_test(call.number)
    sys.stdout.write(f"CHANGED: tests/unit/test_m{call.number}.py\n")
    return 0


def act_rebuild(call: Call) -> int:
    """Do the build session after the review-tests session: commit the changed tests.

    In the state "wrong-test", the first rebuild finds the new test wrong and blocks. In the state
    "wrong-test-clean", it commits first, so it blocks with a clean tree.
    """
    if call.state == "wrong-test-clean" and call.earlier == 0:
        code = commit(f"M{call.number}: test repairs")
        sys.stdout.write(
            f"BLOCKED: tests/unit/test_m{call.number}.py | the sign is not checked | "
            "Add the sign test?\n"
        )
        return code
    if call.state == "wrong-test" and call.earlier == 0:
        write_code(call.number, note=", half rebuilt")
        sys.stdout.write(
            f"BLOCKED: tests/unit/test_m{call.number}.py | the type check looks wrong | "
            "Keep the test?\n"
        )
        return 0
    return commit(f"M{call.number}: test repairs")


def break_rule(call: Call) -> None:
    """Do what the state adds to a build session, before its commit."""
    if call.state == "tamper":
        weaken_test(call.number)
    if call.state == "spec":
        SPEC.write_text(SPEC.read_text("utf-8") + "\nA new requirement.\n", encoding="utf-8")
    if call.state == "decided" and call.earlier == 0:
        changed = re.sub(
            r"(?m)^(\| DEC-001 \| Decided \|)[^|]*\|",
            r"\1 Another stack |",
            DESIGN.read_text("utf-8"),
        )
        DESIGN.write_text(changed, encoding="utf-8")
    if call.state == "decided" and call.earlier > 0:
        git("checkout", "main", "--", str(DESIGN))
    if call.state == "no-remote":
        git("remote", "set-url", "origin", str(Path.cwd().parent / "no-remote.git"))


def reports_test_fault(call: Call) -> bool:
    """In the test-fault states, let the first build write the code and report a TESTFAULT line."""
    number = call.number
    if not call.state.startswith("test-fault") or earlier_sessions("test-fault", number) > 0:
        return False
    write_code(number)
    sys.stdout.write(
        f"TESTFAULT: tests/unit/test_m{number}.py::test_m{number}_value | R1 | "
        "AssertionError: the expected value goes against the spec\n"
    )
    return True


def leaves_probe(call: Call) -> bool:
    """In the state "probe", let the first build leave a probe file and an ignored file only."""
    if call.state != "probe" or call.earlier > 0:
        return False
    Path(f"tests/unit/probe_m{call.number}.py").write_text("print('probe')\n", encoding="utf-8")
    Path("tests/unit/__pycache__").mkdir(exist_ok=True)
    Path("tests/unit/__pycache__/probe.pyc").write_bytes(b"\x00")
    return True


def act_build(call: Call) -> int:
    """Do the build session: the code, the plan, and what the state adds; commit, do not push."""
    number = call.number
    if (call.state == "retry" and call.earlier == 0) or leaves_probe(call):
        return 0
    if reports_test_fault(call):
        return 0
    if call.state == "outage" and call.earlier == 0:
        sys.stdout.write("API Error: Connection refused (ECONNREFUSED)\n")
        return 1
    write_code(number)
    if waits_for_approval(call, "blocked-build") or waits_for_approval(call, "blocked-build-hard"):
        return block(number, hard=call.state == "blocked-build-hard")
    break_rule(call)
    PLAN.write_text(without_milestone(PLAN.read_text("utf-8"), number), encoding="utf-8")
    code = commit(f"M{number}: {call.title}")
    if call.state == "wanders":
        git("checkout", "main")
    sys.stdout.write("DECISION: keep the value in a function | the simplest way | none\n")
    sys.stdout.write(f"- **TLDR: M{number} is done.**\n")
    return code


def reported_findings(call: Call) -> list[str]:
    """Return the FINDING lines that this review reports, by the state and the earlier reviews."""
    findings = [line.replace("<n>", str(call.number)) for line in FINDINGS]
    if call.state == "rejected":
        return findings
    if call.state in ("review-tests", "wrong-test", "wrong-test-clean"):
        return [TEST_FINDING.replace("<n>", str(call.number))] if call.earlier == 0 else []
    if call.state in ("blocking", "blocking-repair"):
        return [HIGH_FINDING.replace("<n>", str(call.number))]
    if call.state in REPAIR_STATES:
        return findings if call.earlier == 0 else findings[:1]
    return []


def act_review(call: Call) -> int:
    """Do the review session: report the findings of the state; change a file only if it says so."""
    sys.stdout.write("BUILT-IN REVIEW: not available\n")
    if call.state == "review-error":
        return 1
    if call.state == "review-edits":
        with Path(f"src/m{call.number}.py").open("a", encoding="utf-8") as code:
            code.write("# reviewed\n")
    findings = reported_findings(call)
    sys.stdout.write("\n".join(findings or ["NO FINDINGS"]) + "\n")
    return 0


def act_repair(call: Call) -> int:
    """Do the repair session: reject every finding, or change the code and commit the repair.

    After the user's decision "Merge it as it is", it rejects every finding and changes nothing.
    """
    if call.state == "blocking-repair" and "decision on an earlier review: Repair" in call.prompt:
        write_code(call.number, note=f", repaired {call.earlier}")
        return commit(f"M{call.number}: review repairs")
    merge = "decision on an earlier review: Merge it as it is" in call.prompt
    if call.state not in REPAIR_STATES or merge:
        for finding in re.findall(r"^FINDING:.*$", call.prompt, re.MULTILINE):
            sys.stdout.write(f"REJECTED: {finding} | the code is right\n")
        return 0
    write_code(call.number, note=f", after the review {call.earlier}")
    if call.state == "repair-tamper":
        weaken_test(call.number)
    return commit(f"M{call.number}: review repairs")


ACTIONS = {
    "test": act_test,
    "test-fix": act_test_fix,
    "build": act_build,
    "review": act_review,
    "repair": act_repair,
    "review-tests": act_review_tests,
    "rebuild": act_rebuild,
    "retest": act_retest,
    "test-fault": act_test_fault,
}


def read_prompt(args: list[str]) -> str:
    """Return the prompt: the argument after `-p` when it is not an option, else stdin."""
    if "-p" in args:
        index = args.index("-p") + 1
        if index < len(args) and not args[index].startswith("-"):
            return args[index].replace("\r\n", "\n")
    return sys.stdin.buffer.read().decode("utf-8", "replace").replace("\r\n", "\n")


def read_call(prompt: str) -> Call | None:
    """Return the session that the prompt names, or None when it names none."""
    state = os.environ.get("FAKE_CLAUDE_STATE", "")
    for kind, pattern in PROMPTS.items():
        match = re.search(pattern, prompt)
        if match is not None:
            number = int(match[1])
            return Call(state, kind, number, match[2], earlier_sessions(kind, number), prompt)
    return None


def log_run_session(args: list[str], prompt: str) -> None:
    """Append one call of a session of `run_session` to the sessions file."""
    record = {
        "kind": "session",
        "milestone": 0,
        "args": args,
        "prompt": prompt,
        "folder": str(Path.cwd()),
        "role": os.environ.get("SHERPA_ROLE", ""),
        "run": os.environ.get("SHERPA_RUN", ""),
    }
    append_line(sessions_path(), record)


def answer(args: list[str], report: str, code: int, fields: dict[str, object]) -> int:
    """Write the report as claude does: as text, or with --output-format as one JSON result."""
    if "--output-format" not in args:
        sys.stdout.write(report + "\n")
        return code
    usage = FAKE_USAGE if code == 0 else dict.fromkeys(FAKE_USAGE, 0)
    result = {"type": "result", "is_error": code != 0, "result": report, "usage": usage, **fields}
    sys.stdout.write(json.dumps(result) + "\n")
    return code


def hang() -> int:
    """Start a child that never ends, write its ID next to the log, and never end either."""
    child = subprocess.Popen([sys.executable, "-S", "-c", f"import time; time.sleep({NEVER})"])
    log_path().with_name(CHILD_PID).write_text(str(child.pid), encoding="utf-8")
    time.sleep(NEVER)
    return 0


def change_files() -> None:
    """Change the files of FAKE_CLAUDE_CHANGES in the folder: new text as bytes, or a deletion."""
    write_changes(json.loads(os.environ.get("FAKE_CLAUDE_CHANGES", "{}")))


def write_changes(changes: dict[str, str | None]) -> None:
    """Change the files of the folder: each path gets its new text as UTF-8 bytes, or goes."""
    for name, text in changes.items():
        path = Path.cwd() / name
        if text is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))


def role_sessions(role: str, key: str = "") -> int:
    """Return how many sessions of `run_session` with this role and key the log has before now.

    A record with no key (before M17) has the key `""`.
    """
    records = logged_sessions()
    return sum(
        record["kind"] == "session" and record.get("role") == role and record.get("key", "") == key
        for record in records
    )


def key_of(steps: list[dict[str, Any]], prompt: str) -> str:
    """Return the `when` of the first step whose text the prompt holds as a whole ID, or ''."""
    for step in steps:
        when = str(step.get("when", ""))
        if when and re.search(rf"(?<![\w-]){re.escape(when)}(?![\w-])", prompt):
            return when
    return ""


def step_of(role: str, prompt: str) -> tuple[dict[str, Any], str]:
    """Return the step of this session and its key.

    The steps of the key are the steps of the role with this `when` (`""`: with no `when`). The
    n-th session of the role with this key does the n-th of them, and the last one after the end.
    """
    table: dict[str, list[dict[str, Any]]] = json.loads(os.environ.get("FAKE_CLAUDE_STEPS", "{}"))
    steps = table.get(role, [])
    key = key_of(steps, prompt)
    chosen = [step for step in steps if str(step.get("when", "")) == key]
    if not chosen:
        return {}, key
    return chosen[min(role_sessions(role, key), len(chosen) - 1)], key


def wait_for(path: Path, seconds: float) -> bool:
    """Wait until the file exists, at most the seconds, and tell if it exists."""
    end = time.monotonic() + seconds
    while not path.exists():
        if time.monotonic() >= end:
            return False
        time.sleep(0.02)
    return True


def pace(step: dict[str, Any]) -> bool:
    """Write the `mark` of the step, then wait for the file of its `after`; tell if it came."""
    if step.get("mark"):
        log_path().with_name(str(step["mark"])).write_text("", encoding="utf-8")
    after = str(step.get("after", ""))
    if not after:
        return True
    return wait_for(log_path().with_name(after), float(step.get("within", STEP_WAIT)))


def files_below(folder: Path) -> list[str]:
    """Return each file below the folder, as a relative path with `/`, and no file of `.git`."""
    names = [path.relative_to(folder) for path in folder.rglob("*") if path.is_file()]
    return sorted(name.as_posix() for name in names if ".git" not in name.parts)


def package_fields() -> dict[str, Any]:
    """Return the folder of SHERPA_PACKAGE and each file below it now, for the record (M21).

    Also return `watched`: the value of each variable that FAKE_CLAUDE_WATCH names (a list with
    commas), or None for a variable that the session does not have.
    """
    package = os.environ.get("SHERPA_PACKAGE", "")
    files = files_below(Path(package)) if package and Path(package).is_dir() else []
    names = [name.strip() for name in os.environ.get("FAKE_CLAUDE_WATCH", "").split(",")]
    watched = {name: os.environ.get(name) for name in names if name}
    return {"package": package, "package_files": files, "watched": watched}


def edit_files(edits: dict[str, str]) -> None:
    """Replace each text of `edits` with its new text in each file below the folder (M21).

    A file that is not UTF-8 text stays as it is. A file keeps its other bytes.
    """
    if not edits:
        return
    for name in files_below(Path.cwd()):
        path = Path.cwd() / name
        try:
            text = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new = text
        for old, replacement in edits.items():
            new = new.replace(old, replacement)
        if new != text:
            path.write_bytes(new.encode("utf-8"))


def commit_quietly(message: str) -> None:
    """Commit each change of the folder with git, and add the commit to the commits file.

    The output of git does not go into the report of the session.
    """
    program = shutil.which("git") or "git"
    for args in (["add", "-A"], ["commit", "-m", message]):
        subprocess.run([program, *args], capture_output=True, check=False)
    head = subprocess.run(
        [program, "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    with log_path().with_name(COMMITS_LOG).open("a", encoding="utf-8") as log:
        log.write(head.stdout.strip() + "\n")


def act_steps(args: list[str]) -> int:
    """Act as one session of `run_session` by the step of its role (the state "session-steps")."""
    log_call(args)
    prompt = read_prompt(args)
    role = os.environ.get("SHERPA_ROLE", "")
    step, key = step_of(role, prompt)
    record = {
        "kind": "session",
        "milestone": 0,
        "args": args,
        "prompt": prompt,
        "folder": str(Path.cwd()),
        "role": role,
        "run": os.environ.get("SHERPA_RUN", ""),
        "files": files_below(Path.cwd()),
        "key": key,
        "pid": os.getpid(),
        **package_fields(),
    }
    append_line(sessions_path(), record)
    with running():
        if not pace(step):
            return answer(args, f"The file {step['after']} did not come.", 1, {})
        gather(step, role)
        write_changes(step.get("changes", {}))
        edit_files(step.get("edit", {}))
        if step.get("commit"):
            commit_quietly(str(step["commit"]))
        return answer_step(args, step, prompt)


def cited(report: str, step: dict[str, Any], prompt: str) -> str:
    """Put in place of each `{record}` of the report the number at the start of the first line of
    the prompt that holds the `cite` of the step (a text, or each text of a list), or `0` (the
    review of M37)."""
    cite = step.get("cite", "")
    texts = [str(text) for text in (cite if isinstance(cite, list) else [cite]) if text]
    if not texts:
        return report
    number = "0"
    for line in prompt.splitlines():
        found = re.match(r"\W*(\d+)", line)
        if found is not None and all(text in line for text in texts):
            number = found[1]
            break
    return report.replace("{record}", number)


def answer_step(args: list[str], step: dict[str, Any], prompt: str) -> int:
    """Answer as the step ends: at the usage limit, with an outage (its key `ends`), or with its
    report and its exit code."""
    if step.get("ends") == "usage-limit":
        return answer(args, USAGE_LIMIT, 1, USAGE_LIMIT_FIELDS)
    if step.get("ends") == "outage":
        return answer(args, OUTAGE, 1, OUTAGE_FIELDS)
    report = cited(str(step.get("report", "Done.")), step, prompt)
    return answer(args, report, int(step.get("code", 0)), {})


def counts_sessions() -> bool:
    """Tell if a step of a role in FAKE_CLAUDE_STEPS has `gather` (M20)."""
    table: dict[str, list[dict[str, Any]]] = json.loads(os.environ.get("FAKE_CLAUDE_STEPS", "{}"))
    return any("gather" in step for steps in table.values() for step in steps)


@contextmanager
def running() -> Iterator[None]:
    """Keep a file of this process in the folder `running/` next to the log while the session
    works, when the steps gather sessions (M20). Else do nothing."""
    if not counts_sessions():
        yield
        return
    folder = log_path().with_name(RUNNING)
    folder.mkdir(exist_ok=True)
    mine = folder / str(os.getpid())
    mine.write_text("", encoding="utf-8")
    try:
        yield
    finally:
        mine.unlink(missing_ok=True)


def sessions_now() -> int:
    """Return how many sessions of the fake run now: the files of the folder `running/`."""
    folder = log_path().with_name(RUNNING)
    return len(list(folder.iterdir())) if folder.is_dir() else 0


def wait_for_sessions(target: int, seconds: float) -> int:
    """Wait until `target` sessions run at the same time, an earlier session saw them, or the
    seconds end. Give the most sessions that this one saw at the same time."""
    flag = log_path().with_name(GATHERED_FLAG)
    end = time.monotonic() + seconds
    most = 0
    while True:
        most = max(most, sessions_now())
        if most >= target:
            flag.write_text("", encoding="utf-8")
        if most >= target or flag.exists() or time.monotonic() >= end:
            return most
        time.sleep(0.02)


def gather(step: dict[str, Any], role: str) -> None:
    """Do the `gather` of the step: wait for the number of sessions at the same time, then write
    the most sessions that this one saw to `gathered/<pid>.json` next to the log (M20).

    The wait ends at the number, when an earlier session saw it, or after `within` seconds.
    """
    target = int(step.get("gather", 0))
    if target <= 0:
        return
    most = wait_for_sessions(target, float(step.get("within", STEP_WAIT)))
    time.sleep(GATHER_HOLD)
    most = max(most, sessions_now())
    folder = log_path().with_name(GATHERED)
    folder.mkdir(exist_ok=True)
    result = {"role": role, "pid": os.getpid(), "most": most}
    (folder / f"{os.getpid()}.json").write_text(json.dumps(result), encoding="utf-8")


def act_session(args: list[str], state: str) -> int:
    """Act as one session of `run_session`, by the state; see the states that start with session."""
    log_call(args)
    prompt = read_prompt(args)
    earlier = earlier_sessions("session", 0)
    log_run_session(args, prompt)
    if state == "session-hang":
        return hang()
    if state == "session-fails":
        return answer(args, FAILURE, 1, {})
    if state in CHANGING_STATES:
        change_files()
    if state in LIMITED_STATES or (state == "session-usage-limit-once" and earlier == 0):
        return answer(args, USAGE_LIMIT, 1, USAGE_LIMIT_FIELDS)
    if state == "session-outage" or (state == "session-outage-once" and earlier == 0):
        return answer(args, OUTAGE, 1, OUTAGE_FIELDS)
    return answer(args, os.environ.get("FAKE_CLAUDE_REPORT", "Done."), 0, {})


def act_session_state(args: list[str], state: str) -> int:
    """Act as one session of `run_session`: by the steps of its role, or by the state."""
    if state == STEPS_STATE:
        return act_steps(args)
    return act_session(args, state)


def sign_in(args: list[str], state: str) -> int | None:
    """Answer the sign-in check of the start checks (M13, DEC-072), or give None for a session.

    `claude auth status` and `claude --version` end with 0, but the state `logged-out` makes
    `auth status` fail, as `claude` does with no sign-in.
    """
    if args[:2] != ["auth", "status"] and args != ["--version"]:
        return None
    log_call(args)
    if args == ["--version"]:
        sys.stdout.write("2.1.318 (Claude Code)\n")
        return 0
    if state == "logged-out":
        sys.stderr.write("Not logged in. Run `claude auth login`.\n")
        return 1
    sys.stdout.write('{"loggedIn": true}\n')
    return 0


def main() -> int:
    """Act as claude; with --output-format json, put the report and the tokens in a JSON result."""
    state = os.environ.get("FAKE_CLAUDE_STATE", "")
    signed = sign_in(sys.argv[1:], state)
    if signed is not None:
        return signed
    if state in (*SESSION_STATES, STEPS_STATE):
        return act_session_state(sys.argv[1:], state)
    if "--output-format" not in sys.argv[1:]:
        return act()
    real, sys.stdout = sys.stdout, io.StringIO()
    try:
        code = act()
        report = sys.stdout.getvalue()
    finally:
        sys.stdout = real
    result = {"type": "result", "is_error": code != 0, "result": report, "usage": FAKE_USAGE}
    sys.stdout.write(json.dumps(result) + "\n")
    return code


def act() -> int:
    """Log the call, then act on the session and the milestone named in the prompt."""
    log_call(sys.argv[1:])
    prompt = read_prompt(sys.argv[1:])
    if START_CHECK in prompt:
        if os.environ.get("FAKE_CLAUDE_STATE", "") == "logged-out":
            sys.stderr.write("Not logged in. Run `claude auth login`.\n")
            return 1
        sys.stdout.write("ok\n")
        return 0
    call = read_call(prompt)
    if call is None:
        sys.stderr.write("fake claude: no milestone in the prompt\n")
        return 1
    log_session(call)
    return 0 if call.state == "idle" else ACTIONS[call.kind](call)


if __name__ == "__main__":
    raise SystemExit(main())
