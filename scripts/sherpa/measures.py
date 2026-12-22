"""The measures of point 41, the versions of a run and the keys of the causes (M25, DEC-156).

`MEASURES` has one entry for each row of the table of point 41, in its order. Each entry gives the
value of one run from the records of `.claude/logs/run.jsonl`, the trailers of the commits and
`docs/spec.md`, so a measure costs no session. A measure with no data for a run has the value
`None`, which the dashboard shows as "no value" and not as 0 (MEAS-001). `versions` gives the
fields of the record `run` that starts a run (MEAS-003). `CAUSE_KEYS` is the one list of the keys of
a cause, which the dashboard counts (MEAS-002) and the run review reads (DEC-124).
"""

import json
import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

import check
import spec_coverage

from sherpa import documents, records, repository

VERSION_FILE: Final = Path(__file__).with_name("VERSION")
UNKNOWN: Final = "unknown"  # the version of Sherpa, when the file is missing
NONE: Final = "none"  # the plugin or the models, when there is none
PLUGIN_FILE: Final = Path(".claude") / "plugins" / "build" / ".claude-plugin" / "plugin.json"
# The keys of a cause (DEC-124, DEC-156(3)): the stops of the runner, the three blocks of the last
# review, and `other` last.
CAUSE_KEYS: Final = (
    "usage-limit",
    "session-failed",
    "unexpected-error",
    "review-block",
    "repair-made-fault",
    "missing-test",
    "other",
)
REPEATED: Final = 2  # a cause that occurs this many times is a change to Sherpa (point 40)
PERCENT: Final = re.compile(r"(\d+(?:\.\d+)?)\s*%")
LOCAL_CHECKS: Final = ("lint", "complexity")  # the values of point 27
SHARED_CHECKS: Final = ("boundaries", "duplicates")  # the values of point 28
NUMSTAT: Final = 3  # the parts of a line of `--numstat`: added, deleted, path

type Value = Callable[[Path, str], float | None]


@dataclass(frozen=True)
class Measure:
    """One row of the table of point 41: its group, its name and its target, and its value."""

    group: str
    name: str
    target: str
    value: Value  # the value of one run, or None when the log has no data for it


def _true(value: object) -> bool:
    """Say if a field of a record is true: a JSON `true`, or the text `true`, or the number 1."""
    return value is True or str(value).lower() in ("true", "1")


def _number(value: object) -> float:
    """Return the number of a field of a record, or 0 when it is not a finite number."""
    try:
        number = float(str(value))
    except ValueError:
        return 0.0
    return number if math.isfinite(number) else 0.0


def _percent(part: int, whole: int) -> float | None:
    """Return the percent of the whole, or None when the whole is empty."""
    return None if whole == 0 else 100.0 * part / whole


def runs(root: Path) -> list[str]:
    """Return the IDs of the runs in the order of their first record. A record with no run skips."""
    found = (str(record.get("run", "")) for record in records.read(root))
    return list(dict.fromkeys(run for run in found if run))


def _read(root: Path, kind: str = "", run: str = "") -> list[dict[str, Any]]:
    """Return the records of the run, of the kind if it is given, up to the end of the run.

    The end is the record `run` with the event `end`. The records after it are those of the run
    review (DEC-126), so they are no part of the measures of the run (DEC-165).
    """
    found = records.read(root, run=run)
    ends = [i for i, r in enumerate(found) if r.get("kind") == "run" and r.get("event") == "end"]
    if run and ends:
        found = found[: ends[-1] + 1]
    return [r for r in found if not kind or r.get("kind") == kind]


# --- the measures that count records -----------------------------------------------------------


def _count(kind: str, **match: str) -> Value:
    """Return the measure that counts the records of a kind with these fields, 0 with no record."""

    def count(root: Path, run: str) -> float | None:
        found = _read(root, kind, run)
        return float(sum(all(str(r.get(k)) == v for k, v in match.items()) for r in found))

    return count


def _true_count(kind: str, field: str) -> Value:
    """Return the measure that counts the records of a kind whose field is true."""

    def count(root: Path, run: str) -> float | None:
        return float(sum(_true(r.get(field)) for r in _read(root, kind, run)))

    return count


def _sum(kind: str, field: str, *, none_if_empty: bool = False) -> Value:
    """Return the measure that adds a field of the records of a kind."""

    def total(root: Path, run: str) -> float | None:
        found = _read(root, kind, run)
        if none_if_empty and not found:
            return None
        return sum(_number(r.get(field)) for r in found)

    return total


def _failed_checks(names: Iterable[str] = ()) -> Value:
    """Return the measure that counts the failed checks of these names (all, with no name).

    The value is None when the run has no record `check` of these names: nothing ran.
    """
    wanted = tuple(names)

    def count(root: Path, run: str) -> float | None:
        found = _read(root, "check", run)
        found = [r for r in found if not wanted or r.get("name") in wanted]
        return float(sum(r.get("state") == "failed" for r in found)) if found else None

    return count


def change_failure_rate(root: Path, run: str) -> float | None:
    """Return the percent of the milestones that failed, among those that passed or failed."""
    states = [r.get("state") for r in _read(root, "milestone", run)]
    failed = states.count("failed")
    return _percent(failed, failed + states.count("passed"))


def mutation_score(root: Path, run: str) -> float | None:
    """Return the percent of the mutants that a test killed, among those that it killed or not."""
    states = [r.get("state") for r in _read(root, "mutant", run)]
    killed = states.count("killed")
    return _percent(killed, killed + states.count("survived"))


def branch_coverage(root: Path, run: str) -> float | None:
    """Return the number before `%` in the detail of the last check `coverage` of the run."""
    found = [r for r in _read(root, "check", run) if r.get("name") == "coverage"]
    match = PERCENT.search(str(found[-1].get("detail", ""))) if found else None
    return float(match[1]) if match else None


def tokens(root: Path, run: str) -> float | None:
    """Return the tokens of all the sessions of the run, or None with no record `session`."""
    return _sum("session", "tokens", none_if_empty=True)(root, run)


def time_of_run(root: Path, run: str) -> float | None:
    """Return the seconds from the first record of the run to its end, or None with no record."""
    times = [datetime.fromisoformat(str(r["at"])) for r in _read(root, run=run) if "at" in r]
    return (times[-1] - times[0]).total_seconds() if times else None


def second_tries(root: Path, run: str) -> float | None:
    """Return the second tries, the milestones that failed and the reports of a wrong test.

    A second try is a try of a milestone above the first.
    """
    found = _read(root, "milestone", run)
    tries = sum(max(int(_number(r.get("tries"))) - 1, 0) for r in found)
    failed = sum(r.get("state") == "failed" for r in found)
    wrong = _read(root, "fault", run)
    return float(tries + failed + sum(r.get("fault") == "wrong test" for r in wrong))


# --- the measures that read the spec and the commits -------------------------------------------


def launch_coverage(root: Path, run: str) -> float | None:
    """Return the percent of the ten launch parts with a requirement or `not applicable`.

    The spec has the table Launch checklist. The value is None with no such table. All the runs
    have the value of the spec now.
    """
    rows = documents.table(root, "spec", spec_coverage.LAUNCH_CHECKLIST)
    if not rows:
        return None
    named = {
        row.get("Part", "").strip().lower() for row in rows if row.get("Requirements", "").strip()
    }
    parts = spec_coverage.LAUNCH_PARTS
    return _percent(sum(part.lower() in named for part in parts), len(parts))


def requirement_coverage(root: Path, run: str) -> float | None:
    """Return the percent of the requirements of the spec that a record `proof` of the run names."""
    lines = spec_coverage.read_lines(documents.path_of(root, "spec"))
    wanted = spec_coverage.spec_ids_of(lines)
    proofs = _read(root, "proof", run)
    if not wanted or not proofs:
        return None
    named = {part.strip() for p in proofs for part in str(p.get("requirements", "")).split(",")}
    return _percent(sum(each in named for each in wanted), len(wanted))


def _commits(root: Path) -> list[tuple[str, int]]:
    """Return the run trailer and the added lines outside `docs/` of each commit, the oldest first.

    A commit with no trailer `Sherpa-Run` is the work of a person: its run is "". A file that git
    gives as binary has no line.
    """
    form = f"--format={repository.RECORD}%(trailers:key={repository.RUN},valueonly)"
    log = ("log", "--reverse", "--numstat", "--no-renames", form, "HEAD")
    output = check.git(root, "-c", "core.quotePath=false", *log)
    found: list[tuple[str, int]] = []
    for commit in output.decode("utf-8", errors="replace").split(repository.RECORD)[1:]:
        head, *changes = commit.splitlines()
        found.append((head.strip(), _added(changes)))
    return found


def _added(changes: Iterable[str]) -> int:
    """Return the added lines of the `--numstat` lines, with no file below `docs/`."""
    total = 0
    for change in changes:
        parts = change.split("\t", NUMSTAT - 1)  # added, deleted and path; a binary file has "-"
        if len(parts) == NUMSTAT and parts[0].isdigit() and not parts[2].startswith("docs/"):
            total += int(parts[0])
    return total


def lines_no_session_wrote(root: Path, run: str) -> float | None:
    """Return the lines that commits with no `Sherpa-Run` trailer add outside `docs/` (DEC-156).

    The lines count from after the last commit of the nearest earlier run that has a commit with its
    trailer (the first commit, with none) up to the last commit of this run. The value is None when
    no commit has the trailer of this run, and when git cannot read the history.
    """
    order = runs(root)
    earlier = order[: order.index(run)] if run in order else []
    try:
        history = _commits(root)
    except check.CheckError:
        return None
    ends = [place for place, (name, _) in enumerate(history) if name == run]
    if not ends:
        return None
    start = 0
    for name in reversed(earlier):  # the nearest earlier run that has a commit with its trailer
        places = [place for place, (each, _) in enumerate(history) if each == name]
        if places:
            start = places[-1] + 1
            break
    window = history[start : ends[-1]]
    return float(sum(added for name, added in window if not name))


MEASURES: Final[tuple[Measure, ...]] = (
    Measure("Zero lines of code", "Lines that no session wrote", "0", lines_no_session_wrote),
    Measure(
        "Production-level",
        'Launch coverage: the parts of point 6 with a requirement, and the parts that are "not '
        'applicable"',
        "100% together",
        launch_coverage,
    ),
    Measure(
        "Production-level",
        "Bugs after a release: fix milestones whose Fixes: entry names a milestone of an earlier "
        "release",
        "Falling",
        _count("fault", source="release"),
    ),
    Measure("Production-level", "Change failure rate", "Under 10%", change_failure_rate),
    Measure(
        "High-quality: correct",
        "Faults found after the gate of their milestone, for each step that finds them",
        "Falling",
        _count("fault"),
    ),
    Measure(
        "High-quality: correct",
        "Faults that stay after the round of fixes",
        "0",
        _true_count("fault", "stays"),
    ),
    Measure(
        "High-quality: readable",
        "The values of point 27",
        "In the limits",
        _failed_checks(LOCAL_CHECKS),
    ),
    Measure("High-quality: tested", "Requirement coverage", "100%", requirement_coverage),
    Measure("High-quality: tested", "Branch coverage", "80% or more", branch_coverage),
    Measure("High-quality: tested", "Mutation score", "80% or more", mutation_score),
    Measure(
        "High-quality: tested",
        "Flaky tests (point 25)",
        "0",
        _failed_checks(("random",)),
    ),
    Measure(
        "High-quality: maintainable",
        "The values of point 28",
        "In the limits",
        _failed_checks(SHARED_CHECKS),
    ),
    Measure("Run", "Stops, with their causes", "0", _count("stop")),
    Measure("Run", "Time that the run waits for the human", "0", _sum("wait", "seconds")),
    Measure(
        "Run", "Time of the run, and of each milestone, session and check", "Falling", time_of_run
    ),
    Measure("Run", "Tokens of each session", "Falling", tokens),
    Measure(
        "Run",
        "Second tries, reports of a wrong test, and requirements that stay in the plan",
        "Falling",
        second_tries,
    ),
    Measure("Run", "Refused changes of a locked file (point 24)", "0", _count("refused")),
    Measure(
        "Run",
        "Faults that each check and each review finds, with its time",
        "No target",
        _failed_checks(),
    ),
)


def values(root: Path) -> dict[str, list[float | None]]:
    """Return the value of each measure for each run, by name, with the runs in their order.

    The order is the order of the first record of each run in the log, the oldest first.
    """
    order = runs(root)
    return {m.name: [m.value(root, run) for run in order] for m in MEASURES}


def causes(root: Path) -> dict[str, int]:
    """Return the count of each cause of the records `stop` of all the runs, by its key.

    The causes with the most records come first, then the keys in their order.
    """
    counts: dict[str, int] = {}
    for record in records.read(root, "stop"):
        key = str(record.get("cause", "")).strip() or CAUSE_KEYS[-1]
        counts[key] = counts.get(key, 0) + 1
    unknown = len(CAUSE_KEYS)  # a key that is not in the list comes after the listed ones
    order = {key: place for place, key in enumerate(CAUSE_KEYS)}
    return dict(sorted(counts.items(), key=lambda i: (-i[1], order.get(i[0], unknown), i[0])))


# --- the versions of a run ---------------------------------------------------------------------


def sherpa_version() -> str:
    """Return the first line of the file `sherpa/VERSION` of the scripts that run (point 49)."""
    try:
        lines = VERSION_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return UNKNOWN
    return lines[0].strip() if lines and lines[0].strip() else UNKNOWN


def plugin_version(root: Path) -> str:
    """Return the version of the plugin of the role `build` of the project, or `none`."""
    try:
        data: Any = json.loads((root / PLUGIN_FILE).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return NONE
    version = data.get("version") if isinstance(data, dict) else None
    return str(version).strip() if version else NONE


def models_of(root: Path) -> str:
    """Return the models of the milestones of the plan, sorted and joined with `, `, or `none`."""
    names = sorted({milestone.model for milestone in documents.milestones(root) if milestone.model})
    return ", ".join(names) or NONE


def versions(root: Path) -> dict[str, str]:
    """Return the fields of the record `run` of the start: Sherpa, the plugin and the models."""
    return {
        "sherpa": sherpa_version(),
        "plugin": plugin_version(root),
        "models": models_of(root),
    }
