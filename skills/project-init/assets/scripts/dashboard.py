"""Show the state of the project in the browser: the stages of the version and its reviews.

Standard library only. The script reads the files and git, and holds no fact of its own: each fact
comes from its owner. It writes two files, which git ignores: `dashboard.html` at the project root
(the page), and `.claude/dashboard.json` (the port and the process of the server).

The page is light. It has a left panel that folds: the project, the time of the last read,
Refresh, the stages of the current version, the link Older versions, and the files
docs/spec.md, docs/design.md, docs/plan.md and docs/unapproved-ideas.md, which open in a new
browser tab. A stage opens in the main window. The stage of the user is the first true row of:

1. Version: section 1 of docs/spec.md is not filled in, or a release has its name.
2. Spec draft: the spec has no approval, and has an open question or no functional requirement.
3. UI design: UI design is `yes`, and docs/reference/ui/ui.md does not exist.
4. Spec review: the spec has no approval. An approval is the hash of the document in
   docs/approvals.json, and a changed character ends it (APPR-001).
5. Design: the design has an open question, or its last change is older than that of the spec.
6. Plan: the plan has no milestone row, and git has no milestone commit after the last release tag.
7. Design review: the design has no approval (its hash is not the approved one) or a decision is
   `Proposed`, unless a build is in progress (a milestone row and a new milestone commit). A
   decision that a milestone adds waits for the end of the build (APPR-002).
8. Run report: the last run ended, and a human test needs a human (REP-001).
9. Build: the plan has a milestone row.
10. Release: git has milestone commits after the last release tag.
11. Plan: none of the rows above.

The order is the order of the step of `/sherpa`: version, spec, screens, spec approval, design,
plan, design approval, run, run report, release.

An app that is command-line only (UI design `no`) has no UI design stage. Each page opens with a
second panel that folds and lists its parts, and shows one part at a time. The reviews copy the
text of the spec and the design, and change none. Each review has one button, Approve, only when
its document has no problem (APPR-004). The button sends a POST with the token of the page, and the
server refuses any other POST with 403 (APPR-003). The approval of the design also approves the
change of the spec since its approval, which the page of the design shows (APPR-002):

- Spec review: the version, each user scenario (a title and its lines, no ID), the functional
  requirements, the non-functional requirements, and the UI screens.
- Design review: the libraries, the directory structure, the components, the data model, the UI
  screens and the external services (the last three only when the project has them).

Each other page names an ID with its kind and its file, such as "requirement PAY-001 in spec.md".
The Build page also shows the table of docs/bugs.md: the known bugs, such as a timed test that
failed.
The dashboard has the pages of the spec, the design, the plan, the build, the run report and the
release, and the older versions. It has no code map, no trace, no budget of the checks and no part
with the principles. The Build page starts with the live table of the milestones (DASH-002,
DEC-097): one row for each milestone of the last run in `.claude/logs/run.jsonl`, with its state
and its time. Refresh reads the log again.

The run report (REP-001, REP-002, DEC-149) shows the last run: its stops, the milestones that stay,
the questions, the decisions, the findings that stay, the human tests and the checks of the version
and the release. It reads only `.claude/logs/run.jsonl` and the plan. Each human test that needs a
human has the buttons Pass and Fail. A button sends a POST with the token of the page, the number
of its test and the checksum of the package that the page showed. The answer is a record `human`
with that checksum. An answer Fail also adds one fix milestone to the plan and commits the plan.

The page Measures (MEAS-001, MEAS-002, DEC-156) is linked in the panel, not in the list of stages.
It has one row for each measure of point 41 with its group, its target, its value in the last run
and its trend, and one row for each cause of a stop with its count. A cause with a count of two or
more has the mark "change to Sherpa". A measure with no data shows "no value", and not 0.

Run:
    python scripts/dashboard.py [--port N] [--no-browser]   # serves the page on 127.0.0.1
    python scripts/dashboard.py --background   # starts the server alone, and prints its address
    python scripts/dashboard.py --out FILE   # saves the page to FILE, and serves nothing
With no --port, the page is on port 8765, or on a free port when another program holds 8765.
Refresh asks the server to read the files again, write dashboard.html again, and put the new
content in place. With no server, the page says how to start it. The browser draws the Markdown and
the Mermaid diagrams with pinned scripts from a CDN, which it checks by their hash. With no
network, it shows the text as it is.
"""

import argparse
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

import spec_coverage

from sherpa import documents, guard, lanes, measures, records, run_report

ROOT = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
PAGE_FILE = "dashboard.html"
STATE_FILE = Path(".claude") / "dashboard.json"
START_SECONDS = 15  # how long --background waits for the server
DOC_FILES = ("docs/spec.md", "docs/design.md", "docs/plan.md", "docs/unapproved-ideas.md")
UI_DIR = "docs/reference/ui"
UI_INDEX = f"{UI_DIR}/ui.md"
SCREEN_NAME = re.compile(r"[A-Za-z0-9_-]+\.html")
MARKED = (
    "https://unpkg.com/marked@18.3.0/lib/marked.umd.js",
    "sha384-hH4NOxDIQY57RnVrD2fqqLH/RL4DK2iPPnw/nHh2KuepyxA6z62hUUPNnuXf6AMX",
)
MERMAID = (
    "https://unpkg.com/mermaid@12.4.0/dist/mermaid.min.js",
    "sha384-n1jHfucCtiftsu9hl/KCcarRUTI3jLj33rYUj5vXdu3PkUfNVZh6p9TcXnwiHLv/",
)
ANY_ID = re.compile(r"\b(?:[A-Z][A-Z0-9]*-\d{3,}|M\d+)\b")
KIND_AND_ID = re.compile(
    r"\b(?:(?:requirement|design decision|acceptance example|scenario|milestone)\s+)?"
    rf"({ANY_ID.pattern})"
)
PLAN_ROW = re.compile(r"^\|\s*\*\*M(\d+)\*\*\s*([^|]*)\|")
MILESTONE_COMMIT = re.compile(r"^M(\d+): (?!blocked$|partial work$|review repairs$|test repairs$)")
RELEASE_TAG_GLOB = "v[0-9][0-9][0-9][0-9].[0-9][0-9].[0-9][0-9]*"
FENCE = "```"
# The token of the server (APPR-003, DEC-037): made at its start, held by each page it sends, and
# needed in the header of each POST. Another page or program does not know it.
TOKEN = secrets.token_urlsafe(24)
TOKEN_HEADER = "X-Sherpa-Token"  # noqa: S105 (the name of a header, not a secret)
HASH_HEADER = "X-Sherpa-Hash"
TEST_HEADER = "X-Sherpa-Test"
PACKAGE_HEADER = "X-Sherpa-Package"
HUMAN_PATH = re.compile(r"^/human/(pass|fail)$")
HUMAN_LOCK = threading.Lock()  # one answer at a time: a failed answer commits the plan
ANSWERS = {"pass": run_report.PASSED, "fail": run_report.FAILED}
SPEC_HASH_HEADER = "X-Sherpa-Spec-Hash"
APPROVE_PATH = re.compile(r"^/approve/(spec|design)$")
APPROVAL_LOCK = threading.Lock()  # one approval at a time: each one commits
ENTRY = re.compile(r"^- \*\*(Name|UI design|In scope|Out of scope):\*\*\s*(.*?)\s*$")
SUB_ITEM = re.compile(r"^\s+- (.*?)\s*$")
SCENARIO = re.compile(r"^###\s+(.*?)\s*$")
SCENARIO_LINE = re.compile(r"^- (.*?)\s*$")
BLOCKED_ENTRY = "- **Blocked:**"
KINDS = {"EX": "acceptance example", "DEC": "design decision"}
FILES = {"EX": "spec.md", "DEC": "design.md"}

FOLD = "M10 3.5L5.5 8l4.5 4.5"  # the icons: a chevron to the left; turned when folded
CHECK = "M3 8.5l3 3 7-7"
PERSON = (
    "M8 2.2a2.8 2.8 0 1 1 0 5.6a2.8 2.8 0 1 1 0-5.6M2.5 14.5c.6-3 2.7-4.6 5.5-4.6s4.9 1.6 5.5 4.6"
)
OPENS = "M9 3h4v4M13 3L7 9M11 10v3H3V5h3"  # a file opens in a new tab
GO = "M6 3.5L10.5 8 6 12.5"

# The mark of Sherpa: a faceted mountain. Each facet is a class (g, i, p or w) and its points.
LOGO_FACETS = (
    ("g", "10,120 40,82 56,94 56,120"),
    ("i", "56,94 84,50 70,100"),
    ("p", "56,94 70,100 92,120 56,120"),
    ("g", "84,50 98,64 112,92 70,100"),
    ("i", "70,100 112,92 92,120"),
    ("p", "98,64 130,12 122,50 112,92"),
    ("g", "130,12 160,54 146,70 122,50"),
    ("w", "122,50 146,70 128,120 112,92"),
    ("i", "112,92 128,120 92,120"),
    ("i", "160,54 188,40 172,84 146,70"),
    ("g", "146,70 172,84 166,120 128,120"),
    ("p", "188,40 232,120 204,120 172,84"),
    ("w", "172,84 204,120 166,120"),
)
LOGO = (
    "<svg class='logo' viewBox='0 0 244 152' aria-hidden='true'><g>"
    + "".join(f"<polygon class='{kind}' points='{points}'/>" for kind, points in LOGO_FACETS)
    + "<path class='base' d='M2 120H242M30 131H88M100 131H214M64 142H132M144 142H184'/></g></svg>"
)

type Row = dict[str, str]  # the cells of a table row, by the header of each column
type Part = tuple[str, str, str]  # a part of a page: its key, its label, and its HTML


@dataclass(frozen=True)
class Stage:
    """One stage of a version: its key in the page, its label, and whether the user reviews it."""

    key: str
    label: str
    review: bool


STAGES = (
    Stage("version", "Version", review=False),
    Stage("spec", "Spec draft", review=False),
    Stage("ui", "UI design", review=False),
    Stage("spec-review", "Spec review", review=True),
    Stage("design", "Design", review=False),
    Stage("plan", "Plan", review=False),
    Stage("design-review", "Design review", review=True),
    Stage("build", "Build", review=False),
    Stage("report", "Run report", review=False),
    Stage("release", "Release", review=False),
)


@dataclass(frozen=True)
class Version:
    """The version block, section 1 of the spec. A placeholder such as `<yes or no>` is empty."""

    name: str = ""
    ui_design: str = ""
    in_scope: tuple[str, ...] = ()
    out_of_scope: tuple[str, ...] = ()

    @property
    def filled(self) -> bool:
        """Return True when the block has a name, UI design `yes` or `no`, and a scope."""
        return bool(self.name and self.ui_design in ("yes", "no") and self.in_scope)


@dataclass(frozen=True)
class Facts:
    """What the stage rules read: one fact from each owner."""

    version: Version
    approved: bool
    requirements: int
    open_questions: int
    ui_index: bool
    design_questions: int
    design_older: bool
    proposed: int
    milestone_rows: int
    new_commits: int
    released: bool
    design_approved: bool = True
    run_ended: bool = False  # the last record `run` of the log has the event `end`
    human_open: int = 0  # the human tests that need a human now (REP-001)


@dataclass(frozen=True)
class Scenario:
    """A user scenario of docs/spec.md: the title of its heading and the lines under it."""

    title: str
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Spec:
    """The parts of docs/spec.md that the page shows."""

    approved: bool
    version: Version
    scenarios: tuple[Scenario, ...]
    functional: tuple[Row, ...]
    non_functional: tuple[Row, ...]
    open_questions: tuple[str, ...]
    sha256: str  # the hash of the text that these parts come from (DEC-039)


@dataclass(frozen=True)
class Design:
    """The parts of docs/design.md that the page shows."""

    sha256: str  # the hash of the text that these parts come from (DEC-039)
    decisions: tuple[Row, ...]
    questions: tuple[str, ...]
    folders: tuple[list[str], list[list[str]]]
    libraries: tuple[list[str], list[list[str]]]
    services: tuple[list[str], list[list[str]]]
    components: list[str]
    data_model: list[str]


def named(identifier: str) -> str:
    """Return an ID with its kind and its file, such as "requirement PAY-001 in spec.md"."""
    if re.fullmatch(r"M\d+", identifier):
        return f"milestone {identifier} in plan.md"
    prefix = identifier.split("-")[0]
    return f"{KINDS.get(prefix, 'requirement')} {identifier} in {FILES.get(prefix, 'spec.md')}"


def with_names(text: str) -> str:
    """Return a text in which each ID is named with its kind and its file.

    A kind that the text already writes before the ID, such as "milestone M1", is not repeated.
    """
    return KIND_AND_ID.sub(lambda match: named(match[1]), text)


def read(relative: str) -> list[str]:
    """Return the lines of a project file, or no line when it does not exist."""
    path = ROOT / relative
    return path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []


def _read_with_hash(document: str) -> tuple[list[str], str]:
    """Read `docs/<document>.md` one time, and return its lines and the hash of that same text.

    The button of a review carries this hash (DEC-039), so the text that the page shows and the
    hash that the button sends come from one read. A missing file gives no line and no hash.
    """
    try:
        text = documents.normalized_text(ROOT, document)
    except FileNotFoundError:
        return [], ""
    return text.splitlines(), documents.digest(text)


def _approved_as_read(document: str, sha256: str) -> bool:
    """Say if the approved hash is the hash of the text that the page read and of the text now.

    A text that changed after the page read it shows the button, not the note: its hash is the
    shown one, so a press gets 409 (APPR-001, DEC-044).
    """
    row = documents.read_approvals(ROOT).get(document)
    return (
        bool(sha256)
        and row is not None
        and row.get("sha256") == sha256
        and documents.is_approved(ROOT, document)
    )


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command in the project and return its result."""
    program = shutil.which(command[0]) or command[0]
    return subprocess.run(
        [program, *command[1:]],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


# --- Markdown ------------------------------------------------------------------------------------


def section_of(lines: list[str], title: str) -> list[str]:
    """Return the lines under the first heading with this title (`documents.section`)."""
    return [lines[index] for index in documents.section(lines, title)]


def first_table(lines: list[str], title: str) -> tuple[list[str], list[list[str]]]:
    """Return the header and the rows of the table below the heading (`documents.find`)."""
    found = documents.find(lines, title)
    return found.header, [row for _, row in found.rows]


def table_rows(lines: list[str], title: str) -> list[Row]:
    """Return each row of the table below the heading, by the header of each column."""
    header, rows = first_table(lines, title)
    return [dict(zip(header, row, strict=True)) for row in rows]


def blocks_from_first(lines: list[str]) -> list[str]:
    """Return the lines from the first code block (the diagram) to the end, or none without one.

    The lines above the diagram tell the AI what to write, so the review leaves them out.
    """
    start = next((i for i, line in enumerate(lines) if line.lstrip().startswith(FENCE)), None)
    return [] if start is None else lines[start:]


def cleaned(value: str) -> str:
    """Return a value of the version block without its backticks, or '' for a placeholder."""
    value = value.strip().strip("`").strip()
    return "" if value.startswith("<") and value.endswith(">") else value


# --- the spec and the design ---------------------------------------------------------------------


def read_version(lines: list[str]) -> Version:
    """Read the version block: Name, UI design, In scope and Out of scope."""
    values: dict[str, str] = {}
    lists: dict[str, list[str]] = {"In scope": [], "Out of scope": []}
    current = ""
    for line in section_of(lines, "Version"):
        entry = ENTRY.match(line)
        item = SUB_ITEM.match(line)
        if entry:
            current = entry[1]
            values[current] = cleaned(entry[2])
        elif item and current in lists and cleaned(item[1]):
            lists[current].append(cleaned(item[1]))
    return Version(
        values.get("Name", ""),
        values.get("UI design", "").lower(),
        tuple(lists["In scope"]),
        tuple(lists["Out of scope"]),
    )


def _read_scenarios(lines: list[str]) -> tuple[Scenario, ...]:
    """Read the scenarios of the section User scenarios: a `###` title, then its bullet lines."""
    found: list[tuple[str, list[str]]] = []
    for line in section_of(lines, "User scenarios"):
        heading, entry = SCENARIO.match(line), SCENARIO_LINE.match(line)
        if heading:
            found.append((heading[1], []))
        elif entry and found:
            found[-1][1].append(entry[1].replace("**", ""))
    return tuple(Scenario(title, tuple(entries)) for title, entries in found)


def read_spec() -> Spec:
    """Read the approval, the version, the scenarios, the requirements and the open questions.

    The spec is approved when its hash is the approved hash of docs/approvals.json (APPR-001). The
    file is read one time: the parts, the approval and `sha256` come from the same text.
    """
    lines, sha256 = _read_with_hash("spec")
    scenarios = _read_scenarios(lines)
    functional = [
        row
        for row in table_rows(lines, "Functional requirements")
        if row.get("Status", "").lower() != "withdrawn"
    ]
    non_functional = [
        row
        for row in table_rows(lines, "Non-functional requirements")
        if row.get("Status", "").lower() != "withdrawn"
    ]
    _, questions = first_table(lines, "Open questions")
    return Spec(
        _approved_as_read("spec", sha256),
        read_version(lines),
        scenarios,
        tuple(functional),
        tuple(non_functional),
        tuple(row[0] for row in questions if row[0]),
        sha256,
    )


def read_design() -> Design:
    """Read the decisions, the open questions, the architecture tables and the diagrams.

    The file is read one time: the parts and `sha256` come from the same text.
    """
    lines, sha256 = _read_with_hash("design")
    questions = [row.get("Question", "") for row in table_rows(lines, "Open design questions")]
    return Design(
        sha256,
        tuple(table_rows(lines, "Decisions")),
        tuple(question for question in questions if question.strip("- ")),
        first_table(lines, "Directory structure"),
        first_table(lines, "Libraries"),
        first_table(lines, "External services"),
        blocks_from_first(section_of(lines, "Components")),
        blocks_from_first(section_of(lines, "Data model")),
    )


def screens() -> list[str]:
    """Return the file name of each saved UI screen of docs/reference/ui/, sorted."""
    folder = ROOT / UI_DIR
    found = folder.glob("*.html") if folder.is_dir() else ()
    return sorted(path.name for path in found if SCREEN_NAME.fullmatch(path.name))


def last_change(relative: str) -> float:
    """Return when a file last changed: now when git sees a change, else its last commit time."""
    if run(["git", "status", "--porcelain", "--", relative]).stdout.strip():
        return time.time()
    stamp = run(["git", "log", "-1", "--format=%ct", "--", relative]).stdout.strip()
    return float(stamp) if stamp.isdigit() else 0.0


# --- the stage -----------------------------------------------------------------------------------


def stage_rules(facts: Facts) -> list[tuple[str, bool]]:
    """Return each stage rule in its order: the key of the stage, and whether the rule is true."""
    draft = not facts.approved
    building = facts.milestone_rows > 0 and facts.new_commits > 0  # a build is in progress
    return [
        ("version", not facts.version.filled or facts.released),
        ("spec", draft and (facts.open_questions > 0 or facts.requirements == 0)),
        ("ui", draft and facts.version.ui_design == "yes" and not facts.ui_index),
        ("spec-review", draft),
        ("design", facts.design_questions > 0 or facts.design_older),
        ("plan", facts.milestone_rows == 0 and facts.new_commits == 0),
        (
            "design-review",
            (facts.proposed > 0 or not facts.design_approved) and not building,
        ),
        ("report", facts.run_ended and facts.human_open > 0),
        ("build", facts.milestone_rows > 0),
        ("release", facts.new_commits > 0),
    ]


def stage_of(facts: Facts) -> str:
    """Return the key of the stage of the user: the first true rule, or Plan when none is."""
    return next((key for key, true in stage_rules(facts) if true), "plan")


def stages_of(version: Version) -> list[Stage]:
    """Return the stages of a version. With UI design `no` it has no UI design stage."""
    return [stage for stage in STAGES if stage.key != "ui" or version.ui_design != "no"]


# --- the plan and the releases --------------------------------------------------------


def plan_rows() -> list[list[str]]:
    """Return the cells of each row of the table "Milestones at a glance", the milestone named."""
    rows: list[list[str]] = []
    for line in read("docs/plan.md"):
        match = PLAN_ROW.match(line)
        if match:
            row = documents.cells(line)
            rows.append([f"{named('M' + match[1])}: {match[2].strip()}", *map(with_names, row[1:])])
    return rows


def seconds_since(record: dict[str, Any], now: float) -> str:
    """Return the time from the `at` of a record to now, or "" for a time that cannot be read."""
    try:
        return lanes.duration(now - datetime.fromisoformat(str(record.get("at"))).timestamp())
    except ValueError:
        return ""


def milestone_row(number: object, found: list[dict[str, Any]], now: float) -> list[str]:
    """Return the row of one milestone: `M<n>`, its state and its time (DEC-097).

    With a record `milestone`, the state and the time are those of the last one. Else the state is
    the step of the last record `step`, and the time runs from the first record `step`.
    """
    ends = [record for record in found if record.get("kind") == "milestone"]
    if ends:
        try:
            time_text = lanes.duration(float(ends[-1].get("seconds", 0)))
        except (TypeError, ValueError):
            time_text = ""
        return [f"M{number}", str(ends[-1].get("state", "")), time_text]
    steps = [record for record in found if record.get("kind") == "step"]
    return [f"M{number}", str(steps[-1].get("step", "")), seconds_since(steps[0], now)]


def run_rows(now: float) -> list[list[str]]:
    """Return the live table of the last run: one row for each milestone (DASH-002, DEC-097).

    The last run is the run of the last record of `.claude/logs/run.jsonl` that has a run: a session
    of `--questions` adds a record with no run (DEC-103). A milestone has a row when a record `step`
    or `milestone` of that run names it.
    """
    found = records.read(ROOT)
    runs = [record.get("run") for record in found if record.get("run")]
    if not runs:
        return []
    last = runs[-1]
    mine = [
        record
        for record in found
        if record.get("run") == last and record.get("kind") in ("step", "milestone")
    ]
    numbers = list(dict.fromkeys(record.get("milestone") for record in mine))
    return [
        milestone_row(number, [item for item in mine if item.get("milestone") == number], now)
        for number in numbers
    ]


def known_bugs() -> tuple[list[str], list[list[str]]]:
    """Return the header and the rows of the table of docs/bugs.md (RUN-54)."""
    return first_table(read("docs/bugs.md"), "Known bugs")


def blocked_milestones() -> list[str]:
    """Return each blocked milestone of the plan with its Blocked entry."""
    blocked: list[str] = []
    current = ""
    for line in read("docs/plan.md"):
        heading = re.match(r"^### (M\d+)\b", line)
        current = heading[1] if heading else current
        if line.startswith(BLOCKED_ENTRY):
            entry = with_names(line[len(BLOCKED_ENTRY) :].strip())
            blocked.append(f"{named(current)}: {entry}")
    return blocked


def approval_problems(document: str) -> list[str]:
    """Return the problems that stop the approval of a document, each line as the script gives it.

    The spec has the problems of `spec_coverage.py --spec` (SPEC-001 to SPEC-003). The design has
    the problems of `--consistency` (PLAN-003), and also those of the spec, because its approval
    approves the text of the spec too (APPR-002). No problem gives no line (APPR-004).
    """
    found = checked(spec_coverage.spec_problems)
    if document == "design":
        found = found + checked(spec_coverage.consistency_problems)
        # DEC-042: the design button does not approve a spec that has no earlier approval. The
        # rule reads the row, not `is_approved`, so a spec that changed after its approval stays
        # approvable with the design.
        if not _spec_row_counts(documents.read_approvals(ROOT).get("spec")):
            found.append("The spec has no earlier approval. Approve the spec first.")
    return list(dict.fromkeys(found))


def _spec_row_counts(row: dict[str, Any] | None) -> bool:
    """Say if a row of the spec in docs/approvals.json is an earlier approval (DEC-042).

    The row needs a `sha256` of 64 hexadecimal digits and a `text` string.
    """
    if row is None:
        return False
    sha256, text = row.get("sha256"), row.get("text")
    return (
        isinstance(sha256, str)
        and re.fullmatch(r"[0-9a-fA-F]{64}", sha256) is not None
        and isinstance(text, str)
    )


def checked(check: Callable[[Path], list[str]]) -> list[str]:
    """Return the lines of one check of spec_coverage. A check that fails is one problem line."""
    try:
        return [line for line in check(ROOT) if line.strip()]
    except (OSError, ValueError) as error:
        return [f"{check.__name__} could not read the documents: {error}"]


def consistency_problems() -> list[str]:
    """Return the problems of `spec_coverage.py --consistency`, each ID named."""
    return [with_names(line) for line in checked(spec_coverage.consistency_problems)]


def release_rows() -> list[Row]:
    """Return each row of docs/releases.md, by the header of each column."""
    return documents.table(ROOT, "releases", "Releases")


def milestone_commits() -> list[tuple[str, str, str]]:
    """Return the hash, the milestone and the subject of each commit that finished a milestone.

    The newest commit comes first. Only the commits after the last release tag.
    """
    tag = run(["git", "describe", "--tags", "--abbrev=0", "--match", RELEASE_TAG_GLOB, "HEAD"])
    span = [f"{tag.stdout.strip()}..HEAD"] if tag.returncode == 0 else ["HEAD"]
    commits: list[tuple[str, str, str]] = []
    for line in run(["git", "log", "--format=%H%x09%s", *span]).stdout.splitlines():
        sha, _, subject = line.partition("\t")
        match = MILESTONE_COMMIT.match(subject)
        if match:
            commits.append((sha, f"M{match[1]}", subject))
    return commits


# --- HTML parts ----------------------------------------------------------------------------------


def escape(text: str) -> str:
    """Return the text safe for HTML."""
    return html.escape(text, quote=True)


def counted(number: int, noun: str) -> str:
    """Return a number with its noun, such as "1 decision" or "2 decisions"."""
    return f"{number} {noun}{'' if number == 1 else 's'}"


def quiet(text: str) -> str:
    """Return a muted paragraph."""
    return f"<p class='quiet'>{escape(text)}</p>"


def items(lines: Iterable[str], empty: str) -> str:
    """Render lines as an HTML list, or a muted sentence when there is none."""
    body = "".join(f"<li>{escape(line)}</li>" for line in lines)
    return f"<ul>{body}</ul>" if body else quiet(empty)


def inline(text: str) -> str:
    """Return the text safe for HTML, with each `code` span of Markdown as code."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(text))


def table(header: list[str], rows: list[list[str]], empty: str) -> str:
    """Render rows as an HTML table, or a muted sentence when there is none."""
    if not rows:
        return quiet(empty)
    head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
    body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rows)
    rows_html = f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
    return f"<div class='wide'><table>{rows_html}</table></div>"


def markdown(lines: list[str]) -> str:
    """Return Markdown that the browser draws, with its text as the fallback."""
    return f"<div class='md'><pre class='md-source'>{escape(chr(10).join(lines))}</pre></div>"


def icon(path: str, size: int = 14) -> str:
    """Return a small line icon of the page, drawn in the color of its text."""
    return (
        f"<svg width='{size}' height='{size}' viewBox='0 0 16 16' fill='none' "
        "stroke='currentColor' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' "
        f"aria-hidden='true'><path d='{path}'/></svg>"
    )


def parted(key: str, title: str, intro: str, parts: list[Part]) -> str:
    """Return one page of the main window: a second panel that folds and lists its parts.

    The page shows one part at a time. The text of a review (spec-review, design-review) is
    copied from the spec or the design, so its IDs stay as they are.
    """
    copied = key.endswith("-review")
    what = "review" if copied else "page"
    buttons = "".join(
        f"<button type='button' class='part-link' data-part='{key}:{part}'>{escape(label)}</button>"
        for part, label, _ in parts
    )
    bodies = "".join(
        f"<section class='{'copied part' if copied else 'part'}' data-part-body='{key}:{part}' "
        f"hidden><h3>{escape(label.split(' (')[0])}</h3>{body}</section>"
        for part, label, body in parts
    )
    return (
        f"<div class='view parted' data-view='{key}' hidden>"
        f"<aside class='parts' aria-label='Part of the {what}'><div class='bar'>"
        f"<span class='label'>Part of the {what}</span>"
        f"<button type='button' class='fold' data-fold='{key}' title='Fold the parts' "
        f"aria-label='Fold the parts'>{icon(FOLD)}</button></div><nav>"
        f"{buttons}</nav></aside><div class='parted-body'><h2>{escape(title)}</h2>"
        f"{intro}{bodies}</div></div>"
    )


def screen_figure(name: str) -> str:
    """Return one saved UI screen shown in place, with a link that opens it alone."""
    return (
        f"<figure><iframe src='{UI_DIR}/{escape(name)}' sandbox='' loading='lazy' "
        f"title='{escape(name)}'></iframe><figcaption><a href='{UI_DIR}/{escape(name)}' "
        f"target='_blank' rel='noopener'>{escape(name)}</a></figcaption></figure>"
    )


def screen_figures(names: list[str]) -> str:
    """Return each saved UI screen shown in place, with a link that opens it alone."""
    if not names:
        return quiet(f"No screen is saved in {UI_DIR}/ yet.")
    return f"<div class='screens'>{''.join(screen_figure(name) for name in names)}</div>"


def version_block(version: Version) -> str:
    """Return the version block as a list of terms."""
    if not version.filled:
        return quiet("Section 1 of docs/spec.md is not filled in yet: /write-spec asks for it.")
    return (
        "<dl class='terms'>"
        f"<dt>Name</dt><dd>{escape(version.name)}</dd>"
        f"<dt>UI design</dt><dd>{escape(version.ui_design)}</dd>"
        f"<dt>In scope</dt><dd>{items(version.in_scope, 'Nothing.')}</dd>"
        f"<dt>Out of scope</dt><dd>{items(version.out_of_scope, 'Nothing.')}</dd></dl>"
    )


def requirement_items(rows: Iterable[Row]) -> str:
    """Return requirements as bullets: the ID and the EARS text only."""
    body = "".join(
        f"<li><strong>{escape(row.get('ID', ''))}</strong> "
        f"{escape(row.get('EARS requirement', ''))}</li>"
        for row in rows
    )
    return f"<ul>{body}</ul>" if body else quiet("None.")


# --- the pages of the stages ---------------------------------------------------------------------


def approval_block(
    document: str, problems: list[str], approved: bool, shown: dict[str, str]
) -> str:
    """Return the approval part of a review: each problem, or the note, or the button Approve.

    A document with a problem has no button (APPR-004): the page shows each problem line as the
    script gives it. The button is the only way to approve (DEC-037): it sends a POST with the
    token of the page and the hash of the text that the page shows (`data-hash`, DEC-039). `shown`
    maps `spec` and `design` to the hashes of the texts that the page was built from
    (`Spec.sha256`, `Design.sha256`), never to a new read of the file.
    """
    if problems:
        say = f"The {document} has {counted(len(problems), 'problem')}. Repair each one, then read."
        # The lines are copied as the script prints them, so each ID stays as it is.
        return quiet(say) + f"<section class='copied part'>{items(problems, '')}</section>"
    if approved:
        return quiet(f"The {document} is approved. A change of its text ends the approval.")
    # The approval of the design also approves the text of the spec (DEC-037), so its button holds
    # the hash of the spec that the page shows (DEC-040).
    spec_hash = f" data-spec-hash='{shown['spec']}'" if document == "design" else ""
    return (
        f"<p class='approval'><button type='button' class='approve' data-approve='{document}' "
        f"data-hash='{shown[document]}'{spec_hash}>Approve</button></p>"
        "<p class='note' data-approve-note hidden></p>"
    )


def shown_hash(document: str) -> str:
    """Return the hash of the text of the document as the page shows it (DEC-039)."""
    try:
        return documents.digest(documents.normalized_text(ROOT, document))
    except (OSError, ValueError):
        return ""


def _stale_text(document: str, shown: str, shown_spec: str) -> str:
    """Return the refusal if the page showed an old text (DEC-039, DEC-040), or "" if it did not.

    The design approval also approves the spec, so the page of the design shows both hashes.
    """
    if document == "design":
        if shown and shown == shown_hash("design") and shown_spec == shown_hash("spec") != "":
            return ""
        return "The design or the spec changed after the page was made. Read again."
    if shown and shown == shown_hash(document):
        return ""
    return f"The {document} changed after the page was made. Refresh and read it."


def spec_review_view(spec: Spec, names: list[str], problems: list[str]) -> str:
    """Return the spec review: the version, the scenarios, the other requirements, the screens."""
    blocks = "".join(
        f"<h4>{escape(scenario.title)}</h4>" + items(list(scenario.lines), "No line.")
        for scenario in spec.scenarios
    )
    parts = [
        ("version", "Version and scope", version_block(spec.version)),
        (
            "scenarios",
            f"User scenarios ({len(spec.scenarios)})",
            blocks or quiet("The spec has no user scenario yet."),
        ),
        (
            "functional",
            f"Functional requirements ({len(spec.functional)})",
            requirement_items(spec.functional),
        ),
        (
            "nfr",
            f"Non-functional requirements ({len(spec.non_functional)})",
            requirement_items(spec.non_functional),
        ),
    ]
    if spec.version.ui_design != "no":
        parts.append(("ui", f"UI screens ({len(names)})", screen_figures(names)))
    intro = (
        "From docs/spec.md, with the UI screens. The text is copied, not changed. Answer in the "
        "chat, one question at a time. You approve the whole spec once, with the button below."
    )
    intro_html = quiet(intro) + approval_block(
        "spec", problems, spec.approved, {"spec": spec.sha256}
    )
    return parted("spec-review", f"Spec review: {spec.version.name}", intro_html, parts)


def spec_change_part(change: str) -> list[Part]:
    """Return the part of the design review that shows the change of the spec, or no part."""
    if not change:
        return []
    note = quiet(
        "The spec changed after its approval. The approval of the design approves this change too."
    )
    body = note + f"<pre class='diff'>{escape(change)}</pre>"
    return [("spec-change", "Change of the spec", body)]


def design_review_view(design: Design, spec: Spec, names: list[str], problems: list[str]) -> str:
    """Return the design review: libraries, folders, components, data, UI, services.

    The approval part shows the change of the spec since its approval, because the approval of the
    design approves that change too (APPR-002). The design needs the approval of both texts.
    """
    libraries, folders, services = design.libraries, design.folders, design.services
    parts = [
        *spec_change_part(documents.change_since_approval(ROOT, "spec")),
        ("libraries", "Libraries", table(*libraries, "The design names no library.")),
        ("folders", "Directory structure", table(*folders, "The design has no folder table.")),
        (
            "components",
            "Layers and components",
            markdown(design.components) if design.components else quiet("Not written yet."),
        ),
    ]
    if design.data_model:
        parts.append(("data", "Data model", markdown(design.data_model)))
    if names:
        note = quiet("You approved these screens with the spec. They are here to read.")
        parts.append(("ui", "UI", note + screen_figures(names)))
    if services[1]:
        parts.append(("services", "External services", table(*services, "")))
    intro = (
        "From docs/design.md and docs/reference/ui/. The text is copied, not changed. Answer in "
        "the chat, one question at a time. You approve the whole design once, with the button "
        "below."
    )
    approved = _approved_as_read("design", design.sha256) and spec.approved
    shown = {"design": design.sha256, "spec": spec.sha256}
    intro_html = quiet(intro) + approval_block("design", problems, approved, shown)
    return parted("design-review", f"Design review: {spec.version.name}", intro_html, parts)


def ui_parts(names: list[str]) -> list[Part]:
    """Return a part for each saved UI screen, shown wide, or one part that says there is none."""
    if not names:
        return [("screens", "Screens", quiet(f"No screen is saved in {UI_DIR}/ yet."))]
    return [
        (name.removesuffix(".html"), name, f"<div class='screen'>{screen_figure(name)}</div>")
        for name in names
    ]


def run_part() -> Part:
    """Return the part of the live table of the milestones of the last run (DASH-002)."""
    rows = run_rows(time.time())
    process = guard.working_runner(ROOT)
    note = (
        f"A run works now (process {process}). Refresh reads the log again."
        if process
        else "No run works now: the table shows the last run."
    )
    body = quiet(f"From .claude/logs/run.jsonl. {note}")
    body += table(["Milestone", "State", "Time"], rows, "No run has a record yet.")
    return ("run", f"The run ({len(rows)})", body)


def build_view(plan_table: str, plan_count: int, problems: list[str]) -> str:
    """Return the Build page: the run, the plan, the blocked milestones, the bugs and the logs."""
    blocked, bugs = blocked_milestones(), known_bugs()
    uncommitted = run(["git", "status", "--porcelain", "--", "docs"]).stdout.strip()
    warning = (
        quiet("docs/ has uncommitted changes: commit them before a run.") if uncommitted else ""
    )
    parts: list[Part] = [
        run_part(),
        ("plan", f"Milestones ({plan_count})", plan_table),
        (
            "blocked",
            f"Blocked milestones ({len(blocked)})",
            items(blocked, "No milestone is blocked."),
        ),
        (
            "bugs",
            f"Known bugs ({len(bugs[1])})",
            quiet("From docs/bugs.md.") + table(*bugs, "No known bug."),
        ),
        (
            "problems",
            f"Problems that stop the runner ({len(problems)})",
            items(problems, "None."),
        ),
    ]
    return parted("build", "Build", warning, parts)


def human_test_block(test: run_report.OpenTest, checksum: str) -> str:
    """Return one human test: its requirement, its steps and the buttons Pass and Fail (REP-002).

    Each button carries the number of the line of the test in the log and the checksum of the
    package that the page shows (DEC-149(3)). The server refuses an answer for another package.
    """
    steps = "".join(f"<li>{escape(line)}</li>" for line in test.steps.splitlines() if line.strip())
    shown = f"data-test='{test.line}' data-package='{escape(checksum)}'"
    buttons = "".join(
        f"<button type='button' class='answer' data-human='{answer}' {shown}>{label}</button>"
        for answer, label in (("pass", "Pass"), ("fail", "Fail"))
    )
    return (
        f"<div class='human'><h4>{escape(test.requirement)}</h4><ol>{steps}</ol>"
        f"<p class='approval'>{buttons}</p></div>"
    )


def human_part(tests: list[run_report.OpenTest], checksum: str) -> Part:
    """Return the part of the human tests: each test that needs a human, with its two buttons.

    `checksum` is the checksum of the package now, which `app` reads one time for the page.
    """
    say = "Test the package as the steps say, then press Pass or Fail. A failed test is a fix."
    body = quiet(say) if tests else quiet("No test needs a human.")
    body += "".join(human_test_block(test, checksum) for test in tests)
    body += "<p class='note' data-human-note hidden></p>"
    return ("human", f"Human tests ({len(tests)})", body)


def check_rows(report: run_report.Report) -> list[list[str]]:
    """Return one row for each check of the version and the release: name, state, detail, time."""
    return [
        [
            result.name,
            result.state,
            result.detail,
            "cached" if result.cached else lanes.duration(result.seconds),
        ]
        for result in report.checks
    ]


def report_parts(
    report: run_report.Report, tests: list[run_report.OpenTest], checksum: str
) -> list[Part]:
    """Return the parts of the run report: the counts, then each list of REP-001."""
    staying = [f"M{item.id} {item.title}: {item.stays}" for item in report.staying]
    findings = [run_report.fault_text(fault) for fault in report.findings]
    counts = (
        f"<p>{counted(len(report.stops), 'stop')}, "
        f"{counted(len(report.staying), 'milestone')} that stay and "
        f"{counted(len(report.questions), 'question')}.</p>"
    )
    return [
        ("counts", "The three counts", counts),
        ("stops", f"Stops ({len(report.stops)})", items(report.stops, "The run had no stop.")),
        ("staying", f"Milestones that stay ({len(staying)})", items(staying, "None stays.")),
        (
            "questions",
            f"Questions ({len(report.questions)})",
            items(report.questions, "The run has no question."),
        ),
        (
            "decisions",
            f"Decisions ({len(report.decisions)})",
            items(report.decisions, "The run has no decision."),
        ),
        ("findings", f"Findings that stay ({len(findings)})", items(findings, "None stays.")),
        human_part(tests, checksum),
        (
            "checks",
            f"Checks of the version and the release ({len(report.checks)})",
            table(["Check", "State", "Detail", "Time"], check_rows(report), "No check ran."),
        ),
    ]


def report_view(tests: list[run_report.OpenTest], checksum: str) -> str:
    """Return the run report: the last run, with the human tests of the whole log (REP-001).

    The last run is the run of the last record `run` of `.claude/logs/run.jsonl`. The page reads
    only that log and the plan. It builds no package. `tests` and `checksum` come from `app`.
    """
    run_id = run_report.last_run(ROOT)
    try:
        report = run_report.run_report(ROOT, run_id, tests)
    except (OSError, ValueError) as error:
        return parted("report", "Run report", quiet(f"The report cannot be read: {error}"), [])
    note = f"From .claude/logs/run.jsonl: the run {run_id}." if run_id else "No run has a record."
    return parted("report", "Run report", quiet(note), report_parts(report, tests, checksum))


def stage_views(spec: Spec, design: Design, names: list[str], report: str) -> str:
    """Return the page of each stage that is not a review, each with its parts.

    `report` is the page of the run report, which `app` makes with the tests that need a human.
    """
    version = spec.version
    questions = [with_names(question) for question in spec.open_questions]
    design_questions = [with_names(question) for question in design.questions]
    proposed = [
        named(row.get("ID", "")) for row in design.decisions if row.get("Status") == "Proposed"
    ]
    rows, problems = plan_rows(), consistency_problems()
    plan_header = ["Milestone", "Description", "Model", "Effort", "Human test", "Status"]
    plan_table = table(plan_header, rows, "No milestone is planned.")
    problem_part = (
        "problems",
        f"Problems that stop the runner ({len(problems)})",
        items(problems, "None."),
    )
    return "".join(
        [
            parted(
                "version",
                f"Version: {version.name or 'not named yet'}",
                quiet("From section 1 of docs/spec.md."),
                [("scope", "Version and scope", version_block(version))],
            ),
            parted(
                "spec",
                "Spec draft",
                "",
                [
                    (
                        "summary",
                        "Summary",
                        f"<p>The draft has {counted(len(spec.scenarios), 'user scenario')}, "
                        f"{counted(len(spec.functional), 'functional requirement')} and "
                        f"{counted(len(spec.non_functional), 'non-functional requirement')}.</p>",
                    ),
                    (
                        "questions",
                        f"Open questions ({len(questions)})",
                        quiet("From docs/spec.md.")
                        + items(questions, "No question is open.")
                        + quiet(
                            "Nothing is deferred: the spec is not approved while a question is "
                            "open."
                        ),
                    ),
                ],
            ),
            parted(
                "ui",
                "UI design",
                quiet(f"/write-ui saves the screens in {UI_DIR}/, with the index {UI_INDEX}."),
                ui_parts(names),
            ),
            parted(
                "design",
                "Design",
                "",
                [
                    (
                        "summary",
                        "Summary",
                        f"<p>docs/design.md has {counted(len(design.decisions), 'decision')}.</p>",
                    ),
                    (
                        "questions",
                        f"Open design questions ({len(design_questions)})",
                        items(design_questions, "No design question is open."),
                    ),
                    (
                        "proposed",
                        f"Proposed decisions ({len(proposed)})",
                        items(proposed, "No decision is Proposed."),
                    ),
                ],
            ),
            parted(
                "plan",
                "Plan",
                quiet(
                    "/write-plan writes and commits the plan. There is no approval of the plan: "
                    "your start of python scripts/milestones-runner.py is the go."
                ),
                [("milestones", f"Milestones ({len(rows)})", plan_table), problem_part],
            ),
            build_view(plan_table, len(rows), problems),
            report,
            parted(
                "release",
                "Release",
                "",
                [
                    (
                        "command",
                        "The release",
                        f"<p>One release ends version {escape(version.name)}: "
                        "<code>python scripts/release.py [--without ID ...]</code>. The release "
                        "refuses the last files when a proof is missing. Name a requirement with "
                        "<code>--without</code> to release with no proof of it: the row of the "
                        "release records its ID. A fix after the release goes into the next "
                        "version.</p>",
                    ),
                ],
            ),
        ]
    )


def shown_value(value: float | None) -> str:
    """Return a measure as text: a whole number with no decimals, or `no value` for None."""
    if value is None:
        return "no value"
    return str(int(value)) if value == int(value) else f"{value:.1f}"


def measure_rows(found: dict[str, list[float | None]]) -> list[list[str]]:
    """Return a row for each measure: group, name, target, the last value, and the trend.

    The trend is the value of each run, the oldest first.
    """
    return [
        [
            measure.group,
            measure.name,
            measure.target,
            shown_value(found[measure.name][-1]) if found[measure.name] else "no value",
            " ".join(shown_value(value) for value in found[measure.name]) or "no run",
        ]
        for measure in measures.MEASURES
    ]


def cause_rows(counts: dict[str, int]) -> list[list[str]]:
    """Return a row for each cause of a stop: its key, its count, and the mark of a repeat.

    A cause that occurs two times or more is a change to Sherpa (MEAS-002).
    """
    return [
        [key, str(count), "change to Sherpa" if count >= measures.REPEATED else ""]
        for key, count in counts.items()
    ]


def measures_view() -> str:
    """Return the page of the measures of point 41, and the count of each cause of a stop.

    It reads only `.claude/logs/run.jsonl`, the commits and `docs/spec.md` (MEAS-001, MEAS-002).
    """
    try:
        found, counts = measures.values(ROOT), measures.causes(ROOT)
    except (OSError, ValueError) as error:
        return parted("measures", "Measures", quiet(f"The measures cannot be read: {error}"), [])
    note = quiet(
        "One value for each run, from .claude/logs/run.jsonl. The trend starts with the oldest."
    )
    header = ["Group", "Measure", "Target", "Last run", "Trend"]
    return parted(
        "measures",
        "Measures",
        note,
        [
            ("table", "Measures", table(header, measure_rows(found), "No measure.")),
            (
                "causes",
                f"Causes of the stops ({sum(counts.values())})",
                table(["Cause", "Count", "Mark"], cause_rows(counts), "No run stopped."),
            ),
        ],
    )


def older_view(releases: list[Row], stages: list[Stage]) -> str:
    """Return the older versions: a part for each release, with its version name and its stages."""
    strip = "<div class='strip'>" + "".join(
        f"<span>{escape(stage.label)}</span>" for stage in stages
    )
    strip += "</div>"
    parts: list[Part] = [
        (
            f"release-{index}",
            f"{row.get('Name', '') or 'No name'} · released as {row.get('Version', '')}",
            strip + table(list(row), [[with_names(cell) for cell in row.values()]], ""),
        )
        for index, row in enumerate(releases, 1)
    ]
    if not parts:
        parts = [("none", "Older versions", quiet("No version is released yet."))]
    return parted("older", "Older versions", "", parts)


# --- the panel and the page ----------------------------------------------------------------------


def stage_buttons(stages: list[Stage], current: str) -> str:
    """Return a button for each stage: done, current or future; a person marks a review."""
    keys = [stage.key for stage in stages]
    place = keys.index(current)
    marks = {
        "done": f"<span class='mark'>{icon(CHECK, 11)}</span>",
        "current": "<span class='mark'></span>",
        "future": "<span class='mark'></span>",
    }
    person = (
        "<span class='person' role='img' aria-label='You review this stage' "
        f"title='You review this stage'>{icon(PERSON)}</span>"
    )
    buttons = []
    for index, stage in enumerate(stages):
        state = "done" if index < place else "current" if index == place else "future"
        disabled = " disabled" if state == "future" else ""
        buttons.append(
            f"<button type='button' class='stage {state}' data-go='{stage.key}'{disabled}>"
            f"{marks[state]}<span class='name'>{escape(stage.label)}</span>"
            f"{person * stage.review}</button>"
        )
    return "".join(buttons)


def panel(version: Version, stages: list[Stage], current: str, releases: int) -> str:
    """Return the left panel: the project, Refresh, the stages, the links and the files."""
    title = f"Version {version.name}" if version.filled else "Version"
    if current == "version" and version.name:
        title = "Next version"
    files = "".join(
        f"<a class='file' href='{name}' data-served='/file/{name}' target='_blank' "
        f"rel='noopener' title='Opens the file in a new browser tab'><span>{escape(name)}</span>"
        f"{icon(OPENS, 13)}</a>"
        for name in DOC_FILES
    )
    return (
        "<aside id='panel' aria-label='Stages'><div class='bar'><div>"
        f"<span class='brand'>{LOGO}<span class='label'>Sherpa Dashboard</span></span>"
        f"<h1>{escape(ROOT.name)}</h1>"
        f"<span class='read'>Read at {time.strftime('%Y-%m-%d %H:%M:%S')}</span></div>"
        "<button type='button' class='fold' data-fold='panel' title='Fold the panel' "
        f"aria-label='Fold the panel'>{icon(FOLD)}</button></div>"
        "<button type='button' id='refresh' title='Read the files again, and put the new content "
        f"in place'>{icon('M13 8a5 5 0 1 1-1.5-3.6M13 2.5V5h-2.5')}Refresh</button>"
        "<p id='refresh-note' class='note' hidden></p>"
        f"<div class='group'><span class='label'>{escape(title)}</span>"
        f"<div class='stages'>{stage_buttons(stages, current)}</div></div><div class='links'>"
        "<button type='button' class='link' data-go='older'><span>Older versions</span>"
        f"<span class='count'>{releases}</span>{icon(GO)}</button>"
        f"<button type='button' class='link' data-go='measures'><span>Measures</span>{icon(GO)}"
        "</button></div>"
        f"<div class='links'><span class='label'>Files</span>{files}</div></aside>"
    )


def facts_of(
    spec: Spec, design: Design, releases: list[Row], tests: list[run_report.OpenTest]
) -> Facts:
    """Return the facts that the stage rules read. `tests` are the human tests that need a human."""
    return Facts(
        version=spec.version,
        approved=spec.approved,
        requirements=len(spec.functional),
        open_questions=len(spec.open_questions),
        ui_index=(ROOT / UI_INDEX).is_file(),
        design_questions=len(design.questions),
        design_older=last_change("docs/design.md") < last_change("docs/spec.md"),
        proposed=sum(1 for row in design.decisions if row.get("Status") == "Proposed"),
        milestone_rows=len(plan_rows()),
        new_commits=len(milestone_commits()),
        released=any(row.get("Name") == spec.version.name for row in releases),
        design_approved=documents.is_approved(ROOT, "design"),
        run_ended=run_report.run_ended(ROOT),
        human_open=len(tests),
    )


def app() -> str:
    """Read every owner of a fact, and return the content of the page that Refresh replaces."""
    spec, design, releases, names = read_spec(), read_design(), release_rows(), screens()
    tests, checksum = run_report.needs_human(ROOT), run_report.package_checksum(ROOT)
    current = stage_of(facts_of(spec, design, releases, tests))
    stages = stages_of(spec.version)
    views = [
        stage_views(spec, design, names, report_view(tests, checksum)),
        spec_review_view(spec, names, approval_problems("spec")),
        design_review_view(design, spec, names, approval_problems("design")),
        older_view(releases, stages),
        measures_view(),
    ]
    return (
        f"<div id='app' data-current='{current}'>"
        f"{panel(spec.version, stages, current, len(releases))}"
        "<aside id='panel-folded' hidden><button type='button' class='fold' data-fold='panel' "
        f"title='Open the panel' aria-label='Open the panel'>{icon(GO)}</button></aside>"
        f"<main>{''.join(views)}</main></div>"
    )


STYLE = """
[hidden] { display: none !important; }
body { margin: 0; font: 15px/1.6 Inter, system-ui, 'Segoe UI', sans-serif; color: #0f1115;
  background: #fff; }
button { font: inherit; color: inherit; cursor: pointer; }
svg { flex: none; }
#app { display: flex; min-height: 100vh; align-items: flex-start; }
#panel, #panel-folded, .parts { position: sticky; top: 0; height: 100vh; box-sizing: border-box;
  overflow-y: auto; border-right: 1px solid #ececf0; }
#panel, #panel-folded { background: #f8f8fa; }
#panel { flex: 0 0 280px; padding: 20px 16px; display: flex; flex-direction: column; gap: 18px; }
#panel-folded { flex: 0 0 56px; padding: 20px 12px; }
#panel h1 { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.02em; }
.bar { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;
  padding: 0 4px; }
.bar > div { display: flex; flex-direction: column; gap: 4px; }
.label { font-size: 11px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase;
  color: #6b7280; padding: 0 4px; }
.read { font-size: 12px; color: #6b7280; }
.fold { width: 30px; height: 30px; padding: 0; display: flex; align-items: center;
  justify-content: center; background: #fff; color: #4b5563; border: 1px solid #e5e7eb;
  border-radius: 8px; box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05); }
.parts.folded .fold svg { transform: rotate(180deg); }
#refresh { padding: 8px 12px; display: flex; align-items: center; justify-content: center;
  gap: 8px; font-size: 13px; font-weight: 500; background: #fff; color: #111827;
  border: 1px solid #e5e7eb; border-radius: 10px; box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05); }
#refresh svg { color: #4f46e5; }
.note { margin: 0; font-size: 13px; color: #b45309; }
.group { display: flex; flex-direction: column; gap: 6px; }
.stages, .links, .parts nav { display: flex; flex-direction: column; gap: 2px; }
.links { padding-top: 16px; border-top: 1px solid #ececf0; }
.stage, .link, .part-link { width: 100%; box-sizing: border-box; padding: 8px 10px;
  display: flex; align-items: center; gap: 10px; text-align: left; font-size: 14px;
  line-height: 1.35; background: transparent; color: #374151; border: 1px solid transparent;
  border-radius: 10px; }
.stage .name, .link span:first-child { flex: 1 1 auto; }
.stage.current { color: #3730a3; font-weight: 600; }
.stage.future { color: #6b7280; cursor: default; }
.stage.shown, .link.shown, .part-link.shown { background: #fff; color: #0f1115;
  border-color: #e5e7eb; font-weight: 600; box-shadow: 0 1px 3px rgba(16, 24, 40, 0.08); }
.stage.current.shown { color: #3730a3; }
.stage:has(.person) { background: #fffbe9; border-color: #ebe3b4; }
.stage:has(.person).shown { border-color: #d9cc85; }
.brand { display: flex; align-items: center; gap: 8px; }
.logo { width: 44px; height: auto; }
.logo g { stroke: #1b2768; stroke-width: 3.2; stroke-linejoin: round; stroke-linecap: round; }
.logo .base { fill: none; }
.logo .g { fill: #5eb6e4; }
.logo .i { fill: #7fe7ff; }
.logo .p { fill: #c4f4ff; }
.logo .w { fill: #fff; }
.mark { width: 18px; height: 18px; flex: none; display: flex; align-items: center;
  justify-content: center; }
.done .mark { border-radius: 50%; background: #dcfce7; color: #15803d; }
.done .mark svg { stroke-width: 2.4; }
.current .mark::after { content: ''; width: 8px; height: 8px; border-radius: 50%;
  background: #4f46e5; box-shadow: 0 0 0 4px #e0e7ff; }
.future .mark::after { content: ''; width: 10px; height: 10px; box-sizing: border-box;
  border-radius: 50%; border: 1.5px solid #c4c8d0; }
.person { display: flex; margin-left: auto; }
.link svg { color: #9ca3af; }
.count { padding: 0 8px; border-radius: 999px; background: #eef0f3; color: #374151;
  font-size: 12px; font-weight: 500; }
.file { padding: 6px 10px; display: flex; align-items: center; gap: 8px; color: #374151;
  border-radius: 8px; text-decoration: none; font: 12.5px ui-monospace, Consolas, monospace; }
.file span { flex: 1 1 auto; }
.file svg { color: #4f46e5; }
.file:hover { background: #fff; }
main { flex: 1 1 auto; min-width: 0; }
.view { padding: 40px 48px 64px; }
.parted { display: flex; padding: 0; align-items: flex-start; }
.parts { flex: 0 0 240px; padding: 20px 16px; background: #fcfcfd; display: flex;
  flex-direction: column; gap: 14px; }
.parts .bar { padding: 0; }
.parts .label { padding: 6px 4px 0; }
.parts.folded { flex-basis: 56px; padding: 20px 12px; }
.parts.folded nav, .parts.folded .label { display: none; }
.parted-body { flex: 1 1 auto; min-width: 0; padding: 40px 48px 64px; }
h2 { margin: 0 0 6px; font-size: 28px; font-weight: 600; letter-spacing: -0.02em;
  line-height: 1.2; }
h3 { margin: 32px 0 8px; font-size: 17px; font-weight: 600; letter-spacing: -0.01em; }
h4 { margin: 20px 0 4px; font-size: 15px; font-weight: 600; }
a { color: #4f46e5; text-decoration: none; }
a:hover { color: #3730a3; text-decoration: underline; }
code { font: 12.5px ui-monospace, Consolas, monospace; padding: 1px 6px; border-radius: 6px;
  background: #f4f4f6; color: #1f2937; }
.quiet { margin: 0 0 12px; color: #5d6470; }
.terms { margin: 8px 0 0; padding: 20px 24px; display: grid;
  grid-template-columns: 120px minmax(0, 1fr); gap: 14px 20px; border: 1px solid #ececf0;
  border-radius: 12px; }
.terms dt { font-size: 13px; font-weight: 500; color: #6b7280; }
.terms dd { margin: 0; }
.terms ul { margin: 0; padding-left: 20px; }
.wide { overflow-x: auto; margin: 8px 0 16px; border: 1px solid #ececf0; border-radius: 12px; }
table { border-collapse: separate; border-spacing: 0; width: 100%; font-size: 14px; }
th { font-size: 11px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
  color: #6b7280; text-align: left; padding: 10px 14px; background: #fafafb;
  border-bottom: 1px solid #ececf0; white-space: nowrap; }
td { padding: 10px 14px; border-bottom: 1px solid #f1f1f4; vertical-align: top; }
tbody tr:last-child td { border-bottom: none; }
.screens { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px; }
figure { margin: 0; }
iframe { width: 100%; aspect-ratio: 16 / 10; border: 1px solid #ececf0; border-radius: 12px; }
figcaption { margin-top: 8px; font-size: 13px; }
.strip { display: flex; flex-wrap: wrap; gap: 6px; font-size: 14px; }
.strip span { padding: 4px 12px; background: #f4f4f6; color: #374151; border-radius: 999px; }
.md-source { white-space: pre-wrap; font: 13px/1.4 ui-monospace, Consolas, monospace; }
.diff { white-space: pre-wrap; font: 13px/1.4 ui-monospace, Consolas, monospace; padding: 12px 16px;
  background: #fafafb; border: 1px solid #ececf0; border-radius: 12px; }
.approval { margin: 16px 0 8px; }
.approve { padding: 8px 20px; font-size: 14px; font-weight: 600; color: #fff; background: #4f46e5;
  border: 1px solid #4338ca; border-radius: 10px; }
.human { margin: 12px 0 20px; padding: 4px 20px 8px; border: 1px solid #ececf0;
  border-radius: 12px; }
.answer { margin-right: 8px; padding: 8px 20px; font-size: 14px; font-weight: 600;
  background: #fff; border: 1px solid #c4c8d0; border-radius: 10px; }
.answer[data-human='pass'] { color: #15803d; border-color: #86efac; }
.answer[data-human='fail'] { color: #b91c1c; border-color: #fca5a5; }
"""

SCRIPT = """
const START = 'Start the dashboard: python scripts/dashboard.py';
const MERMAID = %MERMAID%;
function app() { return document.getElementById('app'); }
function pick(key) {
  const views = [...document.querySelectorAll('[data-view]')];
  if (!views.some(v => v.dataset.view === key)) key = app().dataset.current;
  views.forEach(v => { v.hidden = v.dataset.view !== key; });
  document.querySelectorAll('[data-go]').forEach(b => {
    b.classList.toggle('shown', b.dataset.go === key);
  });
  const part = sessionStorage.getItem('part:' + key);
  history.replaceState(null, '', '#' + (part || key));
  drawShown();
}
function pickPart(id) {
  const [key] = id.split(':');
  document.querySelectorAll(`[data-part-body^="${key}:"]`).forEach(p => {
    p.hidden = p.dataset.partBody !== id;
  });
  document.querySelectorAll(`[data-part^="${key}:"]`).forEach(b => {
    b.classList.toggle('shown', b.dataset.part === id);
  });
  sessionStorage.setItem('part:' + key, id);
}
function fold(key, folded) {
  if (key === 'panel') {
    document.getElementById('panel').hidden = folded;
    document.getElementById('panel-folded').hidden = !folded;
  } else {
    const parts = document.querySelector(`[data-view="${key}"] .parts`);
    if (parts) parts.classList.toggle('folded', folded);
  }
  sessionStorage.setItem('fold:' + key, folded ? '1' : '');
}
function loadMermaid() {
  if (window.mermaid) return Promise.resolve();
  return new Promise((done, fail) => {
    const s = document.createElement('script');
    s.src = MERMAID[0]; s.integrity = MERMAID[1]; s.crossOrigin = 'anonymous';
    s.onload = done; s.onerror = fail; document.head.appendChild(s);
  });
}
function draw() {
  if (!window.marked) return;
  document.querySelectorAll('.md').forEach(box => {
    const source = box.querySelector('.md-source');
    if (!source) return;
    box.innerHTML = marked.parse(source.textContent);
    box.querySelectorAll('code.language-mermaid').forEach(code => {
      const pre = document.createElement('pre');
      pre.className = 'mermaid'; pre.textContent = code.textContent;
      code.parentElement.replaceWith(pre);
    });
  });
  drawShown();
}
function drawShown() {
  // Mermaid measures the text, so a diagram drawn while hidden comes out empty:
  // draw each one when its part is first shown.
  const diagrams = [...document.querySelectorAll('pre.mermaid:not([data-processed])')]
    .filter(d => d.offsetParent !== null);
  if (diagrams.length) {
    loadMermaid().then(() => {
      mermaid.initialize({ startOnLoad: false, theme: 'neutral' });
      mermaid.run({ nodes: diagrams });
    }).catch(() => {});
  }
}
function apply() {
  if (location.protocol.startsWith('http')) {
    document.querySelectorAll('[data-served]').forEach(a => { a.href = a.dataset.served; });
  }
  document.querySelectorAll('.parted').forEach(r => {
    const key = r.dataset.view;
    const first = r.querySelector('[data-part]');
    pickPart(sessionStorage.getItem('part:' + key) || (first && first.dataset.part) || '');
    fold(key, !!sessionStorage.getItem('fold:' + key));
  });
  fold('panel', !!sessionStorage.getItem('fold:panel'));
  const [key, part] = location.hash.slice(1).split(':');
  if (part) pickPart(key + ':' + part);
  pick(key);
  draw();
}
async function refresh() {
  const note = document.getElementById('refresh-note');
  try {
    if (!location.protocol.startsWith('http')) throw new Error('no server');
    const answer = await fetch('/refresh', { cache: 'no-store' });
    if (!answer.ok) throw new Error(answer.statusText);
    const page = new DOMParser().parseFromString(await answer.text(), 'text/html');
    app().replaceWith(page.getElementById('app'));
    apply();
  } catch (error) {
    note.textContent = START;
    note.hidden = false;
  }
}
async function approve(button) {
  const note = button.closest('.view').querySelector('[data-approve-note]');
  const token = document.querySelector('meta[name="sherpa-token"]').content;
  try {
    if (!location.protocol.startsWith('http')) throw new Error(START);
    const answer = await fetch('/approve/' + button.dataset.approve, {
      method: 'POST', cache: 'no-store',
      headers: { 'X-Sherpa-Token': token, 'X-Sherpa-Hash': button.dataset.hash,
                 'X-Sherpa-Spec-Hash': button.dataset.specHash || '' } });
    if (!answer.ok) throw new Error((await answer.text()) || answer.statusText);
    await refresh();
  } catch (error) {
    note.textContent = error.message;
    note.hidden = false;
  }
}
async function answer(button) {
  const note = button.closest('.view').querySelector('[data-human-note]');
  const token = document.querySelector('meta[name="sherpa-token"]').content;
  try {
    if (!location.protocol.startsWith('http')) throw new Error(START);
    const reply = await fetch('/human/' + button.dataset.human, {
      method: 'POST', cache: 'no-store',
      headers: { 'X-Sherpa-Token': token, 'X-Sherpa-Test': button.dataset.test,
                 'X-Sherpa-Package': button.dataset.package || '' } });
    if (!reply.ok) throw new Error((await reply.text()) || reply.statusText);
    await refresh();
  } catch (error) {
    note.textContent = error.message;
    note.hidden = false;
  }
}
document.addEventListener('click', event => {
  const target = event.target.closest('button');
  if (!target) return;
  if (target.id === 'refresh') refresh();
  else if (target.dataset.approve) approve(target);
  else if (target.dataset.human) answer(target);
  else if (target.dataset.go) pick(target.dataset.go);
  else if (target.dataset.part) {
    pickPart(target.dataset.part);
    pick(target.dataset.part.split(':')[0]);
  }
  else if (target.dataset.fold) {
    const key = target.dataset.fold;
    fold(key, !sessionStorage.getItem('fold:' + key));
  }
});
apply();
"""


def library_tag() -> str:
    """Return the script tag of the pinned Markdown library, checked by its hash."""
    return (
        f"<script src='{MARKED[0]}' integrity='{MARKED[1]}' crossorigin='anonymous' "
        "referrerpolicy='no-referrer'></script>"
    )


def document(title: str, body: str, script: str, token: str = "") -> str:
    """Return a whole HTML page: the head, the style, the body and the scripts.

    A page with a token holds it in `<meta name='sherpa-token'>`: the button Approve sends it.
    """
    held = f"<meta name='sherpa-token' content='{escape(token)}'>" if token else ""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"{held}<title>{escape(title)}</title><style>{STYLE}</style></head><body>{body}"
        f"{library_tag()}<script>{script.replace('%MERMAID%', json.dumps(MERMAID))}</script>"
        "</body></html>"
    )


def page() -> str:
    """Read every owner of a fact, and return the whole page."""
    return document(f"Dashboard - {ROOT.name}", app(), SCRIPT, TOKEN)


def file_page(relative: str) -> str:
    """Return a page that draws one Markdown file of the project."""
    body = f"<div class='view'><h2>{escape(relative)}</h2>{markdown(read(relative))}</div>"
    return document(
        f"{relative} - {ROOT.name}", body, SCRIPT.split("function apply()")[0] + "draw();"
    )


def write_page() -> str:
    """Build the page, write it to dashboard.html at the project root, and return it."""
    text = page()
    (ROOT / PAGE_FILE).write_text(text, encoding="utf-8")
    return text


# --- the server ----------------------------------------------------------------------------------


class PageHandler(BaseHTTPRequestHandler):
    """Answers a GET (the page, a Markdown file, a saved UI screen, the health check) and a POST."""

    def _host_allowed(self) -> bool:
        """Say if the `Host` header names this server: 127.0.0.1 or localhost, with its port.

        A page that rebinds a name of its own to 127.0.0.1 sends another `Host`, and gets 403
        (APPR-003).
        """
        port = cast(ThreadingHTTPServer, self.server).server_port
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self) -> None:
        """Send what the path asks for, 403 for a foreign `Host`, or 404."""
        if not self._host_allowed():
            self.send("The request has a foreign Host.", "text/plain", status=403)
            return
        path = self.path.split("?")[0].split("#")[0]
        screen = path.removeprefix(f"/{UI_DIR}/")
        if path in ("/", "/refresh"):
            self.send(write_page(), "text/html")
        elif path == "/health":
            self.send(json.dumps({"root": str(ROOT)}), "application/json")
        elif path.removeprefix("/file/") in DOC_FILES:
            self.send(file_page(path.removeprefix("/file/")), "text/html")
        elif screen != path and SCREEN_NAME.fullmatch(screen) and screen in screens():
            self.send((ROOT / UI_DIR / screen).read_text(encoding="utf-8"), "text/html")
        else:
            self.send("Not found.", "text/plain", status=404)

    def do_POST(self) -> None:
        """Approve a document, only for a request with the token of the page (APPR-003).

        A request with no token, another token or a foreign `Host` gets 403, and the server
        changes nothing.
        """
        if not self._host_allowed():
            self.send("The request has a foreign Host.", "text/plain", status=403)
            return
        token = self.headers.get(TOKEN_HEADER, "")
        if not token or not secrets.compare_digest(token.encode(), TOKEN.encode()):
            self.send("The request has no valid token.", "text/plain", status=403)
            return
        path = self.path.split("?")[0]
        approving, answering = APPROVE_PATH.fullmatch(path), HUMAN_PATH.fullmatch(path)
        if approving:
            self.approve(
                approving[1],
                self.headers.get(HASH_HEADER, ""),
                self.headers.get(SPEC_HASH_HEADER, ""),
            )
        elif answering:
            self.answer(answering[1])
        else:
            self.send("Not found.", "text/plain", status=404)

    def answer(self, button: str) -> None:
        """Record the answer of the human to one test (REP-002, DEC-149(3)).

        The button sends the number of the line of its test and the checksum of the package that
        its page showed. A test that the log does not hold gets 404, and a package that is not the
        package now gets 409. Nothing is written then.
        """
        test = self.headers.get(TEST_HEADER, "")
        if not (test.isascii() and test.isdigit()):
            self.send("The request names no human test.", "text/plain", status=404)
            return
        shown = self.headers.get(PACKAGE_HEADER, "")
        with HUMAN_LOCK:
            status, text = run_report.answer(ROOT, int(test), ANSWERS[button], shown)
        kind = "application/json" if status == run_report.OK else "text/plain"
        self.send(text, kind, status=status)

    def approve(self, document: str, shown: str, shown_spec: str = "") -> None:
        """Approve the document if it has no problem (APPR-004) and is the text the page showed.

        The button sends the hash of the text that its page showed. A text that changed since then
        gets 409 and no approval: the human reads the page again (DEC-039). The design approval
        also approves the spec, so the button of the design sends the hash of the spec too
        (DEC-040).
        """
        with APPROVAL_LOCK:
            problems = approval_problems(document)
            if problems:
                self.send("\n".join(problems), "text/plain", status=409)
                return
            say = _stale_text(document, shown, shown_spec)
            if say:
                self.send(say, "text/plain", status=409)
                return
            try:
                documents.approve(
                    ROOT,
                    document,
                    sha256=shown,
                    spec_sha256=shown_spec if document == "design" else None,
                )
            except (OSError, ValueError, RuntimeError) as error:
                stale = isinstance(error, documents.StaleTextError)
                self.send(str(error), "text/plain", status=409 if stale else 500)
                return
        self.send(json.dumps({"approved": document}), "application/json")

    def send(self, text: str, kind: str, status: int = 200) -> None:
        """Send a text with its type."""
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Print nothing for each request."""


class PageServer(ThreadingHTTPServer):
    """Serves the page, and refuses a port that another program holds.

    On Windows, SO_REUSEADDR lets a second socket bind a port that a program already listens on,
    and the browser can then reach that program. So the server does not set it there.
    """

    allow_reuse_address = sys.platform != "win32"


def open_server(port: int | None) -> PageServer:
    """Bind the server to the port given; with none, to DEFAULT_PORT, or else to a free port.

    Raises OSError when the port given is not free. Windows can report a port that another
    program holds as WinError 10013 (access forbidden), not as "in use".
    """
    if port is not None:
        return PageServer((HOST, port), PageHandler)
    try:
        return PageServer((HOST, DEFAULT_PORT), PageHandler)
    except OSError:
        return PageServer((HOST, 0), PageHandler)


def running_url() -> str | None:
    """Return the address of the dashboard server of this project when it answers, else None."""
    try:
        state = json.loads((ROOT / STATE_FILE).read_text(encoding="utf-8"))
        url = f"http://{HOST}:{int(state['port'])}/"
        with urllib.request.urlopen(f"{url}health", timeout=2) as answer:  # noqa: S310 (local)
            root = json.loads(answer.read().decode("utf-8")).get("root")
    except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError):
        return None
    return url if root == str(ROOT) else None


def spawn(port: int | None) -> None:
    """Start this script as a server in its own process, which outlives this one.

    On Windows the server gets a hidden console of its own. With no console (DETACHED_PROCESS),
    each git command of the page opens a new one, and the server takes about 6 s more to start.
    """
    command = [sys.executable, str(Path(__file__).resolve()), "--no-browser"]
    command += ["--port", str(port)] if port is not None else []
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        command,
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        start_new_session=sys.platform != "win32",
    )


def start_alone(port: int | None) -> int:
    """Start the server as its own process, wait until it answers, and print its address.

    When the server of this project already answers, print its address and start nothing.
    """
    url = running_url()
    if url is None:
        spawn(port)
        deadline = time.monotonic() + START_SECONDS
        while url is None and time.monotonic() < deadline:
            time.sleep(0.2)
            url = running_url()
    if url is None:
        sys.stderr.write(
            f"The dashboard did not start in {START_SECONDS} seconds. Run "
            "python scripts/dashboard.py to see why.\n"
        )
        return 1
    sys.stdout.write(f"The dashboard is at {url} (the page is also in {PAGE_FILE}).\n")
    return 0


def write_state(port: int) -> Path:
    """Write the port and the process of the server to the state file, and return its path."""
    state = ROOT / STATE_FILE
    state.parent.mkdir(exist_ok=True)
    state.write_text(json.dumps({"port": port, "pid": os.getpid()}), encoding="utf-8")
    return state


def serve(server: PageServer, open_browser: bool) -> None:
    """Write the page and the state file, print the address, and serve until Ctrl+C."""
    port = server.server_address[1]
    url = f"http://{HOST}:{port}/"
    write_page()
    state = write_state(port)
    sys.stdout.write(f"The dashboard is at {url} (Ctrl+C stops it).\n")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.stdout.write("Stopped.\n")
    finally:
        state.unlink(missing_ok=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description="Show the state of the project in the browser.")
    parser.add_argument("--out", type=Path, default=None, help="save the page to this file")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"the port on {HOST} (default: {DEFAULT_PORT}, or a free port if it is taken)",
    )
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument(
        "--background",
        action="store_true",
        help="start the server as its own process, print its address, and return",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Save the page, start the server alone, or serve the page until Ctrl+C."""
    args = parse_args(argv)
    if args.out is not None:
        args.out.write_text(page(), encoding="utf-8")
        return 0
    if args.background:
        return start_alone(args.port)
    try:
        server = open_server(args.port)
    except OSError as error:
        sys.stderr.write(
            f"Port {args.port} on {HOST} is not free: another program holds it, or Windows "
            f"reserves it ({error.strerror}). Give another port, or leave out --port.\n"
        )
        return 1
    serve(server, open_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
