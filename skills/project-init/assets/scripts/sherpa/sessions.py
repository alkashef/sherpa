"""Start one session of `claude` with its role, its prompt and its skills (SES-001 to SES-003).

The session reads its prompt on its standard input, and it loads only the settings and the servers
of the project. Only the role `build` gets the plugin with its two skills (DEC-046). The time limit
stops the session with each process that it started (CMD-001). At the usage limit or an outage, the
session waits and starts again, and the wait is not a try (DEC-008, DEC-047). The report lines of
section 3.4 of the design become records of `run.jsonl` (DEC-007). A shell command can go around
the hook of the guard, so each file outside the role comes back after the session, and each path
is a record `refused` (GUARD-003).
"""

import contextlib
import contextvars
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from dataclasses import field as dataclass_field
from pathlib import Path
from typing import IO, Any, Final

from sherpa import commands, guard, records
from sherpa.documents import Milestone

MINUTE: Final = 60
# The waits after the usage limit or an outage, in seconds: 1, 5 and 15 minutes, then each 15
# minutes, up to six hours (DEC-047). A test makes them short.
WAITS: tuple[float, ...] = (1 * MINUTE, 5 * MINUTE, *(15 * MINUTE,) * 23)
TIME_LIMIT: float = 180 * MINUTE  # the time limit of one start of `claude`; a test makes it short
ROLES: Final = ("test", "build", "review", "use", "questions", "run-review")  # section 3.6
# The roles whose end gives no record `stop`: a run review that fails is a fault (LEARN-005).
NO_STOP_ROLES: Final = frozenset({"run-review"})
PLUGIN: Final = Path(".claude") / "plugins" / "build"  # the skills of the role build
SKILLS: Final = Path(".claude") / "skills"  # the project skills, which each session loads
ROLE_SKILLS: Final = {  # the project skills of each role, section 3.6 of the design (DEC-050)
    "test": frozenset({"write-tests", "write-scenarios"}),
    "build": frozenset(),
    "review": frozenset({"code-review-sherpa"}),
    "use": frozenset({"use-software"}),
    "questions": frozenset(),
    "run-review": frozenset(),
}
MCP_CONFIG: Final = ".mcp.json"  # the servers of the project
# More variables for each session that this thread starts, such as SHERPA_PACKAGE (DEC-130).
_SETTINGS: Final = contextvars.ContextVar[Mapping[str, str] | None]("sherpa_settings", default=None)
# The signs that make cmd.exe split or change an argument that has no quotes around it.
CMD_SIGNS: Final = frozenset("&|<>^() \t")
# The report lines of section 3.4 of the design, with the number of parts of each one. Marks that
# are not words, such as `- `, `**` or a backtick, can come before the word and between the word
# and its colon (DEC-053).
FORMS: Final = {"DECISION": 3, "TESTFAULT": 3, "CANNOT": 2, "FINDING": 4, "QUESTION": 4}
LINE: Final = re.compile(r"^\W*(" + "|".join(FORMS) + r")\W*:(.*)$")
MARKS: Final = " \t*`"  # the spaces and the marks of Markdown that a part loses at its two ends
USAGE_LIMIT: Final = "You've hit your"  # the start of the text of claude at the usage limit
LIMIT_ERROR: Final = "usage_limit_reached"  # the `api_error` of the JSON at the usage limit
LIMIT_STATUS: Final = 429  # the `api_error_status` of the JSON at the usage limit
STOP_CAUSES: Final = {"usage-limit": "usage-limit", "outage": "session-failed"}  # DEC-124
API_ERROR: Final = "API Error:"  # the start of the text of claude when its service fails
USAGE_KEYS: Final = (
    "input_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "output_tokens",
)
MODEL_KEYS: Final = (
    "inputTokens",
    "cacheCreationInputTokens",
    "cacheReadInputTokens",
    "outputTokens",
)
RULES: Final = (
    "",
    "Rules of this run. A rule of this prompt is stronger than a rule of a skill.",
    "- Nobody can answer a question during this run. Do not ask a question, and do not wait.",
    "- Use only the skills that this session has. Do not use any other skill.",
    "- When you must decide, select the most conservative option and continue. Write each",
    "  decision as one line of your report, in this form:",
    "DECISION: <decision> | <reason> | <cost if it is wrong>",
    "- A report line starts with its word and a colon, and `|` separates its parts. A line with",
    "  fewer parts or an empty part is not data.",
)
# The prompt of the question gate (point 16, DEC-067). The session did not write the documents.
QUESTIONS_PROMPT: Final = "\n".join(
    [
        "You are the question gate of a version. You wrote none of the three documents.",
        "Read docs/spec.md, docs/design.md and docs/plan.md in full. Change no file.",
        "List each probable cause of a stop of the build: a requirement that is not clear, a",
        "dependency that is missing, or a decision that a build session must take alone.",
        "Write one line for each cause, in this form, and no other line that starts with QUESTION:",
        "QUESTION: <question> | <document and ID> | <what can stop> | <best answer>",
        "Give the best answer that you can, so that the human can accept it. If nothing can stop",
        "the build, write no QUESTION line.",
    ]
)


@dataclass(frozen=True)
class SessionReport:
    """The end of one session: its state, its report lines, its tokens, model and seconds.

    The state is `finished`, `failed` or `timed out`. The lines are by the word before the colon,
    each one as its parts. Refused holds the paths of the changes that the guard refused. Text is
    the whole report of the last start, for a reader of a line of another form (DEC-164).
    """

    state: str
    lines: dict[str, list[tuple[str, ...]]]
    tokens: int
    model: str
    seconds: float
    refused: tuple[str, ...]
    text: str = ""


@dataclass(frozen=True)
class Job:
    """What each start of one session gets: its command, its folder, its prompt and its role.

    `settings` holds the variables that the session gets in addition to those of the runner.
    """

    command: tuple[str, ...]
    folder: Path
    prompt: str
    role: str
    settings: Mapping[str, str] = dataclass_field(default_factory=dict)


@contextlib.contextmanager
def settings(extra: Mapping[str, str]) -> Iterator[None]:
    """Give these variables to each session that the thread starts in the `with` block (DEC-130).

    The variables of the runner do not change, so another thread does not get them.
    """
    token = _SETTINGS.set(dict(extra))
    try:
        yield
    finally:
        _SETTINGS.reset(token)


@dataclass(frozen=True)
class Start:
    """One start of `claude`: its end, the text of its report, its tokens and its model.

    The cause is `usage-limit` or `outage` when the start ended for one of them, else "".
    """

    done: commands.Done
    text: str
    tokens: int
    model: str
    failed: bool
    cause: str


def result_of(output: str) -> dict[str, Any] | None:
    """Return the JSON object of type `result` that `claude` wrote last, or None."""
    for line in reversed(output.splitlines()):
        text = line.strip()
        if not text.startswith("{"):
            continue
        try:
            data = json.loads(text)
        except ValueError:  # a line of other text that starts with a brace
            continue
        if isinstance(data, dict) and data.get("type") == "result":
            return data
    return None


def last_line(text: str) -> str:
    """Return the last line of the text that is not empty, with no spaces at its ends."""
    return next((line.strip() for line in reversed(text.splitlines()) if line.strip()), "")


def cause_of(done: commands.Done, data: Mapping[str, Any], text: str) -> str:
    """Return `usage-limit` or `outage` if the start ended for one of them, else "".

    Section 2.7 of the design gives the JSON and the text of `claude` at the usage limit.
    """
    if done.timed_out or done.code == 0:
        return ""
    words = (text.strip(), last_line(text))
    limit = data.get("api_error") == LIMIT_ERROR or data.get("api_error_status") == LIMIT_STATUS
    if limit or any(line.startswith(USAGE_LIMIT) for line in words):
        return "usage-limit"
    if data.get("terminal_reason") == "api_error" or any(w.startswith(API_ERROR) for w in words):
        return "outage"
    return ""


def count(usage: object, keys: Sequence[str]) -> int:
    """Return the sum of the whole numbers of these keys in a usage object of `claude`."""
    if not isinstance(usage, dict):
        return 0
    values = (usage.get(key) for key in keys)
    return sum(value for value in values if isinstance(value, int) and value > 0)


def tokens_of(data: Mapping[str, Any]) -> int:
    """Return the tokens of a result: the sum of its `modelUsage` (with subagents), else `usage`."""
    models = data.get("modelUsage")
    if isinstance(models, dict) and models:
        return sum(count(model, MODEL_KEYS) for model in models.values())
    return count(data.get("usage"), USAGE_KEYS)


def model_of(data: Mapping[str, Any]) -> str:
    """Return the model that used the most tokens in a result, or "" when the result names none."""
    models = data.get("modelUsage")
    if not isinstance(models, dict) or not models:
        return ""
    return str(max(models, key=lambda name: count(models[name], MODEL_KEYS)))


def skill_denials(root: Path, role: str, folder: Path) -> list[str]:
    """Return the options that deny the project skills that the role does not get (DEC-050).

    A session loads each skill of `.claude/skills/` of its folder, so its command must deny the
    others, of the folder and of the root. With no such skill, the list is empty.
    """
    found = {
        path.parent.name
        for base in dict.fromkeys((folder, root))
        for path in (base / SKILLS).glob("*/SKILL.md")
    }
    denied = sorted(found - ROLE_SKILLS[role])
    if not denied:
        return []
    return ["--disallowedTools", ",".join(f"Skill({name})" for name in denied)]


def session_command(root: Path, role: str, milestone: Milestone | None, folder: Path) -> list[str]:
    """Return the command of one session of the role, in the folder (DEC-046, DEC-050).

    Raises:
        FileNotFoundError: If no program `claude` is on the PATH.
    """
    program = shutil.which("claude")
    if program is None:
        raise FileNotFoundError("The program claude is not on the PATH.")
    command = [program, "-p", "--permission-mode", "bypassPermissions"]
    command += ["--setting-sources", "project", "--strict-mcp-config", "--output-format", "json"]
    if (folder / MCP_CONFIG).is_file():
        command += ["--mcp-config", str(folder / MCP_CONFIG)]
    if milestone is not None and milestone.model:
        command += ["--model", milestone.model]
    if milestone is not None and milestone.effort:
        command += ["--effort", milestone.effort]
    if role == "build":
        command += ["--plugin-dir", str(root / PLUGIN)]
    return command + skill_denials(root, role, folder)


def feed(stream: IO[str] | None, text: str) -> None:
    """Write the text as UTF-8 to the standard input of a process, and close it.

    A process that ends before it reads all of the text closes the pipe: that is not a fault here,
    because the end of the process tells it.
    """
    if stream is None:
        return
    try:
        with contextlib.suppress(OSError):
            if isinstance(stream, io.TextIOWrapper):  # the bytes, with no change of a line end
                stream.buffer.write(text.encode("utf-8"))
            else:
                stream.write(text)
    finally:
        with contextlib.suppress(OSError):
            stream.close()


def _quoted(argument: str) -> str:
    """Return the argument for a Windows command line, in quotes if cmd.exe can change it.

    In quotes, a backslash before a quote and the backslashes at the end are doubled, so the
    program gets the argument as it is.
    """
    if argument and not any(sign in argument for sign in CMD_SIGNS):
        return subprocess.list2cmdline([argument])
    text = re.sub(r'(\\*)"', r'\1\1\\"', argument)
    text = re.sub(r"(\\+)$", r"\1\1", text)
    return f'"{text}"'


def _command_line(command: Sequence[str]) -> str | list[str]:
    """Return the command for Popen: on Windows, one text with each path of signs in quotes.

    On Windows, `cmd.exe` starts a `.cmd` program, such as `claude.cmd`. It splits an argument
    without quotes at `&` and removes its `^`, so a folder such as `R&D^1` must be in quotes.
    """
    if sys.platform == "win32":
        return " ".join(_quoted(argument) for argument in command)
    else:  # with this form, the type checker finds no unreachable line on each system
        return list(command)


def start_once(job: Job) -> Start:
    """Start `claude` one time with the prompt on its standard input, up to the time limit.

    The prompt goes through a pipe, in a thread: `cmd.exe`, which starts a `.cmd` program on
    Windows, gives its program no text of a file on its standard input.
    """
    began = time.monotonic()
    process = subprocess.Popen(
        _command_line(job.command),
        cwd=job.folder,
        env={**os.environ, **job.settings, "SHERPA_ROLE": job.role},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    threading.Thread(target=feed, args=(process.stdin, job.prompt), daemon=True).start()
    return start_of(commands.finish(process, TIME_LIMIT, began))


def start_of(done: commands.Done) -> Start:
    """Return the start that this end of `claude` gives: its report, tokens, model and cause."""
    data = result_of(done.output)
    found = data or {}
    text = str(found.get("result") or "") if data is not None else done.output
    failed = done.timed_out or done.code != 0 or found.get("is_error") is True
    cause = cause_of(done, found, text)
    return Start(done, text, tokens_of(found), model_of(found), failed, cause)


def starts_with_waits(root: Path, job: Job) -> list[Start]:
    """Start the session, and start it again after each wait for the usage limit or an outage.

    Each wait is a record `wait` with its cause, its reason and its seconds. After the last wait,
    the last start stays as it ended.
    """
    waits = list(WAITS)
    starts = [start_once(job)]
    while starts[-1].cause and waits:
        wait, last = waits.pop(0), starts[-1]
        reason = last_line(last.text) or f"claude ended with the exit code {last.done.code}"
        records.add(root, "wait", cause=last.cause, reason=reason, seconds=wait)
        time.sleep(wait)
        starts.append(start_once(job))
    return starts


def guarded_starts(root: Path, job: Job, number: int) -> tuple[list[Start], tuple[str, ...], float]:
    """Run the starts of a session, and then repair the files outside its role (GUARD-003).

    A shell command can go around the hook of the guard, so each file outside the role comes back
    as it was, and each new one is deleted. The repair reads the folder of the session, and the
    root only when it is that folder (DEC-059). Each such path gets a record `refused` of the
    milestone `number`. The repair and its records come also when the session ends with an error.

    Returns:
        The starts, the paths that the repair put back or deleted, and the seconds of the session.
    """
    before = guard.snapshot(job.folder, job.role)
    began = time.monotonic()
    try:
        starts = starts_with_waits(root, job)
        seconds = time.monotonic() - began
    finally:
        refused = tuple(guard.restore(job.folder, job.role, before))
        for path in refused:
            records.add(root, "refused", milestone=number, role=job.role, path=path)
    return starts, refused, seconds


def parts_of(text: str, size: int) -> tuple[str, ...] | None:
    """Return the parts of a report line, or None if it has fewer than its form or an empty one.

    Each part loses its spaces and its Markdown marks at its two ends. A line with more parts than
    its form keeps the rest in its last part.
    """
    parts = [part.strip(MARKS) for part in text.split("|")]
    if len(parts) < size or not all(parts):
        return None
    return (*parts[: size - 1], " | ".join(parts[size - 1 :]))


def report_lines(text: str) -> tuple[dict[str, list[tuple[str, ...]]], list[str]]:
    """Return the report lines of the text by their word, and the lines with too few parts."""
    lines: dict[str, list[tuple[str, ...]]] = {word: [] for word in FORMS}
    broken: list[str] = []
    for raw in text.splitlines():
        match = LINE.match(raw)
        if match is None:
            continue
        parts = parts_of(match[2], FORMS[match[1]])
        if parts is None:
            broken.append(raw.strip())
        else:
            lines[match[1]].append(parts)
    return lines, broken


def record_lines(
    root: Path, number: int, lines: Mapping[str, list[tuple[str, ...]]], broken: Sequence[str]
) -> None:
    """Add a record `decision` for each DECISION line, and a record `broken` for each bad line."""
    for decision, reason, cost in lines["DECISION"]:
        records.add(root, "decision", milestone=number, decision=decision, reason=reason, cost=cost)
    for text in broken:
        records.add(root, "broken", milestone=number, text=text)


def record_end(root: Path, number: int, role: str, report: SessionReport) -> None:
    """Add the record `session` of the end of the session."""
    records.add(
        root,
        "session",
        milestone=number,
        role=role,
        state=report.state,
        seconds=report.seconds,
        tokens=report.tokens,
        model=report.model,
    )


def _record_stop(root: Path, last: Start, seconds: float) -> None:
    """Add a record `stop` when the waits ended and the last start still has its cause (DEC-008)."""
    if last.cause:
        reason = last_line(last.text) or f"claude ended with the exit code {last.done.code}"
        records.add(root, "stop", cause=STOP_CAUSES[last.cause], reason=reason, seconds=seconds)


def state_of(start: Start) -> str:
    """Return the state of a session from its last start: finished, failed or timed out."""
    if start.done.timed_out:
        return "timed out"
    return "failed" if start.failed else "finished"


def report_of(
    starts: Sequence[Start],
    milestone: Milestone | None,
    seconds: float,
    lines: dict[str, list[tuple[str, ...]]],
) -> SessionReport:
    """Return the report of a session from its starts and the report lines of its last start."""
    last = starts[-1]
    tokens = sum(start.tokens for start in starts)
    model = next((s.model for s in reversed(starts) if s.model), "")
    if not model and milestone is not None:
        model = milestone.model
    return SessionReport(state_of(last), lines, tokens, model, seconds, (), last.text)


def full_prompt(prompt: str) -> str:
    """Return the prompt of the caller with the rules of a session of a run."""
    return "\n".join([prompt.rstrip(), *RULES]) + "\n"


def folder_of(root: Path, folder: Sequence[Path]) -> Path:
    """Return the folder of a session: the one that the caller gives, else the root.

    Raises:
        TypeError: If the caller gives more than one folder.
    """
    if len(folder) > 1:
        raise TypeError("run_session takes one folder at most.")
    return folder[0] if folder else root


def _full_paths(root: Path, folder: Sequence[Path]) -> tuple[Path, Path]:
    """Return the full paths of the root and of the folder of a session (DEC-053).

    The session runs in its folder, so a relative path of an option would name another file.

    Raises:
        ValueError: If the path of the root or of the folder holds a `%` (DEC-054): cmd.exe,
            which starts `claude.cmd`, changes `%NAME%` also in quotes, so the paths of the
            plugin and of the servers would reach `claude` changed.
    """
    root = root.resolve()
    where = folder_of(root, folder).resolve()
    for name, path in (("root", root), ("folder", where)):
        if "%" in str(path):
            raise ValueError(f"The path of the {name} {path} holds a %, which cmd.exe changes.")
    return root, where


def run_session(
    root: Path, role: str, prompt: str, milestone: Milestone | None, *folder: Path
) -> SessionReport:
    """Run one session of the role with the prompt, and record its end, its decisions and its waits.

    See `_run_session` for the arguments, the result and the faults.
    """
    return _run_session(root, role, prompt, milestone, *folder)[0]


def _run_session(
    root: Path, role: str, prompt: str, milestone: Milestone | None, *folder: Path
) -> tuple[SessionReport, list[str]]:
    """Run one session as `run_session` does, and also return its lines with too few parts.

    Args:
        root: The root of the project, which holds the log of the run and the plugin.
        role: A role of section 3.6 of the design. The session gets it in SHERPA_ROLE.
        prompt: The text of the caller. The session gets it with the rules of a run.
        milestone: The milestone of the session, or None. Its model and its effort go to claude.
        folder: The folder of the session, at most one (DEC-048). With none, the root.

    Returns:
        The report of the session, and the report lines that have too few parts.

    Raises:
        ValueError: If the role is not a role of the design, the path of the root holds a `%`, or
            the Tools table has a fault (DEC-019): the guard reads the files of the role there.
    """
    if role not in ROLES:
        raise ValueError(f"{role!r} is not a role of a session.")
    root, where = _full_paths(root, folder)
    command = tuple(session_command(root, role, milestone, where))
    job = Job(command, where, full_prompt(prompt), role, _SETTINGS.get() or {})
    number = milestone.id if milestone is not None else 0
    starts, refused, seconds = guarded_starts(root, job, number)
    lines, broken = report_lines(starts[-1].text)
    report = replace(report_of(starts, milestone, seconds, lines), refused=refused)
    record_lines(root, number, lines, broken)
    record_end(root, number, role, report)
    if role not in NO_STOP_ROLES:
        _record_stop(root, starts[-1], seconds)
    return report, broken


def _is_question(text: str) -> bool:
    """Return True if the report line is a QUESTION line."""
    match = LINE.match(text)
    return match is not None and match[1] == "QUESTION"


def ask_questions(root: Path) -> list[str]:
    """Start a fresh session of the role `questions`, and return its QUESTION lines (GATE-001).

    The session reads the spec, the design and the plan, and changes no file. Each line has the
    word `QUESTION:` and its four parts, joined with ` | `. A session that gives no question gives
    an empty list (DEC-067).

    Args:
        root: The root of the project.

    Returns:
        The QUESTION lines of the report, in order, and no other text.

    Raises:
        RuntimeError: If the session does not end as `finished`: its silence is no proof that
            nothing can stop the run. Also if a QUESTION line has too few parts: the session
            did ask, so the gate is not whole, and the gate must run again. The message holds
            each such line in full.
    """
    report, broken = _run_session(root, "questions", QUESTIONS_PROMPT, None)
    if report.state != "finished":
        raise RuntimeError(f"The session of the question gate ended as {report.state}.")
    bad = [text.strip() for text in broken if _is_question(text)]
    if bad:
        raise RuntimeError(
            f"The session of the question gate gave {len(bad)} QUESTION line(s) with too few "
            "parts, so a question is lost and the gate must run again:\n" + "\n".join(bad)
        )
    return [f"QUESTION: {' | '.join(parts)}" for parts in report.lines["QUESTION"]]
