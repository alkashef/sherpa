"""Tests of sherpa/documents.py: the tables of the documents (DOC-001, EX-003)."""

from pathlib import Path

from sherpa.documents import set_cell, table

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


def write_document(root: Path, name: str, text: str) -> Path:
    """Write docs/<name>.md below root, with LF line ends, and give its path."""
    path = root / "docs" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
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
    """One cell of one row of one table changes, and each other character of the file stays.

    A second case: a value with a `|` stays one cell, and the table gives the value back.
    """
    path = write_document(tmp_path, "design", DECISIONS)

    set_cell(tmp_path, "design", "Decisions", "DEC-002", "Status", "Superseded")

    old_row = "| DEC-002 | Proposed | Two | Point 2 |"
    new_row = "| DEC-002 | Superseded | Two | Point 2 |"
    assert path.is_file()
    changed = DECISIONS.replace(old_row, new_row, 1)
    assert path.read_text(encoding="utf-8") == changed

    before = table(tmp_path, "design", "Decisions")
    set_cell(tmp_path, "design", "Decisions", "DEC-003", "Decision", "x | y")

    assert table(tmp_path, "design", "Decisions") == [
        *before[:2],
        {**before[2], "Decision": "x | y"},
    ]
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(changed.splitlines())
    assert [line for line in lines if "DEC-003" not in line] == [
        line for line in changed.splitlines() if "DEC-003" not in line
    ]
