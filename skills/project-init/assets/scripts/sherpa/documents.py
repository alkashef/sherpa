"""Read and change the tables of the documents in `docs/` (DOC-001), and the milestones of the plan.

A table is the first Markdown table below a heading, up to the next heading of the same level or a
higher level. The number of a heading (`## 2.5 Parts`) is not part of its title, and a line in a
code block is never a heading. A bar after a backslash in a cell is a bar of the value. This module
imports no other module of Sherpa.

A milestone of the plan (PLAN-001) is a row of the table Milestones at a glance and a block below
the heading Milestones, in the form of section 3.3 of the design of Sherpa:

    ### M<n> — <title>

    - **Refs:** <requirement IDs and EX-NNN>
    - **Module:** <the module>
    - **Depends on:** <requirement IDs, or none>
    - **Build:** <one step, or one nested item for each step>
    - **Human test:** <the same form>
    - **Fixes:** <M-numbers>
    - **Stays:** <the reason>

An approval of the spec or the design (APPR-001, DEC-006, DEC-037, DEC-038) is a row of
`docs/approvals.json`: the SHA-256 of the document, and its text for the diff of a later change.
Only the dashboard calls `approve`.
"""

import difflib
import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Final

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
APPROVALS: Final = "docs/approvals.json"
APPROVABLE: Final = ("spec", "design")  # the design also approves the spec (APPR-002)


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


@dataclass(frozen=True)
class Milestone:
    """One milestone of the plan: its row in the table and its block (PLAN-001).

    `stays` is the reason why the run kept the milestone in the plan, or "" when it is open.
    """

    id: int
    title: str
    model: str
    effort: str
    requirements: tuple[str, ...]
    examples: tuple[str, ...]
    module: str
    depends_on: tuple[str, ...]
    build: tuple[str, ...]
    human_test: tuple[str, ...]
    fixes: tuple[int, ...]
    stays: str


@dataclass(frozen=True)
class Block:
    """The place of the block of one milestone: from its heading up to the next heading."""

    number: int
    title: str
    start: int
    end: int


@dataclass(frozen=True)
class Plan:
    """The lines of `docs/plan.md` with no line end, and the form that writes them back."""

    path: Path
    lines: list[str]
    newline: str
    bom: str


PLAN: Final = "plan"
GLANCE: Final = "Milestones at a glance"
BLOCKS_TITLE: Final = "Milestones"
STATUS: Final = "Status"
OPEN: Final = "open"
STAYS: Final = "stays"
NONE_PLANNED: Final = "None planned."
BOM: Final = "﻿"
BLOCK_LEVEL: Final = 3  # a block ends at the next heading of this level or a higher level
LINE_END: Final = re.compile(r"\r\n|\r|\n")
DASHES: Final = "-" + chr(0x2013) + chr(0x2014)  # a hyphen, an en dash and an em dash
BLOCK_HEADING: Final = re.compile(rf"^###\s+M(\d+)\b(?:\s+[{DASHES}]\s*(.*?))?\s*$")
NUMBER: Final = re.compile(r"\bM(\d+)\b")
ENTRY: Final = re.compile(r"^- \*\*(.+?):\*\*(.*)$")
STEP: Final = re.compile(r"^\s+[-*]\s+(.*)$")
# A line with no indent that starts a list item, a heading, a quote or a code block: in Markdown,
# it does not continue the text above it.
INTERRUPT: Final = re.compile(r"^(?:[-*+](?:\s|$)|\d{1,9}[.)](?:\s|$)|#{1,6}(?:\s|$)|>|```|~~~)")
ANY_ID: Final = re.compile(r"\b[A-Z][A-Z0-9]*-\d{3,}\b")
COUNTER: Final = re.compile(r"^(\*\*Next milestone number: M)(\d+)(\*\*\s*)$")
NOT_REQUIREMENTS: Final = ("EX", "DEC")  # the prefixes of an example and of a decision


def read_plan(root: Path) -> Plan:
    """Return the lines of `docs/plan.md` below root. A line ends at LF, CR or CRLF (DEC-016)."""
    path = path_of(root, PLAN)
    text = path.read_bytes().decode("utf-8")
    bom = BOM if text.startswith(BOM) else ""
    text = text.removeprefix(BOM)
    lines = LINE_END.split(text)
    if lines[-1] == "":
        lines.pop()
    return Plan(path, lines, "\r\n" if "\r\n" in text else "\n", bom)


def write_plan(plan: Plan) -> None:
    """Write the lines of the plan back, with no blank line at the end of the file."""
    lines = list(plan.lines)
    while lines and not lines[-1].strip():
        lines.pop()
    text = plan.bom + plan.newline.join(lines) + plan.newline
    plan.path.write_bytes(text.encode("utf-8"))


def heading_lines(lines: list[str]) -> list[int]:
    """Return the index of each heading of level 1 to 3. A line in a code block is no heading."""
    found: list[int] = []
    in_code = False
    for index, line in enumerate(lines):
        in_code ^= line.lstrip().startswith(FENCE)
        match = None if in_code else HEADING.match(line)
        if match and len(match[1]) <= BLOCK_LEVEL:
            found.append(index)
    return found


def blocks_of(lines: list[str]) -> list[Block]:
    """Return the block of each milestone of the plan, in the order of the file."""
    starts = heading_lines(lines)
    found: list[Block] = []
    for start, end in zip(starts, [*starts[1:], len(lines)], strict=True):
        match = BLOCK_HEADING.match(lines[start])
        if match:
            found.append(Block(int(match[1]), (match[2] or "").strip(), start, end))
    return found


def block_numbered(lines: list[str], number: int) -> Block:
    """Return the block of the milestone with this number.

    Raises:
        ValueError: If the plan has no such block.
    """
    block = next((block for block in blocks_of(lines) if block.number == number), None)
    if block is None:
        raise ValueError(f"The plan has no milestone M{number}.")
    return block


def glance_rows(lines: list[str]) -> dict[int, tuple[int, dict[str, str]]]:
    """Return the index of the line and the cells of each row of the plan table, by number."""
    found = find(lines, GLANCE)
    rows: dict[int, tuple[int, dict[str, str]]] = {}
    for index, row in found.rows:
        number = NUMBER.search(row[0])
        if number:
            rows.setdefault(int(number[1]), (index, dict(zip(found.header, row, strict=True))))
    return rows


def add_text(texts: list[str], line: str) -> list[str] | None:
    """Add a nested item or a next line to the texts of an entry. None: the entry ended."""
    if not line.strip():
        return texts
    if not line[:1].isspace():
        return None
    step = STEP.match(line)
    if step or not texts:
        texts.append((step[1] if step else line).strip())
    else:
        texts[-1] = f"{texts[-1]} {line.strip()}"
    return texts


def continues(line: str, previous: str) -> bool:
    """Tell if a line with no indent continues the entry text on the line above it.

    As in Markdown, the line continues the text when it is not blank, the line above it is not
    blank, and it does not start a list item, a heading, a quote or a code block.
    """
    return bool(line.strip() and previous.strip()) and not INTERRUPT.match(line)


def entries(lines: list[str]) -> dict[str, list[str]]:
    """Return the texts of each `- **<label>:**` entry: its own text, then each nested item.

    A line with no indent right below the text of an entry continues it (`continues`).
    """
    found: dict[str, list[str]] = {}
    texts: list[str] | None = None
    previous = ""
    for line in lines:
        entry = ENTRY.match(line)
        if entry:
            texts = found.setdefault(entry[1].strip(), [])
            texts.extend([entry[2].strip()] if entry[2].strip() else [])
        elif texts is not None and not line[:1].isspace() and continues(line, previous):
            texts[-1:] = [" ".join([*texts[-1:], line.strip()])]
        elif texts is not None:
            texts = add_text(texts, line)
        previous = line
    return found


def ids_in(texts: list[str]) -> tuple[str, ...]:
    """Return each ID (such as PAY-001 or EX-002) that the texts name, in order, one time each."""
    return tuple(dict.fromkeys(ANY_ID.findall(" ".join(texts))))


def plain(text: str) -> str:
    """Return the text without the backticks around it, as `src/pay.py` gives src/pay.py."""
    inner = text.strip()
    if len(inner) > 1 and inner[0] == inner[-1] == "`" and "`" not in inner[1:-1]:
        return inner[1:-1]
    return inner


def milestone_of(lines: list[str], block: Block, row: dict[str, str]) -> Milestone:
    """Return the milestone of one block, with the model and the effort of its row."""
    found = entries(lines[block.start + 1 : block.end])
    refs = ids_in(found.get("Refs", []))
    return Milestone(
        id=block.number,
        title=block.title,
        model=row.get("Model", ""),
        effort=row.get("Effort", ""),
        requirements=tuple(ref for ref in refs if ref.split("-")[0] not in NOT_REQUIREMENTS),
        examples=tuple(ref for ref in refs if ref.split("-")[0] == NOT_REQUIREMENTS[0]),
        module=plain(" ".join(found.get("Module", []))),
        depends_on=ids_in(found.get("Depends on", [])),
        build=tuple(found.get("Build", [])),
        human_test=tuple(found.get("Human test", [])),
        fixes=tuple(int(number) for number in NUMBER.findall(" ".join(found.get("Fixes", [])))),
        stays=" ".join(found.get("Stays", [])),
    )


def milestones(root: Path) -> list[Milestone]:
    """Return each milestone of `docs/plan.md`, in the order of the file (PLAN-001).

    A missing plan, or a plan with no block, gives no milestone. A block with no row in the table
    has no model and no effort.
    """
    if not path_of(root, PLAN).is_file():
        return []
    lines = read_plan(root).lines
    rows = glance_rows(lines)
    return [
        milestone_of(lines, block, rows.get(block.number, (0, {}))[1]) for block in blocks_of(lines)
    ]


def entry_lines(label: str, texts: Sequence[str]) -> list[str]:
    """Return the lines of one entry: no line with no text, one text in its line, else items."""
    if not texts:
        return []
    if len(texts) == 1:
        return [f"- **{label}:** {texts[0]}"]
    return [f"- **{label}:**", *(f"  - {text}" for text in texts)]


def _module_text(module: str) -> str:
    """Return the module as the block writes it: in backticks, or as it is if it has a backtick."""
    return f"`{module}`" if module and "`" not in module else module


def block_text(milestone: Milestone) -> list[str]:
    """Return the lines of the block of a milestone (section 3.3 of the design of Sherpa)."""
    refs = ", ".join((*milestone.requirements, *milestone.examples)) or "none"
    lines = [f"### M{milestone.id} — {milestone.title}".rstrip(), "", f"- **Refs:** {refs}"]
    lines.append(f"- **Module:** {_module_text(milestone.module)}".rstrip())
    lines.append(f"- **Depends on:** {', '.join(milestone.depends_on) or 'none'}")
    lines += entry_lines("Build", milestone.build)
    lines += entry_lines("Human test", milestone.human_test)
    fixes = ", ".join(f"M{number}" for number in milestone.fixes)
    return (
        lines
        + entry_lines("Fixes", [fixes] if fixes else [])
        + entry_lines("Stays", [milestone.stays] if milestone.stays else [])
    )


def row_text(milestone: Milestone) -> str:
    """Return the row of a milestone in the table Milestones at a glance."""
    values = (
        f"**M{milestone.id}** {milestone.title}",
        milestone.title,
        milestone.model,
        milestone.effort,
        "yes" if milestone.human_test else "no",
        STAYS if milestone.stays else OPEN,
    )
    return "| " + " | ".join(value.replace("|", ESCAPED_BAR) for value in values) + " |"


def check_texts(milestone: Milestone) -> None:
    """Refuse a milestone that its block cannot hold, as it would read back as another milestone.

    Raises:
        ValueError: If a text has a line end, or if the module reads back as another module, as
            `` `src/x.py` `` reads back as `src/x.py` (DEC-033).
    """
    texts = (milestone.title, milestone.model, milestone.effort, milestone.module, milestone.stays)
    lists = (milestone.requirements, milestone.examples, milestone.depends_on)
    every = [*texts, *(text for part in lists for text in part)]
    if any(LINE_END.search(text) for text in [*every, *milestone.build, *milestone.human_test]):
        raise ValueError("A text of a milestone cannot have a line end.")
    if plain(_module_text(milestone.module)) != milestone.module:
        raise ValueError(f"The module {milestone.module!r} would read back as another module.")


def table_end(lines: list[str]) -> int:
    """Return the index after the last line of the table Milestones at a glance.

    Raises:
        ValueError: If the plan has no such table.
    """
    rows = section(lines, GLANCE)
    end = next((index for index in rows if lines[index].lstrip().startswith("|")), None)
    if end is None:
        raise ValueError(f"The plan has no table {GLANCE}.")
    while end < rows.stop and lines[end].lstrip().startswith("|"):
        end += 1
    return end


def insert_block(lines: list[str], block: list[str]) -> None:
    """Put the block at the end of the section Milestones, in place of `None planned.`.

    Raises:
        ValueError: If the plan has no heading Milestones.
    """
    place = section(lines, BLOCKS_TITLE)
    if place.start == 0:  # a heading that is there starts its range below it
        raise ValueError(f"The plan has no heading {BLOCKS_TITLE}.")
    body = [line for line in lines[place.start : place.stop] if line.strip() != NONE_PLANNED]
    while body and not body[-1].strip():
        body.pop()
    after = [""] if place.stop < len(lines) else []
    lines[place.start : place.stop] = [*body, "", *block, *after]


def next_number(lines: list[str], taken: list[int]) -> int:
    """Return the next free number: the counter of the plan, or one more than the last number."""
    counters = [int(match[2]) for match in map(COUNTER.match, lines) if match]
    return max([*counters, *(number + 1 for number in taken), 1])


def count_up(lines: list[str], number: int) -> None:
    """Set the counter `Next milestone number` of the plan above the number, if it is not."""
    for index, line in enumerate(lines):
        match = COUNTER.match(line)
        if match and int(match[2]) <= number:
            lines[index] = f"{match[1]}{number + 1}{match[3]}"


def add_milestone(root: Path, milestone: Milestone) -> int:
    """Add the row and the block of a milestone to `docs/plan.md`, and return its number.

    A milestone with the number 0 gets the next free number. The counter of the plan goes up.

    Raises:
        ValueError: If the plan has the number already, if a text has a line end, if the
            milestone would read back as another milestone (DEC-035), or if the plan has no table
            Milestones at a glance or no heading Milestones.
    """
    check_texts(milestone)
    plan = read_plan(root)
    taken = [block.number for block in blocks_of(plan.lines)]
    number = milestone.id if milestone.id > 0 else next_number(plan.lines, taken)
    if number in taken:
        raise ValueError(f"The plan has the milestone M{number} already.")
    added = replace(milestone, id=number)
    table_end(plan.lines)  # refuse a plan with no table before a change
    insert_block(plan.lines, block_text(added))
    plan.lines.insert(table_end(plan.lines), row_text(added))
    _check_read_back(plan.lines, added)
    count_up(plan.lines, number)
    write_plan(plan)
    return number


def _check_read_back(lines: list[str], added: Milestone) -> None:
    """Refuse a milestone that the new lines of the plan give back as another milestone (DEC-035).

    Raises:
        ValueError: If the block and the row of the milestone read back different, such as a title
            with spaces at its ends, an empty build step, or an example among the requirements.
    """
    row = glance_rows(lines).get(added.id, (0, {}))[1]
    read = milestone_of(lines, block_numbered(lines, added.id), row)
    different = [name for name in vars(added) if getattr(read, name) != getattr(added, name)]
    if different:
        raise ValueError(
            f"The milestone M{added.id} would read back as another milestone: "
            f"{', '.join(different)} would change."
        )


def remove_milestone(root: Path, number: int) -> None:
    """Delete the block and the row of one milestone from `docs/plan.md`. The others stay the same.

    Raises:
        ValueError: If the plan has no block of the milestone.
    """
    plan = read_plan(root)
    block = block_numbered(plan.lines, number)
    row = glance_rows(plan.lines).get(number)
    spans = [(block.start, block.end), *([(row[0], row[0] + 1)] if row else [])]
    for start, end in sorted(spans, reverse=True):
        del plan.lines[start:end]
    write_plan(plan)


def with_stays(lines: list[str], reason: str) -> list[str]:
    """Return the lines of a block with one Stays entry, the reason, after its last line of text."""
    kept: list[str] = []
    inside = False
    previous = ""
    for line in lines:
        entry = ENTRY.match(line)
        part = line[:1].isspace() or continues(line, previous)
        inside = entry[1].strip() == "Stays" if entry else inside and part
        if not inside:
            kept.append(line)
        previous = line
    end = len(kept)
    while end and not kept[end - 1].strip():
        end -= 1
    return [*kept[:end], f"- **Stays:** {reason}", *kept[end:]]


def keep_milestone(root: Path, number: int, reason: str) -> None:
    """Keep a milestone in the plan: the reason goes into its block, and its Status is `stays`.

    Raises:
        ValueError: If the reason is empty or has a line end, or if the plan has no block or no
            row of the milestone.
    """
    if not reason.strip() or LINE_END.search(reason):
        raise ValueError("The reason of a kept milestone is one line of text.")
    plan = read_plan(root)
    block = block_numbered(plan.lines, number)
    row = glance_rows(plan.lines).get(number)
    header = find(plan.lines, GLANCE).header
    if row is None or STATUS not in header:
        raise ValueError(f"The table {GLANCE} has no Status of the milestone M{number}.")
    plan.lines[row[0]] = with_cell(plan.lines[row[0]], header.index(STATUS), STAYS)
    plan.lines[block.start : block.end] = with_stays(
        plan.lines[block.start : block.end], reason.strip()
    )
    write_plan(plan)


def waits_for(milestone: Milestone, staying: Sequence[Milestone]) -> str:
    """Return the first dependency of the milestone that a staying milestone holds, or "".

    PLAN-002: while a requirement stays in the plan, each milestone that depends on it waits.
    """
    held = {
        requirement
        for other in staying
        if other.id != milestone.id
        for requirement in other.requirements
    }
    return next((requirement for requirement in milestone.depends_on if requirement in held), "")


# --- approvals (APPR-001, APPR-002, DEC-006, DEC-037, DEC-038) -----------------------------------


def approvable(document: str) -> str:
    """Return the name of a document that has an approval: `spec` or `design`.

    Raises:
        ValueError: If the document is another one.
    """
    if document not in APPROVABLE:
        raise ValueError(f"Only the spec and the design have an approval, not {document!r}.")
    return document


def normalized_text(root: Path, document: str) -> str:
    """Return the text of `docs/<document>.md` as its hash sees it: UTF-8, each line end as LF."""
    text = path_of(root, document).read_bytes().decode("utf-8-sig")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def digest(text: str) -> str:
    """Return the SHA-256 of a text, as 64 hexadecimal digits."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_approvals(root: Path) -> dict[str, dict[str, Any]]:
    """Return the rows of `docs/approvals.json` by document. A missing or bad file has no row."""
    try:
        data = json.loads((root / APPROVALS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {name: row for name, row in data.items() if isinstance(row, dict)}


def git_run(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Run git in the project, and give its result. The caller reads the exit code."""
    return subprocess.run(
        [shutil.which("git") or "git", *arguments],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def commit_paths(root: Path, paths: Sequence[str], message: str) -> None:
    """Commit these paths and no other. A commit with no change is no error.

    Raises:
        RuntimeError: If git refuses, for example when the folder is no repository or the hook of
            the commit fails. The paths are then not staged, except those that the user had staged
            before the call.
    """
    staged = set(git_run(root, "diff", "--cached", "--name-only", "--", *paths).stdout.split())
    done = git_run(root, "add", "--", *paths)
    if done.returncode == 0:
        if not git_run(root, "status", "--porcelain", "--", *paths).stdout.strip():
            return
        done = git_run(root, "commit", "-m", message, "--", *paths)
    if done.returncode:
        unstaged = [path for path in paths if Path(path).as_posix() not in staged]
        if unstaged:
            git_run(root, "reset", "-q", "--", *unstaged)
        raise RuntimeError(f"git did not commit the approval: {done.stderr}{done.stdout}".strip())


def write_approvals(root: Path, rows: dict[str, dict[str, Any]]) -> None:
    """Write `docs/approvals.json` as UTF-8 with LF line ends, whatever the system."""
    text = json.dumps(rows, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    (root / APPROVALS).write_bytes(text.encode("utf-8"))


def approval_rows(root: Path, names: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Return the new row of each document: the hash and the text that the human approves."""
    rows: dict[str, dict[str, Any]] = {}
    for name in names:
        if not path_of(root, name).is_file():
            raise ValueError(f"docs/{name}.md does not exist, so it has no approval.")
        text = normalized_text(root, name)
        rows[name] = {"sha256": digest(text), "text": text}
    return rows


def _check_shown_hashes(rows: dict[str, dict[str, Any]], shown: dict[str, str | None]) -> None:
    """Raise ValueError if a text differs from the hash that the page showed (DEC-043).

    `shown` maps a document to its shown hash. A hash that is None, or of a document that is not in
    `rows`, is not compared.
    """
    for name, hash_shown in shown.items():
        if name in rows and hash_shown is not None and hash_shown != rows[name]["sha256"]:
            raise ValueError(f"The {name} changed after the page was made.")


def _changed_since_read(root: Path, new_rows: dict[str, dict[str, Any]]) -> bool:
    """Say if a document of `new_rows` has not the hash that its row holds (APPR-001)."""
    try:
        return any(digest(normalized_text(root, n)) != row["sha256"] for n, row in new_rows.items())
    except (OSError, UnicodeDecodeError):
        return True


def _undo_commit(root: Path, head_before: str, paths: Sequence[str]) -> None:
    """Remove the commit that was just made, if there is one, and unstage its paths."""
    if git_run(root, "rev-parse", "-q", "--verify", "HEAD").stdout.strip() == head_before:
        return
    if head_before:
        git_run(root, "reset", "--soft", head_before)
    else:
        git_run(root, "update-ref", "-d", "HEAD")
    git_run(root, "reset", "-q", "--", *paths)


def _commit_checked(
    root: Path, new_rows: dict[str, dict[str, Any]], paths: list[str], message: str
) -> None:
    """Commit the paths if the documents of `new_rows` keep their hashes (APPR-001).

    Raises:
        RuntimeError: If git does not commit, or a document changed. A commit that was made is
            then removed.
    """
    head_before = git_run(root, "rev-parse", "-q", "--verify", "HEAD").stdout.strip()
    if _changed_since_read(root, new_rows):
        raise RuntimeError("A document changed during the approval, so it is not approved.")
    commit_paths(root, paths, message)
    if _changed_since_read(root, new_rows):
        _undo_commit(root, head_before, paths)
        raise RuntimeError("A document changed during the commit, so it is not approved.")


def _write_and_commit(
    root: Path, rows: dict[str, dict[str, Any]], new_rows: dict[str, dict[str, Any]], message: str
) -> None:
    """Write the approvals and commit them with the documents of `new_rows`.

    A commit that fails, or a document that changes before or during it, restores the approvals.
    """
    path = root / APPROVALS
    before = path.read_bytes() if path.is_file() else None
    write_approvals(root, rows)
    try:
        _commit_checked(root, new_rows, [APPROVALS, *(f"docs/{n}.md" for n in new_rows)], message)
    except RuntimeError:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(before)
        raise


def approve(
    root: Path, document: str, *, sha256: str | None = None, spec_sha256: str | None = None
) -> None:
    """Approve the document as it is now, and commit the approval with the document.

    The row has the SHA-256 of the text with LF line ends. The approval of the design also approves
    the text of the spec (APPR-002), and commits both documents. A commit that fails leaves the
    approvals as they were. `sha256` is the hash of the document that the page showed, and
    `spec_sha256` the hash of the spec for the design (DEC-043): the text read here must have them,
    or nothing is written. A hash that is None is not compared.

    Raises:
        ValueError: If the document is not `spec` or `design`, a document to approve is missing, or
            a text changed after the page showed its hash (the message holds `changed`).
        RuntimeError: If git does not commit, or a document changes during the commit (the
            approvals stay as they were, and a commit that was made is removed).
    """
    names = APPROVABLE if approvable(document) == "design" else (document,)
    new_rows = approval_rows(root, names)
    _check_shown_hashes(new_rows, {"spec": spec_sha256, document: sha256})
    _write_and_commit(root, {**read_approvals(root), **new_rows}, new_rows, f"Approve {document}")


def is_approved(root: Path, document: str) -> bool:
    """Say if the hash of the document today is its approved hash (APPR-001).

    A document that was never approved, a missing file or a bad `docs/approvals.json` give False.
    """
    row = read_approvals(root).get(approvable(document))
    if row is None or not path_of(root, document).is_file():
        return False
    try:
        return bool(row.get("sha256") == digest(normalized_text(root, document)))
    except UnicodeDecodeError:
        return False


def change_since_approval(root: Path, document: str) -> str:
    """Return a unified diff from the approved text to the text now, or "" when there is none.

    A document that was never approved has no change to show. A change of the line ends only gives
    "", because the approval does not see it. A document that is not valid UTF-8 gives "".
    """
    row = read_approvals(root).get(approvable(document))
    old = row.get("text") if row else None
    if not isinstance(old, str) or not path_of(root, document).is_file():
        return ""
    try:
        now = normalized_text(root, document)
    except UnicodeDecodeError:
        return ""
    lines = difflib.unified_diff(
        old.split("\n"),
        now.split("\n"),
        f"approved/{document}.md",
        f"docs/{document}.md",
        lineterm="",
    )
    return "\n".join(lines)
