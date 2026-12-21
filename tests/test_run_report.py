"""The run report and its page (M23: REP-001, REP-002, DEC-013, DEC-149, points 39 and 15).

REP-001 is a `unit` requirement: `run_report` reads real files (the log of a run and the plan of a
new project), and the page is read as text from `scripts/dashboard.py --out`. REP-002 is an `e2e`
requirement: the dashboard of a new project runs on 127.0.0.1, and a test does what the buttons Pass
and Fail do (a POST with the token of the page, DEC-037). The package is a file of the project that
the Report cell of the row `build` names. The tests change its bytes, and no program builds it.
"""

import contextlib
import hashlib
import html
import http.client
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from helpers import Sandbox, run
from test_approvals import free_port, new_project, request, token_of, wait_for_server
from test_documents import PAY
from test_spec_coverage import TOOL_NAMES, design_with_tools

from sherpa.documents import Milestone, add_milestone, keep_milestone, milestones
from sherpa.records import add, read
from sherpa.run_report import Report, run_report

Fields = dict[str, str | int | float]
Records = list[tuple[str, Fields]]  # the kind and the fields of each record of a run
START: Fields = {"event": "start", "sherpa": "unreleased", "plugin": "7.0.2", "models": "sonnet"}
END: Fields = {**START, "event": "end"}
REASON = "The gate failed two times: no passed test has PAY-001 in its name."
REQUIREMENT = "PAY-001"
STEPS = "Open the payment page.\nPress Pay.\nThe page shows Paid."
PACKAGE = "dist/package.zip"
PACKAGE_A, PACKAGE_B, PACKAGE_C = b"package A", b"package B", b"package C"
# The trailers of the commit of a milestone that built PAY-001 (docs/design.md, section 3.6).
TRAILERS = (
    "Sherpa-Run: run-0\nSherpa-Milestone: M7\nSherpa-Module: src/payments/record.py\n"
    "Sherpa-Refs: PAY-001, EX-001"
)


def put(
    root: Path, patch: pytest.MonkeyPatch, run_id: str, kind: str, **fields: str | int | float
) -> None:
    """Add one record to the log of the project, as the run `run_id` writes it."""
    patch.setenv("SHERPA_RUN", run_id)
    add(root, kind, **fields)
    patch.delenv("SHERPA_RUN")


def write_run(root: Path, patch: pytest.MonkeyPatch, run_id: str, records: Records) -> None:
    """Add each record of the list to the log, with the run `run_id`."""
    for kind, fields in records:
        put(root, patch, run_id, kind, **fields)


def visible(page: str) -> str:
    """Return the visible text of a page, on one line."""
    text = re.sub(r"<style>.*?</style>|<script.*?</script>|<[^>]+>", " ", page, flags=re.DOTALL)
    return " ".join(html.unescape(text).split())


def view_of(page: str, key: str) -> str:
    """Return the HTML of one page of the dashboard: from its data-view to the next one."""
    assert f"data-view='{key}'" in page, f"the dashboard has no page `{key}`"
    start = page.index(f"data-view='{key}'")
    end = page.find("data-view='", start + 1)
    return page[start : end if end > 0 else len(page)]


def report_text(project: Sandbox) -> str:
    """Run the dashboard of the project with --out, and return the visible text of the report."""
    out = project.folder.parent / "page.html"
    command = [sys.executable, "scripts/dashboard.py", "--out", str(out)]
    done = run(command, project.folder, project.env)
    assert done.returncode == 0, done.stderr
    assert out.is_file(), "the dashboard wrote no page"
    return visible(view_of(out.read_text("utf-8"), "report"))


def sha256_of(data: bytes) -> str:
    """Return the checksum of a package as the report writes it: 64 lower-case digits."""
    return hashlib.sha256(data).hexdigest()


# --- REP-001: one page with all that needs the human ----------------------------------------------

CAUSE = "session-failed"
GAP = "The spec does not say the order of a list."
# An earlier run, with a stop and a question: the report of the run after it shows none of them.
OLD_RUN: Records = [
    ("run", START),
    ("stop", {"cause": "old-cause-zz", "reason": "An old stop.", "seconds": 1}),
    (
        "fault",
        {
            "fault": "spec gap",
            "text": "Old question zz.",
            "source": "round",
            "requirement": "PAY-002",
            "module": "",
            "stays": True,
        },
    ),
    ("run", END),
]
RUN_M1: Records = [
    ("run", START),
    ("milestone", {"milestone": 1, "state": "failed", "tries": 2, "seconds": 30, "reason": REASON}),
    ("run", END),
]
# A stop with its cause, and a gap of the spec that no session repairs, in the run that ended.
STOP_AND_GAP: Records = [
    ("stop", {"cause": CAUSE, "reason": "The session ended.", "seconds": 3}),
    (
        "fault",
        {
            "fault": "spec gap",
            "text": GAP,
            "source": "round",
            "requirement": "PAY-002",
            "module": "",
            "stays": True,
        },
    ),
]


def new_root(sandbox: Sandbox) -> Path:
    """Make a new project with one milestone, M1, that stays in the plan with its reason."""
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    add_milestone(sandbox.folder, PAY)
    keep_milestone(sandbox.folder, 1, REASON)
    return sandbox.folder


def counts(report: Report) -> tuple[int, int, int]:
    """Give the three counts: the stops, the requirements that stay and the questions."""
    return len(report.stops), len(report.staying), len(report.questions)


def test_rep_001_report_has_the_three_counts(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-073: a run with one milestone that stays gives the counts 0, 1 and 0, and its reason.
    root = new_root(sandbox)
    write_run(root, monkeypatch, "run-0", OLD_RUN)
    write_run(root, monkeypatch, "run-1", RUN_M1)

    report = run_report(root, "run-1")

    assert counts(report) == (0, 1, 0)
    assert (report.staying[0].id, report.staying[0].stays) == (1, REASON)
    text = report_text(sandbox)
    assert REASON in text
    assert not [old for old in ("old-cause-zz", "Old question zz") if old in text]

    write_run(root, monkeypatch, "run-1", STOP_AND_GAP)

    report = run_report(root, "run-1")

    assert counts(report) == (1, 1, 1)
    assert CAUSE in report.stops[0]
    assert GAP in report.questions[0]
    assert all(part in report_text(sandbox) for part in (CAUSE, GAP, REASON))


FINDING = "Refund: the balance ignores a refund."
FINDING_FIELDS: Fields = {
    "fault": "behavior",
    "source": "review",
    "requirement": "PAY-001",
    "module": "src/pay.py",
}
OLD_FINDING_RUN: Records = [
    ("run", START),
    ("decision", {"milestone": 1, "decision": "old decision zz", "reason": "r", "cost": "c"}),
    ("fault", {**FINDING_FIELDS, "text": "Old finding zz.", "stays": True}),
    ("run", END),
]
DECISION_ONE: Fields = {
    "milestone": 1,
    "decision": "keep the payments in a list",
    "reason": "the simplest way",
    "cost": "a rewrite of the store",
}
DECISION_TWO: Fields = {
    "milestone": 0,
    "decision": "leave the refund finding",
    "reason": "it needs the spec",
    "cost": "a refund shows a wrong total",
}
CHECK: Fields = {"detail": "", "seconds": 1.5, "cached": 0}
# The version checks have the milestone 0, and a check of a milestone is not a version check.
RUN_WITH_FINDINGS: Records = [
    ("run", START),
    ("decision", DECISION_ONE),
    ("decision", DECISION_TWO),
    # A finding that stays, and a fault that the round repaired (no `stays`): only the first shows.
    ("fault", {**FINDING_FIELDS, "text": FINDING, "stays": True}),
    ("fault", {**FINDING_FIELDS, "text": "Repaired fault zz.", "stays": False}),
    ("check", {**CHECK, "milestone": 0, "name": "lint", "state": "passed"}),
    ("check", {**CHECK, "milestone": 0, "name": "unit", "state": "failed", "detail": "2 failed"}),
    ("check", {**CHECK, "milestone": 1, "name": "gate-only", "state": "passed"}),
    ("human", {"requirement": "PAY-002", "state": "open", "steps": STEPS, "sha256": ""}),
    ("run", END),
]


def check_decisions(report: Report) -> None:
    """The report has one text for each decision of the run, with its reason and its cost."""
    assert len(report.decisions) == 2, report.decisions
    for decision, text in zip((DECISION_ONE, DECISION_TWO), report.decisions, strict=True):
        assert all(str(decision[part]) in text for part in ("decision", "reason", "cost")), text


def check_human_list(report: Report) -> None:
    """The one human test of the run is in the list, with its requirement and each step."""
    assert len(report.human_tests) == 1, report.human_tests
    text = report.human_tests[0]
    assert "PAY-002" in text
    assert all(step in text for step in STEPS.splitlines()), text


def check_the_page_has_the_same_facts(sandbox: Sandbox) -> None:
    """The one page of the report has the decisions, the finding, the steps and the checks."""
    text = report_text(sandbox)
    shown = ("keep the payments in a list", "leave the refund finding", FINDING, "lint", "unit")
    assert all(part in text for part in (*shown, "2 failed", *STEPS.splitlines()))
    old = ("old decision zz", "Old finding zz", "Repaired fault zz", "gate-only")
    assert not [part for part in old if part in text]


def test_rep_001_report_lists_the_decisions_and_the_findings_that_stay(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    write_run(sandbox.folder, monkeypatch, "run-0", OLD_FINDING_RUN)
    write_run(sandbox.folder, monkeypatch, "run-1", RUN_WITH_FINDINGS)

    report = run_report(sandbox.folder, "run-1")

    check_decisions(report)
    assert [(f.kind, f.text, f.source, f.requirement) for f in report.findings] == [
        ("behavior", FINDING, "review", "PAY-001")
    ]
    assert [(check.name, check.state) for check in report.checks] == [
        ("lint", "passed"),
        ("unit", "failed"),
    ]
    check_human_list(report)
    check_the_page_has_the_same_facts(sandbox)


# --- REP-002: the answer of the human -------------------------------------------------------------


OPEN_TEST: Fields = {"requirement": REQUIREMENT, "state": "open", "steps": STEPS, "sha256": ""}
RUN_WITH_A_HUMAN_TEST: Records = [("run", START), ("human", OPEN_TEST), ("run", END)]


@dataclass
class Served:
    """A new project with a human test, a package and its dashboard on 127.0.0.1."""

    project: Sandbox
    port: int

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.project.folder

    def page(self) -> str:
        """Return the page of the dashboard, as the server makes it now."""
        status, text = request(self.port, "GET", "/")
        assert status == 200
        return text

    def head(self) -> str:
        """Return the commit that HEAD points to."""
        return self.project.git("rev-parse", "HEAD")


def make_history(sandbox: Sandbox) -> None:
    """Commit the design with the row `build`, the commit of M7 that built PAY-001, and a package.

    M7 is on the branch of the version, so `built_by` finds its module and its milestone. The
    package is a file of the project, and the row `build` names it. It is not committed.
    """
    root = sandbox.folder
    design = design_with_tools(TOOL_NAMES)
    design = re.sub(r"(?m)^\| build \|.*$", f"| build | python build.py | | {PACKAGE} |", design)
    assert PACKAGE in design
    (root / "docs" / "design.md").write_bytes(design.encode("utf-8"))
    sandbox.git("add", "-A")
    sandbox.git("commit", "--no-verify", "-m", "The tools of the design")
    sandbox.git("switch", "-c", "version/v1")
    (root / "src" / "payments").mkdir(parents=True)
    (root / "src" / "payments" / "record.py").write_text('"""Records a payment."""\n', "utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "--no-verify", "-m", "M7: Pay", "-m", TRAILERS)
    (root / PACKAGE).parent.mkdir(parents=True)
    (root / PACKAGE).write_bytes(PACKAGE_A)


@pytest.fixture
def served(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> Iterator[Served]:
    """Give a project whose run `run-1` ended with one open human test and one package."""
    root = new_project(sandbox, monkeypatch)
    make_history(sandbox)
    write_run(root, monkeypatch, "run-1", RUN_WITH_A_HUMAN_TEST)
    port = free_port()
    command = [sys.executable, "scripts/dashboard.py", "--port", str(port), "--no-browser"]
    server = subprocess.Popen(command, cwd=root, env=sandbox.env)
    try:
        wait_for_server(port)
        yield Served(sandbox, port)
    finally:
        server.terminate()
        server.wait(timeout=20)


def buttons(view: str) -> dict[str, dict[str, str]]:
    """Give the attributes `data-*` of each button of the view, by its answer (`pass` or `fail`)."""
    tags = re.findall(r"<[^>]*\bdata-human=[^>]*>", view)
    found: dict[str, dict[str, str]] = {}
    for tag in tags:
        attributes = dict(re.findall(r"""data-([\w-]+)=['"]([^'"]*)['"]""", tag))
        assert "test" in attributes, f"a button of a human test names its test: {tag}"
        assert "package" in attributes, f"a button carries the checksum of the package: {tag}"
        found[attributes["human"]] = attributes
    assert len(found) == len(tags), "each human test has one button for each answer"
    return found


@contextlib.contextmanager
def index_locked(root: Path) -> Iterator[None]:
    """Hold a lock on the index of git in `root`, so that a commit fails."""
    lock = root / ".git" / "index.lock"
    lock.write_bytes(b"")
    try:
        yield
    finally:
        lock.unlink()


def post_full(
    port: int, answer: str, button: dict[str, str], *, token: str | None, package: str | None
) -> tuple[int, str]:
    """Do what a button does (a POST with the token and the package). Give the status and body."""
    headers = {"X-Sherpa-Test": button["test"]}
    if token is not None:
        headers["X-Sherpa-Token"] = token
    if package is not None:
        headers["X-Sherpa-Package"] = package
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request("POST", f"/human/{answer}", headers=headers)
        response = connection.getresponse()
        return response.status, response.read().decode("utf-8", "replace")
    finally:
        connection.close()


def post(
    port: int, answer: str, button: dict[str, str], *, token: str | None, package: str | None
) -> int:
    """Do what a button does: a POST with the token of the page and the package of the button."""
    return post_full(port, answer, button, token=token, package=package)[0]


def press(served: Served, page: str, answer: str) -> int:
    """Press a button of this page, with the token and the package that the page holds."""
    button = buttons(view_of(page, "report"))[answer]
    return post(served.port, answer, button, token=token_of(page), package=button["package"])


def state_of(served: Served) -> tuple[list[Milestone], list[dict[str, Any]], str]:
    """Give what an answer can change: the milestones, the records `human` and the commit."""
    return milestones(served.root), read(served.root, "human"), served.head()


def is_answered(served: Served) -> bool:
    """Tell if no test needs a human: the report has none, and the page has no button."""
    report = run_report(served.root, "run-1")
    return report.human_tests == () and buttons(view_of(served.page(), "report")) == {}


def check_refused_without_token(served: Served, button: dict[str, str]) -> None:
    """A POST with no token, or with another token, gets 403, and the server writes nothing."""
    before = state_of(served)
    for token in (None, "not-the-token"):
        assert post(served.port, "fail", button, token=token, package=button["package"]) == 403
    assert state_of(served) == before


def check_fix_milestone(served: Served, plan: list[Milestone], head: str) -> None:
    """The plan has one new milestone: the requirement, the milestone M7 and the steps."""
    added = [m for m in milestones(served.root) if m.id not in {old.id for old in plan}]
    assert len(added) == 1, milestones(served.root)
    steps = " ".join(added[0].build)
    assert all(step in steps for step in STEPS.splitlines()), added[0].build
    assert REQUIREMENT in added[0].requirements
    assert 7 in added[0].fixes
    # The plan of the next run is committed (START-001), and it is the only change.
    assert served.head() != head
    assert served.project.git("log", "-1", "--format=%s").startswith("Plan of the next run: M")
    assert served.project.git("status", "--porcelain", "--", "docs") == ""


def test_rep_002_failed_human_test_becomes_a_fix_milestone(served: Served) -> None:
    # EX-074: the human presses Fail, and the plan gets one fix milestone with the steps.
    page = served.page()
    found = buttons(view_of(page, "report"))
    assert all(step in visible(view_of(page, "report")) for step in STEPS.splitlines())
    assert sorted(found) == ["fail", "pass"]
    assert found["fail"]["package"] == sha256_of(PACKAGE_A)
    plan, _, head = state_of(served)
    check_refused_without_token(served, found["fail"])

    assert press(served, page, "fail") == 200

    failed = [record for record in read(served.root, "human") if record["state"] == "failed"]
    assert len(failed) == 1, read(served.root, "human")
    assert failed[0]["sha256"] == sha256_of(PACKAGE_A)
    assert (failed[0]["requirement"], failed[0]["steps"]) == (REQUIREMENT, STEPS)
    check_fix_milestone(served, plan, head)
    assert is_answered(served)


def pass_button(page: str, package: bytes) -> dict[str, str]:
    """Give the button Pass of the page, which carries the checksum of this package."""
    button = buttons(view_of(page, "report"))["pass"]
    assert button["package"] == sha256_of(package)
    return button


def answer_for(served: Served, package: bytes) -> None:
    """Press Pass on a new page, which shows the checksum of this package."""
    page = served.page()
    pass_button(page, package)
    assert press(served, page, "pass") == 200


def passed_checksums(served: Served) -> list[str]:
    """Give the checksum of each answer `passed` in the log, in order."""
    return [r["sha256"] for r in read(served.root, "human") if r["state"] == "passed"]


def test_rep_002_old_human_test_does_not_prove_a_new_package(served: Served) -> None:
    # REP-002: the answer has the checksum of its package. A page of the package A cannot answer
    # for the package B, and an answer for B does not prove the package C.
    old_page = served.page()
    old = pass_button(old_page, PACKAGE_A)
    (served.root / PACKAGE).write_bytes(PACKAGE_B)
    before = state_of(served)

    # The human read the page of the package A: the server does not write that for the package B.
    assert post(served.port, "pass", old, token=token_of(old_page), package=old["package"]) == 409
    assert state_of(served) == before

    answer_for(served, PACKAGE_B)

    assert passed_checksums(served) == [sha256_of(PACKAGE_B)]
    assert is_answered(served)
    assert milestones(served.root) == before[0], "a Pass adds no milestone"

    # The package changes again: the test needs the human again, and the old answer stays.
    (served.root / PACKAGE).write_bytes(PACKAGE_C)
    assert len(run_report(served.root, "run-1").human_tests) == 1
    answer_for(served, PACKAGE_C)

    assert passed_checksums(served) == [sha256_of(PACKAGE_B), sha256_of(PACKAGE_C)]
    assert is_answered(served)


# --- REP-002: a test that failed and was built again needs the human again ------------------------


def fail_and_reopen(root: Path, patch: pytest.MonkeyPatch, checksum: str) -> None:
    """Add what a run adds after an open test: the answer `failed`, and a new open record."""
    answer: Fields = {"requirement": REQUIREMENT, "steps": STEPS, "sha256": checksum}
    put(root, patch, "run-1", "human", **{**answer, "state": "failed"})
    put(root, patch, "run-1", "human", **OPEN_TEST)


def test_rep_002_failed_test_that_is_open_again_needs_the_human_again(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An answer counts only when it comes after the last open record of its test (DEC-149(2)): the
    # fix milestone has the steps as its human test, so the lane opens the test again, with the
    # same package. The checksum of the answer `failed` is the checksum of the package that is
    # still there, and the test is in the list again, with its two buttons.
    checksum = sha256_of(PACKAGE_A)

    fail_and_reopen(served.root, monkeypatch, checksum)

    report = run_report(served.root, "run-1")
    assert len(report.human_tests) == 1, report.human_tests
    assert REQUIREMENT in report.human_tests[0]
    page = served.page()
    assert pass_button(page, PACKAGE_A)["package"] == checksum
    assert press(served, page, "pass") == 200
    assert passed_checksums(served) == [checksum]
    assert is_answered(served)


def test_rep_002_failed_test_with_no_package_is_open_again(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The same with no package (the checksum is ""): an answer from before the new open record
    # does not hide the test for good. An answer after the last open record closes it.
    root = new_root(sandbox)
    write_run(root, monkeypatch, "run-1", [("run", START), ("human", OPEN_TEST)])
    fail_and_reopen(root, monkeypatch, "")
    write_run(root, monkeypatch, "run-1", [("run", END)])

    assert len(run_report(root, "run-1").human_tests) == 1

    answer: Fields = {"requirement": REQUIREMENT, "steps": STEPS, "sha256": "", "state": "passed"}
    put(root, monkeypatch, "run-1", "human", **answer)

    assert run_report(root, "run-1").human_tests == ()


# --- REP-002: the refusals and the failures of an answer (DEC-149(3), DEC-150(2) and (3)) --------


@pytest.mark.parametrize("line", ["9999", "abc"], ids=["unknown-line", "not-a-number"])
def test_rep_002_unknown_test_gets_404_and_nothing_is_written(served: Served, line: str) -> None:
    # A line of the log that is no open test gets 404, and so does a header that is no number.
    page = served.page()
    button = buttons(view_of(page, "report"))["fail"]
    before = state_of(served)

    unknown = {**button, "test": line}
    status = post(served.port, "fail", unknown, token=token_of(page), package=button["package"])

    assert status == 404
    assert state_of(served) == before


@pytest.mark.parametrize("answer", ["pass", "fail"])
def test_rep_002_answer_before_the_run_ends_gets_409_and_nothing_is_written(
    served: Served, monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    # DEC-151(2): the runner may still work on the plan, so an answer while the run has not ended
    # (the last record `run` is `start`) gets 409. No record, no milestone and no commit is written.
    page = served.page()
    found = buttons(view_of(page, "report"))
    token = token_of(page)
    put(served.root, monkeypatch, "run-1", "run", **START)  # the runner starts again
    plan_file = served.root / "docs" / "plan.md"
    text = plan_file.read_bytes()
    before = state_of(served)

    status = post(served.port, answer, found[answer], token=token, package=found[answer]["package"])

    assert status == 409
    assert state_of(served) == before
    assert plan_file.read_bytes() == text


@pytest.mark.parametrize("second", ["pass", "fail"])
def test_rep_002_second_answer_for_the_same_package_gets_409(served: Served, second: str) -> None:
    # The test is no longer open for that package: a second answer, of the same kind or not, gets
    # 409, and the server writes nothing: no record, no milestone and no commit.
    page = served.page()
    found = buttons(view_of(page, "report"))
    token = token_of(page)
    first = post(served.port, "pass", found["pass"], token=token, package=found["pass"]["package"])
    assert first == 200
    before = state_of(served)

    again = post(served.port, second, found[second], token=token, package=found[second]["package"])

    assert again == 409
    assert state_of(served) == before
    assert passed_checksums(served) == [sha256_of(PACKAGE_A)]


def test_rep_002_failed_test_with_no_module_asks_a_question_and_adds_no_milestone(
    served: Served, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-149(4): no commit built the requirement of the test, so `built_by` gives no module. The
    # answer `failed` adds no milestone. It adds a question that stays, in the report of the run.
    answer_for(served, PACKAGE_A)
    other: Fields = {**OPEN_TEST, "requirement": "PAY-099"}
    put(served.root, monkeypatch, "run-1", "human", **other)
    questions = len(run_report(served.root, "run-1").questions)
    plan = milestones(served.root)
    page = served.page()
    button = buttons(view_of(page, "report"))["fail"]

    status = post(served.port, "fail", button, token=token_of(page), package=button["package"])

    assert status == 200
    assert milestones(served.root) == plan
    assert len(run_report(served.root, "run-1").questions) == questions + 1
    failed = [r for r in read(served.root, "human") if r["state"] == "failed"]
    assert [record["requirement"] for record in failed] == ["PAY-099"]
    assert is_answered(served)


def test_rep_002_plan_that_cannot_be_committed_gets_500_and_its_text_back(
    served: Served,
) -> None:
    # DEC-150(3): the commit of the plan fails (git has a lock on its index). The plan file gets
    # back its text, no answer is written, no milestone stays, the server answers 500 with a
    # reason, and the test still needs the human.
    page = served.page()
    button = buttons(view_of(page, "report"))["fail"]
    plan_file = served.root / "docs" / "plan.md"
    text = plan_file.read_bytes()
    before = state_of(served)

    with index_locked(served.root):
        status, body = post_full(
            served.port, "fail", button, token=token_of(page), package=button["package"]
        )

    assert status == 500, body
    assert body.strip(), "the answer 500 gives no reason"
    assert plan_file.read_bytes() == text
    assert state_of(served) == before
    assert len(run_report(served.root, "run-1").human_tests) == 1
