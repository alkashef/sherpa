"""Show the state of the project in the browser: the stages of the version, its reviews, the trace.

Standard library only. The script reads the files and git, and holds no fact of its own: each fact
comes from its owner. It writes two files, which git ignores: `dashboard.html` at the project root
(the page), and `.claude/dashboard.json` (the port and the process of the server).

The page is light. It has a left panel that folds: the project, the time of the last read,
Refresh, the stages of the current version, the links Project and Older versions, and the files
docs/spec.md, docs/design.md, docs/plan.md and docs/unapproved-ideas.md, which open in a new
browser tab. A stage opens in the main window. The stage of the user is the first true row of:

1. Version: section 1 of docs/spec.md is not filled in, or a release has its name.
2. Spec draft: the spec is not `Approved`, and has an open question or no functional requirement.
3. UI design: UI design is `yes`, and docs/reference/ui/ui.md does not exist.
4. Spec review: the spec is not `Approved`.
5. Design: the design has an open question, or its last change is older than that of the spec.
6. Design review: a decision is `Proposed`, and the plan has no milestone row. A decision that a
   milestone adds waits for the end of the build.
7. Build: the plan has a milestone row.
8. Release: git has milestone commits after the last release tag.
9. Plan: none of the rows above.

An app that is command-line only (UI design `no`) has no UI design stage. Each page opens with a
second panel that folds and lists its parts, and shows one part at a time. The reviews copy the
text of the spec and the design, and change none:

- Spec review: the version, each user scenario with the functional requirements that name it,
  the requirements of no scenario, the non-functional requirements, and the UI screens.
- Design review: the libraries, the directory structure, the components, the data model, the UI
  screens and the external services (the last three only when the project has them).

Each other page names an ID with its kind and its file, such as "requirement PAY-001 in spec.md".
The decisions and findings of the runner come from the logs of the machine that ran the milestones.
So does the table of the time and the tokens of each milestone on the Build page: from
.claude/logs/timings.csv (one row for each run of a milestone) and .claude/logs/sessions.csv (one
row for each session). Each time is its share of the milestone's total, with the time in brackets.
Under it, the table of the measures (USER-35a) shows the value, the target and the trend of
Autonomy, Cost and Simplicity over the milestones, with each value off its target in red, and a
list gives each stop of a run with its cause.
The Build page also shows the table of docs/bugs.md: the known bugs, such as a timed test that
failed (RUN-54).
Under the table, a list says what each column means.

The Project page shows the whole project, at any stage:

- Principles: a summary of each principle of docs/workflow.html with its status at the last
  milestone, then a section for each, with its measures.
- Trace: each requirement with its design, code, tests, state and milestone.
- Data model: the Mermaid diagram of the design.
- Lines by module: a bar for the lines of each Python file of src/, grouped by the modules of the
  table Module boundaries of the design. A file of no module is under "Not in the design".
- The imports between the modules, and the classes.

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
import ast
import csv
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sherpa import documents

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
    "https://cdn.jsdelivr.net/npm/marked@18.3.0/lib/marked.umd.js",
    "sha384-hH4NOxDIQY57RnVrD2fqqLH/RL4DK2iPPnw/nHh2KuepyxA6z62hUUPNnuXf6AMX",
)
MERMAID = (
    "https://cdn.jsdelivr.net/npm/mermaid@12.4.0/dist/mermaid.min.js",
    "sha384-n1jHfucCtiftsu9hl/KCcarRUTI3jLj33rYUj5vXdu3PkUfNVZh6p9TcXnwiHLv/",
)
ANY_ID = re.compile(r"\b(?:[A-Z][A-Z0-9]*-\d{3,}|M\d+)\b")
KIND_AND_ID = re.compile(
    r"\b(?:(?:requirement|design decision|acceptance example|scenario|milestone)\s+)?"
    rf"({ANY_ID.pattern})"
)
STATE_LINE = re.compile(r"^([A-Z][A-Z0-9]*-\d{3,})\s+(tested|manual|planned|missing)$")
PLAN_ROW = re.compile(r"^\|\s*\*\*M(\d+)\*\*\s*([^|]*)\|")
MILESTONE_COMMIT = re.compile(r"^M(\d+): (?!blocked$|partial work$|review repairs$|test repairs$)")
RELEASE_TAG_GLOB = "v[0-9][0-9][0-9][0-9].[0-9][0-9].[0-9][0-9]*"
HEADING = re.compile(r"^(#{1,6})\s+(?:[\d.]+\s+)?(.*?)\s*$")
FENCE = "```"
CELL_SPLIT = re.compile(r"(?<!\\)\|")
STATUS = re.compile(r"^Status:\s*`?(\w+)`?\s*$")
ENTRY = re.compile(r"^- \*\*(Name|UI design|In scope|Out of scope):\*\*\s*(.*?)\s*$")
SUB_ITEM = re.compile(r"^\s+- (.*?)\s*$")
SCENARIO = re.compile(r"^### (SCN-\d{3,}):\s*(.*?)\s*$")
BLOCKED_ENTRY = "- **Blocked:**"
LOG_LINE = re.compile(r"^\W*(DECISION|FINDING):\s*(.*?)\W*$")
KINDS = {"EX": "acceptance example", "SCN": "scenario", "DEC": "design decision"}
FILES = {"EX": "spec.md", "SCN": "spec.md", "DEC": "design.md"}
LOG_DIR = Path(".claude") / "logs"
LOG_TIME = "%Y-%m-%d %H:%M:%S"  # the local time of timings.csv and sessions.csv
SESSION_GROUPS = {  # the kind of a session in sessions.csv, and its column in the table
    "test": "Test",
    "build": "Build",
    "test-fix": "Repair",
    "review-tests": "Repair",
    "rebuild": "Repair",
    "repair": "Repair",
    "retest": "Repair",
    "test-fault": "Repair",
    "review": "Review",
    "review-last": "Review",
}
CHECKS = "Runner checks"  # the time of a run outside its sessions
WAITING = "Waiting"  # from the end of a blocked or failed run to the next run of the milestone
# In the order of a run: the test session, the build, the review, the repairs.
TIME_COLUMNS = ("Test", "Build", "Review", "Repair", CHECKS, WAITING)
TOKEN_COLUMNS = ("input", "cache_write", "cache_read", "output")
RUN_HEADER = [  # in the order of the table of the runner, then the time of each step of a run
    "Milestone",
    "Title",
    "Model",
    "Effort",
    "Sessions",
    "Tokens",
    *TIME_COLUMNS,
    "Total",
    "Result",
]
MILLION, THOUSAND = 1_000_000, 1000
TIME_TERMS = (  # what each column of the table of time and tokens means
    ("Sessions", "the claude sessions of the milestone, in all its runs."),
    (
        "Tokens",
        "the input, cache write, cache read and output tokens of those sessions, with their "
        "subagents. Most are cache reads, which cost the least.",
    ),
    ("Test", "the test session, which writes the failing tests."),
    ("Build", "the build session, which makes them pass, and its retries."),
    ("Review", "the first review and the last review."),
    (
        "Repair",
        "the sessions that repair after a check, a review or a block: the repair of the tests "
        "after the runner's check, the tests and the code after the review, and the tests after "
        "your approval or a test fault.",
    ),
    (
        CHECKS,
        "the time of a run outside its sessions: the runner's own checks (ruff, mypy and the "
        "older tests), the branch, the worktree of the review, the merge and the push.",
    ),
    (
        WAITING,
        "from the end of a blocked or failed run to the next run of the milestone: mostly the "
        "wait for your approval.",
    ),
    ("Total", "all of the above. Each time is its share of the Total, with the time in brackets."),
    ("Result", "how the last run of the milestone ended."),
)
SLACK_SECONDS = 2.0  # a session that starts this close to a run still belongs to it
# USER-35a: the kinds of session that each measure of Simplicity counts.
BUILD_TRIES = frozenset({"build", "rebuild"})
TEST_ROUNDS = frozenset({"test", "test-fix", "review-tests", "retest", "test-fault"})
REPAIRS = frozenset({"repair"})
REVIEWS = frozenset({"review", "review-last"})
SESSION_TYPES = ("Test", "Build", "Review", "Repair")  # the groups of SESSION_GROUPS
STOPS = ("failed", "blocked")  # the results of timings.csv that stop a run
ZERO, FALLING = "0", "falling"  # the targets that a value can be off
UNDER_10, MOST_FAILURES = "under 10%", 0.10  # the target of the change failure rate
AT_LEAST_80, ALL = "80% or more", "100%"  # the targets of the branch and requirement coverage
LEAST_SHARES = {AT_LEAST_80: 0.80, ALL: 1.0}  # a share under its target is off the target
SESSION_TRAILER = "co-authored-by: claude"  # in the body of a commit that a session made
CODE_FOLDERS = ("src/", "tests/")
NUMSTAT_PARTS = 3  # the lines added, the lines deleted, the path
BUDGET_KEY = "check_budget_minutes"  # the setting of the budget of a full check
MINUTE = 60.0
CHECK_RUNS_SHOWN = 50  # the full checks on the trend line, the last ones
OVER_BUDGET_SHOWN = 10  # the full checks over the budget in the list, the last ones
SPARK_WIDTH, SPARK_HEIGHT, SPARK_PAD, SPARK_STEP = 240, 28, 5, 16  # pixels of a trend line
MEASURE_TERMS = (  # what the table of the measures shows
    ("Last", "the value of the last milestone that ran."),
    (
        "Trend",
        "the value of each milestone, from the first to the last that ran. Hover over a "
        "point for its milestone and its value.",
    ),
    (ZERO, "a value over 0 is off the target."),
    (FALLING, "a value over the median of the milestones before it is off the target."),
    (UNDER_10, "a share over 10% is off the target."),
    (AT_LEAST_80, "a share under 80% is off the target."),
    (ALL, "a share under 100% is off the target."),
    ("none", "the value has no target: read its trend."),
    ("Off target", "the value and its point are red, and the value says so."),
)

FOLD = "M10 3.5L5.5 8l4.5 4.5"  # the icons: a chevron to the left; turned when folded
CHECK = "M3 8.5l3 3 7-7"
PERSON = (
    "M8 2.2a2.8 2.8 0 1 1 0 5.6a2.8 2.8 0 1 1 0-5.6M2.5 14.5c.6-3 2.7-4.6 5.5-4.6s4.9 1.6 5.5 4.6"
)
OPENS = "M9 3h4v4M13 3L7 9M11 10v3H3V5h3"  # a file opens in a new tab
GO = "M6 3.5L10.5 8 6 12.5"
MISSES = "M8 3.5v5.5M8 12.2v.3"
NO_TARGET = "M4 8h8"
PRINCIPLES_LIST = re.compile(r"<dl class=[\"']principles[\"']>(.*?)</dl>", re.DOTALL)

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
PRINCIPLE = re.compile(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", re.DOTALL)
OUTSIDE = "Not in the design"  # the group of a file of src/ that no module of the table holds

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
    Stage("design-review", "Design review", review=True),
    Stage("plan", "Plan", review=False),
    Stage("build", "Build", review=False),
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


@dataclass(frozen=True)
class Spec:
    """The parts of docs/spec.md that the page shows."""

    approved: bool
    version: Version
    scenarios: tuple[tuple[str, str], ...]
    functional: tuple[Row, ...]
    non_functional: tuple[Row, ...]
    open_questions: tuple[str, ...]


@dataclass(frozen=True)
class Design:
    """The parts of docs/design.md that the page shows."""

    decisions: tuple[Row, ...]
    questions: tuple[str, ...]
    folders: tuple[list[str], list[list[str]]]
    modules: tuple[list[str], list[list[str]]]
    libraries: tuple[list[str], list[list[str]]]
    services: tuple[list[str], list[list[str]]]
    components: list[str]
    data_model: list[str]


@dataclass(frozen=True)
class Requirement:
    """One requirement of the spec, with what traces it: state, design, milestone, tests, code."""

    spec_id: str
    state: str
    design: list[str]
    milestones: list[str]
    tests: list[str]
    modules: list[str]


@dataclass(frozen=True)
class SourceFile:
    """One file of src/: its path from the project, its lines, its imports and its classes."""

    path: str
    lines: int
    imports: list[str]
    classes: list[tuple[str, str]]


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


def script_output(name: str, *args: str) -> subprocess.CompletedProcess[str] | None:
    """Return the result of a script of scripts/, run with this Python, or None without it."""
    if not (ROOT / "scripts" / name).is_file():
        return None
    return run([sys.executable, str(ROOT / "scripts" / name), *args])


# --- Markdown ------------------------------------------------------------------------------------


def section_of(lines: list[str], title: str) -> list[str]:
    """Return the lines under the first heading with this text, up to a heading of its level.

    The number of a heading ("## 4. User scenarios") is not part of its text. A line in a code
    block is never a heading.
    """
    found: list[str] = []
    level = 0
    in_code = False
    for line in lines:
        in_code ^= line.lstrip().startswith(FENCE)
        match = None if in_code else HEADING.match(line)
        if level:
            if match and len(match[1]) <= level:
                break
            found.append(line)
        elif match and match[2].lower() == title.lower():
            level = len(match[1])
    return found


def cells(line: str) -> list[str]:
    """Return the cells of a table line. A bar after a backslash stays in its cell."""
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip().replace("\\|", "|") for cell in CELL_SPLIT.split(inner)]


def first_table(lines: list[str]) -> tuple[list[str], list[list[str]]]:
    """Return the header and the rows of the first table of the lines.

    A row with no text (only spaces and `-`) is left out, and each row has one cell per column.
    """
    header: list[str] = []
    rows: list[list[str]] = []
    for line in lines:
        if not line.lstrip().startswith("|"):
            if header:
                break
            continue
        row = cells(line)
        if not header:
            header = row
        elif "".join(row).strip("-: "):
            rows.append((row + [""] * len(header))[: len(header)])
    return header, rows


def table_rows(lines: list[str]) -> list[Row]:
    """Return each row of the first table of the lines, by the header of each column."""
    header, rows = first_table(lines)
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


def read_spec() -> Spec:
    """Read the status, the version, the scenarios, the requirements and the open questions."""
    lines = read("docs/spec.md")
    status = next((match[1] for match in map(STATUS.match, lines) if match), "")
    scenarios = tuple((match[1], match[2]) for match in map(SCENARIO.match, lines) if match)
    functional = [
        row
        for row in documents.table(ROOT, "spec", "Functional requirements")
        if row.get("Status", "").lower() != "withdrawn"
    ]
    non_functional = [
        row
        for row in documents.table(ROOT, "spec", "Non-functional requirements")
        if row.get("Status", "").lower() != "withdrawn"
    ]
    _, questions = first_table(section_of(lines, "Open questions"))
    return Spec(
        status.lower() == "approved",
        read_version(lines),
        scenarios,
        tuple(functional),
        tuple(non_functional),
        tuple(row[0] for row in questions if row[0]),
    )


def read_design() -> Design:
    """Read the decisions, the open questions, the architecture tables and the diagrams."""
    lines = read("docs/design.md")
    questions = [
        row.get("Question", "") for row in documents.table(ROOT, "design", "Open design questions")
    ]
    return Design(
        tuple(documents.table(ROOT, "design", "Decisions")),
        tuple(question for question in questions if question.strip("- ")),
        first_table(section_of(lines, "Directory structure")),
        first_table(section_of(lines, "Rules modules")),
        first_table(section_of(lines, "Libraries")),
        first_table(section_of(lines, "External services")),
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
    return [
        ("version", not facts.version.filled or facts.released),
        ("spec", draft and (facts.open_questions > 0 or facts.requirements == 0)),
        ("ui", draft and facts.version.ui_design == "yes" and not facts.ui_index),
        ("spec-review", draft),
        ("design", facts.design_questions > 0 or facts.design_older),
        ("design-review", facts.proposed > 0 and facts.milestone_rows == 0),
        ("build", facts.milestone_rows > 0),
        ("release", facts.new_commits > 0),
    ]


def stage_of(facts: Facts) -> str:
    """Return the key of the stage of the user: the first true rule, or Plan when none is."""
    return next((key for key, true in stage_rules(facts) if true), "plan")


def stages_of(version: Version) -> list[Stage]:
    """Return the stages of a version. With UI design `no` it has no UI design stage."""
    return [stage for stage in STAGES if stage.key != "ui" or version.ui_design != "no"]


# --- the plan, the releases and the trace --------------------------------------------------------


def requirement_states() -> dict[str, str]:
    """Return each requirement and example ID with its state, from `spec_coverage.py`."""
    listing = script_output("spec_coverage.py")
    lines = listing.stdout.splitlines() if listing is not None else []
    matches = (STATE_LINE.match(line) for line in lines)
    return {match[1]: match[2] for match in matches if match}


def plan_rows() -> list[list[str]]:
    """Return the cells of each row of the table "Milestones at a glance", the milestone named."""
    rows: list[list[str]] = []
    for line in read("docs/plan.md"):
        match = PLAN_ROW.match(line)
        if match:
            row = cells(line)
            rows.append([f"{named('M' + match[1])}: {match[2].strip()}", *map(with_names, row[1:])])
    return rows


def known_bugs() -> tuple[list[str], list[list[str]]]:
    """Return the header and the rows of the table of docs/bugs.md (RUN-54)."""
    return first_table(read("docs/bugs.md"))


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


def log_lines() -> tuple[list[str], list[str]]:
    """Return the DECISION lines and the kept FINDING lines of the runner logs of this machine."""
    logs = ROOT / ".claude" / "logs"
    found: dict[str, list[str]] = {"DECISION": [], "FINDING": []}
    for path in sorted(logs.glob("M*.log")) if logs.is_dir() else []:
        keeps_findings = path.stem.endswith("review-last")
        for match in map(LOG_LINE.match, path.read_text(encoding="utf-8").splitlines()):
            if match and (match[1] == "DECISION" or keeps_findings):
                found[match[1]].append(f"{path.name}: {with_names(match[2])}")
    return found["DECISION"], found["FINDING"]


@dataclass
class MilestoneTime:
    """The time and the tokens of one milestone over all its runs, from the logs of the runner.

    seconds holds the time of each column of TIME_COLUMNS; tokens is None when no session of the
    milestone has token counts.
    """

    id: str
    title: str = ""
    model: str = ""
    effort: str = ""
    result: str = ""
    sessions: int = 0
    tokens: int | None = None
    seconds: dict[str, float] = field(default_factory=lambda: dict.fromkeys(TIME_COLUMNS, 0.0))
    stops: list[tuple[str, str]] = field(default_factory=list)  # the result and reason of each
    kinds: dict[str, int] = field(default_factory=dict)  # the count of each kind of session
    type_tokens: dict[str, int] = field(default_factory=dict)  # the tokens of each session type
    spec_refusals: int = 0  # USER-35c: the refused changes of the spec
    fixes_needed: int = 0  # the merged fix milestones that name this milestone
    flaky: int = 0  # the flaky tests that check.py found during its runs
    human_lines: int = 0  # the lines in src/ and tests/ of commits that no session made
    failure_rate: float | None = None  # the share of the merged milestones up to it with a fix
    branches: float | None = None  # USER-35d: the branch coverage of its last full check
    requirements: float | None = None  # the requirements with a test, at its last full check

    def add_run(self, run: Row) -> None:
        """Keep the model, the effort and the result of a run of timings.csv, and its stop."""
        self.model, self.effort = run.get("model", ""), run.get("effort", "")
        self.result = run.get("result", "")
        if self.result in STOPS:
            self.stops.append((self.result, run.get("reason") or ""))

    def add_session(self, session: Row) -> float:
        """Add a session of sessions.csv to its column, its kind and its tokens; return its time."""
        seconds = number(session.get("seconds"))
        kind = session.get("kind", "")
        group = SESSION_GROUPS.get(kind, "Build")
        self.seconds[group] += seconds
        self.sessions += 1
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        if all(session.get(column) for column in TOKEN_COLUMNS):
            tokens = sum(int(number(session.get(column))) for column in TOKEN_COLUMNS)
            self.tokens = (self.tokens or 0) + tokens
            self.type_tokens[group] = self.type_tokens.get(group, 0) + tokens
        return seconds

    def stop_count(self, result: str) -> int:
        """Return the count of the runs of the milestone that ended with this result."""
        return sum(1 for outcome, _ in self.stops if outcome == result)

    def kind_count(self, kinds: frozenset[str]) -> int:
        """Return the count of the sessions of these kinds."""
        return sum(count for kind, count in self.kinds.items() if kind in kinds)

    def total(self) -> float:
        """Return the whole time of the milestone: runs, waits, and sessions outside a run."""
        return sum(self.seconds.values())


def log_rows(name: str) -> list[Row]:
    """Return the rows of a CSV file of the runner logs, or none when it is missing or bad."""
    path = ROOT / LOG_DIR / name
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except (OSError, csv.Error, UnicodeDecodeError):
        return []


def log_time(text: str) -> float | None:
    """Return a local time of the logs as seconds, or None when it is not one."""
    try:
        return datetime.strptime(text.strip(), LOG_TIME).timestamp()
    except ValueError:
        return None


def number(text: str | None) -> float:
    """Return the number in a cell of the logs, or 0 when the cell has none."""
    try:
        return float(text or 0)
    except ValueError:
        return 0.0


type Windows = dict[str, list[tuple[float, float]]]  # the start and end of each run, by milestone


def add_runs(times: dict[str, MilestoneTime], runs: list[Row]) -> Windows:
    """Add each run of timings.csv to its milestone, and return the windows of the runs.

    A run counts first as the runner's checks; add_sessions takes the time of its sessions out.
    The waiting time is the gap from the end of one run of a milestone to its next run.
    """
    windows: Windows = {}
    for run in runs:
        start = log_time(run.get("start", ""))
        if start is None or not run.get("id"):
            continue
        item = times.setdefault(run["id"], MilestoneTime(run["id"]))
        item.add_run(run)
        seconds = number(run.get("seconds"))
        earlier = windows.setdefault(item.id, [])
        if earlier:
            item.seconds[WAITING] += max(0.0, start - earlier[-1][1])
        earlier.append((start, start + seconds))
        item.seconds[CHECKS] += seconds
    return windows


def add_sessions(
    times: dict[str, MilestoneTime],
    sessions: list[Row],
    windows: Windows,
) -> None:
    """Add each session of sessions.csv to its column; the rest of a run is the runner's checks.

    A session outside every run of its milestone (a chat step) adds its own time to the total.
    """
    for session in sessions:
        identifier, start = session.get("id", ""), log_time(session.get("start", ""))
        if not identifier or start is None:
            continue
        item = times.setdefault(identifier, MilestoneTime(identifier))
        seconds = item.add_session(session)
        runs = windows.get(identifier, [])
        if any(begin - SLACK_SECONDS <= start <= end for begin, end in runs):
            item.seconds[CHECKS] -= seconds
    for item in times.values():
        item.seconds[CHECKS] = max(0.0, item.seconds[CHECKS])


def add_events(times: dict[str, MilestoneTime], windows: Windows) -> None:
    """Add the events of .claude/logs/events.csv to their milestones (USER-35c).

    A refused change of the spec has its milestone. A merged fix milestone names the milestones
    that it fixes. A flaky test of check.py belongs to the milestone whose run held its time.
    """
    for row in log_rows("events.csv"):
        event, identifier, detail = row.get("event", ""), row.get("id", ""), row.get("detail", "")
        if event == "spec-refused" and identifier in times:
            times[identifier].spec_refusals += 1
        elif event == "fixes" and detail in times:
            times[detail].fixes_needed += 1
        elif event == "flaky":
            for item in milestones_at(times, windows, row.get("start", "")):
                item.flaky += 1


def milestones_at(
    times: dict[str, MilestoneTime], windows: Windows, text: str
) -> list[MilestoneTime]:
    """Return the milestones whose runs held a time of the logs, such as a full check."""
    start = log_time(text)
    if start is None:
        return []
    return [
        times[name]
        for name, runs in windows.items()
        if name in times and any(begin <= start <= end for begin, end in runs)
    ]


def share_of(text: str | None) -> float | None:
    """Return a share of the logs, such as 0.8125, or None for an empty or a wrong value."""
    try:
        return float(text) if text else None
    except ValueError:
        return None


def add_coverage(times: dict[str, MilestoneTime], windows: Windows) -> None:
    """Give each milestone the coverage of the last full check in its runs (USER-35d).

    check.py adds a row to .claude/logs/coverage.csv after each full pass of pytest.
    """
    for row in log_rows("coverage.csv"):
        branches, requirements = share_of(row.get("branches")), share_of(row.get("requirements"))
        for item in milestones_at(times, windows, row.get("start", "")):
            item.branches = item.branches if branches is None else branches
            item.requirements = item.requirements if requirements is None else requirements


def human_line_counts() -> dict[str, int]:
    """Return the lines in src/ and tests/ of the commits that no session made, by milestone.

    A commit of a session has the subject of a milestone (`M<n>: ...`) or the trailer of Claude.
    The lines of the commits by hand before a milestone commit belong to that milestone. The first
    commit of the project does not count: /project-init made it.
    """
    log = run(["git", "log", "--reverse", "--format=%x1e%H%x1f%P%x1f%s%x1f%b%x1f", "--numstat"])
    counts: dict[str, int] = {}
    pending = 0
    for record in log.stdout.split("\x1e")[1:]:
        _, parents, subject, body, numstat = (record.split("\x1f") + [""] * 5)[:5]
        milestone = MILESTONE_COMMIT.match(subject)
        if milestone:
            counts.setdefault(f"M{milestone[1]}", pending)
            pending = 0
        elif parents.strip() and SESSION_TRAILER not in body.lower():
            pending += changed_lines(numstat)
    return counts


def changed_lines(numstat: str) -> int:
    """Return the lines added and deleted in src/ and tests/ of the numstat of one commit."""
    total = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == NUMSTAT_PARTS and parts[2].startswith(CODE_FOLDERS):
            total += sum(int(part) for part in parts[:2] if part.isdigit())
    return total


def add_failure_rate(times: list[MilestoneTime]) -> None:
    """Give each milestone the share of the merged milestones up to it that needed a fix."""
    merged = needed = 0
    for item in times:
        if item.result == "done":
            merged += 1
            needed += 1 if item.fixes_needed else 0
        item.failure_rate = needed / merged if merged else None


def milestone_titles() -> dict[str, str]:
    """Return the title of each milestone: from the plan, else from the commit that finished it."""
    titles: dict[str, str] = {}
    for _, identifier, subject in milestone_commits():
        titles.setdefault(identifier, subject.partition(": ")[2])
    for line in read("docs/plan.md"):
        match = PLAN_ROW.match(line)
        if match:
            titles[f"M{match[1]}"] = match[2].strip()
    return titles


def milestone_times() -> list[MilestoneTime]:
    """Return the time and the tokens of each milestone in the logs, in the order of its runs."""
    times: dict[str, MilestoneTime] = {}
    windows = add_runs(times, log_rows("timings.csv"))
    add_sessions(times, log_rows("sessions.csv"), windows)
    if not times:
        return []
    add_events(times, windows)
    add_coverage(times, windows)
    titles, lines = milestone_titles(), human_line_counts()
    for item in times.values():
        item.title = titles.get(item.id, "")
        item.human_lines = lines.get(item.id, 0)
    add_failure_rate(list(times.values()))
    return list(times.values())


def duration(seconds: float) -> str:
    """Return a time such as "1h 05m", "12m" or "40s"."""
    whole = round(seconds)
    hours, minutes = whole // 3600, whole % 3600 // 60
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m" if minutes else f"{whole}s"


def share(part: float, total: float) -> str:
    """Return the share of a part as "42% (12m)", or "-" when the part is nothing."""
    if part <= 0 or total <= 0:
        return "-"
    return f"{round(100 * part / total)}% ({duration(part)})"


def token_count(tokens: int | None) -> str:
    """Return a count of tokens such as "14.3M" or "820k", or "-" when there is none."""
    if tokens is None:
        return "-"
    if tokens >= MILLION:
        return f"{tokens / MILLION:.1f}M"
    return f"{round(tokens / THOUSAND)}k" if tokens >= THOUSAND else str(tokens)


def time_row(item: MilestoneTime) -> list[str]:
    """Return the cells of one milestone, or of the Total row, in the order of RUN_HEADER."""
    total = item.total()
    return [
        named(item.id) if ANY_ID.fullmatch(item.id) else item.id,
        item.title,
        item.model,
        item.effort,
        str(item.sessions),
        token_count(item.tokens),
        *(share(item.seconds[column], total) for column in TIME_COLUMNS),
        duration(total),
        item.result,
    ]


def time_table(times: list[MilestoneTime]) -> str:
    """Return the table of the time and the tokens of each milestone, with a Total row."""
    rows = [time_row(item) for item in times]
    if times:
        total = MilestoneTime("Total", sessions=sum(item.sessions for item in times))
        counted_tokens = [item.tokens for item in times if item.tokens is not None]
        total.tokens = sum(counted_tokens) if counted_tokens else None
        for column in TIME_COLUMNS:
            total.seconds[column] = sum(item.seconds[column] for item in times)
        rows.append(time_row(total))
    return table(RUN_HEADER, rows, "No milestone has run on this machine yet.", "nowrap")


@dataclass(frozen=True)
class Measure:
    """One measure of the build page: its principle, its target, and how to read and show it.

    target is ZERO, FALLING, or a text when the measure has no target that a value can be off.
    """

    name: str
    principle: str
    target: str
    value: Callable[[MilestoneTime], float | None]
    shown: Callable[[float], str]


def count(value: float) -> str:
    """Return a count, such as "3"."""
    return str(round(value))


def percent(value: float) -> str:
    """Return a share, such as "42%"."""
    return f"{round(100 * value)}%"


def percent_down(value: float) -> str:
    """Return a share rounded down, so that 99.6% never shows as "100%"."""
    return f"{math.floor(100 * value)}%"


def checks_share(item: MilestoneTime) -> float | None:
    """Return the share of the runner's checks in the time of a milestone, or None with no time."""
    total = item.total()
    return item.seconds[CHECKS] / total if total > 0 else None


def type_tokens(group: str) -> Callable[[MilestoneTime], float | None]:
    """Return the reader of the tokens of one session type, None when none has token counts."""
    return lambda item: item.type_tokens.get(group)


def tokens_shown(value: float) -> str:
    """Return a count of tokens, such as "14.3M"."""
    return token_count(round(value))


MEASURES = (  # USER-35a and USER-35c, in the order of the principles, then Quality
    Measure("Refused changes of the spec", "Intent", ZERO, lambda m: m.spec_refusals, count),
    Measure(
        "Lines from commits that no session made", "Method", ZERO, lambda m: m.human_lines, count
    ),
    Measure("Bugs found after the merge", "Independence", ZERO, lambda m: m.fixes_needed, count),
    Measure("Branch coverage", "Proof", AT_LEAST_80, lambda m: m.branches, percent_down),
    Measure("Requirement coverage", "Proof", ALL, lambda m: m.requirements, percent_down),
    Measure("Failed stops", "Autonomy", ZERO, lambda m: m.stop_count("failed"), count),
    Measure(
        "Blocked stops",
        "Autonomy",
        "none: a decision of the human",
        lambda m: m.stop_count("blocked"),
        count,
    ),
    Measure("Wait for the human", "Autonomy", "none", lambda m: m.seconds[WAITING], duration),
    Measure("Time of the milestone", "Cost", "none", MilestoneTime.total, duration),
    Measure("Tokens", "Cost", "none", lambda m: m.tokens, tokens_shown),
    Measure("Share of the runner checks", "Cost", "none", checks_share, percent),
    *(
        Measure(
            f"Tokens of the {group.lower()} sessions",
            "Cost",
            "none",
            type_tokens(group),
            tokens_shown,
        )
        for group in SESSION_TYPES
    ),
    Measure("Sessions", "Simplicity", FALLING, lambda m: m.sessions, count),
    Measure("Build tries", "Simplicity", FALLING, lambda m: m.kind_count(BUILD_TRIES), count),
    Measure("Test rounds", "Simplicity", FALLING, lambda m: m.kind_count(TEST_ROUNDS), count),
    Measure("Repairs", "Simplicity", FALLING, lambda m: m.kind_count(REPAIRS), count),
    Measure("Reviews", "Simplicity", FALLING, lambda m: m.kind_count(REVIEWS), count),
    Measure("Change failure rate", "Quality", UNDER_10, lambda m: m.failure_rate, percent),
    Measure("Flaky tests", "Quality", ZERO, lambda m: m.flaky, count),
)


def off_target(target: str, values: list[float], index: int) -> bool:
    """Tell whether the value at index is off its target, against the values before it."""
    value = values[index]
    if target == ZERO:
        return value > 0
    if target == UNDER_10:
        return value > MOST_FAILURES
    if target in LEAST_SHARES:
        return value < LEAST_SHARES[target]
    if target == FALLING and index > 0:
        earlier = sorted(values[:index])
        middle = len(earlier) // 2
        median = (
            earlier[middle] if len(earlier) % 2 else (earlier[middle - 1] + earlier[middle]) / 2
        )
        return value > median
    return False


type Point = tuple[str, float, bool]  # the label, the value, and whether it is off target


def measure_points(measure: Measure, times: list[MilestoneTime]) -> list[Point]:
    """Return the point of each milestone that has a value of the measure, in the order of runs."""
    known = [(item.id, value) for item in times if (value := measure.value(item)) is not None]
    values = [float(value) for _, value in known]
    return [
        (f"milestone {identifier}", values[index], off_target(measure.target, values, index))
        for index, (identifier, _) in enumerate(known)
    ]


def point_label(shown: Callable[[float], str], point: Point) -> str:
    """Return the text of one point, such as "milestone M3: 2 (off target)"."""
    label, value, off = point
    return f"{label}: {shown(value)}" + (" (off target)" if off else "")


def spark_line(name: str, points: list[Point], shown: Callable[[float], str]) -> str:
    """Return the trend of a measure as a small SVG line, with a point for each milestone.

    A point off its target is red. Each point has its milestone and its value as a tooltip.
    """
    width = min(SPARK_WIDTH, 2 * SPARK_PAD + SPARK_STEP * max(1, len(points) - 1))
    values = [value for _, value, _ in points]
    low, high = min(values), max(values)
    step = (width - 2 * SPARK_PAD) / (len(points) - 1) if len(points) > 1 else 0.0
    rise = SPARK_HEIGHT - 2 * SPARK_PAD
    spots = [
        (
            SPARK_PAD + index * step if len(points) > 1 else width / 2,
            SPARK_PAD + rise * (1 - (value - low) / (high - low) if high > low else 0.5),
        )
        for index, value in enumerate(values)
    ]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in spots)
    marks = "".join(
        f"<circle class='point{' off' if point[2] else ''}' cx='{x:.1f}' cy='{y:.1f}' r='4'>"
        f"<title>{escape(point_label(shown, point))}</title></circle>"
        for point, (x, y) in zip(points, spots, strict=True)
    )
    series = ", ".join(f"{label}: {shown(value)}" for label, value, _ in points)
    return (
        f"<svg class='spark' width='{width:.0f}' height='{SPARK_HEIGHT}' role='img'>"
        f"<title>{escape(name)}: {escape(series)}</title>"
        f"<polyline points='{line}'/>{marks}</svg>"
    )


def measure_row(measure: Measure, times: list[MilestoneTime], principle: bool = True) -> str:
    """Return the table row of one measure: its principle, its target, its last value, its trend."""
    points = measure_points(measure, times)
    if points:
        last = points[-1]
        style = " class='off'" if last[2] else ""
        last_cell = f"<td{style}>{escape(point_label(measure.shown, last))}</td>"
        trend = f"<td>{spark_line(measure.name, points, measure.shown)}</td>"
    else:
        last_cell, trend = "<td>-</td>", "<td>-</td>"
    cells = (
        (measure.name, measure.principle, measure.target)
        if principle
        else (
            measure.name,
            measure.target,
        )
    )
    named_cells = "".join(f"<td>{escape(cell)}</td>" for cell in cells)
    return f"<tr>{named_cells}{last_cell}{trend}</tr>"


def measures_table(
    times: list[MilestoneTime], measures: Iterable[Measure] = MEASURES, principle: bool = True
) -> str:
    """Return the table of the measures, with a column of their principle or without it."""
    if not times:
        return quiet("No milestone has run on this machine yet.")
    names = ("Measure", "Principle", "Target", "Last", "Trend")
    head = "".join(f"<th>{name}</th>" for name in names if principle or name != "Principle")
    body = "".join(measure_row(measure, times, principle) for measure in measures)
    return (
        f"<div class='wide'><table class='measures'><thead><tr>{head}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def stop_lines(times: list[MilestoneTime]) -> list[str]:
    """Return each stop of a run, with its milestone, its result and its cause."""
    return [
        f"{named(item.id)}: {result}: {reason or 'no cause in the log'}"
        for item in times
        for result, reason in item.stops
    ]


type CheckRun = tuple[str, float, str, str]  # the start, the seconds, the result and the caller


def check_budget() -> float | None:
    """Return the budget of a full check in seconds, from config/sherpa.json, or None (USER-35b).

    The budget has no default number: a value from the runs of one project would fit sherpa to it.
    """
    try:
        settings = json.loads((ROOT / "config" / "sherpa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    minutes = settings.get(BUDGET_KEY) if isinstance(settings, dict) else None
    if isinstance(minutes, bool) or not isinstance(minutes, int | float) or minutes <= 0:
        return None
    return float(minutes) * MINUTE


def check_runs() -> list[CheckRun]:
    """Return each full run of check.py in .claude/logs/checks.csv, in the order of the file."""
    return [
        (
            row.get("start", ""),
            number(row.get("seconds")),
            row.get("result", ""),
            row.get("caller", ""),
        )
        for row in log_rows("checks.csv")
        if log_time(row.get("start", "")) is not None
    ]


def slowest_by_start() -> dict[str, list[tuple[str, float]]]:
    """Return the slowest tests of each full run in .claude/logs/slowest.csv, by its start."""
    slowest: dict[str, list[tuple[str, float]]] = {}
    for row in log_rows("slowest.csv"):
        slowest.setdefault(row.get("start", ""), []).append(
            (row.get("test", ""), number(row.get("seconds")))
        )
    return slowest


def run_label(run: CheckRun) -> str:
    """Return the name of a full run: its start to the minute and its caller."""
    return f"{run[0][:16]} ({run[3] or 'session'})"


def over_budget_items(runs: list[CheckRun], budget: float) -> str:
    """Return the runs over the budget, the last first, each with its slowest tests."""
    slowest = slowest_by_start()
    over = [run for run in runs if run[1] > budget][-OVER_BUDGET_SHOWN:]
    if not over:
        return ""
    body = "".join(
        f"<li>{escape(run_label(run))}: {escape(duration(run[1]))} ({escape(run[2])})"
        + items(
            (f"{test}: {duration(seconds)}" for test, seconds in slowest.get(run[0], [])),
            "No slowest tests in the log.",
        )
        + "</li>"
        for run in reversed(over)
    )
    return f"<h4>Over the budget, with the slowest tests</h4><ul>{body}</ul>"


def check_time_section() -> str:
    """Return the time of each full check, against the budget when there is one (USER-35b)."""
    runs = check_runs()[-CHECK_RUNS_SHOWN:]
    if not runs:
        return quiet("No full check has run on this machine yet.")
    budget = check_budget()
    points: list[Point] = [
        (run_label(run), run[1], budget is not None and run[1] > budget) for run in runs
    ]
    last = points[-1]
    style = " class='off'" if last[2] else ""
    rule = (
        f"Budget: {duration(budget)}. A full check over it is red."
        if budget is not None
        else f"No budget: set {BUDGET_KEY} in config/sherpa.json, in minutes, after the trial runs."
    )
    return (
        quiet(f"The last {len(runs)} full runs of check.py, from .claude/logs/checks.csv. {rule}")
        + f"<p{style}>Last: {escape(point_label(duration, last))}</p>"
        + spark_line("Time of each full check", points, duration)
        + (over_budget_items(runs, budget) if budget is not None else "")
    )


def consistency_problems() -> list[str]:
    """Return the problems of `spec_coverage.py --consistency`, each ID named."""
    done = script_output("spec_coverage.py", "--consistency")
    problems = done.stdout if done is not None and done.returncode else ""
    return [with_names(line) for line in problems.splitlines() if line.strip()]


def release_rows() -> list[Row]:
    """Return each row of docs/releases.md, by the header of each column."""
    return table_rows(read("docs/releases.md"))


def milestone_commits(since_last_release: bool = False) -> list[tuple[str, str, str]]:
    """Return the hash, the milestone and the subject of each commit that finished a milestone.

    The newest commit comes first. With since_last_release, only the commits after the last
    release tag.
    """
    span = ["HEAD"]
    if since_last_release:
        tag = run(["git", "describe", "--tags", "--abbrev=0", "--match", RELEASE_TAG_GLOB, "HEAD"])
        span = [f"{tag.stdout.strip()}..HEAD"] if tag.returncode == 0 else ["HEAD"]
    commits: list[tuple[str, str, str]] = []
    for line in run(["git", "log", "--format=%H%x09%s", *span]).stdout.splitlines():
        sha, _, subject = line.partition("\t")
        match = MILESTONE_COMMIT.match(subject)
        if match:
            commits.append((sha, f"M{match[1]}", subject))
    return commits


def refs_of_commit(sha: str) -> list[str]:
    """Return the IDs of the Refs entry that a commit deleted from docs/plan.md."""
    diff = run(["git", "show", "--format=", sha, "--", "docs/plan.md"]).stdout.splitlines()
    refs = [line for line in diff if line.startswith("-- **Refs:**")]
    return ANY_ID.findall(" ".join(refs))


def milestones_by_requirement() -> dict[str, list[str]]:
    """Return the milestones of each requirement: open blocks of the plan, then finished ones."""
    found: dict[str, list[str]] = {}
    current = ""
    for line in read("docs/plan.md"):
        heading = re.match(r"^### (M\d+)\b", line)
        current = heading[1] if heading else current
        for spec_id in ANY_ID.findall(line) if line.startswith("- **Refs:**") else []:
            found.setdefault(spec_id, []).append(current)
    for sha, number, _ in milestone_commits():
        for spec_id in refs_of_commit(sha):
            found.setdefault(spec_id, []).append(number)
    return found


def design_by_requirement() -> dict[str, list[str]]:
    """Return the design decisions and test-design rows that cite each requirement."""
    found: dict[str, list[str]] = {}
    for line in read("docs/design.md"):
        if not line.startswith("|"):
            continue
        decision = re.match(r"^\|\s*(DEC-\d{3,})\s*\|", line)
        label = named(decision[1]) if decision else "a table row of design.md"
        for spec_id in {i for i in ANY_ID.findall(line) if not i.startswith(("DEC-", "M"))}:
            labels = found.setdefault(spec_id, [])
            if label not in labels:
                labels.append(label)
    return found


def test_names() -> list[str]:
    """Return the name of each Python test under tests/."""
    names: list[str] = []
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        names += re.findall(
            r"^\s*(?:async\s+)?def\s+(test_\w+)", path.read_text(encoding="utf-8"), re.MULTILINE
        )
    return names


def tests_of(spec_id: str, names: Iterable[str]) -> list[str]:
    """Return the tests whose name carries an ID, such as test_pay_001_... for PAY-001."""
    key = spec_id.lower().replace("-", "_")
    return [name for name in names if re.search(rf"(?:^|_){key}(?:_|$)", name)]


def trace(states: dict[str, str], files: list[SourceFile]) -> list[Requirement]:
    """Return the trace of each requirement of the spec (examples left out)."""
    design, milestones, names = design_by_requirement(), milestones_by_requirement(), test_names()
    modules = module_citations(files)
    return [
        Requirement(
            spec_id,
            state,
            design.get(spec_id, []),
            sorted(set(milestones.get(spec_id, []))),
            tests_of(spec_id, names),
            modules.get(spec_id, []),
        )
        for spec_id, state in states.items()
        if not spec_id.startswith("EX-")
    ]


# --- the code map --------------------------------------------------------------------------------


def source_file(path: Path) -> SourceFile:
    """Read one Python file of src/: its lines, the modules it imports, its classes."""
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            imports.append(node.module)
    classes = [
        (node.name, (ast.get_docstring(node) or "").split("\n")[0])
        for node in tree.body
        if isinstance(node, ast.ClassDef)
    ]
    relative = path.relative_to(ROOT).as_posix()
    return SourceFile(relative, len(text.splitlines()), imports, classes)


def source_files() -> list[SourceFile]:
    """Return every Python file of src/ that parses."""
    files: list[SourceFile] = []
    for path in sorted((ROOT / "src").rglob("*.py")):
        try:
            files.append(source_file(path))
        except SyntaxError:
            continue  # ruff reports the error; the map shows the files that parse
    return files


def module_citations(files: list[SourceFile]) -> dict[str, list[str]]:
    """Return the files whose module docstring cites each ID."""
    found: dict[str, list[str]] = {}
    for file in files:
        docstring = (
            ast.get_docstring(ast.parse((ROOT / file.path).read_text(encoding="utf-8"))) or ""
        )
        for spec_id in set(ANY_ID.findall(docstring)):
            found.setdefault(spec_id, []).append(file.path)
    return found


def boundary_table() -> dict[str, set[str]]:
    """Return each module of the table "Module boundaries" of the design, and what it may import."""
    table: dict[str, set[str]] = {}
    for line in section_of(read("docs/design.md"), "Module boundaries"):
        if line.startswith("|") and "`" in line:
            row = [cell.strip("`") for cell in cells(line)]
            table[dotted(row[0])] = {dotted(name) for name in row[1].split(",")} - {"", "none"}
    return table


def dotted(path: str) -> str:
    """Return a module path (`src/payments`, `src/clock.py`) as a dotted name (`src.payments`)."""
    name = Path(path.strip().strip("`").strip("/"))
    return ".".join(name.with_suffix("").parts) if name.parts else ""


def owner(name: str, modules: Iterable[str]) -> str:
    """Return the most specific module of the table that holds a dotted name, or ''."""
    holders = [module for module in modules if f"{name}.".startswith(f"{module}.")]
    return max(holders, key=len, default="")


def import_edges(
    files: list[SourceFile], table: dict[str, set[str]]
) -> list[tuple[str, str, bool]]:
    """Return each import between two modules of the table, and whether the table permits it."""
    edges: set[tuple[str, str, bool]] = set()
    for file in files:
        home = owner(dotted(file.path), table)
        for target in (owner(name, table) for name in file.imports) if home else ():
            if target and target != home:
                edges.add((home, target, target in table[home]))
    return sorted(edges)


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


def table(header: list[str], rows: list[list[str]], empty: str, kind: str = "") -> str:
    """Render rows as an HTML table, or a muted sentence when there is none.

    kind is the class of the table: "nowrap" keeps each cell on one line, and the table scrolls.
    """
    if not rows:
        return quiet(empty)
    head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
    body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rows)
    rows_html = f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
    css = f" class='{kind}'" if kind else ""
    return f"<div class='wide'><table{css}>{rows_html}</table></div>"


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


def scenario_ids(row: Row, known: set[str]) -> set[str]:
    """Return the scenarios of the spec that a requirement names in its Scenarios column."""
    return set(re.findall(r"SCN-\d{3,}", row.get("Scenarios", ""))) & known


def spec_review_view(spec: Spec, names: list[str]) -> str:
    """Return the spec review: the version, the scenarios, the other requirements, the screens."""
    known = {scn for scn, _ in spec.scenarios}
    blocks = "".join(
        f"<h4>{escape(scn)}: {escape(title)}</h4>"
        + requirement_items(row for row in spec.functional if scn in scenario_ids(row, known))
        for scn, title in spec.scenarios
    )
    other = [row for row in spec.functional if not scenario_ids(row, known)]
    parts = [
        ("version", "Version and scope", version_block(spec.version)),
        (
            "scenarios",
            f"User scenarios ({len(spec.scenarios)})",
            blocks or quiet("The spec has no user scenario yet."),
        ),
        (
            "other",
            f"Other requirements ({len(other)})",
            quiet("Functional requirements that no scenario names.") + requirement_items(other),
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
        "chat, one question at a time. You approve the whole spec once."
    )
    return parted("spec-review", f"Spec review: {spec.version.name}", quiet(intro), parts)


def design_review_view(design: Design, version: Version, names: list[str]) -> str:
    """Return the design review: libraries, folders, modules, components, data, UI, services."""
    libraries, folders, services = design.libraries, design.folders, design.services
    parts = [
        ("libraries", "Libraries", table(*libraries, "The design names no library.")),
        ("folders", "Directory structure", table(*folders, "The design has no folder table.")),
        ("modules", "Rules modules", table(*design.modules, "The design names no module.")),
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
        "the chat, one question at a time."
    )
    return parted("design-review", f"Design review: {version.name}", quiet(intro), parts)


def ui_parts(names: list[str]) -> list[Part]:
    """Return a part for each saved UI screen, shown wide, or one part that says there is none."""
    if not names:
        return [("screens", "Screens", quiet(f"No screen is saved in {UI_DIR}/ yet."))]
    return [
        (name.removesuffix(".html"), name, f"<div class='screen'>{screen_figure(name)}</div>")
        for name in names
    ]


def build_view(
    plan_table: str, plan_count: int, problems: list[str], times: list[MilestoneTime]
) -> str:
    """Return the Build page: the plan, the time and the measures, the stops and the logs."""
    decisions, findings = log_lines()
    stops, blocked, bugs = stop_lines(times), blocked_milestones(), known_bugs()
    uncommitted = run(["git", "status", "--porcelain", "--", "docs"]).stdout.strip()
    warning = (
        quiet("docs/ has uncommitted changes: commit them before a run.") if uncommitted else ""
    )
    logs = quiet("From the runner logs of this machine.")
    parts: list[Part] = [
        ("plan", f"Milestones ({plan_count})", plan_table),
        (
            "time",
            "Time and tokens",
            quiet("From .claude/logs/timings.csv and sessions.csv of this machine.")
            + time_table(times)
            + items((f"{term}: {meaning}" for term, meaning in TIME_TERMS), ""),
        ),
        (
            "measures",
            f"Measures ({len(MEASURES)})",
            quiet(
                "From the same logs. Each measure shows its value, its target and its trend "
                "over the milestones, in the order of their runs."
            )
            + measures_table(times)
            + items((f"{term}: {meaning}" for term, meaning in MEASURE_TERMS), ""),
        ),
        ("stops", f"Stops and their causes ({len(stops)})", items(stops, "No run stopped.")),
        ("checks", "Time of each full check", check_time_section()),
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
        ("decisions", f"Decisions ({len(decisions)})", logs + items(decisions, "None.")),
        (
            "findings",
            f"Findings of the last reviews ({len(findings)})",
            logs + items(findings, "None."),
        ),
        (
            "problems",
            f"Problems that stop the runner ({len(problems)})",
            items(problems, "None."),
        ),
    ]
    return parted("build", "Build", warning, parts)


def stage_views(spec: Spec, design: Design, names: list[str], times: list[MilestoneTime]) -> str:
    """Return the page of each stage that is not a review, each with its parts."""
    version = spec.version
    known = {scn for scn, _ in spec.scenarios}
    no_scenario = sum(1 for row in spec.functional if not scenario_ids(row, known))
    questions = [with_names(question) for question in spec.open_questions]
    design_questions = [with_names(question) for question in design.questions]
    proposed = [
        named(row.get("ID", "")) for row in design.decisions if row.get("Status") == "Proposed"
    ]
    rows, problems = plan_rows(), consistency_problems()
    commits = milestone_commits(since_last_release=True)
    last = commits[0][1] if commits else "M<n>"
    plan_header = ["Milestone", "Description", "Model", "Effort", "Human test", "Status"]
    plan_table = table(plan_header, rows, "No milestone is planned.")
    problem_part = (
        "problems",
        f"Problems that stop the runner ({len(problems)})",
        items(problems, "None."),
    )
    done = [with_names(subject) for _, _, subject in commits]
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
                        f"{counted(len(spec.functional), 'functional requirement')} "
                        f"({no_scenario} with no scenario) and "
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
            build_view(plan_table, len(rows), problems, times),
            parted(
                "release",
                "Release",
                "",
                [
                    (
                        "command",
                        "The release",
                        f"<p>One release ends version {escape(version.name)}: "
                        f"<code>python scripts/release.py {escape(last)}</code>. A fix after the "
                        "release goes into the next version.</p>",
                    ),
                    (
                        "done",
                        f"Milestones done since the last release ({len(done)})",
                        items(done, "None yet."),
                    ),
                ],
            ),
        ]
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


def principles() -> list[tuple[str, str]]:
    """Return each principle of the philosophy in docs/workflow.html, with its text.

    Then each other principle that a measure names, such as Quality, which is not a principle.
    """
    found = PRINCIPLES_LIST.search("\n".join(read("docs/workflow.html")))
    listed = [
        (html.unescape(re.sub(r"<[^>]+>", "", name)).strip(), html.unescape(text).strip())
        for name, text in PRINCIPLE.findall(found[1] if found else "")
    ]
    names = {name for name, _ in listed}
    for measure in MEASURES:
        if measure.principle not in names:
            listed.append((measure.principle, "Not a principle of docs/workflow.html."))
            names.add(measure.principle)
    return listed


def principle_status(name: str, times: list[MilestoneTime]) -> tuple[str, str]:
    """Return the status of one principle at the last milestone: its kind and its text."""
    measures = [measure for measure in MEASURES if measure.principle == name]
    judged = [measure for measure in measures if not measure.target.startswith("none")]
    if not measures:
        return "none", "No measure"
    if not judged:
        return "none", "No target: read the trend"
    if not times:
        return "none", "No milestone has run yet"
    off = 0
    for measure in judged:
        points = measure_points(measure, times)
        off += bool(points and points[-1][2])
    if off:
        return "off", f"{off} of {len(judged)} off target"
    return "on", "On target"


def status_tag(kind: str, text: str) -> str:
    """Return the status of a principle as a tag with an icon, so that color is not alone."""
    path = {"on": CHECK, "off": MISSES}.get(kind, NO_TARGET)
    return f"<span class='status {kind}'>{icon(path, 12)}{escape(text)}</span>"


def principles_part(times: list[MilestoneTime]) -> str:
    """Return the principles: a summary, then a section for each with its measures."""
    rows, sections = [], []
    for name, text in principles():
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        tag = status_tag(*principle_status(name, times))
        measures = [measure for measure in MEASURES if measure.principle == name]
        count_text = counted(len(measures), "measure") if measures else "-"
        rows.append(
            f"<tr><td><button type='button' class='to' data-scroll='principle-{slug}'>"
            f"{escape(name)}</button></td><td>{escape(text)}</td>"
            f"<td class='nowrap'>{count_text}</td><td>{tag}</td></tr>"
        )
        body = measures_table(times, measures, principle=False) if measures else ""
        sections.append(
            f"<section class='principle' id='principle-{slug}'><div class='heading'>"
            f"<h4>{escape(name)}</h4>{tag}</div>{quiet(text)}{body}</section>"
        )
    head = "".join(
        f"<th>{name}</th>" for name in ("Principle", "What it asks", "Measures", "Status")
    )
    return (
        quiet(
            "The principles of docs/workflow.html, each with its measures over the milestones "
            "that ran. The status reads the last milestone. The Build page has the same measures "
            "in one table."
        )
        + "<h4>Summary</h4>"
        + f"<div class='wide'><table><thead><tr>{head}</tr></thead>"
        + f"<tbody>{''.join(rows)}</tbody></table></div>"
        + "".join(sections)
    )


def lines_by_module(files: list[SourceFile], modules: Iterable[str]) -> str:
    """Return a bar for the lines of each file of src/, grouped by the modules of the design.

    The largest module comes first. A file that no module of the table holds is in the last group.
    """
    if not files:
        return quiet("src/ holds no Python yet.")
    groups: dict[str, list[SourceFile]] = {}
    for file in files:
        groups.setdefault(owner(dotted(file.path), modules) or OUTSIDE, []).append(file)
    order = sorted(
        (name for name in groups if name != OUTSIDE),
        key=lambda name: (-sum(file.lines for file in groups[name]), name),
    ) + [OUTSIDE] * (OUTSIDE in groups)
    most = max(file.lines for file in files) or 1
    rows = []
    for name in order:
        members = sorted(groups[name], key=lambda file: (-file.lines, file.path))
        total = sum(file.lines for file in members)
        why = ": the module table of docs/design.md names no module for it" * (name == OUTSIDE)
        rows.append(
            f"<div class='group'><strong>{escape(name)}</strong><span class='quiet'>"
            f"{counted(len(members), 'file')}, {counted(total, 'line')}{why}</span></div>"
        )
        rows += [
            f"<span class='bar-name' title='{escape(file.path)}'>"
            f"{escape(file.path.removeprefix('src/'))}</span><span class='bar-track'>"
            f"<span class='bar-fill' style='width:calc((100% - 56px) * {file.lines / most:.3f})' "
            f"title='{escape(file.path)}: {counted(file.lines, 'line')}'></span>"
            f"<span class='bar-value'>{file.lines}</span></span>"
            for file in members
        ]
    return (
        quiet(
            "One bar for each Python file of src/, grouped by the modules of the table Module "
            "boundaries of docs/design.md, the largest module first."
        )
        + f"<div class='bars' role='img' aria-label='Lines of each Python file of src/, by "
        f"module'>{''.join(rows)}</div>"
    )


def project_view(
    requirements: list[Requirement],
    files: list[SourceFile],
    design: Design,
    times: list[MilestoneTime],
) -> str:
    """Return the whole project, at any stage: the principles, the trace and the code."""
    rows = [
        [
            named(item.spec_id),
            "; ".join(item.design) or "-",
            ", ".join(item.modules) or "-",
            ", ".join(item.tests) or "-",
            item.state,
            ", ".join(named(m) for m in item.milestones) or "-",
        ]
        for item in requirements
    ]
    modules = boundary_table()
    edges = [
        [a, b, "yes" if ok else "no: the table does not permit it"]
        for a, b, ok in import_edges(files, modules)
    ]
    classes = [[name, file.path, doc or "-"] for file in files for name, doc in file.classes]
    header = ["Requirement", "Design", "Code", "Tests", "State", "Milestone"]
    data = (
        quiet("From the Data model section of docs/design.md.") + markdown(design.data_model)
        if design.data_model
        else quiet("The design has no data model yet.")
    )
    parts: list[Part] = [
        ("principles", "Principles", principles_part(times)),
        ("trace", "Trace", table(header, rows, "The spec has no requirement yet.")),
        ("data", "Data model", data),
        ("lines", "Lines by module", lines_by_module(files, modules)),
        (
            "imports",
            "Imports between the modules",
            table(
                ["From", "To", "Permitted"], edges, "No import between the modules of the table."
            ),
        ),
        (
            "classes",
            "Classes",
            table(["Class", "File", "Responsibility"], classes, "No class yet."),
        ),
    ]
    return parted("project", "Project", quiet("The whole project, at any stage."), parts)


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
        "<button type='button' class='link' data-go='project'><span>Project: trace and code "
        f"map</span>{icon(GO)}</button>"
        "<button type='button' class='link' data-go='older'><span>Older versions</span>"
        f"<span class='count'>{releases}</span>{icon(GO)}</button></div>"
        f"<div class='links'><span class='label'>Files</span>{files}</div></aside>"
    )


def facts_of(spec: Spec, design: Design, releases: list[Row]) -> Facts:
    """Return the facts that the stage rules read."""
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
        new_commits=len(milestone_commits(since_last_release=True)),
        released=any(row.get("Name") == spec.version.name for row in releases),
    )


def app() -> str:
    """Read every owner of a fact, and return the content of the page that Refresh replaces."""
    spec, design, releases, names = read_spec(), read_design(), release_rows(), screens()
    current = stage_of(facts_of(spec, design, releases))
    stages = stages_of(spec.version)
    files = source_files()
    states = requirement_states()
    times = milestone_times()
    views = [
        stage_views(spec, design, names, times),
        spec_review_view(spec, names),
        design_review_view(design, spec.version, names),
        project_view(trace(states, files), files, design, times),
        older_view(releases, stages),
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
table.nowrap td, td.nowrap { white-space: nowrap; }
table { border-collapse: separate; border-spacing: 0; width: 100%; font-size: 14px; }
th { font-size: 11px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
  color: #6b7280; text-align: left; padding: 10px 14px; background: #fafafb;
  border-bottom: 1px solid #ececf0; white-space: nowrap; }
td { padding: 10px 14px; border-bottom: 1px solid #f1f1f4; vertical-align: top; }
tbody tr:last-child td { border-bottom: none; }
.measures td.off, td.off { color: #b91c1c; font-weight: 600; background: #fef2f2; }
.spark polyline { fill: none; stroke: #94a3b8; stroke-width: 2; }
.spark .point { fill: #64748b; stroke: #fff; stroke-width: 1.5; }
.spark .point.off { fill: #dc2626; }
.screens { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px; }
figure { margin: 0; }
iframe { width: 100%; aspect-ratio: 16 / 10; border: 1px solid #ececf0; border-radius: 12px; }
figcaption { margin-top: 8px; font-size: 13px; }
.strip { display: flex; flex-wrap: wrap; gap: 6px; font-size: 14px; }
.strip span { padding: 4px 12px; background: #f4f4f6; color: #374151; border-radius: 999px; }
.status { display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px;
  border-radius: 999px; font-size: 12.5px; font-weight: 500; white-space: nowrap;
  background: #f4f4f6; color: #4b5563; }
.status.on { background: #dcfce7; color: #166534; }
.status.off { background: #fef2f2; color: #b91c1c; }
.to { padding: 0; background: none; border: none; color: #4f46e5; font-weight: 600; }
.to:hover { text-decoration: underline; }
.principle { margin-top: 28px; scroll-margin-top: 16px; }
.principle .heading { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.principle h4 { margin: 0; }
.principle .quiet { margin: 4px 0 8px; }
.bars { margin: 8px 0 16px; padding: 16px 20px 20px; display: grid;
  grid-template-columns: minmax(120px, max-content) minmax(0, 1fr); column-gap: 12px;
  row-gap: 4px; align-items: center; border: 1px solid #ececf0; border-radius: 12px; }
.bars .group { grid-column: 1 / -1; flex-direction: row; align-items: baseline; gap: 8px;
  margin-top: 10px; padding-bottom: 4px; border-bottom: 1px solid #ececf0; font-size: 13px; }
.bars .group .quiet { margin: 0; font-size: 12px; }
.bar-name { font: 12.5px ui-monospace, Consolas, monospace; color: #374151; white-space: nowrap; }
.bar-track { display: flex; align-items: center; gap: 8px; height: 26px; }
.bar-fill { height: 14px; min-width: 2px; background: #4f46e5; border-radius: 0 4px 4px 0; }
.bar-value { font-size: 12px; color: #374151; font-variant-numeric: tabular-nums; }
.md-source { white-space: pre-wrap; font: 13px/1.4 ui-monospace, Consolas, monospace; }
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
document.addEventListener('click', event => {
  const target = event.target.closest('button');
  if (!target) return;
  if (target.id === 'refresh') refresh();
  else if (target.dataset.scroll) {
    const section = document.getElementById(target.dataset.scroll);
    if (section) section.scrollIntoView({ behavior: 'smooth' });
  }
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


def document(title: str, body: str, script: str) -> str:
    """Return a whole HTML page: the head, the style, the body and the scripts."""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body>{body}"
        f"{library_tag()}<script>{script.replace('%MERMAID%', json.dumps(MERMAID))}</script>"
        "</body></html>"
    )


def page() -> str:
    """Read every owner of a fact, and return the whole page."""
    return document(f"Dashboard - {ROOT.name}", app(), SCRIPT)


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
    """Answers a GET: the page, read again; a Markdown file; a saved UI screen; the health check."""

    def do_GET(self) -> None:
        """Send what the path asks for, or 404."""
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
