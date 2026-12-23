"""convert_docs.py: the conversion of the documents of the old workflow (M49: SUPD-005, DEC-181).

The first part calls the functions with a small template of each document. The second part runs the
update on a project of the old workflow, with the templates of the skill. It uses the installed
skill and the two small releases of test_update_project.py.
"""

import re
from collections.abc import Mapping, Sequence

import pytest
from convert_docs import convert_design, convert_plan, convert_spec, lost_requirements
from helpers import LAUNCH_PARTS, Sandbox
from spec_coverage import spec_problems
from test_approvals import button, page_of, shows_each, view_of, visible
from test_update_project import (
    BEFORE,
    BEFORE_FILES,
    LATEST,
    NEW,
    OLD_FILES,
    PLAN,
    SPEC,
    VERSION,
    Update,
    commit_project,
    plan,
    prepare,
    state_of,
    stopped_output,
)

from sherpa.documents import Milestone, add_milestone, is_approved, milestones, set_cell, table

DESIGN = "docs/design.md"
OLD_RELEASES = ("2026.12.02", "2026.12.03")

# --- The spec of a project of the old workflow, and the same spec in the format of the release ----

# The slots are the four parts that DEC-181 changes. Each other line stays.
SPEC_FORM = """# Spec — flock

{status}What Flock does for a shepherd.

## 1. Version

- **Name:** v1
- **UI design:** no
- **In scope:**
  - The count of the sheep.
- **Out of scope:**
  - The sale of the wool.

## 4. User scenarios

### {first}Count the sheep

- **Start:** the shepherd closes the gate.
- **Main path:** Flock counts each sheep.
- **Failure:** the gate is open. Flock gives no number.

### {second}Shear: the days of spring

- **Start:** the first warm day.

## 5. Functional requirements

### 5.1 Count

{count}
### 5.2 Shear

{shear}
## 6. Non-functional requirements

| ID | EARS requirement | Priority | Status | Business reason | Source | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- |
| NFR-001 | Flock shall give the number in 2 seconds. | Must | Confirmed | Rain | Interview | Test |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | RUN-12 | 3 sheep are in the fold | The number 3 |
| EX-002 | RUN-13 | 3 sheep and 2 lambs | `3 \\| 2` |

## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| The fold has one gate. | The interview | Two gates need two counts. |

### 8.2 Open questions

None.

{checklist}## 9. Review and approval

- The shepherd approved RUN-12 on December 4, 2026.
"""
Row = tuple[str, ...]
HEADER: Row = (
    "ID",
    "EARS requirement",
    "Priority",
    "Status",
    "Business reason",
    "Source",
    "Examples",
)
RUN_12_TEXT = "When the shepherd closes the gate, Flock shall give the number of sheep."
RUN_12: Row = (
    "RUN-12",
    RUN_12_TEXT,
    "Must",
    "Confirmed",
    "No sheep is lost",
    "Interview",
    "EX-001",
)
RUN_13: Row = (
    "RUN-13",
    r"Flock shall print the count as `sheep \| lambs`.",
    "Must",
    "Confirmed",
    "The café reads it",
    "Interview",
    "EX-002",
)
SHEAR_001: Row = (
    "SHEAR-001",
    "Flock shall name the day of the shears.",
    "Should",
    "Withdrawn",
    "The wool",
    "Interview",
    "",
)
COUNT_ROWS = (HEADER, RUN_12, RUN_13)
SHEAR_ROWS = (HEADER, SHEAR_001)
# The cells of the column that leaves: one for each row of COUNT_ROWS and of SHEAR_ROWS.
COUNT_SCENARIOS = ("Scenarios", "SCN-001", "SCN-001, SCN-012")
SHEAR_SCENARIOS = ("Scenarios", "")
SCENARIOS_PLACE = 4

EMPTY_CHECKLIST = "".join(f"| {part} |  |  |\n" for part in LAUNCH_PARTS)
CHECKLIST_SECTION = f"""## 9. Launch checklist

Each part names its requirements, or gives a reason.

| Part | Requirements | Reason |
| --- | --- | --- |
{EMPTY_CHECKLIST}
"""
SPEC_TEMPLATE = f"""# Spec — flock

What the software does.

## 1. Version

- **Name:** <the name>

## 5. Functional requirements

{{table}}
{CHECKLIST_SECTION}## 10. Review and approval

- Not approved.
"""


def markdown_table(rows: Sequence[Row]) -> str:
    """Give the Markdown table with these rows. The first one is the header."""
    lines = [f"| {' | '.join(row)} |\n" for row in rows]
    lines.insert(1, f"| {' | '.join('---' for _ in rows[0])} |\n")
    return "".join(lines)


def with_scenarios(rows: Sequence[Row], cells: Sequence[str], place: int) -> list[Row]:
    """Give the rows with the cells of the column Scenarios at this place."""
    pairs = zip(rows, cells, strict=True)
    return [(*row[:place], cell, *row[place:]) for row, cell in pairs]


def old_spec(place: int = SCENARIOS_PLACE) -> str:
    """Give the spec in the format of the old workflow, with the column Scenarios at this place."""
    return SPEC_FORM.format(
        status="Status: Approved\n\n",
        first="SCN-001: ",
        second="SCN-012: ",
        count=markdown_table(with_scenarios(COUNT_ROWS, COUNT_SCENARIOS, place)),
        shear=markdown_table(with_scenarios(SHEAR_ROWS, SHEAR_SCENARIOS, place)),
        checklist="",
    )


def new_spec(checklist: str = CHECKLIST_SECTION) -> str:
    """Give the spec in the format of the release (DEC-181)."""
    return SPEC_FORM.format(
        status="",
        first="",
        second="",
        count=markdown_table(COUNT_ROWS),
        shear=markdown_table(SHEAR_ROWS),
        checklist=checklist,
    )


def spec_template() -> str:
    """Give a small template of the spec, with an empty table of requirements."""
    return SPEC_TEMPLATE.format(table=markdown_table([HEADER]))


def cells_of(line: str) -> Row:
    r"""Give the cells of a row of a Markdown table. A `\|` stays in its cell."""
    cells = re.split(r"(?<!\\)\|", line.strip())[1:-1]
    return tuple(cell.strip() for cell in cells)


def lines_of(text: str) -> list[str | Row]:
    """Give each line that has a text, and the cells of a line of a table.

    DEC-181 does not say which blank lines stay, how a row is padded, or which number the heading
    `Launch checklist` gets. Thus a comparison of these lines does not see them.
    """
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    named = [re.sub(r"^## \d+\. (?=Launch checklist$)", "## ", line) for line in lines]
    return [cells_of(line) if line.startswith("|") else line for line in named]


def row_of(text: str, name: str) -> Row:
    """Give the cells of the one row of a table whose first cell is this ID."""
    rows = [line for line in lines_of(text) if isinstance(line, tuple) and line[0] == name]
    assert len(rows) == 1, f"{name} has {len(rows)} rows"
    return rows[0]


# --- The conversion of the spec -------------------------------------------------------------------


def test_supd_005_spec_gets_the_format_of_the_release_and_each_other_line_stays() -> None:
    converted = convert_spec(old_spec(), spec_template())

    assert lines_of(converted) == lines_of(new_spec())


@pytest.mark.parametrize("place", [1, len(HEADER)], ids=["second-column", "last-column"])
def test_supd_005_column_scenarios_leaves_from_each_place(place: int) -> None:
    converted = convert_spec(old_spec(place), spec_template())

    assert lines_of(converted) == lines_of(new_spec())


def test_supd_005_line_that_only_names_a_scenario_stays() -> None:
    # DEC-181: only the heading of a scenario loses its ID.
    line = "- **Next:** the shepherd starts SCN-012."
    start = "- **Start:** the shepherd closes the gate."
    old, expected = (text.replace(start, f"{start}\n{line}") for text in (old_spec(), new_spec()))

    converted = convert_spec(old, spec_template())

    assert lines_of(converted) == lines_of(expected)


# --- The check of the requirements ----------------------------------------------------------------


def test_supd_005_converted_spec_has_no_lost_requirement() -> None:
    assert lost_requirements(old_spec(), new_spec()) == []


@pytest.mark.parametrize(
    ("text", "changed", "lost"),
    [
        (markdown_table([RUN_12]).splitlines(keepends=True)[0], "", "RUN-12"),
        ("shall give the number of sheep.", "shall give the number of lambs.", "RUN-12"),
        ("No sheep is lost", "One sheep is lost", "RUN-12"),
        (r"`sheep \| lambs`", r"`sheep \| rams`", "RUN-13"),
        ("| SHEAR-001 |", "| SHEAR-002 |", "SHEAR-001"),
        ("in 2 seconds", "in 3 seconds", "NFR-001"),
        ("The number 3", "The number 4", "EX-001"),
        ("| EX-002 | RUN-13 |", "| EX-003 | RUN-13 |", "EX-002"),
    ],
    ids=[
        "no-row",
        "other-text",
        "other-reason",
        "text-after-a-pipe",
        "withdrawn-row",
        "non-functional",
        "other-result",
        "no-example",
    ],
)
def test_supd_005_requirement_with_no_equal_row_is_lost(text: str, changed: str, lost: str) -> None:
    new = new_spec()
    assert new.count(text) == 1

    assert lost_requirements(old_spec(), new.replace(text, changed)) == [lost]


def test_supd_005_each_lost_requirement_is_named() -> None:
    new = new_spec().replace("number of sheep", "number of lambs").replace("in 2 sec", "in 3 sec")

    assert sorted(lost_requirements(old_spec(), new)) == ["NFR-001", "RUN-12"]


# --- The conversion of the design -----------------------------------------------------------------

OLD_DESIGN = """# Design — flock

How to build Flock.

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Decided | The count is a file | RUN-12 needs `sheep \\| lambs` |

## 2. Architecture

The gate counts. The fold keeps the number.

## 9. The dog

The dog has no interface.
"""
EMPTY_DECISIONS = "| ID | Status | Decision | Why |\n| --- | --- | --- | --- |\n"
APPROVED_PARTS = """### 2.5 Approved parts

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |

"""
TOOLS = """### 2.6 Tools

| Check | Command | Files | Report |
| --- | --- | --- | --- |

"""
TEST_LEVELS = """## 5. Test levels

| Requirement | Level | Real part or fake |
| --- | --- | --- |
"""
DESIGN_TEMPLATE = f"""# Design — flock

## 1. Decisions

{EMPTY_DECISIONS}
## 2. Architecture

{APPROVED_PARTS}{TOOLS}{TEST_LEVELS}"""


def test_supd_005_design_keeps_each_line_and_gets_the_missing_tables_at_its_end() -> None:
    converted = convert_design(OLD_DESIGN, DESIGN_TEMPLATE)

    expected = f"{OLD_DESIGN}\n{APPROVED_PARTS}{TOOLS}{TEST_LEVELS}"
    assert lines_of(converted) == lines_of(expected)


def test_supd_005_design_gets_only_the_headings_that_it_does_not_have() -> None:
    row = "| lint | flock lint | src/* |  |\n"
    old = f"{OLD_DESIGN}\n{TOOLS.rstrip()}\n{row}"

    converted = convert_design(old, DESIGN_TEMPLATE)

    assert lines_of(converted) == lines_of(f"{old}\n{APPROVED_PARTS}{TEST_LEVELS}")


# --- The conversion of the plan -------------------------------------------------------------------

COUNTER = "**Next milestone number: M{}**"


def old_plan(number: int) -> str:
    """Give the plan of the old workflow with no open milestone and this next number."""
    text = plan("").replace("# Plan\n", "# Plan — flock\n", 1)
    return f"{text}\nA note of the old workflow.\n\n{COUNTER.format(number)}\n"


def plan_template(number: int) -> str:
    """Give a small template of the plan with this next number."""
    return f"""# Plan — flock

The plan of the new release.

{COUNTER.format(number)}

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
"""


@pytest.mark.parametrize("number", [1, 2, 48, 130])
def test_supd_005_plan_is_the_template_with_the_next_number_of_the_old_plan(number: int) -> None:
    converted = convert_plan(old_plan(number), plan_template(1))

    assert lines_of(converted) == lines_of(plan_template(number))


# --- The update of a project of the old workflow --------------------------------------------------

NEXT_NUMBER = 48
DOCUMENTS = {SPEC: old_spec(), DESIGN: OLD_DESIGN, PLAN: old_plan(NEXT_NUMBER)}
# Other files that a project has and that the update leaves. The dashboard reads some of them.
OTHER_FILES = {
    "config/sherpa.json": '{"test_writer": {"writer": "claude", "model": "", "effort": ""}}\n',
    "docs/releases.md": "# Releases\n\n| Version | Name | Date | Without |\n"
    "| --- | --- | --- | --- |\n",
    "docs/unapproved-ideas.md": "# Unapproved ideas\n\nNone yet.\n",
}
# The columns of the tables that the release reads in a design (docs/design.md, section 3).
RELEASE_TABLES: dict[str, Row] = {
    "Approved parts": ("Part", "Kind", "Why", "Ceiling", "Check"),
    "Tools": ("Check", "Command", "Files", "Report"),
    "Test levels": ("Requirement", "Level", "Real part or fake"),
}
# The end of a copy of convert_docs.py whose conversion loses RUN-12.
LOSSY = '''

def convert_spec(old: str, template: str) -> str:
    """Lose each line that names RUN-12."""
    return "".join(line for line in old.splitlines(keepends=True) if "RUN-12" not in line)
'''


def old_workflow(
    sandbox: Sandbox, documents: Mapping[str, str] = DOCUMENTS, release: str = OLD_RELEASES[-1]
) -> Update:
    """Commit a project of the old workflow, which has no file VERSION, and install the skill."""
    files = {path: text for path, text in OLD_FILES.items() if path != VERSION}
    update = prepare(sandbox, files, (release, NEW))
    commit_project(sandbox, {**OTHER_FILES, **documents})
    sandbox.git("rm", VERSION)
    sandbox.git("commit", "-m", "No file VERSION")
    return update


def titles(text: str) -> list[str]:
    """Give the title of each `## ` heading, with no number."""
    return re.findall(r"(?m)^## (?:\d+\. )?(.+?)\s*$", text)


def without_checklist(text: str) -> list[str | Row]:
    """Give the lines of a spec with no section Launch checklist."""
    section = re.compile(r"^## (?:\d+\. )?Launch checklist$.*?(?=^## )", re.MULTILINE | re.DOTALL)
    return lines_of(section.sub("", text))


def table_below(text: str, title: str) -> list[Row]:
    """Give the header and the rows of the first table below the one heading with this title."""
    parts = re.split(rf"(?m)^#+ (?:[\d.]+ )?{re.escape(title)}\s*$", text)
    assert len(parts) == 2, f"the document has {len(parts) - 1} headings {title}"
    section = re.split(r"(?m)^#+ ", parts[1])[0]
    rows = [line for line in lines_of(section) if isinstance(line, tuple)]
    assert rows, f"{title} has no table"
    return [rows[0], *rows[2:]]


def test_supd_005_ex_094_new_spec_has_run_12_and_the_spec_review_shows_it(
    sandbox: Sandbox,
) -> None:
    update = old_workflow(sandbox)

    update.updated()

    assert row_of(update.text(SPEC), "RUN-12") == RUN_12
    shown = visible(view_of(page_of(sandbox), "spec-review"))
    assert f"RUN-12 {RUN_12_TEXT}" in shown
    # It is the new spec: a scenario has its title and no ID.
    assert "Count the sheep" in shown
    assert "SCN-001" not in shown


@pytest.mark.parametrize("release", OLD_RELEASES)
def test_supd_005_update_converts_the_spec_of_each_old_release(
    sandbox: Sandbox, release: str
) -> None:
    update = old_workflow(sandbox, release=release)

    update.updated()

    text = update.text(SPEC)
    assert without_checklist(text) == lines_of(new_spec(checklist=""))
    assert titles(text)[-2:] == ["Launch checklist", "Review and approval"]
    rows = table(sandbox.folder, "spec", "Launch checklist")
    cells = sorted((row["Part"], row["Requirements"], row["Reason"]) for row in rows)
    assert cells == sorted((part, "", "") for part in LAUNCH_PARTS)


def test_supd_005_crlf_documents_keep_each_requirement(sandbox: Sandbox) -> None:
    # Section 8 of the design, case 6: the files of a project can have CRLF line ends.
    documents = {path: text.replace("\n", "\r\n") for path, text in DOCUMENTS.items()}
    update = old_workflow(sandbox, documents)

    update.updated()

    assert without_checklist(update.text(SPEC)) == lines_of(new_spec(checklist=""))
    assert COUNTER.format(NEXT_NUMBER) in update.text(PLAN)
    assert row_of(update.text(DESIGN), "DEC-001") == row_of(OLD_DESIGN, "DEC-001")


def test_supd_005_update_gives_the_design_the_tables_of_the_release(sandbox: Sandbox) -> None:
    update = old_workflow(sandbox)

    update.updated()

    text = update.text(DESIGN)
    old = lines_of(OLD_DESIGN)
    assert lines_of(text)[: len(old)] == old
    found = {title: table_below(text, title) for title in RELEASE_TABLES}
    assert {title: rows[0] for title, rows in found.items()} == RELEASE_TABLES
    # The human fills them with /write-design, so no row has a text.
    assert [row for rows in found.values() for row in rows[1:] if any(row)] == []


def test_supd_005_update_gives_the_plan_of_the_release_with_the_next_number(
    sandbox: Sandbox,
) -> None:
    update = old_workflow(sandbox)

    update.updated()

    text, shipped = update.text(PLAN), update.shipped(PLAN)
    assert titles(text) == titles(shipped)
    assert "A note of the old workflow." not in text
    assert text.count("Next milestone number") == shipped.count("Next milestone number")
    assert milestones(sandbox.folder) == []
    # The number 0 asks for the next free number (DEC-030).
    count = Milestone(
        id=0,
        title="Count",
        model="sonnet",
        effort="high",
        requirements=("SHEAR-001",),
        examples=("EX-001",),
        module="src/count.py",
        depends_on=(),
        build=("Count the sheep.",),
        human_test=(),
        fixes=(),
        stays="",
    )
    assert add_milestone(sandbox.folder, count) == NEXT_NUMBER


def test_supd_005_converted_documents_have_the_name_of_the_project_and_no_placeholder(
    sandbox: Sandbox,
) -> None:
    # The folder of the project is `demo`, and the first heading of each document names `flock`.
    update = old_workflow(sandbox)

    update.updated()

    assert [name for name in DOCUMENTS if "{{" in update.text(name)] == []
    first = update.shipped(PLAN).splitlines()[0].replace("{{PROJECT_NAME}}", "flock")
    assert update.text(PLAN).splitlines()[0] == first
    assert update.text(SPEC).splitlines()[0] == "# Spec — flock"
    assert update.text(DESIGN).splitlines()[0] == "# Design — flock"


def test_supd_005_converted_spec_waits_for_the_human(sandbox: Sandbox) -> None:
    # The old spec has the line `Status: Approved`. The approval of the release is the button.
    update = old_workflow(sandbox)
    root = sandbox.folder

    update.updated()

    assert not is_approved(root, "spec")
    assert not is_approved(root, "design")
    problems = spec_problems(root)
    named = [part for part in LAUNCH_PARTS if any(part in problem for problem in problems)]
    assert named == list(LAUNCH_PARTS)
    view = view_of(page_of(sandbox), "spec-review")
    assert shows_each(view, problems)
    assert not button(view, "spec")
    # The launch checklist is the only gap. When the human fills it, the page has the button.
    for part in LAUNCH_PARTS:
        set_cell(root, "spec", "Launch checklist", part, "Requirements", "not applicable")
        set_cell(root, "spec", "Launch checklist", part, "Reason", "Flock has one gate.")
    assert spec_problems(root) == []
    assert button(view_of(page_of(sandbox), "spec-review"), "spec")


def test_supd_005_lost_requirement_stops_the_update_and_changes_nothing(sandbox: Sandbox) -> None:
    # DEC-181: a lost ID stops the update. The skill gets a conversion that loses RUN-12.
    update = old_workflow(sandbox)
    script = update.skill / "scripts" / "convert_docs.py"
    assert script.is_file()
    script.write_text(script.read_text(encoding="utf-8") + LOSSY, encoding="utf-8")
    before = state_of(sandbox)

    output = stopped_output(update.start())

    assert "RUN-12" in output[output.index("Stopped:") :], output
    assert state_of(sandbox) == before


def test_supd_005_project_of_a_later_release_keeps_its_documents(sandbox: Sandbox) -> None:
    # DEC-181: the conversion is only for the two releases of the old workflow.
    update = prepare(sandbox, BEFORE_FILES, (BEFORE, LATEST))
    commit_project(sandbox, {**BEFORE_FILES, **OTHER_FILES, **DOCUMENTS})

    update.updated()

    assert update.text(VERSION) == f"{LATEST}\n"
    assert {name: update.text(name) for name in DOCUMENTS} == DOCUMENTS
