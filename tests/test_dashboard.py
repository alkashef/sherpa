"""scripts/dashboard.py in a new project: the stages, the pages of the documents and the server."""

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

import pytest
from helpers import ASSETS, REPO, Sandbox, run

# The words of NFR-001: the tools of a language, which no shipped file names.
LANGUAGE_WORDS = ("pytest", "ruff", "mypy", "npm", "eslint", "tsc", "playwright", "conda")
DASHBOARD_FILE = REPO / "skills" / "project-init" / "assets" / "scripts" / "dashboard.py"

VERSION_BLOCK = (
    "- **Name:** v1\n- **UI design:** yes\n- **In scope:**\n  - Payments.\n"
    "- **Out of scope:**\n  - Refunds.\n"
)
# A scenario has no ID since M7 (SPEC-001): its `###` heading holds a title and no ID.
SCENARIO = (
    "### Pay a bill\n\n"
    "- **Start:** the user opens the payment page.\n"
    "- **Main path:** the user pays, and the system records the payment.\n"
    "- **Failure:** the payment is over the limit, and the system refuses it.\n\n"
)
FUNCTIONAL = (
    "| PAY-001 | When the user pays, the system shall record it. | Must | Confirmed | x | y "
    "| EX-001 |\n"
    "| PAY-002 | The system shall refuse a payment over the limit. | Must | Confirmed | x | y "
    "| |\n"
    "| PAY-003 | The system shall print a receipt. | Must | Withdrawn | x | y | |\n"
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
COMPONENTS = "```mermaid\nflowchart LR\n  Browser --> web\n```\n\n- **web** shows the pages.\n"
PLAN_ROWS = (
    "| **M1** Pay | Records a payment | sonnet | low | no | blocked |\n"
    "| **M2** Limit | Refuses a payment over the limit | sonnet | low | no | open |\n"
)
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
    result = sandbox.init("--no-github")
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
    return sandbox


def write_spec(spec: Path) -> None:
    """Fill the version block, the requirements and an example of the spec."""
    replace_in(spec, "- **UI design:** <yes or no>", "- **UI design:** yes")
    replace_in(spec, "  - <one line for each item>\n- **Out", "  - Payments.\n- **Out")
    replace_in(spec, "  - <one line for each item>\n", "  - Refunds.\n")
    header = "| ID | EARS requirement | Priority | Status | Business reason | Source |"
    insert_after(spec, f"{header} Examples", FUNCTIONAL)
    insert_after(spec, f"{header} Acceptance", NON_FUNCTIONAL)
    insert_after(spec, "| ID | Requirement IDs |", EXAMPLE)
    write_scenario(spec)


def write_scenario(spec: Path) -> None:
    """Put the scenario, with its ID-less heading, at the start of the section User scenarios."""
    text = spec.read_text(encoding="utf-8")
    heading = re.search(r"^## (?:\d+\.\s*)?User scenarios[^\n]*\n+", text, flags=re.MULTILINE)
    assert heading is not None, "docs/spec.md of a new project has no section User scenarios."
    spec.write_text(text[: heading.end()] + SCENARIO + text[heading.end() :], encoding="utf-8")


def write_design(design: Path) -> None:
    """Fill a decision, the test design, the boundaries, a library and the components."""
    insert_after(design, "| ID | Status |", DECISIONS)
    insert_after(design, "| Requirement | Level |", TEST_DESIGN)
    insert_after(design, "| Module | May import |", BOUNDARIES)
    insert_after(design, "| Library | Why |", LIBRARIES)
    owns = "what it does and what it owns.\n\n"
    replace_in(design, f"{owns}TBD", owns + COMPONENTS)


def write_plan(plan: Path) -> None:
    """Fill the plan with two milestones, the first one blocked."""
    replace_in(plan, "None planned.\n", PLAN_BLOCKS.lstrip("\n"))
    insert_after(plan, "| Milestone | Description |", PLAN_ROWS)


def write_code(folder: Path) -> None:
    """Write two code files, a test and a saved UI screen.

    A new project has no folder for the code or the tests (M6): the design selects them.
    """
    (folder / "src").mkdir(exist_ok=True)
    (folder / "tests" / "unit").mkdir(parents=True, exist_ok=True)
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
    path = ASSETS / "scripts/dashboard.py"
    spec = importlib.util.spec_from_file_location("dashboard", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- the parts that leave (NFR-001, DASH-001) ----------------------------------------------------


def test_nfr_001_dashboard_names_no_language() -> None:
    assert DASHBOARD_FILE.is_file(), DASHBOARD_FILE
    text = DASHBOARD_FILE.read_text(encoding="utf-8")
    found = [
        word for word in LANGUAGE_WORDS if re.search(rf"\b{word}\b", text, flags=re.IGNORECASE)
    ]
    assert found == []


REMOVED_TEXTS = (
    # The code map: the lines by module, the imports and the classes of the code.
    "Lines by module",
    "Imports between the modules",
    "Classes",
    "Code map",
    "src.pay src.clock",
    "Keeps the payments of one user.",
    # The trace: each requirement with its decision, its module, its test and its milestone.
    "Trace",
    "test_pay_001_records_a_payment",
    "tested milestone",
    # The budget of the full checks, and the time of each one.
    "Time of each full check",
    "Budget",
    "check_budget_minutes",
    # The part with the principles. The page `measures` shows the measures of point 41 (M25).
    "Principles",
    # The tables of times and tokens read CSV files that the runner no longer writes.
    "Time and tokens",
    "Stops and their causes",
)


# The values of the CSV files that the runner no longer feeds to the page. Each one is a value that
# no other text of a page holds, so a page that still read the files would show it.
CSV_VALUES = (
    "918273",  # tokens
    "4321.5",  # seconds of a session
    "8642.25",  # seconds of a full check
    "7654.5",  # seconds of a slow test
    "context-overflow-zz",  # a stop cause
    "stall-cause-qq",  # a stop cause
    "flaky-detail-9f3a1c",  # the detail of an event
    "0.6137",  # a coverage figure, as it is written
    "61.37",  # the same, as a percent
    "61.4",
    "0.4829",
    "48.29",
    "48.3",
    "4737",  # the budget of the full checks, in minutes
)
CSV_FILES = {
    "timings.csv": (
        ["start", "milestone", "kind", "seconds", "tokens"],
        [["2026-12-01T10:00:00", "M2", "build", "4321.5", "918273"]],
    ),
    "sessions.csv": (
        ["start", "milestone", "kind", "seconds", "tokens", "cause", "stops"],
        [
            ["2026-12-01T10:00:00", "M2", "build", "4321.5", "918273", "context-overflow-zz", "1"],
            ["2026-12-01T11:00:00", "M2", "review", "4321.5", "918273", "stall-cause-qq", "1"],
        ],
    ),
    "checks.csv": (
        ["start", "seconds", "result", "caller", "ruff", "mypy", "pytest", "eslint"],
        [["2026-12-01T10:00:00", "8642.25", "passed", "session", "1.5", "2.5", "7654.5", ""]],
    ),
    "slowest.csv": (
        ["start", "test", "seconds"],
        [["2026-12-01T10:00:00", "tests/unit/test_pay.py::test_pay_001", "7654.5"]],
    ),
    "events.csv": (
        ["start", "event", "detail"],
        [["2026-12-01T10:00:00", "flaky", "flaky-detail-9f3a1c"]],
    ),
    "coverage.csv": (
        ["start", "branches", "requirements"],
        [["2026-12-01T10:00:00", "0.6137", "0.4829"]],
    ),
}


def write_csv_logs(folder: Path) -> None:
    """Write each CSV file that an older runner wrote, with rows, and a budget in the config."""
    logs = folder / ".claude" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    for name, (header, rows) in CSV_FILES.items():
        lines = [",".join(header), *(",".join(row) for row in rows)]
        (logs / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    config = folder / "config" / "sherpa.json"
    settings = json.loads(config.read_text(encoding="utf-8"))
    settings["check_budget_minutes"] = 4737
    config.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def test_dash_001_removed_parts_are_not_on_a_page(project: Sandbox) -> None:
    # EX-006: a project with a built milestone (M2 left the plan with its commit).
    write_csv_logs(project.folder)
    page = page_html(project)
    text = visible(page)
    # The pages of the documents, the build and the release stay.
    for key in ("spec", "design", "plan", "build", "release"):
        assert f"data-view='{key}'" in page, key
    assert [part for part in REMOVED_TEXTS if part in text] == []
    assert "principle-" not in page
    # No value of a CSV file or of the budget is on any page, whatever label it would have.
    assert [value for value in CSV_VALUES if value in page] == []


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
        # The order of /sherpa (M23, DEC-149): the plan comes before the approval of the design, so
        # a design with a Proposed decision or no approval, and no row of the plan, is at the plan.
        ({"proposed": 1}, "plan"),
        ({"design_approved": False}, "plan"),
        # With the rows of the plan and no new commit, the design waits for its review (APPR-001,
        # APPR-002); a build in progress wins.
        ({"proposed": 1, "milestone_rows": 2}, "design-review"),
        ({"design_approved": False, "milestone_rows": 2}, "design-review"),
        ({"design_approved": False, "milestone_rows": 2, "new_commits": 1}, "build"),
        # A decision that a milestone adds waits for the end of the build, then for its review.
        ({"proposed": 1, "milestone_rows": 2, "new_commits": 1}, "build"),
        ({"proposed": 1, "new_commits": 1}, "design-review"),
        ({"milestone_rows": 2}, "build"),
        ({"milestone_rows": 2, "new_commits": 1}, "build"),
        # The run report (REP-001): after the end of a run, a human test that needs a human is at
        # the report, also when a milestone stays in the plan. While a run works, the build wins.
        ({"new_commits": 1, "run_ended": True, "human_open": 2}, "report"),
        ({"milestone_rows": 2, "new_commits": 1, "run_ended": True, "human_open": 1}, "report"),
        ({"milestone_rows": 2, "new_commits": 1, "human_open": 1}, "build"),
        ({"new_commits": 1, "run_ended": True}, "release"),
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
        ("future", "plan"),
        ("future", "design-review"),
        ("future", "build"),
        ("future", "report"),
        ("future", "release"),
    ]
    # The person that marks a review is at the right of its stage.
    assert re.findall(r"<span class='name'>([^<]+)</span><span class='person'", panel) == [
        "Spec review",
        "Design review",
    ]
    # The unapproved ideas are a file, as the spec, the design and the plan.
    for name in ("docs/spec.md", "docs/design.md", "docs/plan.md", "docs/unapproved-ideas.md"):
        assert f"href='{name}' data-served='/file/{name}' target='_blank'" in panel
    assert "data-go='ideas'" not in page


def test_the_spec_review_copies_the_requirements_and_screens(project: Sandbox) -> None:
    review = view_of(page_html(project), "spec-review")
    text = visible(review)
    assert "PAY-001 When the user pays, the system shall record it." in text
    assert "PAY-002 The system shall refuse a payment over the limit." in text
    assert "NFR-001 The system shall record a payment within 1 second." in text
    assert "<iframe src='docs/reference/ui/pay.html' sandbox=''" in review
    # A scenario has a title and no ID: the review shows both of them, with its lines.
    assert "Pay a bill" in text
    assert "the user pays, and the system records the payment." in text
    # The examples and the withdrawn rows are left out.
    assert "A payment of 10" not in text
    assert "PAY-003" not in text


def test_the_design_review_shows_libraries_folders_modules_components_and_ui(
    project: Sandbox,
) -> None:
    review = view_of(page_html(project), "design-review")
    text = visible(review)
    # The table Rules modules left the design in M8: a project has no rules module.
    parts = "Libraries Directory structure Layers and components UI"
    assert f"{parts} Design review: v1" in text
    assert "Rules modules" not in text
    assert "Library Why How it is used Flask A small web server. Serves the pages." in text
    assert "<td><code>src/</code></td><td>All source code.</td>" in review
    assert "<pre class='md-source'>```mermaid\nflowchart LR\n  Browser --&gt; web\n```" in review
    # The data model has no diagram yet, and no service is named: both parts are left out.
    assert "Data model" not in text
    assert "External services" not in text


def test_the_other_pages_show_the_plan_the_build_and_the_release(project: Sandbox) -> None:
    page = page_html(project)
    # Each page opens with a second panel of its parts.
    for key in ("version", "spec", "ui", "design", "plan", "build", "release", "older"):
        assert "<aside class='parts' aria-label='Part of the page'>" in view_of(page, key), key
    build = visible(view_of(page, "build"))
    assert "milestone M1 in plan.md: Pay Records a payment sonnet low no blocked" in build
    assert "Known bugs From docs/bugs.md. No known bug." in build
    # M24: the release page names the command with no milestone (DEC-152), and the list of the
    # milestones since the last release left with the milestones in the commit titles.
    release = visible(view_of(page, "release"))
    assert "python scripts/release.py" in release
    assert "--without" in release
    assert re.search(r"release\.py\s+M\d", release) is None, release
    assert "Milestones done since the last release" not in release
    design = visible(view_of(page, "design"))
    assert "Proposed decisions design decision DEC-002 in design.md" in design


def test_a_released_version_leads_to_the_next_version(project: Sandbox) -> None:
    releases = project.folder / "docs" / "releases.md"
    # M24: the row of a release has the columns Version, Name, Date and Without (DEC-152).
    assert "| Version | Name | Date | Without |" in releases.read_text(encoding="utf-8")
    insert_after(releases, "| Version | Name |", "| 2026.11.20 | v1 | 2026-11-20 | none |\n")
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
    assert "PAY-002" in spec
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
