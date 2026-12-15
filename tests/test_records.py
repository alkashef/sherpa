"""Tests of sherpa/records.py: the log of a run (LOG-001, EX-004, DEC-007)."""

import json
import sys
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from sherpa import records
from sherpa.records import add, read

THREADS = 8
LINES_EACH = 300


@pytest.fixture
def forced_races(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make a missing lock fail every time, not by chance.

    The interpreter switches threads at the smallest interval, and the check that the file ends
    with an end of line yields between the check and the write that follows it.
    """
    previous = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)

    original = getattr(records, "ends_cleanly", None)
    if original is not None:

        def yielding(*args: Any, **kwargs: Any) -> Any:
            result = original(*args, **kwargs)
            time.sleep(0)
            return result

        monkeypatch.setattr(records, "ends_cleanly", yielding)
    yield
    sys.setswitchinterval(previous)


def log_file(root: Path) -> Path:
    """The one log of a run, as DEC-007 places it."""
    return root / ".claude" / "logs" / "run.jsonl"


def add_lines(root: Path, thread: int, start: threading.Barrier) -> None:
    """Add LINES_EACH records from one thread, after both threads are ready."""
    start.wait(timeout=1)
    for number in range(LINES_EACH):
        add(
            root,
            "check",
            milestone=1,
            name=f"thread-{thread}",
            state="passed",
            detail="x" * 200,
            seconds=0.5,
            cached=number,
        )


def add_from_threads(root: Path) -> None:
    """Run the threads, and raise the error of any of them."""
    start = threading.Barrier(THREADS)
    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        futures = [pool.submit(add_lines, root, thread, start) for thread in range(THREADS)]
        for future in futures:
            future.result(timeout=30)


def check_raw_lines(raw: str) -> None:
    """Each line of the file is complete JSON, and the file ends with an end of line."""
    assert raw.endswith("\n")
    lines = raw.splitlines()
    assert len(lines) == THREADS * LINES_EACH
    for line in lines:
        record = json.loads(line)
        assert record["kind"] == "check"
        assert record["run"] == "run-one"
        assert record["at"]


def kinds(root: Path) -> list[str]:
    """The kinds of the records that `read` gives, in order."""
    return [record["kind"] for record in read(root)]


@pytest.mark.usefixtures("forced_races")
def test_log_001_records_from_two_threads_keep_each_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EX-004: threads add many lines at once, and the log has all of them, each complete.

    EX-004 names 2 threads with 200 lines each. This test is stricter: more threads and lines,
    with forced thread switches, so that a log without its lock fails every time.
    """
    monkeypatch.setenv("SHERPA_RUN", "run-one")
    add_from_threads(tmp_path)

    assert log_file(tmp_path).is_file()
    check_raw_lines(log_file(tmp_path).read_text(encoding="utf-8"))

    records = read(tmp_path)
    assert len(records) == THREADS * LINES_EACH
    for thread in range(THREADS):
        own = [record for record in records if record["name"] == f"thread-{thread}"]
        assert sorted(record["cached"] for record in own) == list(range(LINES_EACH))
    assert len(read(tmp_path, kind="check")) == THREADS * LINES_EACH
    assert read(tmp_path, kind="session") == []
    assert read(tmp_path, run="run-one") == records
    assert read(tmp_path, run="another-run") == []


def test_log_001_broken_last_line_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A crash in the middle of a write does not break `read`, and the next `add` is not lost."""
    monkeypatch.setenv("SHERPA_RUN", "run-two")
    add(tmp_path, "run", event="start", sherpa="1", plugin="1", models="sonnet")
    add(tmp_path, "stop", cause="usage", reason="limit", seconds=3)
    assert log_file(tmp_path).is_file()

    # The crash: half of a record, with no end of line.
    with log_file(tmp_path).open("ab") as handle:
        handle.write(b'{"at": "2026-12-15T10:00:00", "run": "run-two", "kind": "ch')
    assert kinds(tmp_path) == ["run", "stop"]

    add(tmp_path, "decision", milestone=1, decision="a", reason="b", cost="c")
    records = read(tmp_path)
    assert [record["kind"] for record in records] == ["run", "stop", "decision"]
    last = records[-1]
    assert (last["decision"], last["reason"], last["cost"]) == ("a", "b", "c")
    assert (last["milestone"], last["run"]) == (1, "run-two")


def test_log_001_last_line_that_is_not_json_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A last line that ends with an end of line, but is not JSON, does not break `read`."""
    monkeypatch.setenv("SHERPA_RUN", "run-three")
    add(tmp_path, "run", event="start", sherpa="1", plugin="1", models="sonnet")
    assert log_file(tmp_path).is_file()
    with log_file(tmp_path).open("ab") as handle:
        handle.write(b"not json at all\n")
    assert kinds(tmp_path) == ["run"]
    add(tmp_path, "wait", cause="outage", reason="down", seconds=1)
    assert kinds(tmp_path) == ["run", "wait"]
