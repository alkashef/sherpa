"""The log of a run: one JSON line for each event, in `.claude/logs/run.jsonl` (DEC-007).

Each line has `at`, `run` and `kind`, and then the fields of its kind (section 3.5 of the design).
The run is the value of the variable `SHERPA_RUN`, which the runner sets. This module imports no
other module of Sherpa.
"""

import json
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Final

LOG: Final = Path(".claude") / "logs" / "run.jsonl"
RESERVED: Final = ("at", "run")
END: Final = b"\n"
_WRITING: Final = threading.Lock()
# Each log file: its size and change time after the last write of this process.
_ENDED: Final[dict[Path, tuple[int, int]]] = {}


def _state(path: Path) -> tuple[int, int]:
    """Return the size and the change time of the file."""
    status = path.stat()
    return status.st_size, status.st_mtime_ns


def line_of(kind: str, fields: dict[str, str | int | float]) -> bytes:
    """Return the bytes of one record, with its end of line."""
    clash = [name for name in RESERVED if name in fields]
    if clash:
        raise ValueError(f"A record cannot set its own {', '.join(clash)}.")
    record = {
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "run": os.environ.get("SHERPA_RUN", ""),
        "kind": kind,
        **fields,
    }
    return json.dumps(record, ensure_ascii=True, allow_nan=False).encode("ascii") + END


def ends_cleanly(path: Path) -> bool:
    """Return True if the file is missing, empty, or ends with an end of line."""
    if not path.is_file() or path.stat().st_size == 0:
        return True
    # The size and the change time are the same as after the last write of this process, so the
    # file is the same and ends cleanly. A file that is replaced or cut changes its time, and is
    # read. Measured on December 15, 2026: one read of the last byte takes 0.2 ms alone, but with
    # 8 threads that switch at the smallest interval, 2400 records take 1 s with this check and
    # 60 s without.
    if _ENDED.get(path) == _state(path):
        return True
    with path.open("rb") as handle:
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) == END


def add(root: Path, kind: str, **fields: str | int | float) -> None:
    """Add one record to the log of the run. It is safe for more than one thread.

    After a crash, the file can end with half of a line. The record then starts on a new line, so
    that the next record is not lost with the half line.
    """
    path = root / LOG
    data = line_of(kind, fields)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _WRITING:
        if not ends_cleanly(path):
            data = END + data
        with path.open("ab") as handle:
            handle.write(data)
        _ENDED[path] = _state(path)


def record_of(raw: bytes) -> dict[str, Any] | None:
    """Return the record of one line, or None when the line is not a complete JSON object."""
    try:
        record = json.loads(raw.decode("utf-8"))
    except ValueError:  # a broken line, or text that is not UTF-8
        return None
    return record if isinstance(record, dict) else None


def read(root: Path, kind: str = "", run: str = "") -> list[dict[str, Any]]:
    """Return the records of the log in order, for one kind and one run if they are given.

    A line that is not a complete JSON object, such as the half line of a crash, is skipped.
    """
    path = root / LOG
    if not path.is_file():
        return []
    records = (record_of(raw) for raw in path.read_bytes().split(END) if raw.strip())
    return [
        record
        for record in records
        if record is not None
        and (not kind or record.get("kind") == kind)
        and (not run or record.get("run") == run)
    ]
