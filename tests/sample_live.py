"""A small `live` test tool for the Tools table of a sample project (M19, LIVE-001, point 30).

Usage: sample_live.py LOG ACTION [ARGUMENTS...]

Each call writes one JSON file into the folder LOG, so that a test knows what ran and with which
setting: the name of a file starts with the time of the call.

- `live URL FAKE REPORT FILES...`: one test for each file. A file names the field that it needs in
  its line `FIELD = "<name>"`. The answer comes from the fake, the JSON file FAKE, or, when the
  setting SAMPLE_REAL is `1`, from the service: a GET of URL, a local server of the test. The test
  `test_<stem of the file>` passes when the answer has the field. Write the JUnit XML report
  REPORT, and end with 1 if a test fails. The log has `real` (the setting was there) and `results`.
- `ping`: end with 0, as the check of the part in the table Approved parts.
"""

import http.client
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

FIELD = re.compile(r'^FIELD = "(.*)"$', re.MULTILINE)
REAL = "SAMPLE_REAL"  # the setting of the row `real-services`: SAMPLE_REAL=1


def log(folder: Path, entry: dict[str, object]) -> None:
    """Write one JSON file of this call into the log folder."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{time.time_ns():020d}-{os.getpid()}.json"
    part = path.with_suffix(".part")
    part.write_text(json.dumps({**entry, "pid": os.getpid()}), encoding="utf-8")
    part.replace(path)


def ask_service(url: str) -> dict[str, Any]:
    """Return the JSON answer of the service to a GET of the URL."""
    parts = urllib.parse.urlsplit(url)
    connection = http.client.HTTPConnection(parts.hostname or "127.0.0.1", parts.port, timeout=5)
    try:
        connection.request("GET", parts.path or "/")
        answer: dict[str, Any] = json.loads(connection.getresponse().read().decode("utf-8"))
    finally:
        connection.close()
    return answer


def case(name: str, field: str, passed: bool) -> str:
    """Return the JUnit XML element of one test."""
    failure = "" if passed else f"<failure message={quoteattr(f'the answer has no {field}')}/>"
    return f'<testcase classname="live" name={quoteattr(name)}>{failure}</testcase>'


def live(logs: Path, arguments: list[str]) -> int:
    """Run one test for each file against the answer of the fake or of the service."""
    url, fake, report, *names = arguments
    real = os.environ.get(REAL) == "1"
    answer = ask_service(url) if real else json.loads(Path(fake).read_text(encoding="utf-8"))
    results: dict[str, str] = {}
    body = ""
    for name in names:
        match = FIELD.search(Path(name).read_text(encoding="utf-8"))
        field = match.group(1) if match else ""
        passed = bool(field) and field in answer
        results[f"test_{Path(name).stem}"] = "passed" if passed else "failed"
        body += case(f"test_{Path(name).stem}", field, passed)
    log(logs, {"action": "live", "real": real, "results": results})
    return write_report(Path(report), results, body)


def write_report(report: Path, results: dict[str, str], body: str) -> int:
    """Write the JUnit XML report of the tests, and return 1 if a test failed, else 0."""
    failures = list(results.values()).count("failed")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n<testsuite name="live" '
        f'tests="{len(results)}" failures="{failures}">{body}</testsuite>\n',
        encoding="utf-8",
    )
    return 1 if failures else 0


def main(arguments: list[str]) -> int:
    """Do the action of the arguments."""
    logs, action, *rest = arguments
    if action == "ping":
        log(Path(logs), {"action": "ping", "real": os.environ.get(REAL) == "1"})
        return 0
    return live(Path(logs), rest)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
