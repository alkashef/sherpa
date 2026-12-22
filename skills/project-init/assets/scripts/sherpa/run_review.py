"""The run review: the causes of the stops and the blocks of a run (LEARN-001 to LEARN-005).

After the run report, one fresh session of the role `run-review` gets the records of the run, each
with the number of its line in `run.jsonl`, and the cause keys of `measures.CAUSE_KEYS` (DEC-123,
DEC-124, DEC-163). The session changes no file. It answers one `CAUSE` line for each cause. The
script, not the model, reads these lines and writes one line for each key into the section "Causes
from the runs" of `docs/unapproved-ideas.md` (DEC-125), and commits that file alone (DEC-165), so
the proofs of the run still count for the release. A cause with the count 1 proposes no change,
and from the count 2 its line proposes one change (LEARN-002, LEARN-003). The review changes no
spec, no design and no plan (LEARN-004). A session that fails is a record `fault` with the source
`run-review`, not a stop (LEARN-005, DEC-126).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Final

import check

from sherpa import records, repository, run_report, sessions
from sherpa.measures import CAUSE_KEYS

ROLE: Final = "run-review"  # the role of the session, and the source of its fault (DEC-126)
IDEAS: Final = Path("docs") / "unapproved-ideas.md"
SECTION: Final = "Causes from the runs"
OTHER: Final = CAUSE_KEYS[-1]  # the key of a cause whose key is not in the list (DEC-123)
NONE: Final = "none"
NO_CHANGE: Final = "none yet"  # the change of a line with the count 1 (LEARN-002, EX-083)
# The change of a line from the count 2 when no cause named one (DEC-163(5)).
SPEC_CHANGE: Final = "a requirement for the spec that prevents this cause"
REPEATED: Final = 2  # from this count, a line proposes one change (LEARN-003)
CAUSE_PARTS: Final = 4  # the parts after the word CAUSE: key, records, cause, prevented by
# A CAUSE line: the word, then `|` or `:`, then the parts. Marks such as `- ` or `**` can come
# before the word and after it (as DEC-053 says for the other lines of a report).
CAUSE_LINE: Final = re.compile(r"^\W*CAUSE[\s*`]*[|:](.*)$")
HEADING: Final = re.compile(rf"^(#+)[ \t]+{re.escape(SECTION)}[ \t]*$")
ANY_HEADING: Final = re.compile(r"^(#+)[ \t]")
KEY_LINE: Final = re.compile(r"^- ([\w-]+) \(count (\d+)\)")
# The rest of a line of the cause list after its count, in the form of DEC-125 and DEC-163(4).
REST: Final = re.compile(
    r"^: last case (?P<day>[^,]*), runs (?P<runs>.*?)\. (?P<text>.*)\. "
    r"Prevented by: (?P<prevented>.*)\. Change: .*$"
)
RUN_PART: Final = re.compile(r"([^\s,()]+)(?: \(records ([^)]*)\))?")
# The meaning of each key in the prompt. A key with no meaning here gets none.
MEANINGS: Final = {
    "usage-limit": "the usage limit of the AI service ended a session, after each wait",
    "session-failed": "an outage of the AI service ended a session, after each wait",
    "unexpected-error": "an error that nobody expected stopped a step of the runner",
    "review-block": "the last review found a fault after the gate of a milestone passed",
    "repair-made-fault": "the last review found a fault that a repair of the same milestone made",
    "missing-test": "a test that an approval named is missing",
    "other": "each other cause",
}


@dataclass(frozen=True)
class Cause:
    """One cause of a `CAUSE` line (DEC-123, DEC-163(5)).

    It has its key, the numbers of its records, its text, and the requirement or the check that
    should prevent it, or `none`.
    """

    key: str
    records: tuple[int, ...]
    text: str
    prevented_by: str


@dataclass
class Entry:
    """One line of the cause list: one key, its count, and the facts of its cases (DEC-125)."""

    key: str
    count: int = 0
    day: str = ""
    runs: dict[str, list[int]] = field(default_factory=dict)
    text: str = ""
    prevented: str = NONE


# --- the CAUSE lines -----------------------------------------------------------------------------


def _numbers(text: str) -> tuple[int, ...] | None:
    """Return the record numbers of a part split at `,`, or None if one is not a whole number."""
    found = [part.strip(sessions.MARKS) for part in text.split(",")]
    if not found or not all(part.isascii() and part.isdigit() for part in found):
        return None
    return tuple(int(part) for part in found)


def cause_of(line: str) -> Cause | None:
    """Return the cause of one report line, or None when it is no complete CAUSE line.

    A line with more parts than its form keeps the rest, with ` | `, in its last part.
    """
    match = CAUSE_LINE.match(line.strip())
    if match is None:
        return None
    parts = sessions.parts_of(match[1], CAUSE_PARTS)
    numbers = _numbers(parts[1]) if parts is not None else None
    if parts is None or numbers is None:
        return None
    return Cause(key=parts[0], records=numbers, text=parts[2], prevented_by=parts[3])


def causes_of(report: str) -> list[Cause]:
    """Return the cause of each complete CAUSE line of the report, in order (DEC-163(2))."""
    return [cause for line in report.splitlines() if (cause := cause_of(line)) is not None]


def broken_lines(report: str) -> list[str]:
    """Return each line that starts with the word CAUSE and is no complete CAUSE line."""
    lines = (line.strip() for line in report.splitlines())
    return [line for line in lines if CAUSE_LINE.match(line) and cause_of(line) is None]


# --- the cause list ------------------------------------------------------------------------------


def key_of(key: str) -> str:
    """Return the key of the list for the key of a cause: a key that is not in it is `other`."""
    name = key.strip().lower()
    return name if name in CAUSE_KEYS else OTHER


def _sentence(text: str) -> str:
    """Return the text with no spaces and no full stops at its end."""
    return text.strip().rstrip(".").strip()


def _is_none(text: str) -> bool:
    """Tell if a part names no requirement and no check."""
    return _sentence(text).lower() in {"", NONE}


def _runs_of(text: str) -> dict[str, list[int]]:
    """Return the runs of a line with the numbers of their records, in their order."""
    runs: dict[str, list[int]] = {}
    for match in RUN_PART.finditer(text):
        numbers = _numbers(match[2]) if match[2] else ()
        runs.setdefault(match[1], []).extend(numbers or ())
    return runs


def entry_of(line: str) -> Entry | None:
    """Return the entry of one line of the cause list, or None for another line.

    A line whose rest does not have the form of DEC-125 keeps only its key and its count.
    """
    start = KEY_LINE.match(line)
    if start is None:
        return None
    entry = Entry(key=start[1], count=int(start[2]))
    rest = REST.match(line[start.end() :].rstrip("\r\n"))
    if rest is not None:
        entry.day, entry.text = rest["day"].strip(), _sentence(rest["text"])
        entry.runs = _runs_of(rest["runs"])
        entry.prevented = _sentence(rest["prevented"]) or NONE
    return entry


def merged(entry: Entry, found: Sequence[Cause], run: str, day: str) -> Entry:
    """Add the causes of one key of one review to its entry (DEC-163(3) to (5)).

    Each cause raises the count by one. The text stays the text of the first cause of the key, and
    the requirement that should prevent it is the newest one that is not `none`.
    """
    entry.count += len(found)
    entry.day = day
    numbers = entry.runs.setdefault(run, [])
    numbers.extend(number for cause in found for number in cause.records)
    entry.runs[run] = sorted(set(numbers))
    entry.text = entry.text or _sentence(found[0].text)
    named = [cause.prevented_by for cause in found if not _is_none(cause.prevented_by)]
    if named:
        entry.prevented = _sentence(named[-1])
    return entry


def change_of(entry: Entry) -> str:
    """Return the change that a line proposes: none at the count 1, else one (LEARN-002, 003)."""
    if entry.count < REPEATED:
        return NO_CHANGE
    return SPEC_CHANGE if _is_none(entry.prevented) else entry.prevented


def line_of(entry: Entry) -> str:
    """Return the text of one line of the cause list, with no line end (DEC-125, DEC-163(4))."""
    runs = ", ".join(
        f"{run} (records {', '.join(map(str, numbers))})" if numbers else run
        for run, numbers in entry.runs.items()
    )
    return (
        f"- {entry.key} (count {entry.count}): last case {entry.day}, runs {runs}. {entry.text}. "
        f"Prevented by: {entry.prevented or NONE}. Change: {change_of(entry)}."
    )


def by_key(found: Sequence[Cause]) -> dict[str, list[Cause]]:
    """Return the causes by their key of the list, in the order of the first cause of each key."""
    grouped: dict[str, list[Cause]] = {}
    for cause in found:
        grouped.setdefault(key_of(cause.key), []).append(cause)
    return grouped


def _ending(line: str, end: str) -> str:
    """Return the line end of a line, or the line end of the file for a last line with none."""
    return line[len(line.rstrip("\r\n")) :] or end


def section_of(lines: list[str]) -> tuple[int, int] | None:
    """Return the index of the heading of the cause list and the index after its section."""
    for place, line in enumerate(lines):
        heading = HEADING.match(line.rstrip("\r\n"))
        if heading is None:
            continue
        for after in range(place + 1, len(lines)):
            other = ANY_HEADING.match(lines[after])
            if other is not None and len(other[1]) <= len(heading[1]):
                return place, after
        return place, len(lines)
    return None


def _with_section(lines: list[str], end: str) -> tuple[int, int]:
    """Add an empty section of the cause list at the end of the lines, and give its place."""
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines[-1] += end
    if lines:
        lines.append(end)
    lines.extend([f"## {SECTION}{end}", end])
    return len(lines) - 2, len(lines)


def _insert(lines: list[str], place: tuple[int, int], new: list[str], end: str) -> None:
    """Put the new lines at the end of the section, after its last line that is not blank."""
    heading, after = place
    last = max(i for i in range(heading, after) if lines[i].strip())
    if not lines[last].endswith(("\n", "\r")):
        lines[last] += end
    gap = [] if KEY_LINE.match(lines[last]) else [end]
    lines[last + 1 : last + 1] = [*gap, *new]


def known_lines(lines: Sequence[str], place: tuple[int, int]) -> dict[str, int]:
    """Return the index of the first line of each key in the section of the cause list."""
    known: dict[str, int] = {}
    for index in range(place[0] + 1, place[1]):
        entry = entry_of(lines[index])
        if entry is not None:
            known.setdefault(entry.key, index)
    return known


def updated(text: str, found: Sequence[Cause], run: str, day: str) -> str:
    """Return the text of the ideas file with the causes in its cause list.

    The line of a key that the list has changes in its place, and a new key gets a new line at the
    end of the section. With no section, the file gets one at its end. Each other line stays.
    """
    end = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    place = section_of(lines) or _with_section(lines, end)
    known = known_lines(lines, place)
    new: list[str] = []
    for key, causes in by_key(found).items():
        if key in known:
            index = known[key]
            entry = entry_of(lines[index]) or Entry(key)
            lines[index] = line_of(merged(entry, causes, run, day)) + _ending(lines[index], end)
        else:
            new.append(line_of(merged(Entry(key), causes, run, day)) + end)
    if new:
        _insert(lines, place, new, end)
    return "".join(lines)


def add_causes(root: Path, found: Sequence[Cause], run: str, day: str) -> None:
    """Count the causes of one review of the run `run` in the cause list of the project.

    Args:
        root: The root of the project, which holds `docs/unapproved-ideas.md`.
        found: The causes of the CAUSE lines of the review.
        run: The ID of the run that the review read.
        day: The day of the review, as `YYYY-MM-DD`: the last case of each key that it counts.
    """
    if not found:
        return
    path = root / IDEAS
    text = path.read_bytes().decode("utf-8") if path.is_file() else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(updated(text, found, run, day).encode("utf-8"))


def reviewed(root: Path, run: str) -> bool:
    """Tell if a line of the cause list names the run `run`: its causes are counted (DEC-165)."""
    path = root / IDEAS
    if not path.is_file():
        return False
    lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    place = section_of(lines)
    if place is None:
        return False
    entries = (entry_of(lines[index]) for index in range(place[0] + 1, place[1]))
    return any(entry is not None and run in entry.runs for entry in entries)


def _commit(root: Path, run: str) -> str:
    """Commit the cause list alone, and give "" or why git did not commit it (DEC-125, DEC-165).

    Git keeps the counts, and the next run starts on a clean tree.
    """
    path = IDEAS.as_posix()
    try:
        check.git(root, "add", "--", path)
        check.git(root, "commit", "--quiet", "-m", f"Run review of {run}", "--", path)
    except check.CheckError as error:
        reason = " ".join(str(error).split())
        return f"git did not commit {path} after the run review of {run}: {reason} Commit it."
    return ""


def _off_version(root: Path, run: str, found: Sequence[Cause]) -> str:
    """Give why the review does not write its causes on a branch of a milestone, or "" (DEC-167).

    A commit on `milestone/M<n>` is lost with that branch, so the cause list does not change there.
    The text keeps each cause, so the causes are not lost with no word.
    """
    done = check.run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", codes=(0, 1))
    branch = done.stdout.decode("utf-8", errors="replace").strip()
    if not branch.startswith(repository.MILESTONE_PREFIX):
        return ""
    causes = "; ".join(f"{cause.key} ({cause.text})" for cause in found)
    return (
        f"The root is on {branch}, not on the branch of the version, so the run review of {run} "
        f"did not write its causes into {IDEAS.as_posix()}: {causes}. Run --review-run {run} on "
        "the branch of the version."
    )


# --- the session ---------------------------------------------------------------------------------


def numbered_records(root: Path, run: str) -> list[tuple[int, str]]:
    """Return each record of the run with the number of its line in `run.jsonl`, from 1.

    The text of a record is its line as the log holds it (DEC-163(1)).
    """
    path = root / records.LOG
    if not path.is_file():
        return []
    found: list[tuple[int, str]] = []
    for number, raw in enumerate(path.read_bytes().split(records.END), 1):
        record = records.record_of(raw) if raw.strip() else None
        if record is not None and record.get("run") == run:
            found.append((number, raw.decode("utf-8").strip()))
    return found


def prompt_of(run: str, numbered: Sequence[tuple[int, str]]) -> str:
    """Return the prompt of the session: the task, the keys, the form, and the numbered records."""
    keys = [f"- {key}: {MEANINGS.get(key, key)}" for key in CAUSE_KEYS]
    lines = [f"{number}: {text}" for number, text in numbered]
    return "\n".join(
        [
            f"You are the run review of the run {run}. You did not run it. Change no file.",
            "Below are the records of the run from .claude/logs/run.jsonl, one on each line, with",
            "the number of its line first. Find each cause of a stop (a record `stop`) and of a",
            "block by the last review (a record `fault` of a review). A fault in the code is not a",
            "cause: a fix milestone repairs it. Give each cause one key of this list:",
            *keys,
            "Write one line for each cause in this form, and no other line that starts with CAUSE:",
            "CAUSE | <key> | <record numbers, split by commas> | <the cause in one sentence> | "
            "<the requirement for the spec or the check for a tool that should prevent it, in one "
            "sentence, or none>",
            "If the run has no stop and no block, write no CAUSE line.",
            "",
            "The records of the run:",
            *lines,
        ]
    )


def has_cause(root: Path, run: str) -> bool:
    """Tell if the run has a record of a cause: a stop, or a fault of a review (DEC-165).

    A fault in the code, such as a fault of the checks, is not a cause: a fix milestone repairs it.
    """
    return any(
        record.get("kind") == "stop"
        or (record.get("kind") == "fault" and record.get("source") in run_report.FINDING_SOURCES)
        for record in records.read(root, run=run)
    )


def record_failure(root: Path, text: str) -> None:
    """Add the record `fault` of a run review that failed: a fact of the log, not a stop."""
    records.add(
        root,
        "fault",
        fault="tool",
        text=text,
        source=ROLE,
        requirement="",
        module="",
        stays=False,
    )


def _failure(root: Path, run: str, report: sessions.SessionReport, found: Sequence[Cause]) -> str:
    """Return why a finished or failed session gives no cause to count, or "" when it gives one."""
    if report.state != "finished":
        return f"The session of the run review of {run} ended as {report.state}."
    if not found and has_cause(root, run):
        return f"The session of the run review of {run} gave no valid CAUSE line."
    return ""


def _own_causes(root: Path, found: Sequence[Cause], run: str, numbers: set[int]) -> list[Cause]:
    """Keep in each cause only the numbers of the records of the run (EX-082, DEC-165).

    Each cause with a number of another record gives a record `broken`. A cause with no number of
    the run is no cause.
    """
    kept: list[Cause] = []
    for cause in found:
        own = tuple(number for number in cause.records if number in numbers)
        other = [str(number) for number in cause.records if number not in numbers]
        if other:
            text = f"CAUSE {cause.key}: the records {', '.join(other)} are not records of {run}."
            records.add(root, "broken", milestone=0, text=text)
        if own:
            kept.append(replace(cause, records=own))
    return kept


def run_review(root: Path, run: str) -> bool:
    """Start the session of the run review of the run `run`, and count its causes (LEARN-001).

    Each CAUSE line with too few parts, or with a number that is not a record of the run, gives a
    record `broken`. A session that does not finish, or that gives no valid CAUSE line for a run
    with a stop or a fault of a review, gives one record `fault` with the source `run-review` and
    changes no file (LEARN-005, DEC-126). It is not started again. The cause list that changes is
    committed alone; when git refuses the commit, or the root is on a branch of a milestone, where
    a commit is lost (DEC-167), the review writes nothing and gives that record `fault` too. A run
    with no stop and no fault of a review has no cause: its review writes nothing (DEC-165(4)).

    Returns:
        True when the causes are in the cause list, and False when the review failed.
    """
    numbered = numbered_records(root, run)
    report = sessions.run_session(root, ROLE, prompt_of(run, numbered), None)
    for text in broken_lines(report.text):
        records.add(root, "broken", milestone=0, text=text)
    found = _own_causes(root, causes_of(report.text), run, {number for number, _ in numbered})
    if not has_cause(root, run):
        found = []  # a run with no stop and no block has no cause: its review writes nothing
    failure = _failure(root, run, report, found)
    if not failure and found:
        failure = _off_version(root, run, found)
    if not failure and found:
        add_causes(root, found, run, date.today().isoformat())
        failure = _commit(root, run)
    if failure:
        record_failure(root, failure)
        return False
    return True
