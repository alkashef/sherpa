"""The live checks after the last milestone: each `live` test with the fake and with the service.

M19: LIVE-001 (EX-062), point 30 and DEC-111(3). The level of LIVE-001 is `e2e`, with a local
server in place of the service (docs/design.md, section 5.2): the test starts a server on
127.0.0.1, and no test calls a real service. The `live` tool of the sample is tests/sample_live.py.
With no setting, its tests read the answer of the fake, a JSON file of the project. With the setting
of the row `real-services` (`SAMPLE_REAL=1`), they ask the server. A test passes when the answer has
its field. The table Approved parts has the service, with its ceiling.
"""

import json
import socketserver
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from helpers import CheckProject, make_check_project

from sherpa.faults import Fault
from sherpa.live_checks import live_faults

SAMPLE_LIVE = Path(__file__).resolve().with_name("sample_live.py")
PART = "Weather service"  # the service in the table Approved parts
REAL = "SAMPLE_REAL"  # the name of the setting of the row `real-services`
FAKE = {"city": "Cairo", "temperature": 20}  # the answer of the fake
OTHER_FIELD = {"city": "Cairo", "temp_c": 20}  # the service answers with another field (EX-062)
LIVE_TESTS = {
    "tests/live_weather.py": 'FIELD = "temperature"\n',  # the fake has it, the service does not
    "tests/live_city.py": 'FIELD = "city"\n',  # the fake and the service have it
}
DESIGN = """# Design of Weather

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |

## 2. Architecture

### 2.5 Approved parts

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |
| {part} | service | The forecast that the app shows | {ceiling} | {check} |

### 2.6 Tools

| Check | Command | Files | Report |
| --- | --- | --- | --- |
| live | {live} | tests/live_*.py | .reports/live.xml |
| real-services | {real}=1 | | |

## 5. Test design
"""


class Service(socketserver.ThreadingTCPServer):
    """A local server on 127.0.0.1 in place of the real service.

    It answers each GET with one JSON object, and keeps the request line of each call.
    """

    daemon_threads = True

    def __init__(self, answer: dict[str, Any]) -> None:
        """Open the server on a free port of 127.0.0.1."""
        super().__init__(("127.0.0.1", 0), Answer)
        self.body = json.dumps(answer).encode("utf-8")
        self.hits: list[str] = []

    def url(self) -> str:
        """Return the URL of the forecast on this server."""
        return f"http://127.0.0.1:{self.server_address[1]}/forecast"


class Answer(socketserver.StreamRequestHandler):
    """The answer of the service to one request: HTTP/1.0 with the JSON object of the server."""

    def handle(self) -> None:
        """Read the request line and the headers, and write the answer."""
        line = self.rfile.readline(65537).decode("latin-1").strip()
        while self.rfile.readline(65537).strip():
            pass
        server = self.server
        assert isinstance(server, Service)
        server.hits.append(line)
        head = (
            "HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(server.body)}\r\nConnection: close\r\n\r\n"
        )
        self.wfile.write(head.encode("ascii") + server.body)


@contextmanager
def service(answer: dict[str, Any]) -> Iterator[Service]:
    """Start the local service with this answer, and stop it at the end."""
    server = Service(answer)
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(1.0)


def tool(log: Path, *arguments: str) -> str:
    """Return a command of the Tools table that runs the live tool with no shell."""
    programs = (Path(sys.executable), SAMPLE_LIVE, log)
    return " ".join([*(f'"{path.as_posix()}"' for path in programs), *arguments])


def make_live_project(root: Path, url: str, ceiling: str) -> tuple[CheckProject, Path]:
    """Make a committed project with two `live` tests, the fake and the service with this ceiling.

    Give the project and the log folder of the live tool, which is outside the project.
    """
    root.mkdir(parents=True, exist_ok=True)
    project = make_check_project(root)
    log = root / "live.log.d"
    live = tool(log, "live", url, "fakes/weather.json", ".reports/live.xml", "{files}")
    check = tool(log, "ping")
    design = DESIGN.format(part=PART, ceiling=ceiling, check=check, live=live, real=REAL)
    project.write("docs/design.md", design)
    project.write("fakes/weather.json", json.dumps(FAKE))
    for name, text in LIVE_TESTS.items():
        project.write(name, text)
    project.write(".gitignore", ".claude/logs/\n.reports/\n__pycache__/\n")
    project.commit("Start")
    return project, log


def live_runs(log: Path) -> list[dict[str, Any]]:
    """Return each run of the live tests, in order: a file name starts with the time."""
    if not log.is_dir():
        return []
    entries = sorted(log.glob("*.json"), key=lambda path: path.name)
    found = [json.loads(path.read_text("utf-8")) for path in entries]
    return [entry for entry in found if entry["action"] == "live"]


def results(log: Path, real: bool) -> dict[str, str]:
    """Return the results of the last run of the live tests with the service, or with the fake."""
    found = [entry["results"] for entry in live_runs(log) if entry["real"] is real]
    which = "the service" if real else "the fake"
    assert found, f"the live tests did not run with {which}"
    return dict(found[-1])


def run_live(root: Path, answer: dict[str, Any], ceiling: str) -> tuple[list[Fault], Path, int]:
    """Make a live project below root, and give its live faults, its log and the calls of the
    service."""
    with service(answer) as server:
        project, log = make_live_project(root, server.url(), ceiling)
        faults = live_faults(project.root)
        hits = len(server.hits)
    return faults, log, hits


def test_live_001_different_result_of_fake_and_service_is_a_fake_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-062: the service answers with another field than the fake. Each `live` test runs two
    # times: with the fake (no setting), and with the service (the setting of `real-services`).
    # The weather test passes with the fake and fails with the service: one fault of the fake,
    # which names it. The city test has the same result two times, so it gives no fault.
    monkeypatch.delenv(REAL, raising=False)
    faults, log, hits = run_live(tmp_path / "other", OTHER_FIELD, "5 USD")
    assert hits >= 1, "the live tests did not ask the service"
    assert results(log, real=False) == {"test_live_weather": "passed", "test_live_city": "passed"}
    assert results(log, real=True) == {"test_live_weather": "failed", "test_live_city": "passed"}
    assert len(faults) == 1, faults
    assert isinstance(faults[0], Fault)
    assert faults[0].kind == "wrong fake", faults[0]
    assert "test_live_weather" in faults[0].text, faults[0].text
    assert "test_live_city" not in faults[0].text, faults[0].text
    # The service answers as the fake: the two runs agree, and no fault comes.
    faults, log, hits = run_live(tmp_path / "same", FAKE, "5 USD")
    assert hits >= 1, "the live tests did not ask the service"
    assert results(log, real=True) == results(log, real=False)
    assert faults == []


def test_live_001_live_checks_do_not_run_with_no_ceiling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # LIVE-001 and point 30: a live test uses the real service only under the budget ceiling of
    # its row in Approved parts. The service has an empty Ceiling: no live test asks the service,
    # no run has the setting of `real-services`, and a fault names the part with no ceiling.
    monkeypatch.delenv(REAL, raising=False)
    faults, log, hits = run_live(tmp_path, OTHER_FIELD, "")
    assert hits == 0, "a live test asked the service with no ceiling"
    assert [entry for entry in live_runs(log) if entry["real"]] == []
    assert any(PART in fault.text for fault in faults), faults
