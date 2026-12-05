"""scripts/dashboard.py in a new project: the stages, the reviews, the trace and the server."""

import html
import http.client
import importlib.util
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import build_instance as bi
import pytest
from helpers import Sandbox, run

VERSION_BLOCK = (
    "- **Name:** v1\n- **UI design:** yes\n- **In scope:**\n  - Payments.\n"
    "- **Out of scope:**\n  - Refunds.\n"
)
SCENARIO = "\n### SCN-001: The user pays a bill.\n\n- Trigger: a bill is due.\n"
FUNCTIONAL = (
    "| PAY-001 | When the user pays, the system shall record it. | Must | Confirmed | x | y "
    "| SCN-001 | EX-001 |\n"
    "| PAY-002 | The system shall refuse a payment over the limit. | Must | Confirmed | x | y "
    "| | |\n"
    "| PAY-003 | The system shall print a receipt. | Must | Withdrawn | x | y | SCN-001 | |\n"
)
NON_FUNCTIONAL = (
    "| NFR-001 | The system shall record a payment within 1 second. | Must | Confirmed | x | y "
    "| a test |\n"
)
EXAMPLE = "| EX-001 | PAY-001 | A payment of 10 | It is recorded |\n"
DECISIONS = "| DEC-002 | Proposed | Store payments in SQLite | PAY-001 needs a store |\n"
TEST_DESIGN = "| PAY-001, PAY-002 | unit | pytest | a database file in a temporary folder |\n"
BOUNDARIES = "| `src/pay.py` | none |\n| `src/clock.py` | none |\n"
LIBRARIES = "| Flask | A small web server. | Serves the pages. |\n"
MODULES = "| `python` | `.claude/rules/python.md` | `src/**/*.py`, `tests/**/*.py` |\n"
COMPONENTS = "```mermaid\nflowchart LR\n  Browser --> web\n```\n\n- **web** shows the pages.\n"
PLAN_ROWS = (
    "| **M1** Pay | Records a payment | sonnet | low | no | blocked |\n"
    "| **M2** Limit | Refuses a payment over the limit | sonnet | low | no | open |\n"
)
TIMINGS = """id,model,effort,start,seconds,result
M2,sonnet,low,2026-11-28 10:00:00,600.0,done
M1,sonnet,low,2026-11-28 11:00:00,300.0,blocked
M1,sonnet,low,2026-11-28 12:00:00,600.0,done
"""
SESSIONS = """id,kind,try,model,effort,start,seconds,input,cache_write,cache_read,output
M2,test,1,sonnet,low,2026-11-28 10:00:10,60.0,10,200,3000,40
M2,build,1,sonnet,low,2026-11-28 10:01:20,300.0,10,200,3000,40
M2,review,1,sonnet,low,2026-11-28 10:06:30,60.0,10,200,3000,40
M1,build,1,sonnet,low,2026-11-28 11:00:05,240.0,,,,
M1,retest,1,sonnet,low,2026-11-28 12:00:05,60.0,10,200,3000,40
M1,build,1,sonnet,low,2026-11-28 12:01:10,300.0,10,200,3000,40
M1,repair,1,sonnet,low,2026-11-28 12:06:15,120.0,10,200,3000,40
"""
PLAN_BLOCKS = """
### M1 — Pay

- **Refs:** PAY-001, DEC-002.
- **Owner:** `src/pay.py`.
- **Blocked:** Needs a decision: which database for DEC-002?

### M2 — Limit

- **Refs:** PAY-002.
"""
PAY_CODE = (
    '"""Records payments (PAY-001)."""\n\nfrom src.clock import now\n\n\n'
    'class Payments:\n    """Keeps the payments of one user.\n\n    More text.\n    """\n'
)
TEST_CODE = "def test_pay_001_records_a_payment() -> None:\n    assert True\n"
LOG = "Done.\nDECISION: keep the payments in a list | the simplest way | none\n"
SCREEN = "<!doctype html><html><body><h1>Pay a bill</h1></body></html>\n"
BARE_ID = re.compile(r"\b(?:[A-Z][A-Z0-9]*-\d{3,}|M\d+)\b")
KIND_BEFORE = re.compile(
    r"(?:requirement|design decision|acceptance example|scenario|milestone)\s+$"
)
COPIED = re.compile(r"<section class='copied part'.*?</section>", re.DOTALL)
CODE = re.compile(r"<code>.*?</code>", re.DOTALL)  # a command, not prose


def insert_after(path: Path, marker: str, text: str) -> None:
    """Insert text after the first table header of a file that starts with the marker."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith(marker))
    lines.insert(index + 2, text)  # after the header and the line under it
    path.write_text("".join(lines), encoding="utf-8")


def replace_in(path: Path, old: str, new: str) -> None:
    """Replace one text of a file, which must hold it."""
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


@pytest.fixture
def project(sandbox: Sandbox) -> Sandbox:
    """A project with a spec draft, a design, a plan, a screen, code, a log and a done milestone."""
    result = sandbox.init("--with", "python", "--no-github", "--no-conda")
    assert result.returncode == 0, result.stderr
    write_spec(sandbox.folder / "docs" / "spec.md")
    write_design(sandbox.folder / "docs" / "design.md")
    write_plan(sandbox.folder / "docs" / "plan.md")
    write_code(sandbox.folder)
    sandbox.git("add", "-A")
    sandbox.git("commit", "--no-verify", "-m", "Spec, design and plan")
    finish_m2(sandbox)
    logs = sandbox.folder / ".claude" / "logs"
    logs.mkdir(parents=True)
    (logs / "M1.log").write_text(LOG, encoding="utf-8")
    (logs / "timings.csv").write_text(TIMINGS, encoding="utf-8")
    (logs / "sessions.csv").write_text(SESSIONS, encoding="utf-8")
    return sandbox


def write_spec(spec: Path) -> None:
    """Fill the version block, a scenario, the requirements and an example of the spec."""
    replace_in(spec, "- **UI design:** <yes or no>", "- **UI design:** yes")
    replace_in(spec, "  - <one line for each item>\n- **Out", "  - Payments.\n- **Out")
    replace_in(spec, "  - <one line for each item>\n", "  - Refunds.\n")
    replace_in(
        spec, "- Source and confirmation status\n", "- Source and confirmation status\n" + SCENARIO
    )
    header = "| ID | EARS requirement | Priority | Status | Business reason | Source |"
    insert_after(spec, f"{header} Scenarios", FUNCTIONAL)
    insert_after(spec, f"{header} Acceptance", NON_FUNCTIONAL)
    insert_after(spec, "| ID | Requirement IDs |", EXAMPLE)


def write_design(design: Path) -> None:
    """Fill a decision, the test design, the boundaries, a library and the components."""
    insert_after(design, "| ID | Status |", DECISIONS)
    insert_after(design, "| Requirement | Level |", TEST_DESIGN)
    insert_after(design, "| Module | May import |", BOUNDARIES)
    insert_after(design, "| Library | Why |", LIBRARIES)
    insert_after(design, "| Module | Rules file |", MODULES)
    owns = "what it does and what it owns.\n\n"
    replace_in(design, f"{owns}TBD", owns + COMPONENTS)


def write_plan(plan: Path) -> None:
    """Fill the plan with two milestones, the first one blocked."""
    replace_in(plan, "None planned.\n", PLAN_BLOCKS.lstrip("\n"))
    insert_after(plan, "| Milestone | Description |", PLAN_ROWS)


def write_code(folder: Path) -> None:
    """Write two code files, a test and a saved UI screen."""
    (folder / "src" / "pay.py").write_text(PAY_CODE, encoding="utf-8")
    (folder / "src" / "clock.py").write_text('"""Clock."""\n', encoding="utf-8")
    (folder / "tests" / "unit" / "test_pay.py").write_text(TEST_CODE, encoding="utf-8")
    screens = folder / "docs" / "reference" / "ui"
    screens.mkdir(parents=True)
    (screens / "pay.html").write_text(SCREEN, encoding="utf-8")


def finish_m2(sandbox: Sandbox) -> None:
    """Do what the build session of M2 does: delete its row and block, and commit `M2: Limit`."""
    plan = sandbox.folder / "docs" / "plan.md"
    text = plan.read_text(encoding="utf-8")
    text = text.replace(PLAN_ROWS.splitlines()[1] + "\n", "")
    text = text[: text.index("### M2 — Limit")].rstrip("\n") + "\n"
    plan.write_text(text, encoding="utf-8")
    sandbox.git("commit", "--no-verify", "-am", "M2: Limit")


def page_html(project: Sandbox) -> str:
    """Run the dashboard with --out, and return the page."""
    out = project.folder.parent / "page.html"
    done = run([sys.executable, "scripts/dashboard.py", "--out", str(out)], project.folder)
    assert done.returncode == 0, done.stderr
    return out.read_text("utf-8")


def visible(page: str) -> str:
    """Return the visible text of a page, on one line."""
    text = re.sub(r"<style>.*?</style>|<script.*?</script>|<[^>]+>", " ", page, flags=re.DOTALL)
    return " ".join(html.unescape(text).split())


def view_of(page: str, key: str) -> str:
    """Return the HTML of one page of the main window: from its data-view to the next one."""
    start = page.index(f"data-view='{key}'")
    end = page.find("data-view='", start + 1)
    return page[start : end if end > 0 else len(page)]


def load_dashboard() -> ModuleType:
    """Import the dashboard.py that new projects get."""
    path = bi.assets_dir() / "scripts/dashboard.py"
    spec = importlib.util.spec_from_file_location("dashboard", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the stage rules -----------------------------------------------------------------------------

DASHBOARD = load_dashboard()
FILLED = DASHBOARD.Version("v1", "yes", ("Payments.",), ())
# The facts at the Plan stage: an approved spec and design, no milestone row, nothing to release.
PLAN = DASHBOARD.Facts(
    version=FILLED,
    approved=True,
    requirements=3,
    open_questions=0,
    ui_index=True,
    design_questions=0,
    design_older=False,
    proposed=0,
    milestone_rows=0,
    new_commits=0,
    released=False,
)


@pytest.mark.parametrize(
    ("changes", "stage"),
    [
        ({"version": DASHBOARD.Version()}, "version"),
        ({"version": DASHBOARD.Version("v1", "<yes or no>", ("Payments.",))}, "version"),
        ({"version": DASHBOARD.Version("v1", "yes")}, "version"),
        ({"released": True}, "version"),
        ({"approved": False, "open_questions": 1}, "spec"),
        ({"approved": False, "requirements": 0}, "spec"),
        ({"approved": False, "ui_index": False}, "ui"),
        (
            {"approved": False, "ui_index": False, "version": replace(FILLED, ui_design="no")},
            "spec-review",
        ),
        ({"approved": False}, "spec-review"),
        ({"design_questions": 1}, "design"),
        ({"design_older": True, "proposed": 1}, "design"),
        ({"proposed": 1}, "design-review"),
        # A decision that a milestone adds waits for the end of the build, then for its review.
        ({"proposed": 1, "milestone_rows": 2, "new_commits": 1}, "build"),
        ({"proposed": 1, "new_commits": 1}, "design-review"),
        ({"milestone_rows": 2, "new_commits": 1}, "build"),
        ({"new_commits": 1}, "release"),
        ({}, "plan"),
    ],
)
def test_the_stage_is_the_first_true_rule(changes: dict[str, object], stage: str) -> None:
    assert DASHBOARD.stage_of(replace(PLAN, **changes)) == stage


def test_an_app_that_is_command_line_only_has_no_ui_design_stage() -> None:
    keys = [s.key for s in DASHBOARD.stages_of(replace(FILLED, ui_design="no"))]
    assert "ui" not in keys
    assert "ui" in [s.key for s in DASHBOARD.stages_of(FILLED)]


# --- the page ------------------------------------------------------------------------------------


def test_the_panel_shows_the_stages_the_links_and_the_files(project: Sandbox) -> None:
    page = page_html(project)
    panel = page[page.index("<aside id='panel'") : page.index("</aside>")]
    text = visible(panel)
    assert text.startswith(f"Sherpa Dashboard {project.folder.name} Read at ")
    assert "Refresh Version v1" in text
    # No ui.md yet and UI design is yes: the user is at the UI design stage.
    assert "data-current='ui'" in page
    assert re.findall(r"class='stage (\w+)' data-go='([\w-]+)'", panel) == [
        ("done", "version"),
        ("done", "spec"),
        ("current", "ui"),
        ("future", "spec-review"),
        ("future", "design"),
        ("future", "design-review"),
        ("future", "plan"),
        ("future", "build"),
        ("future", "release"),
    ]
    # The person that marks a review is at the right of its stage.
    assert re.findall(r"<span class='name'>([^<]+)</span><span class='person'", panel) == [
        "Spec review",
        "Design review",
    ]
    assert "Project: trace and code map Older versions 0 Files" in text
    # The unapproved ideas are a file, as the spec, the design and the plan.
    for name in ("docs/spec.md", "docs/design.md", "docs/plan.md", "docs/unapproved-ideas.md"):
        assert f"href='{name}' data-served='/file/{name}' target='_blank'" in panel
    assert "data-go='ideas'" not in page


def test_the_spec_review_copies_the_scenarios_requirements_and_screens(project: Sandbox) -> None:
    review = view_of(page_html(project), "spec-review")
    text = visible(review)
    assert "Version and scope User scenarios (1) Other requirements (1)" in text
    assert "Non-functional requirements (1) UI screens (1)" in text
    assert (
        "User scenarios SCN-001: The user pays a bill. PAY-001 When the user pays, the system "
        "shall record it. Other requirements" in text
    )
    assert "PAY-002 The system shall refuse a payment over the limit." in text
    assert "NFR-001 The system shall record a payment within 1 second." in text
    assert "<iframe src='docs/reference/ui/pay.html' sandbox=''" in review
    # The examples, the withdrawn rows and the bullets of a scenario block are left out.
    assert "A payment of 10" not in text
    assert "PAY-003" not in text
    assert "Trigger" not in text


def test_the_design_review_shows_libraries_folders_modules_components_and_ui(
    project: Sandbox,
) -> None:
    review = view_of(page_html(project), "design-review")
    text = visible(review)
    parts = "Libraries Directory structure Rules modules Layers and components UI"
    assert f"{parts} Design review: v1" in text
    # The user approves the rules modules with the design: there is no second approval.
    assert "Module Rules file Paths python .claude/rules/python.md src/**/*.py" in text
    assert "Library Why How it is used Flask A small web server. Serves the pages." in text
    assert "<td><code>src/</code></td><td>All source code.</td>" in review
    assert "<pre class='md-source'>```mermaid\nflowchart LR\n  Browser --&gt; web\n```" in review
    # The data model has no diagram yet, and no service is named: both parts are left out.
    assert "Data model" not in text
    assert "External services" not in text


def test_the_other_pages_show_the_plan_the_build_and_the_release(project: Sandbox) -> None:
    page = page_html(project)
    # Each page opens with a second panel of its parts.
    for key in ("version", "spec", "ui", "design", "plan", "build", "release", "project", "older"):
        assert "<aside class='parts' aria-label='Part of the page'>" in view_of(page, key), key
    build = visible(view_of(page, "build"))
    assert (
        "Part of the page Milestones (1) Time and tokens Measures (22) Stops and their causes (1) "
        "Time of each full check Blocked milestones (1) Known bugs (0) Decisions (1) Findings of "
        "the last reviews (0) Problems that stop the runner (" in build
    )
    assert "milestone M1 in plan.md: Pay Records a payment sonnet low no blocked" in build
    assert (
        "Blocked milestones milestone M1 in plan.md: Needs a decision: which database for "
        "design decision DEC-002 in design.md?" in build
    )
    assert (
        "Decisions From the runner logs of this machine. M1.log: keep the payments in a list"
        in build
    )
    assert "Known bugs From docs/bugs.md. No known bug." in build
    release = visible(view_of(page, "release"))
    assert "python scripts/release.py M2" in release
    assert "Milestones done since the last release milestone M2 in plan.md: Limit" in release
    design = visible(view_of(page, "design"))
    assert "Proposed decisions design decision DEC-002 in design.md" in design
    spec = visible(view_of(page, "spec"))
    assert "1 user scenario, 2 functional requirements (1 with no scenario)" in spec


def test_the_build_page_shows_the_time_and_the_tokens_of_each_milestone(project: Sandbox) -> None:
    build = visible(view_of(page_html(project), "build"))
    header = (
        "Milestone Title Model Effort Sessions Tokens Test Build Review Repair Runner checks "
        "Waiting Total Result"
    )
    assert header in build
    # M2: one run of 10 minutes; its sessions take 7, so the runner's checks take 3. Its title
    # comes from the commit that finished it.
    m2 = (
        "milestone M2 in plan.md Limit sonnet low 3 10k 10% (1m) 50% (5m) 10% (1m) - 30% (3m) - "
        "10m done"
    )
    assert m2 in build
    # M1: a blocked run, 55 minutes of waiting, then a run that repairs and finishes. The first
    # session has no token counts, so the tokens count only the other three.
    m1 = (
        "milestone M1 in plan.md Pay sonnet low 4 10k - 13% (9m) - 4% (3m) 4% (3m) 79% (55m) "
        "1h 10m done"
    )
    assert m1 in build
    total = "Total 7 20k 1% (1m) 18% (14m) 1% (1m) 4% (3m) 8% (6m) 69% (55m) 1h 20m"
    assert total in build
    # Under the table, each column is explained.
    assert "Repair: the sessions that repair after a check, a review or a block" in build
    assert "Waiting: from the end of a blocked or failed run to the next run" in build


def test_the_time_table_reads_missing_or_bad_logs_as_no_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(DASHBOARD, "ROOT", tmp_path)
    assert DASHBOARD.milestone_times() == []
    logs = tmp_path / ".claude" / "logs"
    logs.mkdir(parents=True)
    (logs / "timings.csv").write_text("id,start\nM1,not a time\n", encoding="utf-8")
    assert DASHBOARD.milestone_times() == []
    assert "No milestone has run on this machine yet." in DASHBOARD.time_table([])


MEASURE_TIMINGS = """id,model,effort,start,seconds,result,reason
M1,opus,high,2026-12-01 10:00:00,600.0,done,
M2,opus,high,2026-12-01 11:00:00,300.0,failed,the build session ran over the time limit.
M2,opus,high,2026-12-01 12:00:00,600.0,done,
M3,opus,high,2026-12-01 13:00:00,900.0,done,
"""
MEASURE_SESSIONS = """id,kind,try,model,effort,start,seconds,input,cache_write,cache_read,output
M1,test,1,opus,high,2026-12-01 10:00:10,60.0,1,0,0,0
M1,build,1,opus,high,2026-12-01 10:01:10,60.0,2,0,0,0
M1,review,1,opus,high,2026-12-01 10:02:10,60.0,3,0,0,0
M2,test,1,opus,high,2026-12-01 11:00:10,60.0,1,0,0,0
M2,build,1,opus,high,2026-12-01 11:01:10,60.0,2,0,0,0
M2,build,2,opus,high,2026-12-01 12:00:10,60.0,2,0,0,0
M2,review,1,opus,high,2026-12-01 12:01:10,60.0,3,0,0,0
M2,repair,1,opus,high,2026-12-01 12:02:10,60.0,4,0,0,0
M3,test,1,opus,high,2026-12-01 13:00:10,60.0,1,0,0,0
M3,build,1,opus,high,2026-12-01 13:01:10,60.0,2,0,0,0
M3,review,1,opus,high,2026-12-01 13:02:10,60.0,3,0,0,0
M3,repair,1,opus,high,2026-12-01 13:03:10,60.0,4,0,0,0
M3,review-last,1,opus,high,2026-12-01 13:04:10,60.0,3,0,0,0
M3,repair,2,opus,high,2026-12-01 13:05:10,60.0,4,0,0,0
"""


def measure_row(table: str, name: str) -> str:
    """Return the HTML of the row of one measure."""
    (row,) = [row for row in table.split("<tr>") if f"<td>{name}</td>" in row]
    return row


@pytest.fixture
def measured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Give the milestone times of three milestones, read from sample logs (USER-35a)."""
    monkeypatch.setattr(DASHBOARD, "ROOT", tmp_path)
    monkeypatch.setattr(DASHBOARD, "milestone_titles", dict)
    logs = tmp_path / ".claude" / "logs"
    logs.mkdir(parents=True)
    (logs / "timings.csv").write_text(MEASURE_TIMINGS, encoding="utf-8")
    (logs / "sessions.csv").write_text(MEASURE_SESSIONS, encoding="utf-8")
    times: list[object] = DASHBOARD.milestone_times()
    return times


def test_the_build_page_shows_each_measure_with_its_target_and_its_trend(
    measured: list[object],
) -> None:
    # USER-35a: Autonomy, Cost and Simplicity, from the logs that the runner already writes.
    table = DASHBOARD.measures_table(measured)
    assert "<th>Measure</th><th>Principle</th><th>Target</th><th>Last</th><th>Trend</th>" in table
    failed = measure_row(table, "Failed stops")
    assert "<td>Autonomy</td><td>0</td>" in failed
    assert "milestone M3: 0" in failed  # the last milestone, and no red: it did not fail
    assert "class='off'" not in failed.split("<svg")[0]
    assert failed.count("class='point off'") == 1  # M2 failed one time
    series = "milestone M1: 0, milestone M2: 1, milestone M3: 0"
    assert f"<title>Failed stops: {series}</title>" in failed
    repair_tokens = measure_row(table, "Tokens of the repair sessions")
    assert "<td>Cost</td>" in repair_tokens
    assert "milestone M3: 8" in repair_tokens


def test_simplicity_is_off_target_over_the_median_of_the_milestones_before(
    measured: list[object],
) -> None:
    table = DASHBOARD.measures_table(measured)
    repairs = measure_row(table, "Repairs")  # 0, 1, 2: each one over the median before it
    assert "<td>Simplicity</td><td>falling</td>" in repairs
    assert "milestone M3: 2 (off target)" in repairs
    assert repairs.count("class='point off'") == 2
    assert "point off" not in measure_row(table, "Test rounds")  # 1, 1, 1


def test_the_build_page_lists_each_stop_with_its_cause(measured: list[object]) -> None:
    assert DASHBOARD.stop_lines(measured) == [
        "milestone M2 in plan.md: failed: the build session ran over the time limit."
    ]


EVENTS = """start,id,event,detail
2026-12-01 11:02:00,M2,spec-refused,a session changed the spec: docs/spec.md.
2026-12-01 13:05:00,,flaky,abc123
2026-12-01 13:14:00,M3,fixes,M1
"""
SESSION_TRAILER = "\n\nCo-Authored-By: Claude <noreply@anthropic.com>"


def commit(folder: Path, name: str, lines: int, message: str) -> None:
    """Write a file of some lines and commit it with the message."""
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * lines, encoding="utf-8")
    git = ["git", "-c", "user.name=T", "-c", "user.email=t@example.com"]
    run([*git, "add", "-A"], folder)
    run([*git, "commit", "-q", "-m", message], folder)


def commit_history(folder: Path) -> None:
    """Make a git history of commits by hand and by sessions, for the measure of Method."""
    run(["git", "init", "-q"], folder)
    commit(folder, "README.md", 1, "Start the project")  # the first commit does not count
    commit(folder, "src/a.py", 3, "A change by hand")
    commit(folder, "src/b.py", 9, "M1: the first milestone" + SESSION_TRAILER)
    commit(folder, "tests/c.py", 2, "Another change by hand")
    commit(folder, "docs/d.md", 4, "A change of the docs by hand")  # outside src/ and tests/
    commit(folder, "src/e.py", 5, "M2: the second milestone")


MERGE_ROWS = {
    "Refused changes of the spec": (
        "<td>Intent</td><td>0</td>",
        "milestone M1: 0, milestone M2: 1, milestone M3: 0",
    ),
    "Lines from commits that no session made": (
        "milestone M1: 3, milestone M2: 2, milestone M3: 0",
    ),
    "Bugs found after the merge": ("milestone M1: 1, milestone M2: 0, milestone M3: 0",),
    "Change failure rate": (
        "<td>Quality</td><td>under 10%</td>",
        "milestone M1: 100%, milestone M2: 50%, milestone M3: 33%",
        "milestone M3: 33% (off target)",
    ),
    "Flaky tests": ("milestone M1: 0, milestone M2: 0, milestone M3: 1",),
}


def test_the_build_page_shows_intent_method_independence_and_the_quality_of_a_merge(
    measured: list[object], tmp_path: Path
) -> None:
    # USER-35c: from the events of the runner and check.py, and from git.
    (tmp_path / ".claude" / "logs" / "events.csv").write_text(EVENTS, encoding="utf-8")
    commit_history(tmp_path)
    table = DASHBOARD.measures_table(DASHBOARD.milestone_times())
    for name, parts in MERGE_ROWS.items():
        row = measure_row(table, name)
        for part in parts:
            assert part in row, (name, part)


COVERAGE = """start,branches,requirements
2026-12-01 10:05:00,0.7500,0.5000
2026-12-01 10:08:00,0.8125,0.6000
2026-12-01 12:05:00,0.9000,
2026-12-01 13:10:00,0.9960,1.0000
"""


def test_the_build_page_shows_the_branch_and_the_requirement_coverage(
    measured: list[object], tmp_path: Path
) -> None:
    # USER-35d: the last full check in the runs of a milestone gives its coverage.
    (tmp_path / ".claude" / "logs" / "coverage.csv").write_text(COVERAGE, encoding="utf-8")
    table = DASHBOARD.measures_table(DASHBOARD.milestone_times())
    branches = measure_row(table, "Branch coverage")
    assert "<td>Proof</td><td>80% or more</td>" in branches
    assert "milestone M1: 81%, milestone M2: 90%, milestone M3: 99%" in branches  # never 100%
    assert "(off target)" not in branches
    required = measure_row(table, "Requirement coverage")
    assert "<td>Proof</td><td>100%</td>" in required
    assert "milestone M1: 60%, milestone M3: 100%" in required  # M2 has no value
    assert "milestone M1: 60% (off target)" in required


CHECK_RUNS = """start,seconds,result,caller,ruff,mypy,pytest,eslint,tsc,node
2026-12-01 10:00:00,600.0,passed,hook,1.0,20.0,570.0,,,
2026-12-01 11:00:00,1300.0,failed,runner,1.0,20.0,1270.0,,,
2026-12-01 12:00:00,900.0,passed,session,1.0,20.0,870.0,,,
"""
SLOWEST = """start,seconds,test
2026-12-01 11:00:00,61.5,tests/e2e/ui/test_list.py::test_scroll
2026-12-01 11:00:00,40.0,tests/e2e/test_api.py::test_login
"""


def check_time_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, budget: object) -> str:
    """Return the section of the time of the full checks, from sample logs and a budget."""
    monkeypatch.setattr(DASHBOARD, "ROOT", tmp_path)
    logs = tmp_path / ".claude" / "logs"
    logs.mkdir(parents=True)
    (logs / "checks.csv").write_text(CHECK_RUNS, encoding="utf-8")
    (logs / "slowest.csv").write_text(SLOWEST, encoding="utf-8")
    (tmp_path / "config").mkdir()
    settings = {"test_processes": 4, "check_budget_minutes": budget}
    (tmp_path / "config" / "sherpa.json").write_text(json.dumps(settings), encoding="utf-8")
    section: str = DASHBOARD.check_time_section()
    return section


def test_a_full_check_over_the_budget_is_red_with_its_slowest_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # USER-35b: the budget is a setting with no default number (Generality).
    section = check_time_page(tmp_path, monkeypatch, 20)
    assert "Budget: 20m" in visible(section)
    assert "2026-12-01 12:00 (session): 15m" in visible(section)  # the last run, under budget
    assert section.count("class='point off'") == 1
    over = visible(section.split("<h4>")[1])
    assert over.startswith("Over the budget")
    assert "2026-12-01 11:00 (runner): 21m (failed)" in over
    assert "tests/e2e/ui/test_list.py::test_scroll: 1m" in over
    assert "tests/e2e/test_api.py::test_login: 40s" in over


def test_with_no_budget_the_time_of_the_full_checks_has_no_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    section = check_time_page(tmp_path, monkeypatch, None)
    assert "point off" not in section
    assert "No budget: set check_budget_minutes in config/sherpa.json" in visible(section)
    assert "<h4>" not in section


def test_the_project_page_traces_each_requirement_and_maps_the_code(project: Sandbox) -> None:
    text = visible(view_of(page_html(project), "project"))
    parts = "Principles Trace Data model Lines by module Imports between the modules Classes"
    assert f"Part of the page {parts} Project" in text
    # PAY-001: cited by a decision, the module that cites it, a test, tested, planned in M1.
    assert "requirement PAY-001 in spec.md design decision DEC-002 in design.md" in text
    assert "src/pay.py test_pay_001_records_a_payment tested milestone M1 in plan.md" in text
    # PAY-002: its milestone left the plan; the commit `M2: Limit` deleted its block.
    assert "missing milestone M2 in plan.md" in text
    assert "src.pay src.clock no: the table does not permit it" in text
    assert "Payments src/pay.py Keeps the payments of one user." in text
    assert "Data model The design has no data model yet." in text


def test_the_lines_of_the_code_are_bars_grouped_by_module(project: Sandbox) -> None:
    (project.folder / "src" / "tools.py").write_text("x = 1\n" * 30, encoding="utf-8")
    text = visible(view_of(page_html(project), "project"))
    # The largest module first, each file with its lines; a file of no module comes last.
    assert "src.pay 1 file, 10 lines pay.py 10 src.clock 1 file, 1 line clock.py 1" in text
    assert (
        "Not in the design 1 file, 30 lines: the module table of docs/design.md names no module "
        "for it tools.py 30" in text
    )


@pytest.fixture
def principled(measured: list[object], tmp_path: Path) -> str:
    """Give the Principles part of the Project page, with the workflow page of a new project."""
    (tmp_path / "docs").mkdir()
    workflow = (bi.assets_dir() / "docs" / "workflow.html").read_text(encoding="utf-8")
    (tmp_path / "docs" / "workflow.html").write_text(workflow, encoding="utf-8")
    part: str = DASHBOARD.principles_part(measured)
    return part


def test_the_project_page_sums_up_each_principle(principled: str) -> None:
    text = visible(principled)
    # The principles of docs/workflow.html in their order, then Quality, which is not one.
    names = re.findall(r"data-scroll='principle-([a-z-]+)'", principled)
    assert names == [
        "intent",
        "method",
        "proof",
        "independence",
        "autonomy",
        "cost",
        "scope",
        "simplicity",
        "quality",
    ]
    assert "Intent The human owns the spec and each release." in text
    assert "3 measures On target" in text  # Autonomy: M3 did not fail
    assert "7 measures No target: read the trend" in text  # Cost
    assert "Scope sherpa is for Claude Code only. - No measure" in text
    assert "5 measures 3 of 5 off target" in text  # Simplicity: M3's sessions, repairs, reviews


def test_each_principle_has_a_section_with_its_measures(principled: str) -> None:
    # The section has no column of the principle: its heading names it.
    section = principled[principled.index("id='principle-simplicity'") :]
    section = section[: section.index("</section>")]
    assert "<th>Measure</th><th>Target</th><th>Last</th><th>Trend</th>" in section
    assert "<td>Repairs</td><td>falling</td>" in section
    assert "<td>Tokens</td>" not in section


def test_a_released_version_leads_to_the_next_version(project: Sandbox) -> None:
    releases = project.folder / "docs" / "releases.md"
    insert_after(
        releases, "| Version | Name |", "| 2026.11.20 | v1 | 2026-11-20 | M2 | M2: Limit |\n"
    )
    page = page_html(project)
    assert "data-current='version'" in page
    assert "Next version" in page
    older = visible(view_of(page, "older"))
    assert "Older versions v1 · released as 2026.11.20 Version Spec draft UI design" in older
    assert "Older versions 1" in visible(page)


def test_the_page_never_shows_a_bare_id_outside_the_copied_text(project: Sandbox) -> None:
    text = visible(CODE.sub("", COPIED.sub("", page_html(project))))
    bare = [
        match[0]
        for match in BARE_ID.finditer(text)
        if not KIND_BEFORE.search(text[: match.start()])
        and not text[match.end() :].startswith(".log")
    ]
    assert bare == []


# --- the server ----------------------------------------------------------------------------------


def free_port() -> int:
    """Return a TCP port on 127.0.0.1 that nothing listens on now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def fetch(port: int, path: str = "/") -> tuple[int, str]:
    """Return the status and the text that the dashboard serves, once it is up (at most 60 s).

    Each request builds the page again, which runs git and the scripts: under the load of the
    whole suite in 6 workers it can take more than 5 seconds, so a request waits up to 30.
    """
    deadline = time.monotonic() + 60
    while True:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            connection.request("GET", path)
            answer = connection.getresponse()
            return answer.status, answer.read().decode("utf-8")
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)
        finally:
            connection.close()


def held_port() -> socket.socket:
    """Return a socket that listens on a port of 127.0.0.1, as the dashboard of another project.

    It sets SO_REUSEADDR, as Python's HTTP servers do: on Windows, a second server that also sets
    it binds the same port without an error.
    """
    holder = socket.socket()
    holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    holder.bind(("127.0.0.1", 0))
    holder.listen()
    return holder


def test_a_taken_default_port_falls_back_to_a_free_port(monkeypatch: pytest.MonkeyPatch) -> None:
    dashboard = load_dashboard()
    with held_port() as holder:
        taken = holder.getsockname()[1]
        monkeypatch.setattr(dashboard, "DEFAULT_PORT", taken)
        server = dashboard.open_server(None)
        try:
            assert server.server_address[1] not in (0, taken)
        finally:
            server.server_close()


def test_a_taken_port_given_stops_with_a_clear_message(capsys: pytest.CaptureFixture[str]) -> None:
    dashboard = load_dashboard()
    with held_port() as holder:
        taken = holder.getsockname()[1]
        assert dashboard.main(["--port", str(taken), "--no-browser"]) == 1
    assert f"Port {taken} on 127.0.0.1 is not free" in capsys.readouterr().err


@pytest.fixture
def served(project: Sandbox) -> Iterator[tuple[Sandbox, int]]:
    """The project, with its dashboard served on a free port; the port."""
    port = free_port()
    command = [sys.executable, "scripts/dashboard.py", "--port", str(port), "--no-browser"]
    server = subprocess.Popen(command, cwd=project.folder)
    try:
        yield project, port
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_refresh_reads_the_files_again_and_writes_the_page(served: tuple[Sandbox, int]) -> None:
    project, port = served
    first = fetch(port)[1]
    assert "fetch('/refresh'" in first
    assert "Start the dashboard: python scripts/dashboard.py" in first
    assert "No decision is Proposed." not in first
    design = project.folder / "docs" / "design.md"
    design.write_text(design.read_text("utf-8").replace("Proposed", "Decided"), "utf-8")
    status, second = fetch(port, "/refresh")
    assert status == 200
    assert "No decision is Proposed." in second
    written = (project.folder / "dashboard.html").read_text(encoding="utf-8")
    assert "No decision is Proposed." in written
    # The page and the state file are ignored by git: only the edit of the design shows.
    assert project.git("status", "--porcelain") == "M docs/design.md"


def test_the_server_serves_the_docs_and_the_screens(served: tuple[Sandbox, int]) -> None:
    project, port = served
    status, spec = fetch(port, "/file/docs/spec.md")
    assert status == 200
    assert "SCN-001: The user pays a bill." in spec
    assert "integrity='sha384-" in spec
    assert fetch(port, "/docs/reference/ui/pay.html") == (200, SCREEN)
    health = json.loads(fetch(port, "/health")[1])
    assert Path(health["root"]) == project.folder.resolve()


@pytest.mark.parametrize(
    "path",
    [
        "/file/config/.env.example",
        "/docs/reference/ui/../../../config/.env.example",
        "/docs/reference/ui/missing.html",
        "/scripts/dashboard.py",
    ],
)
def test_the_server_serves_nothing_else(served: tuple[Sandbox, int], path: str) -> None:
    assert fetch(served[1], path)[0] == 404


@pytest.fixture
def background(project: Sandbox) -> Iterator[tuple[Sandbox, subprocess.CompletedProcess[str]]]:
    """The project, after `dashboard.py --background`, and its result; the server stops after."""
    result = run([sys.executable, "scripts/dashboard.py", "--background"], project.folder)
    state = project.folder / ".claude" / "dashboard.json"
    pid = json.loads(state.read_text(encoding="utf-8"))["pid"] if state.is_file() else None
    try:
        yield project, result
    finally:
        if pid is not None:
            os.kill(pid, signal.SIGTERM)


def test_background_starts_one_server_that_outlives_the_command(
    background: tuple[Sandbox, subprocess.CompletedProcess[str]],
) -> None:
    project, first = background
    assert first.returncode == 0, first.stderr
    url = re.fullmatch(
        r"The dashboard is at (\S+) \(the page is also in dashboard.html\)\.\n", first.stdout
    )
    assert url is not None
    assert fetch(int(url[1].rsplit(":", 1)[1].strip("/")))[0] == 200
    assert (project.folder / "dashboard.html").is_file()
    # A second call finds the server that runs, and starts no other one.
    state = project.folder / ".claude" / "dashboard.json"
    pid = json.loads(state.read_text(encoding="utf-8"))["pid"]
    second = run([sys.executable, "scripts/dashboard.py", "--background"], project.folder)
    assert second.stdout == first.stdout
    assert json.loads(state.read_text(encoding="utf-8"))["pid"] == pid


def test_background_server_gets_a_hidden_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server with no console opens a new one for each git command: 7.7 s to start, not 1.3 s.

    Under the load of the suite, that start passed the 15 s of START_SECONDS (December 2, 2026).
    """
    dashboard = load_dashboard()
    calls: list[dict[str, object]] = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", lambda *_, **options: calls.append(options))
    dashboard.spawn(None)
    flags = calls[0]["creationflags"]
    assert isinstance(flags, int)
    assert flags & subprocess.CREATE_NO_WINDOW
    assert not flags & subprocess.DETACHED_PROCESS
