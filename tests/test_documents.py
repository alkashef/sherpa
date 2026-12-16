"""Tests of sherpa/documents.py: the tables of the documents (DOC-001, TOOL-001, EX-003, EX-008).

M8: the milestones of the plan (PLAN-001, PLAN-002, EX-022, EX-023).
"""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from helpers import ASSETS

from sherpa.documents import (
    Milestone,
    Tool,
    add_milestone,
    keep_milestone,
    milestones,
    remove_milestone,
    set_cell,
    table,
    tools,
    waits_for,
)

PARTS = """# Design

## 1. Old Parts

| Part | Why |
| --- | --- |
| old | not this table |

### 2.5 Parts

The parts of the program.

| Part | Why |
| --- | :---: |
| reader | a \\| b |
| tools | `lint \\| fix` |
| writer | plain |

Text after the table.

## Notes

| Name | Value |
| --- | --- |
| one | 1 |

## 3. Empty heading

No table here.

## 4. Next heading

| Name | Value |
| --- | --- |
| next | not below the empty heading |
"""

DECISIONS = """# Design

## 1. Decisions

The user approved these decisions.

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Decided | One café | Point 1 |
| DEC-002 | Proposed | Two | Point 2 |
| DEC-003 | Proposed | Three | Point 3 |

## 2. Other decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-002 | Proposed | Not this row | Point 9 |
"""


OLD_ROW = "| DEC-002 | Proposed | Two | Point 2 |"
NEW_ROW = "| DEC-002 | Superseded | Two | Point 2 |"


def characters(codes_list: list[list[int]]) -> tuple[list[str], list[str]]:
    """Give the texts of the codes and their names (codes, so the file holds no invisible text)."""
    texts = ["".join(chr(code) for code in codes) for codes in codes_list]
    names = ["+".join(f"U+{code:04X}" for code in codes) for codes in codes_list]
    return texts, names


# The line ends of Markdown (LF, CR, CRLF; DEC-016). A value with one would split its row.
LINE_ENDS, LINE_END_NAMES = characters([[0x0A], [0x0D], [0x0D, 0x0A]])

# The other line ends of str.splitlines. Markdown does not end a line there (DEC-016), but a
# value with one must not break its row either: set_cell refuses it, or table gives it back.
OTHER_BREAKS, OTHER_BREAK_NAMES = characters(
    [[0x0B], [0x0C], [0x1C], [0x1D], [0x1E], [0x85], [0x2028], [0x2029]]
)


def write_document(root: Path, name: str, text: str, newline: str = "\n") -> Path:
    """Write docs/<name>.md below root, with the line ends of newline, and give its path."""
    path = root / "docs" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline=newline)
    return path


def test_doc_001_table_reads_rows_by_column(tmp_path: Path) -> None:
    """EX-003: an escaped bar below the heading `2.5 Parts` gives the bar alone, for `Parts`."""
    write_document(tmp_path, "design", PARTS)

    assert table(tmp_path, "design", "Parts") == [
        {"Part": "reader", "Why": "a | b"},
        {"Part": "tools", "Why": "`lint | fix`"},
        {"Part": "writer", "Why": "plain"},
    ]
    # A heading with the number `1.` and a heading with no number.
    assert table(tmp_path, "design", "Old Parts") == [{"Part": "old", "Why": "not this table"}]
    assert table(tmp_path, "design", "Notes") == [{"Name": "one", "Value": "1"}]


def test_doc_001_table_of_a_missing_heading_is_empty(tmp_path: Path) -> None:
    """No heading gives no row, and a heading with no table does not give the next table."""
    write_document(tmp_path, "design", PARTS)

    assert table(tmp_path, "design", "Missing part") == []
    assert table(tmp_path, "design", "Empty heading") == []


def test_doc_001_set_cell_changes_only_one_cell(tmp_path: Path) -> None:
    """One cell of one row of one table changes, and each other byte of the file stays.

    A second case: a value with a `|` stays one cell, and the table gives the value back.
    """
    path = write_document(tmp_path, "design", DECISIONS)

    set_cell(tmp_path, "design", "Decisions", "DEC-002", "Status", "Superseded")

    changed = DECISIONS.replace(OLD_ROW, NEW_ROW, 1)
    assert path.read_bytes() == changed.encode("utf-8")  # the bytes: no line end changes

    before = table(tmp_path, "design", "Decisions")
    set_cell(tmp_path, "design", "Decisions", "DEC-003", "Decision", "x | y")

    assert table(tmp_path, "design", "Decisions") == [
        *before[:2],
        {**before[2], "Decision": "x | y"},
    ]
    lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    expected = changed.splitlines(keepends=True)
    assert len(lines) == len(expected)
    assert [line for line in lines if "DEC-003" not in line] == [
        line for line in expected if "DEC-003" not in line
    ]
    [new_line] = [line for line in lines if "DEC-003" in line]
    assert new_line.endswith("|\n")
    assert not new_line.endswith("\r\n")


def test_doc_001_set_cell_keeps_crlf_line_ends(tmp_path: Path) -> None:
    """A document with CRLF line ends keeps each of them, and only the one cell changes."""
    path = write_document(tmp_path, "design", DECISIONS, newline="\r\n")

    set_cell(tmp_path, "design", "Decisions", "DEC-002", "Status", "Superseded")

    changed = DECISIONS.replace(OLD_ROW, NEW_ROW, 1).replace("\n", "\r\n")
    assert path.read_bytes() == changed.encode("utf-8")
    assert table(tmp_path, "design", "Decisions")[1]["Status"] == "Superseded"


@pytest.mark.parametrize("line_end", LINE_ENDS, ids=LINE_END_NAMES)
def test_doc_001_set_cell_refuses_a_value_with_a_line_end(tmp_path: Path, line_end: str) -> None:
    """A value with a line end would split its row, so set_cell refuses it and changes nothing."""
    path = write_document(tmp_path, "design", DECISIONS)

    with pytest.raises(ValueError, match=r".+"):
        set_cell(tmp_path, "design", "Decisions", "DEC-002", "Decision", f"one{line_end}two")

    assert path.read_bytes() == DECISIONS.encode("utf-8")
    assert len(table(tmp_path, "design", "Decisions")) == 3


@pytest.mark.parametrize("other_break", OTHER_BREAKS, ids=OTHER_BREAK_NAMES)
def test_doc_001_set_cell_keeps_the_row_of_a_value_with_another_break(
    tmp_path: Path, other_break: str
) -> None:
    """A value with another break of str.splitlines is refused, or it reads back whole."""
    path = write_document(tmp_path, "design", DECISIONS)
    before = table(tmp_path, "design", "Decisions")
    value = f"one{other_break}two"

    try:
        set_cell(tmp_path, "design", "Decisions", "DEC-002", "Decision", value)
    except ValueError:
        assert path.read_bytes() == DECISIONS.encode("utf-8")
        return

    assert table(tmp_path, "design", "Decisions") == [
        before[0],
        {**before[1], "Decision": value},
        before[2],
    ]


TOOLS_HEADER = "| Check | Command | Files | Report |\n| --- | --- | --- | --- |\n"

TOOLS_DESIGN = """# Design

## 2. Architecture

| Check | Command | Files | Report |
| --- | --- | --- | --- |
| not | the Tools table is not this one | x | y |

### 2.5 Tools

The tool of each check.

| Check | Command | Files | Report |
| --- | --- | --- | --- |
| lint, complexity | python lint.py {files} | src/*.py, lib/*.py | |
| unit | python run_unit.py \\| tee out.txt | tests/unit/*.py | .claude/logs/unit.xml |
| install | python install.py | | |
| types | not applicable: the language has no type checker | | |

## 3. Other tables

| Check | Command | Files | Report |
| --- | --- | --- | --- |
| e2e | not this table | | |
"""


def test_tool_001_tools_gives_one_tool_for_each_name(tmp_path: Path) -> None:
    """EX-008: a row `lint, complexity` with one command gives two tools with this command."""
    write_document(tmp_path, "design", TOOLS_DESIGN)

    found = tools(tmp_path)

    lint_files = ("src/*.py", "lib/*.py")
    assert found["lint"] == Tool(
        check="lint", command="python lint.py {files}", files=lint_files, report="", reason=""
    )
    assert found["complexity"] == Tool(
        check="complexity", command="python lint.py {files}", files=lint_files, report="", reason=""
    )
    assert found["unit"] == Tool(
        check="unit",
        command="python run_unit.py | tee out.txt",  # `\|` is a `|`
        files=("tests/unit/*.py",),
        report=".claude/logs/unit.xml",
        reason="",
    )
    assert found["install"] == Tool(
        check="install", command="python install.py", files=(), report="", reason=""
    )
    # One tool for each name of each row of the table below the heading `Tools`, and no other.
    assert sorted(found) == ["complexity", "install", "lint", "types", "unit"]


def test_tool_001_not_applicable_keeps_its_reason(tmp_path: Path) -> None:
    """A check with no tool has no command, and its tool keeps the reason of the design."""
    write_document(tmp_path, "design", TOOLS_DESIGN)

    tool = tools(tmp_path)["types"]

    assert tool.check == "types"
    assert tool.command == ""
    assert tool.reason == "the language has no type checker"
    assert tools(tmp_path)["lint"].reason == ""


@pytest.mark.parametrize(
    "command",
    [
        "not applicable-linter {files}",
        "not applicable_linter {files}",
        "not applicables {files}",
        "not applicable.py {files}",
    ],
)
def test_tool_001_command_that_starts_with_the_words_not_applicable_stays_a_command(
    tmp_path: Path, command: str
) -> None:
    """DEC-017: only `not applicable: <reason>` has no command. Another command is run."""
    text = TOOLS_HEADER.join(["# Design\n\n### 2.5 Tools\n\n", f"| lint | {command} | | |\n"])
    write_document(tmp_path, "design", text)

    assert tools(tmp_path)["lint"] == Tool(
        check="lint", command=command, files=(), report="", reason=""
    )


def test_tool_001_repeated_check_name_is_refused(tmp_path: Path) -> None:
    """A check named in two rows has two commands: tools refuses it, and does not drop one."""
    text = (
        "# Design\n\n### 2.5 Tools\n\n"
        + TOOLS_HEADER
        + "| lint | python lint_a.py | | |\n| unit | python unit.py | | |\n"
        + "| lint | python lint_b.py | | |\n"
    )
    write_document(tmp_path, "design", text)

    refusal: ValueError | None = None
    result: object = None
    try:
        result = tools(tmp_path)
    except ValueError as error:
        refusal = error

    assert refusal is not None, f"tools returned {result!r} and did not refuse the repeated name"
    assert str(refusal) != ""


def refused_tools(root: Path, text: str) -> ValueError:
    """Write the design, call tools and give the ValueError it raises. Any other outcome fails."""
    write_document(root, "design", text)
    refusal: ValueError | None = None
    result: object = None
    try:
        result = tools(root)
    except ValueError as error:
        refusal = error
    assert refusal is not None, f"tools returned {result!r} and did not refuse the table"
    assert str(refusal) != ""
    return refusal


@pytest.mark.parametrize(
    "header",
    [
        "| Check | Cmd | Files | Report |\n| --- | --- | --- | --- |\n",
        "| Check | Command | Files |\n| --- | --- | --- |\n",
        "| Check | Command | Report |\n| --- | --- | --- |\n",
        "| Name | Command | Files | Report |\n| --- | --- | --- | --- |\n",
    ],
    ids=["Cmd for Command", "no Report", "no Files", "Name for Check"],
)
def test_tool_001_table_with_a_missing_column_is_refused(tmp_path: Path, header: str) -> None:
    """DEC-017: a header with a missing column is a fault of the design, not a tool-less check."""
    cells = header.splitlines()[0].count("|") - 1
    row = "| lint " + "| python lint.py " * (cells - 1) + "|\n"
    text = "# Design\n\n### 2.5 Tools\n\n" + header + row

    refused_tools(tmp_path, text)


@pytest.mark.parametrize(
    "row",
    [
        "| unit | | | |",
        "| unit |   | tests/*.py | .claude/logs/unit.xml |",
        "| unit | not applicable: | | |",
        "| unit | not applicable:   | | |",
    ],
    ids=["empty row", "files but no command", "empty reason", "blank reason"],
)
def test_tool_001_check_with_no_command_and_no_reason_is_refused(tmp_path: Path, row: str) -> None:
    """DEC-017: a check has a command, or `not applicable:` with a reason. It never has neither."""
    text = "# Design\n\n### 2.5 Tools\n\n" + TOOLS_HEADER + row + "\n"

    refused_tools(tmp_path, text)


def test_tool_001_row_with_an_empty_check_cell_is_refused(tmp_path: Path) -> None:
    """A row with no check name is not dropped: the design is wrong, and tools says so."""
    text = (
        "# Design\n\n### 2.5 Tools\n\n"
        + TOOLS_HEADER
        + "| lint | python lint.py | | |\n| | python unit.py | | |\n"
    )

    refused_tools(tmp_path, text)


@pytest.mark.parametrize(
    "text",
    [
        "# Design\n\n## 1. Decisions\n\nNo tools here.\n",
        "# Design\n\n### 2.5 Tools\n\n" + TOOLS_HEADER,
        TOOLS_DESIGN.replace("### 2.5 Tools", "### 2.5 Other things"),
    ],
    ids=["no heading", "a heading with no row", "another heading"],
)
def test_tool_001_project_with_no_tools_table_has_no_tool(tmp_path: Path, text: str) -> None:
    """A project with no Tools table, or one with no row, has no tool: a new project has no code."""
    write_document(tmp_path, "design", text)

    assert tools(tmp_path) == {}


# --- the milestones of the plan (M8: PLAN-001, PLAN-002) -----------------------------------------
# A plan in the form of docs/design.md, sections 3.2 and 3.3: the table Milestones at a glance and
# one block for each milestone. It has no milestone yet.

EMPTY_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones
"""

PAY = Milestone(
    id=1,
    title="Pay",
    model="sonnet",
    effort="medium",
    requirements=("PAY-001", "PAY-002"),
    examples=("EX-001", "EX-002"),
    module="src/pay.py",
    depends_on=(),
    build=("Add `record_payment`, which lowers the balance.", "Refuse a payment over the limit."),
    human_test=(),
    fixes=(),
    stays="",
)
REFUND = Milestone(
    id=2,
    title="Refund a payment",
    model="opus",
    effort="high",
    requirements=("REF-001",),
    examples=("EX-003",),
    module="src/refund.py",
    depends_on=("PAY-001", "TAX-001"),
    build=("Add `refund`.",),
    human_test=("Print the receipt of a refund.", "The receipt shows the refund and the date."),
    fixes=(),
    stays="",
)
FIX = Milestone(
    id=3,
    title="Fix the balance",
    model="sonnet",
    effort="low",
    requirements=("PAY-001",),
    examples=(),
    module="src/pay.py",
    depends_on=(),
    build=("Round the balance to the cent.",),
    human_test=(),
    fixes=(1, 2),
    stays="",
)
TAX = Milestone(
    id=4,
    title="Tax",
    model="sonnet",
    effort="medium",
    requirements=("TAX-001", "TAX-002"),
    examples=("EX-004",),
    module="src/tax.py",
    depends_on=(),
    build=("Add `tax`.",),
    human_test=(),
    fixes=(),
    stays="",
)


def glance(root: Path) -> list[tuple[str, str, str, str]]:
    """Give the model, the effort, the human test and the status of each row of the plan table."""
    rows = table(root, "plan", "Milestones at a glance")
    return [(row["Model"], row["Effort"], row["Human test"], row["Status"]) for row in rows]


def new_project_plan(root: Path) -> Path:
    """Copy the plan that a new project gets to root/docs/plan.md, and return root."""
    template = ASSETS / "docs" / "plan.md"
    assert template.is_file(), template
    (root / "docs").mkdir(parents=True)
    shutil.copyfile(template, root / "docs" / "plan.md")
    return root


def test_plan_001_milestone_round_trip(tmp_path: Path) -> None:
    """EX-022: `add_milestone`, then `milestones`, gives an equal object.

    Each entry of the block of section 3.3 is in the cases: the requirements, the examples, the
    module, the dependencies, the build steps, the model, the effort, a human test and the fixes.
    """
    write_document(tmp_path, "plan", EMPTY_PLAN)
    assert milestones(tmp_path) == []

    for milestone in (PAY, REFUND, FIX):
        assert add_milestone(tmp_path, milestone) == milestone.id

    assert milestones(tmp_path) == [PAY, REFUND, FIX]
    # Each milestone also has its row in the table, with the human test `yes` only for REFUND.
    assert glance(tmp_path) == [
        ("sonnet", "medium", "no", "open"),
        ("opus", "high", "yes", "open"),
        ("sonnet", "low", "no", "open"),
    ]
    names = [row["Milestone"] for row in table(tmp_path, "plan", "Milestones at a glance")]
    assert [name for number, name in enumerate(names, 1) if f"M{number}" not in name] == []

    # The second case: the plan that a new project gets has no milestone, and one added reads back.
    new_project = new_project_plan(tmp_path / "new")
    assert milestones(new_project) == []

    assert add_milestone(new_project, PAY) == 1
    assert add_milestone(new_project, REFUND) == 2

    assert milestones(new_project) == [PAY, REFUND]


def test_plan_001_removed_milestone_leaves_the_others(tmp_path: Path) -> None:
    """The block and the row of one milestone leave, and each other milestone stays the same.

    M1 is not M10 or M11, and the last block of the file leaves too.
    """
    write_document(tmp_path, "plan", EMPTY_PLAN)
    added = [replace(PAY, id=number, title=f"Part {number} of the pay") for number in range(1, 12)]
    for milestone in added:
        add_milestone(tmp_path, milestone)

    remove_milestone(tmp_path, 1)

    assert milestones(tmp_path) == added[1:]
    assert len(table(tmp_path, "plan", "Milestones at a glance")) == 10

    remove_milestone(tmp_path, 11)

    assert milestones(tmp_path) == added[1:10]
    assert len(table(tmp_path, "plan", "Milestones at a glance")) == 9
    text = (tmp_path / "docs" / "plan.md").read_text(encoding="utf-8")
    assert "Part 1 of the pay" not in text
    assert "Part 11 of the pay" not in text
    assert "Part 10 of the pay" in text


def test_plan_001_kept_milestone_has_its_reason_and_its_status(tmp_path: Path) -> None:
    """A kept milestone stays in its place, with its reason in the block and `stays` as status."""
    write_document(tmp_path, "plan", EMPTY_PLAN)
    for milestone in (PAY, REFUND, FIX):
        add_milestone(tmp_path, milestone)
    reason = "The gate failed two times: no passed test has REF-001 in its name."

    keep_milestone(tmp_path, 2, reason)

    assert milestones(tmp_path) == [PAY, replace(REFUND, stays=reason), FIX]
    assert [status for *_, status in glance(tmp_path)] == ["open", "stays", "open"]


def test_plan_002_waits_for_names_the_requirement() -> None:
    """EX-023: M2 depends on PAY-001, and the milestone of PAY-001 stays: M2 waits for PAY-001."""
    reason = "The build session failed two times."
    pay_stays = replace(PAY, stays=reason)
    tax_stays = replace(TAX, stays=reason)

    assert waits_for(REFUND, [pay_stays]) == "PAY-001"
    assert waits_for(REFUND, [tax_stays]) == "TAX-001"
    # No milestone stays, or none that holds a requirement of the dependencies: no wait.
    assert waits_for(REFUND, []) == ""
    assert waits_for(REFUND, [replace(FIX, requirements=("NFR-001",), stays=reason)]) == ""
    # A milestone with no dependency never waits.
    assert waits_for(PAY, [replace(REFUND, stays=reason), tax_stays]) == ""
    # The whole ID counts: PAY-0011 is not PAY-001.
    assert waits_for(REFUND, [replace(PAY, requirements=("PAY-0011",), stays=reason)]) == ""
