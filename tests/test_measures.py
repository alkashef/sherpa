"""The measures of point 41 and the causes of the stops (M25: MEAS-001, MEAS-002, MEAS-003).

`sherpa/measures.py` gives `MEASURES`, `values` and `CAUSE_KEYS`; the page `measures` of
`scripts/dashboard.py` shows them (DEC-156). A test makes a project with `sandbox.init`, writes the
records of two fake runs with `add`, makes the commits with the trailers of section 3.6, and reads
the page as text from `scripts/dashboard.py --out` (section 5.2). The record `run` of MEAS-003 comes
from a real run with the fakes of `claude` and `gh`, because the runner writes it.
"""

import html
import json
import re
import sys
from pathlib import Path

import pytest
from helpers import SHIPPED, Sandbox, run, run_spec
from test_runner import PRODUCT_BUILD, TOTAL_BUILD, make_run

from sherpa.documents import milestones
from sherpa.measures import CAUSE_KEYS, MEASURES, values
from sherpa.records import add, read

Fields = dict[str, str | int | float]
Records = list[tuple[str, Fields]]  # the kind and the fields of each record of a run
Series = list[float | None]
START: Fields = {"event": "start", "sherpa": "unreleased", "plugin": "7.0.2", "models": "sonnet"}
END: Fields = {**START, "event": "end"}
VERSION_FORM = re.compile(r"unreleased|\d{4}\.\d{2}\.\d{2}")
SOURCE_MARK = re.compile(r"\s*\[\d+(?:,\s*\d+)*\]")

# The table of point 41 of `docs/references/sherpa-design/design-choices.md`, as a copy: no test
# reads `docs/`. A Measure cell has no source mark, and no backtick (see `plain`).
TABLE: list[tuple[str, str, str]] = [
    ("Zero lines of code", "Lines that no session wrote", "0"),
    (
        "Production-level",
        'Launch coverage: the parts of point 6 with a requirement, and the parts that are "not '
        'applicable"',
        "100% together",
    ),
    (
        "Production-level",
        "Bugs after a release: fix milestones whose Fixes: entry names a milestone of an earlier "
        "release",
        "Falling",
    ),
    ("Production-level", "Change failure rate", "Under 10%"),
    (
        "High-quality: correct",
        "Faults found after the gate of their milestone, for each step that finds them",
        "Falling",
    ),
    ("High-quality: correct", "Faults that stay after the round of fixes", "0"),
    ("High-quality: readable", "The values of point 27", "In the limits"),
    ("High-quality: tested", "Requirement coverage", "100%"),
    ("High-quality: tested", "Branch coverage", "80% or more"),
    ("High-quality: tested", "Mutation score", "80% or more"),
    ("High-quality: tested", "Flaky tests (point 25)", "0"),
    ("High-quality: maintainable", "The values of point 28", "In the limits"),
    ("Run", "Stops, with their causes", "0"),
    ("Run", "Time that the run waits for the human", "0"),
    ("Run", "Time of the run, and of each milestone, session and check", "Falling"),
    ("Run", "Tokens of each session", "Falling"),
    (
        "Run",
        "Second tries, reports of a wrong test, and requirements that stay in the plan",
        "Falling",
    ),
    ("Run", "Refused changes of a locked file (point 24)", "0"),
    ("Run", "Faults that each check and each review finds, with its time", "No target"),
]


def plain(text: str) -> str:
    """Give a text on one line, with no source mark such as `[63]` and no backtick."""
    return " ".join(SOURCE_MARK.sub("", text).replace("`", "").split())


# --- the records of two fake runs ----------------------------------------------------------------


def session(tokens: int, seconds: int) -> Fields:
    """Give the fields of a record `session` of a build session."""
    return {
        "milestone": 1,
        "role": "build",
        "state": "finished",
        "seconds": seconds,
        "tokens": tokens,
        "model": "sonnet",
    }


def check(name: str, state: str, detail: str = "") -> Fields:
    """Give the fields of a record `check` after a milestone."""
    return {
        "milestone": 1,
        "name": name,
        "state": state,
        "detail": detail,
        "seconds": 1.5,
        "cached": 0,
    }


def milestone(number: int, state: str, tries: int) -> Fields:
    """Give the fields of a record `milestone`."""
    return {"milestone": number, "state": state, "tries": tries, "seconds": 60, "reason": ""}


def stop(cause: str) -> Fields:
    """Give the fields of a record `stop`."""
    return {"cause": cause, "reason": "The run stopped.", "seconds": 3}


def fault(source: str, stays: bool) -> Fields:
    """Give the fields of a record `fault`."""
    return {
        "fault": "behavior",
        "text": f"A fault that the {source} found.",
        "source": source,
        "requirement": "CALC-001",
        "module": "src/total.py",
        "stays": stays,
    }


def mutant(state: str, line: int) -> Fields:
    """Give the fields of a record `mutant`."""
    return {"file": "src/total.py", "line": line, "state": state}


def proof(requirements: str) -> Fields:
    """Give the fields of a record `proof` that names the IDs of the passed cases."""
    return {"name": "full checks", "commit": "0" * 40, "sha256": "", "requirements": requirements}


RUN_1: Records = [
    ("run", START),
    ("step", {"milestone": 1, "step": "build"}),
    ("session", session(1000, 10)),
    ("session", session(2000, 20)),
    ("check", check("lint", "passed")),
    ("check", check("complexity", "failed", "one function has a complexity over 8")),
    ("check", check("boundaries", "passed")),
    ("check", check("duplicates", "passed")),
    ("check", check("coverage", "passed", "branches 82.5%")),
    ("check", check("random", "failed", "a test gave two results")),
    ("milestone", milestone(1, "passed", 1)),
    ("milestone", milestone(2, "failed", 3)),
    ("stop", stop("usage-limit")),
    ("stop", stop("session-failed")),
    ("stop", stop("session-failed")),
    ("wait", {"cause": "human-test", "reason": "A human test is open.", "seconds": 30}),
    ("refused", {"milestone": 1, "role": "build", "path": "tests/test_total.py"}),
    ("refused", {"milestone": 1, "role": "build", "path": "tests/test_total.py"}),
    ("fault", fault("review", True)),
    ("fault", fault("release", False)),
    ("mutant", mutant("killed", 1)),
    ("mutant", mutant("killed", 2)),
    ("mutant", mutant("killed", 3)),
    ("mutant", mutant("survived", 4)),
    ("proof", proof("CALC-001")),
    ("run", END),
]
RUN_2: Records = [
    ("run", START),
    ("step", {"milestone": 1, "step": "build"}),
    ("session", session(500, 5)),
    ("check", check("lint", "passed")),
    ("check", check("complexity", "passed")),
    ("check", check("boundaries", "passed")),
    ("check", check("duplicates", "passed")),
    ("check", check("coverage", "passed", "branches 91%")),
    ("check", check("random", "passed")),
    ("milestone", milestone(1, "passed", 1)),
    ("stop", stop("usage-limit")),
    ("wait", {"cause": "human-test", "reason": "A human test is open.", "seconds": 5}),
    ("mutant", mutant("killed", 1)),
    ("mutant", mutant("survived", 2)),
    ("mutant", mutant("not run", 3)),
    ("proof", proof("CALC-001, CALC-003")),
    ("run", END),
]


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


def commit_file(project: Sandbox, name: str, lines: int, message: str, *, run_id: str = "") -> None:
    """Commit one file of `lines` lines. A run gives the trailers of section 3.6 to the commit."""
    path = project.folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * lines, encoding="utf-8")
    project.git("add", name)
    options = ["commit", "--no-verify", "-m", message]
    if run_id:
        trailers = (
            f"Sherpa-Run: {run_id}\nSherpa-Milestone: M1\nSherpa-Module: {name}\n"
            "Sherpa-Refs: CALC-001"
        )
        options += ["-m", trailers]
    project.git(*options)


def new_project(sandbox: Sandbox) -> Sandbox:
    """Make a new project whose history has two commits of a person and one of each run.

    The commits of the person add 3 and 4 lines. The commit of `run-1` comes before the second
    commit of the person, and the commit of `run-2` after it. A third commit of the person, between
    the two runs, adds 7 lines of a file below `docs/`: it counts not.
    """
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    commit_file(sandbox, "src/hand.py", 3, "A person writes")
    commit_file(sandbox, "src/made_one.py", 5, "M1: Total", run_id="run-1")
    commit_file(sandbox, "docs/notes.md", 7, "A person writes a note")
    commit_file(sandbox, "src/hand_again.py", 4, "A person writes again")
    commit_file(sandbox, "src/made_two.py", 6, "M2: Product", run_id="run-2")
    return sandbox


# --- the page ------------------------------------------------------------------------------------


def page_of(project: Sandbox) -> str:
    """Run the dashboard of the project with --out, and return the page."""
    out = project.folder.parent / "page.html"
    command = [sys.executable, "scripts/dashboard.py", "--out", str(out)]
    done = run(command, project.folder, project.env)
    assert done.returncode == 0, done.stderr
    assert out.is_file(), "the dashboard wrote no page"
    return out.read_text("utf-8")


def measures_rows(page: str) -> list[str]:
    """Return the visible text of each table row of the page `measures`."""
    assert "data-view='measures'" in page, "the dashboard has no page `measures`"
    start = page.index("data-view='measures'")
    end = page.find("data-view='", start + 1)
    view = page[start : end if end > 0 else len(page)]
    rows = re.findall(r"<tr\b.*?</tr>", view, flags=re.DOTALL | re.IGNORECASE)
    return [plain(html.unescape(re.sub(r"<[^>]+>", " ", row))) for row in rows]


def row_of(rows: list[str], name: str) -> str:
    """Return the one row that names the measure. Fail if no row or more than one names it."""
    found = [row for row in rows if plain(name) in row]
    assert len(found) == 1, f"{len(found)} rows name the measure {name!r}: {rows}"
    return found[0]


def numbers_of(text: str) -> list[float]:
    """Return each number of the text, in order. A comma between thousands is not a sign."""
    digits = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    return [float(number) for number in re.findall(r"\d+(?:\.\d+)?", digits)]


def last_index(numbers: list[float], number: float) -> int:
    """Return the place of the last copy of the number in the list."""
    return max(place for place, each in enumerate(numbers) if each == number)


def series(found: dict[str, Series], start: str) -> Series:
    """Return the values of the one measure whose name starts with the text."""
    matches = [each for name, each in found.items() if plain(name).startswith(start)]
    assert len(matches) == 1, f"{len(matches)} measures start with {start!r}"
    return matches[0]


# --- MEAS-001: the table of point 41 -------------------------------------------------------------


def test_meas_001_measures_have_the_names_and_the_targets_of_the_design() -> None:
    # Point 41: one entry for each row of the table, in its order, with its group, its name and its
    # target, and the function that gives the value of a run (DEC-156(1)).
    found = [(m.group, plain(m.name), m.target) for m in MEASURES]
    assert found == [(group, plain(name), target) for group, name, target in TABLE]
    assert [m for m in MEASURES if not callable(m.value)] == []
    assert len({plain(m.name) for m in MEASURES}) == len(MEASURES)


def test_meas_001_each_measure_has_a_value_after_a_fake_run(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-078 shows the case with no data; here a fake run of two runs gives data to each measure.
    project = new_project(sandbox)
    write_run(project.folder, monkeypatch, "run-1", RUN_1)
    write_run(project.folder, monkeypatch, "run-2", RUN_2)

    check_page(page_of(project))

    # The spec of the sample gives the two measures that read it.
    spec = project.folder / "docs" / "spec.md"
    spec.write_text(
        run_spec().replace("- **Name:** v1\n", "- **Name:** v1\n- **UI design:** no\n"),
        encoding="utf-8",
    )
    check_values(values(project.folder))


# The values of the two fake runs (DEC-156(2)), for the measures that a plain sum, count or percent
# of the records gives.
EXPECTED: dict[str, list[float]] = {
    "Launch coverage": [100.0, 100.0],
    "Bugs after a release": [1.0, 0.0],
    "Change failure rate": [50.0, 0.0],
    "Faults found after the gate": [2.0, 0.0],
    "Faults that stay": [1.0, 0.0],
    "The values of point 27": [1.0, 0.0],
    "Requirement coverage": [50.0, 100.0],
    "Branch coverage": [82.5, 91.0],
    "Mutation score": [75.0, 50.0],
    "Flaky tests": [1.0, 0.0],
    "The values of point 28": [0.0, 0.0],
    "Stops, with their causes": [3.0, 1.0],
    "Time that the run waits for the human": [30.0, 5.0],
    "Tokens of each session": [3000.0, 500.0],
    "Second tries": [3.0, 0.0],
    "Refused changes": [2.0, 0.0],
    "Faults that each check": [2.0, 0.0],
}


def check_page(page: str) -> None:
    """The page shows one row for each measure: its group, its target and its value.

    The trend of the tokens is the values of the runs, the oldest first.
    """
    assert "data-go='measures'" in page
    rows = measures_rows(page)
    without_spec = ("Launch coverage", "Requirement coverage")  # these two read the spec
    for group, name, target in TABLE:
        row = row_of(rows, name)
        assert plain(group) in row, row
        assert target in row, row
        if not name.startswith(without_spec):
            assert "no value" not in row, row
    row = row_of(rows, "Tokens of each session")
    numbers = numbers_of(row.replace("Tokens of each session", "").replace("Falling", ""))
    assert 3000.0 in numbers, row
    assert 500.0 in numbers, row
    assert last_index(numbers, 3000.0) < last_index(numbers, 500.0), row


def check_values(found: dict[str, Series]) -> None:
    """Each measure has a value for each of the two runs. The plain ones have the right value."""
    assert sorted(plain(name) for name in found) == sorted(plain(name) for _, name, _ in TABLE)
    for name, each in found.items():
        assert len(each) == 2, f"{name}: {each}"
        assert [value for value in each if value is None] == [], f"{name}: {each}"
    for start, wanted in EXPECTED.items():
        assert series(found, start) == pytest.approx(wanted), start
    # The commits of the person add 3 lines before the run 1 (and the lines of the new project), and
    # 4 lines between the run 1 and the run 2, besides the 7 lines of `docs/notes.md` that were
    # committed in the same window. The commits of a run, and the files below `docs/`, count not.
    lines = series(found, "Lines that no session wrote")
    assert lines[0] is not None
    assert lines[0] >= 3.0, lines
    assert lines[1] == 4.0, lines
    times = series(found, "Time of the run")
    assert [value for value in times if value is None or value < 0.0] == [], times


def test_meas_001_measure_with_no_data_shows_no_value(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-078: a run with no mutation test. The mutation score has no value, and the value is not 0.
    project = new_project(sandbox)
    no_test = [(kind, fields) for kind, fields in RUN_2 if kind != "mutant"]
    write_run(project.folder, monkeypatch, "run-1", no_test)

    assert series(values(project.folder), "Mutation score") == [None]
    row = row_of(measures_rows(page_of(project)), "Mutation score")
    check_no_value(row, ("Mutation score", "80% or more", "High-quality: tested"))


def check_no_value(row: str, cells: tuple[str, ...]) -> None:
    """The row says `no value`, and has no number besides the text of its own cells."""
    rest = row
    for part in cells:
        rest = rest.replace(part, "")
    assert "no value" in rest, row
    assert re.search(r"\d", rest) is None, row


def test_meas_001_lines_have_no_value_when_no_commit_has_the_trailer_of_the_run(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-156(2): a run with records, and no commit with its `Sherpa-Run`. The lines that no session
    # wrote have no value, and the value is not 0.0.
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    commit_file(sandbox, "src/hand.py", 3, "A person writes")
    commit_file(sandbox, "src/made_other.py", 5, "M1: Total", run_id="run-other")
    write_run(sandbox.folder, monkeypatch, "run-1", RUN_2)

    assert series(values(sandbox.folder), "Lines that no session wrote") == [None]
    row = row_of(measures_rows(page_of(sandbox)), "Lines that no session wrote")
    check_no_value(row, ("Lines that no session wrote", "Zero lines of code", "0"))


# --- MEAS-002: the causes of the stops -----------------------------------------------------------

MARK = "change to sherpa"
ONE_STOP: Records = [("run", START), ("stop", stop("usage-limit")), ("run", END)]
TWO_STOPS: Records = [
    ("run", START),
    ("stop", stop("usage-limit")),
    ("stop", stop("session-failed")),
    ("run", END),
]


def test_meas_002_cause_that_occurs_two_times_is_marked(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-079: two runs stop at the usage limit. The cause has the count 2 and the mark. A cause
    # that occurs one time has its count, and no mark.
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    write_run(sandbox.folder, monkeypatch, "run-1", ONE_STOP)
    write_run(sandbox.folder, monkeypatch, "run-2", TWO_STOPS)

    rows = measures_rows(page_of(sandbox))
    limit = cause_row(rows, "usage-limit")
    other = cause_row(rows, "session-failed")
    assert re.search(r"\b2\b", limit), limit
    assert MARK in limit.lower(), limit
    assert re.search(r"\b1\b", other), other
    assert MARK not in other.lower(), other
    check_cause_keys()


def cause_row(rows: list[str], key: str) -> str:
    """Return the one row of the table of causes that names the key."""
    found = [row for row in rows if re.search(rf"(?<![\w-]){key}(?![\w-])", row)]
    assert len(found) == 1, f"{len(found)} rows name the cause {key!r}: {rows}"
    return found[0]


def check_cause_keys() -> None:
    """The keys of the causes are one list (DEC-124), with `other` last."""
    assert len(set(CAUSE_KEYS)) == len(CAUSE_KEYS)
    assert CAUSE_KEYS[-1] == "other"
    wanted = ("usage-limit", "session-failed", "review-block", "repair-made-fault", "missing-test")
    assert [key for key in wanted if key not in CAUSE_KEYS] == []


# --- MEAS-003: the versions of a run -------------------------------------------------------------


def test_meas_003_run_record_has_the_version_of_sherpa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-081: a run with Sherpa of the version 2027.01.15. The scripts of the project hold the
    # file `sherpa/VERSION`, and the record `run` of the start has its first line (DEC-156(4)).
    check_shipped_version()
    made = make_run(tmp_path, monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])
    plugin_version = plugin_version_of(made.root)
    plan_models = sorted({each.model for each in milestones(made.root)})
    assert plan_models, "the plan of the sample has no model"
    version = made.root / "scripts" / "sherpa" / "VERSION"
    assert version.is_file(), "the scripts of the project have no file sherpa/VERSION"
    version.write_text("2027.01.15\n", encoding="utf-8")
    made.project.commit("A new version of Sherpa")

    done = made.start()

    start = start_record(made.root, done.stdout + done.stderr)
    assert start.get("sherpa") == "2027.01.15", start
    # The plugin has the version of its manifest, and the models are those of the plan, sorted.
    assert start.get("plugin") == plugin_version, start
    assert models_of(start) == plan_models, start


def check_shipped_version() -> None:
    """The scripts that the skill ships hold the file `sherpa/VERSION`, in the form of a version."""
    shipped = SHIPPED / "sherpa" / "VERSION"
    assert shipped.is_file(), f"{shipped} is missing"
    assert VERSION_FORM.fullmatch(shipped.read_text(encoding="utf-8").strip())


def models_of(start: dict[str, object]) -> list[str]:
    """Return the sorted models that the record of the start names."""
    return sorted({each for each in re.split(r"[,\s]+", str(start.get("models"))) if each})


def plugin_version_of(root: Path) -> str:
    """Return the version in the manifest of the plugin `build` of the project."""
    manifest = root / ".claude" / "plugins" / "build" / ".claude-plugin" / "plugin.json"
    assert manifest.is_file(), "the plugin of the project has no .claude-plugin/plugin.json"
    return str(json.loads(manifest.read_text(encoding="utf-8"))["version"])


def start_record(root: Path, output: str) -> dict[str, object]:
    """Return the one record `run` of the start of the run."""
    starts = [record for record in read(root, "run") if record.get("event") == "start"]
    assert len(starts) == 1, output
    return starts[0]
