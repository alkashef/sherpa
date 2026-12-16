"""Read and change the tables of the documents in `docs/` (DOC-001).

A table is the first Markdown table below a heading, up to the next heading of the same level or a
higher level. The number of a heading (`## 2.5 Parts`) is not part of its title, and a line in a
code block is never a heading. A bar after a backslash in a cell is a bar of the value. This module
imports no other module of Sherpa.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Final

HEADING: Final = re.compile(r"^(#{1,6})\s+(?:[\d.]+\s+)?(.*?)\s*$")
FENCE: Final = "```"
BAR: Final = re.compile(r"(?<!\\)\|")
ESCAPED_BAR: Final = "\\|"
EMPTY_ROW: Final = "-: "  # a row with only these characters is the line below the header
CELL_PARTS: Final = 3  # the key of the row, the column and the value
TOOLS_TITLE: Final = "Tools"
TOOLS_COLUMNS: Final = ("Check", "Command", "Files", "Report")
NOT_APPLICABLE: Final = re.compile(r"^not applicable\s*(?::\s*(.*))?$", re.IGNORECASE | re.DOTALL)
# A line with its end. Markdown ends a line only at LF, CR or CRLF (DEC-016), not at each break of
# str.splitlines, such as U+2028, which can be in a value of a cell.
LINE: Final = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z")


@dataclass(frozen=True)
class Found:
    """A table of a document: its column names, and the index of each row line with its cells."""

    header: list[str]
    rows: list[tuple[int, list[str]]]


def path_of(root: Path, document: str) -> Path:
    """Return the path of `docs/<document>.md` below root."""
    return root / "docs" / f"{document}.md"


def cells(line: str) -> list[str]:
    """Return the cells of a table line. A bar after a backslash stays in its cell, as a bar."""
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip().replace(ESCAPED_BAR, "|") for cell in BAR.split(inner)]


def section(lines: list[str], title: str) -> range:
    """Return the indexes of the lines below the first heading with this title.

    The range ends at the next heading of the same level or a higher level. No such heading gives
    an empty range.
    """
    start, level, in_code = 0, 0, False
    for index, line in enumerate(lines):
        in_code ^= line.lstrip().startswith(FENCE)
        match = None if in_code else HEADING.match(line)
        if level and match and len(match[1]) <= level:
            return range(start, index)
        if not level and match and match[2].lower() == title.lower():
            start, level = index + 1, len(match[1])
    return range(start, len(lines)) if level else range(0)


def find(lines: list[str], title: str) -> Found:
    """Return the first table below the heading with this title.

    A row with no text (only spaces, `-` and `:`) is left out, and each row has one cell for each
    column.
    """
    header: list[str] = []
    rows: list[tuple[int, list[str]]] = []
    for index in section(lines, title):
        if not lines[index].lstrip().startswith("|"):
            if header:
                break
            continue
        row = cells(lines[index])
        if not header:
            header = row
        elif "".join(row).strip(EMPTY_ROW):
            rows.append((index, (row + [""] * len(header))[: len(header)]))
    return Found(header, rows)


def table(root: Path, document: str, title: str) -> list[dict[str, str]]:
    """Return the rows below the heading `title` of `docs/<document>.md`, by column name.

    A missing document or heading, or a heading with no table, gives no row.
    """
    path = path_of(root, document)
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8-sig")  # each line end is LF now
    found = find(text.split("\n"), title)
    return [dict(zip(found.header, row, strict=True)) for _, row in found.rows]


@dataclass(frozen=True)
class Tool:
    """The tool of one check, from one row of the Tools table (section 3.1 of the design)."""

    check: str
    command: str
    files: tuple[str, ...]
    report: str
    reason: str


def names_in(cell: str) -> tuple[str, ...]:
    """Return the items of a cell that a comma separates, with the spaces cut and no empty item."""
    return tuple(item for item in (part.strip() for part in cell.split(",")) if item)


def tool_of(check: str, row: dict[str, str]) -> Tool:
    """Return the tool of one check from its row. `not applicable: <reason>` has no command."""
    command = row.get("Command", "").strip()
    not_applicable = NOT_APPLICABLE.match(command)
    reason = (not_applicable[1] or "").strip() if not_applicable else ""
    if not command or (not_applicable and not_applicable[1] is not None and not reason):
        raise ValueError(f"The check {check} has no command and no reason in the Tools table.")
    return Tool(
        check=check,
        command="" if not_applicable else command,
        files=names_in(row.get("Files", "")),
        report=row.get("Report", "").strip(),
        reason=reason,
    )


def tools(root: Path) -> dict[str, Tool]:
    """Return one tool for each check of the Tools table of `docs/design.md` (TOOL-001, DEC-017).

    A row that names two checks (`lint, complexity`) gives each of them the same command. A project
    with no such table, or with no row in it, has no tool.

    Raises:
        ValueError: If one check is named twice, as it would have two commands. Also if the table
            lacks one of the columns Check, Command, Files and Report, if a row has no check name,
            or if a check has neither a command nor a reason (DEC-019).
    """
    found: dict[str, Tool] = {}
    for row in table(root, "design", TOOLS_TITLE):
        missing = [column for column in TOOLS_COLUMNS if column not in row]
        if missing:
            raise ValueError(f"The Tools table has no column {', '.join(missing)}.")
        checks = names_in(row["Check"])
        if not checks:
            raise ValueError("A row of the Tools table has no check name.")
        for check in checks:
            if check in found:
                raise ValueError(f"The Tools table names the check {check} more than once.")
            found[check] = tool_of(check, row)
    return found


def with_cell(line: str, index: int, value: str) -> str:
    """Return the table line with a new value in the cell at the index, and each other character.

    The value gets one space on each side, and each `|` in it gets a backslash.
    """
    end = line.rstrip()
    if not end.endswith("|") or end.endswith(ESCAPED_BAR):
        line = end + " |"  # a row with no bar at its end
    bars = [match.start() for match in BAR.finditer(line)]
    while len(bars) < index + 2:  # a row with fewer cells than the header
        line += "  |"
        bars.append(len(line) - 1)
    text = value.replace("|", ESCAPED_BAR)
    return f"{line[: bars[index] + 1]} {text} {line[bars[index + 1] :]}"


def set_cell(root: Path, document: str, title: str, *cell: str) -> None:
    """Change one cell of a table of `docs/<document>.md`. Each other character stays.

    Args:
        root: The folder of the project.
        document: The name of the document, such as `design`.
        title: The heading of the table, without its number.
        *cell: The key (the first cell of the row), the column and the new value.

    Raises:
        TypeError: If cell is not three texts.
        ValueError: If the value has a line end, or the table, the row or the column is missing.
    """
    if len(cell) != CELL_PARTS:
        raise TypeError("set_cell needs the key of the row, the column and the value.")
    key, column, value = cell
    if "\n" in value or "\r" in value:
        raise ValueError("A value of a cell cannot have a line end.")
    path = path_of(root, document)
    lines = LINE.findall(path.read_bytes().decode("utf-8"))  # keeps each line end
    found = find([line.rstrip("\r\n").lstrip("﻿") for line in lines], title)
    line, index = place(found, key, column, f"The table {title} of {path.name}")
    text = lines[line].rstrip("\r\n")
    lines[line] = with_cell(text, index, value) + lines[line][len(text) :]
    path.write_bytes("".join(lines).encode("utf-8"))


def place(found: Found, key: str, column: str, name: str) -> tuple[int, int]:
    """Return the index of the line of the row with this key, and the index of the column.

    Raises:
        ValueError: If the table has no such column or no such row.
    """
    if column not in found.header:
        raise ValueError(f"{name} has no column {column}.")
    line = next((number for number, row in found.rows if row[0] == key), None)
    if line is None:
        raise ValueError(f"{name} has no row {key}.")
    return line, found.header.index(column)
