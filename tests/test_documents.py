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


@pytest.mark.parametrize("module", ["`src/x.py`", "src/`x`.py", "``src/x.py``"])
def test_plan_001_module_with_backticks_reads_back_equal_or_is_refused(
    tmp_path: Path, module: str
) -> None:
    """EX-022, review of M8: the block writes the module in backticks, and reading removes them.

    A module that has backticks itself would read back as another module. `add_milestone` either
    keeps the round trip (the milestone reads back equal) or refuses it with `ValueError` and
    leaves the plan as it was. It never writes a milestone that reads back different.
    """
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    before = plan_text(tmp_path)
    milestone = replace(REFUND, module=module)

    try:
        add_milestone(tmp_path, milestone)
    except ValueError:
        assert plan_text(tmp_path) == before
        assert milestones(tmp_path) == [PAY]
    else:
        assert milestones(tmp_path) == [PAY, milestone]


@pytest.mark.parametrize(
    "milestone",
    [
        replace(REFUND, title=" Pay "),
        replace(REFUND, build=("",)),
        replace(REFUND, requirements=("pay-001",)),
        replace(REFUND, requirements=("EX-002",)),
        replace(REFUND, requirements=("DEC-002",)),
        replace(REFUND, depends_on=("PAY-001 and more",)),
        replace(REFUND, stays=" x "),
    ],
    ids=[
        "title with spaces at the ends",
        "empty build step",
        "requirement in lower case",
        "example as a requirement",
        "decision as a requirement",
        "dependency that is more than one ID",
        "reason with spaces at the ends",
    ],
)
def test_plan_001_milestone_that_reads_back_different_is_refused(
    tmp_path: Path, milestone: Milestone
) -> None:
    """EX-022, DEC-035: `add_milestone` reads its new lines back before it writes the plan.

    Each of these milestones would read back as another milestone: the spaces cut, the step or
    the ID dropped, or an example read as an example and not as a requirement. `add_milestone`
    refuses it with `ValueError` and leaves the plan as it was.
    """
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    before = plan_text(tmp_path)

    try:
        add_milestone(tmp_path, milestone)
    except ValueError as error:
        refusal = str(error) or "a ValueError with no message"
    else:
        refusal = "none"

    assert refusal != "none", "add_milestone wrote a milestone that reads back different"
    assert refusal != "a ValueError with no message"
    assert plan_text(tmp_path) == before
    assert milestones(tmp_path) == [PAY]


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


# --- the parts of `add_milestone` and its neighbors that DEC-030 decides --------------------------

COUNTER = "**Next milestone number: M{}**"


def plan_text(root: Path) -> str:
    """Give the text of docs/plan.md below root."""
    return (root / "docs" / "plan.md").read_text(encoding="utf-8")


def block_lines(root: Path, number: int) -> list[str]:
    """Give the lines of the block of milestone number, from its heading to the next heading."""
    lines = plan_text(root).splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(f"### M{number} ")]
    assert len(starts) == 1, (number, lines)
    end = next(
        (i for i in range(starts[0] + 1, len(lines)) if lines[i].startswith("#")), len(lines)
    )
    return lines[starts[0] : end]


def entry(lines: list[str], name: str) -> list[str]:
    """Give the lines of the block that start with the entry `- **<name>:**`."""
    return [line for line in lines if line.startswith(f"- **{name}:**")]


def test_dec_030_row_has_the_title_and_the_status(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    reason = "The gate failed two times."
    add_milestone(tmp_path, PAY)
    add_milestone(tmp_path, replace(REFUND, stays=reason))

    rows = table(tmp_path, "plan", "Milestones at a glance")
    assert [(row["Milestone"], row["Description"]) for row in rows] == [
        ("**M1** Pay", "Pay"),
        ("**M2** Refund a payment", "Refund a payment"),
    ]
    assert glance(tmp_path) == [
        ("sonnet", "medium", "no", "open"),
        ("opus", "high", "yes", "stays"),
    ]
    assert milestones(tmp_path) == [PAY, replace(REFUND, stays=reason)]


def names_in_order(line: str, names: tuple[str, ...]) -> bool:
    """Tell if each name is in the line, in this order."""
    positions = [line.find(name) for name in names]
    return -1 not in positions and positions == sorted(positions)


def test_dec_030_refs_have_the_requirements_then_the_examples(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    add_milestone(tmp_path, replace(TAX, id=2, requirements=(), examples=()))

    refs = entry(block_lines(tmp_path, 1), "Refs")
    assert len(refs) == 1, refs
    assert names_in_order(refs[0], ("PAY-001", "PAY-002", "EX-001", "EX-002")), refs
    # With no ID: `none`.
    assert entry(block_lines(tmp_path, 2), "Refs") == ["- **Refs:** none"]


def test_dec_030_block_has_the_entries_of_section_3_3(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    for milestone in (PAY, REFUND, FIX):
        add_milestone(tmp_path, milestone)

    pay = block_lines(tmp_path, 1)
    # The module in backticks, and `none` with no dependency.
    assert entry(pay, "Module") == ["- **Module:** `src/pay.py`"]
    assert entry(pay, "Depends on") == ["- **Depends on:** none"]
    depends = entry(block_lines(tmp_path, 2), "Depends on")
    assert len(depends) == 1, depends
    assert names_in_order(depends[0], ("PAY-001", "TAX-001")), depends
    # Fixes and Stays only when they have a value.
    assert entry(pay, "Fixes") == [], pay
    assert entry(pay, "Stays") == [], pay
    fixes = entry(block_lines(tmp_path, 3), "Fixes")
    assert len(fixes) == 1, fixes
    assert names_in_order(fixes[0], ("M1", "M2")), fixes


def test_dec_030_steps_are_one_line_or_one_nested_item_each(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    add_milestone(tmp_path, REFUND)

    # One step: on the line of the entry.
    assert entry(block_lines(tmp_path, 2), "Build") == ["- **Build:** Add `refund`."]
    # Two steps: one nested item for each, below the entry.
    for number, name, steps in ((1, "Build", PAY.build), (2, "Human test", REFUND.human_test)):
        lines = block_lines(tmp_path, number)
        assert entry(lines, name) == [f"- **{name}:**"], lines
        items = [f"- {step}" for step in steps]
        nested = [line.strip() for line in lines if line[:1] == " " and line.strip() in items]
        assert nested == items, lines


def test_dec_030_number_0_gets_the_next_free_number(tmp_path: Path) -> None:
    # With the counter of the plan: it gives the number, and it goes up above each number.
    plan = EMPTY_PLAN.replace(
        "## Milestones at a glance", COUNTER.format(5) + "\n\n## Milestones at a glance", 1
    )
    write_document(tmp_path, "plan", plan)
    assert add_milestone(tmp_path, replace(PAY, id=0)) == 5
    assert COUNTER.format(6) in plan_text(tmp_path)
    assert add_milestone(tmp_path, replace(TAX, id=9)) == 9
    assert COUNTER.format(10) in plan_text(tmp_path)
    assert add_milestone(tmp_path, replace(REFUND, id=0)) == 10
    # A number below the counter does not lower it.
    assert add_milestone(tmp_path, replace(FIX, id=2)) == 2
    text = plan_text(tmp_path)
    assert COUNTER.format(11) in text
    assert text.count("Next milestone number") == 1
    assert [m.id for m in milestones(tmp_path)] == [5, 9, 10, 2]
    assert milestones(tmp_path)[0] == replace(PAY, id=5)


def test_dec_030_number_0_with_no_counter_follows_the_last_block(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    add_milestone(tmp_path, replace(REFUND, id=7))

    assert add_milestone(tmp_path, replace(TAX, id=0)) == 8
    assert [m.id for m in milestones(tmp_path)] == [1, 7, 8]


def test_dec_030_a_number_that_the_plan_has_is_refused(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    before = plan_text(tmp_path)

    with pytest.raises(ValueError, match=r".+"):
        add_milestone(tmp_path, replace(TAX, id=1))

    assert plan_text(tmp_path) == before


@pytest.mark.parametrize("line_end", ["\n", "\r", "\r\n"], ids=["LF", "CR", "CRLF"])
@pytest.mark.parametrize("field", ["title", "module", "build", "human_test", "stays"])
def test_dec_030_a_text_with_a_line_end_is_refused(
    tmp_path: Path, field: str, line_end: str
) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    text = f"one{line_end}two"
    milestones_by_field = {
        "title": replace(PAY, title=text),
        "module": replace(PAY, module=text),
        "build": replace(PAY, build=(text,)),
        "human_test": replace(PAY, human_test=(text,)),
        "stays": replace(PAY, stays=text),
    }
    milestone = milestones_by_field[field]

    with pytest.raises(ValueError, match=r".+"):
        add_milestone(tmp_path, milestone)

    assert plan_text(tmp_path) == EMPTY_PLAN


@pytest.mark.parametrize(
    "plan",
    [
        "# Plan\n\n## Milestones\n",
        EMPTY_PLAN.removesuffix("## Milestones\n"),
    ],
    ids=["no table Milestones at a glance", "no heading Milestones"],
)
def test_dec_030_a_plan_with_no_table_or_no_section_is_refused(tmp_path: Path, plan: str) -> None:
    assert plan != EMPTY_PLAN
    write_document(tmp_path, "plan", plan)

    with pytest.raises(ValueError, match=r".+"):
        add_milestone(tmp_path, PAY)


def test_dec_030_block_goes_to_the_end_of_the_section_milestones(tmp_path: Path) -> None:
    plan = EMPTY_PLAN + "\nNone planned.\n\n## Notes\n\nKeep this note.\n"
    write_document(tmp_path, "plan", plan)

    add_milestone(tmp_path, PAY)
    add_milestone(tmp_path, REFUND)

    text = plan_text(tmp_path)
    assert "None planned." not in text
    assert text.endswith("## Notes\n\nKeep this note.\n"), text
    assert text.index("### M1 ") < text.index("### M2 ") < text.index("## Notes")
    assert milestones(tmp_path) == [PAY, REFUND]


def test_dec_030_milestones_reads_the_row_and_skips_a_decision_of_the_refs(
    tmp_path: Path,
) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    set_cell(tmp_path, "plan", "Milestones at a glance", "**M1** Pay", "Model", "opus")
    set_cell(tmp_path, "plan", "Milestones at a glance", "**M1** Pay", "Effort", "high")
    path = tmp_path / "docs" / "plan.md"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    refs = [i for i, line in enumerate(lines) if line.startswith("- **Refs:**")]
    assert len(refs) == 1, lines
    lines[refs[0]] = lines[refs[0]].rstrip("\n") + ", DEC-004\n"
    path.write_text("".join(lines), encoding="utf-8")

    assert milestones(tmp_path) == [replace(PAY, model="opus", effort="high")]


def wrap_entries(text: str, name: str) -> str:
    """Break each `- **<name>:**` line with two or more IDs after its first comma.

    The rest goes to the next line with no indent, as a writer who wraps a long line does.
    """
    start = f"- **{name}:** "
    lines = []
    for line in text.split("\n"):
        if line.startswith(start) and ", " in line:
            head, rest = line.split(", ", 1)
            lines.extend([head + ",", rest])
        else:
            lines.append(line)
    return "\n".join(lines)


def test_plan_003_milestones_reads_an_unindented_continuation_line(tmp_path: Path) -> None:
    """Review of M8 (EX-024): a line with no indent continues the entry above it.

    It is not blank, it is not a new `- **X:**` entry, and the line before it is not blank. The
    IDs on it belong to the Refs or the Depends on. After a blank line, a line with no indent
    ends the entry.
    """
    write_document(tmp_path, "plan", EMPTY_PLAN)
    for milestone in (PAY, REFUND, FIX):
        add_milestone(tmp_path, milestone)
    path = tmp_path / "docs" / "plan.md"
    text = wrap_entries(wrap_entries(plan_text(tmp_path), "Refs"), "Depends on")
    # The case of the finding: an ID of the requirements, and one of the dependencies, wrapped.
    assert "- **Refs:** PAY-001,\nPAY-002" in text, text
    assert "- **Depends on:** PAY-001,\nTAX-001" in text, text
    # A paragraph after a blank line, at the end of the block of M1, is not a part of an entry.
    text = text.replace("\n### M2 ", "\n\nA note on TAX-009 and EX-009.\n\n### M2 ", 1)
    assert "A note on TAX-009" in text, text
    path.write_text(text, encoding="utf-8")

    assert milestones(tmp_path) == [PAY, REFUND, FIX]


def test_dec_030_remove_and_keep_refuse_a_number_with_no_block(tmp_path: Path) -> None:
    write_document(tmp_path, "plan", EMPTY_PLAN)
    add_milestone(tmp_path, PAY)
    before = plan_text(tmp_path)

    with pytest.raises(ValueError, match=r".+"):
        remove_milestone(tmp_path, 2)
    with pytest.raises(ValueError, match=r".+"):
        keep_milestone(tmp_path, 2, "The gate failed two times.")
    # An empty reason is refused too, also for a milestone that the plan has.
    with pytest.raises(ValueError, match=r".+"):
        keep_milestone(tmp_path, 1, "")

    assert plan_text(tmp_path) == before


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
