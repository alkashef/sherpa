r"""Convert the documents of a project of the old workflow into the formats of the release.

The old workflow is the Sherpa of the releases of OLD_WORKFLOW (SUPD-005, DEC-181). Each function
takes the text of a document and the filled template of the release, with LF line ends, and returns
the new text. It reads and writes no file, and it uses no AI:

- The spec loses its line `Status:`, the IDs of its scenarios and the column `Scenarios`, and gets
  the section `Launch checklist`. Each other line stays.
- The design keeps each line, and gets each heading of the template that it does not have.
- The plan is the template, with the next milestone number of the old plan.

`lost_requirements` then compares the old spec with the new one. The caller stops when it gives an
ID, so no text of a requirement can change without a message.

The caller puts the package `sherpa` of the release on the path of Python first (DEC-182).
"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import zip_longest

from sherpa.documents import BAR, COUNTER, DASHES, FENCE, HEADING, cells, section

OLD_WORKFLOW: tuple[str, ...] = ("2026.12.02", "2026.12.03")
STATUS = "Status:"
SCENARIO_PREFIX = "SCN"  # the start of the ID of a scenario of the old workflow
SCENARIO_HEADING = re.compile(rf"^(###\s+){SCENARIO_PREFIX}-\d+:\s*(?=\S)")
SCENARIOS = "Scenarios"  # the column that leaves
FUNCTIONAL = "Functional requirements"
CHECKLIST = "Launch checklist"
APPROVAL = "Review and approval"
VERSION_LEVEL = 2  # the level of the first heading below the title of a document
TABLE_TOP = 2  # the header of a table and the line below it
# The ID of a requirement or of an example. The old workflow took one digit or more.
ROW_ID = re.compile(r"^\W*([A-Z][A-Z0-9-]*-\d+)\W*$")
TITLE = re.compile(rf"^#\s+(?:Spec|Design|Plan)\s+[{DASHES}]\s+(.+?)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Heading:
    """A heading of a document: the index of its line, its level, and its title with no number."""

    index: int
    level: int
    title: str  # in lower case


def _headings(lines: list[str]) -> list[Heading]:
    """Return each heading. A line in a code block is no heading."""
    found: list[Heading] = []
    in_code = False
    for index, line in enumerate(lines):
        in_code ^= line.lstrip().startswith(FENCE)
        match = None if in_code else HEADING.match(line)
        if match:
            found.append(Heading(index, len(match[1]), match[2].lower()))
    return found


def _tables(lines: list[str], indexes: Iterable[int]) -> list[list[int]]:
    """Return the indexes of the lines of each table. The first one is the header."""
    found: list[list[int]] = []
    in_code = in_table = False
    for index in indexes:
        text = lines[index].lstrip()
        in_code ^= text.startswith(FENCE)
        is_row = text.startswith("|") and not in_code
        if is_row and not in_table:
            found.append([])
        if is_row:
            found[-1].append(index)
        in_table = is_row
    return found


def project_name(document: str, default: str) -> str:
    """Return the name of the project in the first heading of a document, else the default."""
    lines = document.removeprefix("\ufeff").split("\n")
    first = next((line for line in lines if line.startswith("# ")), "")
    match = TITLE.match(first)
    return match[1] if match else default


# The spec.


def _without_status(lines: list[str]) -> list[str]:
    """Remove the line `Status:` that is above the first section, with one blank line."""
    ends = [heading.index for heading in _headings(lines) if heading.level == VERSION_LEVEL]
    top = lines[: ends[0]] if ends else lines
    at = next((i for i, line in enumerate(top) if line.startswith(STATUS)), None)
    if at is None:
        return lines
    # The blank line stays when it is the only one between two paragraphs.
    is_alone = not "".join(lines[at - 1 : at]).strip() and not "".join(lines[at + 1 : at + 2])
    return lines[:at] + lines[at + (2 if is_alone else 1) :]


def _without_scenario_ids(lines: list[str]) -> list[str]:
    """Remove the ID of a scenario from its heading. The name of the scenario stays."""
    places = {heading.index for heading in _headings(lines)}
    return [
        SCENARIO_HEADING.sub(r"\1", line) if index in places else line
        for index, line in enumerate(lines)
    ]


def _without_cell(line: str, column: int, width: int) -> str:
    """Remove one cell of the line of a table with this number of columns.

    Raises:
        ValueError: The line has a text in more cells than the table has columns, so nobody can
            say which cell is the one of the column.
    """
    row = cells(line)
    if any(row[width:]):
        raise ValueError(
            f"the row {row[0]} of {FUNCTIONAL} has more cells than its table has columns. Write "
            r"each bar of a text as `\|`, and commit the change."
        )
    if len(row) <= column:
        return line
    bars = [match.start() for match in BAR.finditer(line)]
    end = [*bars[column + 1 :], len(line)][0]
    return line[: bars[column]] + line[end:]


def _without_scenarios(lines: list[str]) -> list[str]:
    """Remove the column `Scenarios` from each table of the functional requirements."""
    new = list(lines)
    for rows in _tables(lines, section(lines, FUNCTIONAL)):
        header = cells(lines[rows[0]])
        if SCENARIOS in header:
            column = header.index(SCENARIOS)
            for index in rows:
                new[index] = _without_cell(lines[index], column, len(header))
    return new


def _with_checklist(lines: list[str], template: list[str]) -> str:
    """Put the launch checklist of the template before the section of the approval.

    Its heading gets no number, because a section of the old spec can have that number already.
    """
    places = {heading.title: heading.index for heading in reversed(_headings(lines))}
    if CHECKLIST.lower() in places:
        return "\n".join(lines)
    at = places.get(APPROVAL.lower(), len(lines))
    body = section(template, CHECKLIST)
    checklist = [f"## {CHECKLIST}", *template[body.start : body.stop]]
    parts = (lines[:at], checklist, lines[at:])
    texts = ["\n".join(part).strip("\n") for part in parts]
    return "\n\n".join(text for text in texts if text) + "\n"


def convert_spec(old: str, template: str) -> str:
    """Return the spec in the format of the release.

    Args:
        old: The spec of the old workflow.
        template: The spec of the release, with a value for each placeholder.

    Raises:
        ValueError: A row of the functional requirements has too many cells.
    """
    lines = _without_scenario_ids(_without_status(old.split("\n")))
    return _with_checklist(_without_scenarios(lines), template.split("\n"))


def _id_rows(text: str) -> Iterator[tuple[str, tuple[tuple[str, str], ...]]]:
    """Give the ID of each row that has one, with the column and the text of each cell that stays.

    The check compares the cells by the names of their columns. It shares only the reading of the
    tables (`_tables` and `cells`) with the conversion that it checks.
    """
    lines = text.split("\n")
    for rows in _tables(lines, range(len(lines))):
        header = cells(lines[rows[0]])
        for index in rows:
            row = cells(lines[index])
            match = ROW_ID.match(row[0])
            if match:
                pairs = zip_longest(header, row, fillvalue="")
                yield match[1], tuple(pair for pair in pairs if pair[0] != SCENARIOS)


def lost_requirements(old: str, new: str) -> list[str]:
    """Return the ID of each requirement and example of the old spec with no equal row in the new.

    Two rows are equal when each cell has the same text, but for the column that leaves.
    """
    kept = set(_id_rows(new))
    return list(dict.fromkeys(row[0] for row in _id_rows(old) if row not in kept))


# The design.


def _with_empty_tables(lines: list[str]) -> str:
    """Return the lines with no row in a table: only its header and the line below it."""
    rows = {index for table in _tables(lines, range(len(lines))) for index in table[TABLE_TOP:]}
    return "\n".join(line for index, line in enumerate(lines) if index not in rows).strip("\n")


def convert_design(old: str, template: str) -> str:
    """Return the design with each heading of the template that it does not have, at its end.

    Args:
        old: The design of the old workflow. Each of its lines stays.
        template: The design of the release, with a value for each placeholder.
    """
    have = {heading.title for heading in _headings(old.split("\n"))}
    lines = template.split("\n")
    found = _headings(lines)
    ends = [*(heading.index for heading in found[1:]), len(lines)]
    parts = [
        _with_empty_tables(lines[heading.index : end])
        for heading, end in zip(found, ends, strict=True)
        if heading.level > 1 and heading.title not in have
    ]
    return "\n\n".join([old.rstrip("\n"), *parts]) + "\n"


# The plan.


def convert_plan(old: str, template: str) -> str:
    """Return the plan of the release with the next milestone number of the old plan.

    Raises:
        ValueError: The old plan has no such number. A number of the template would then name a
            milestone that the git history already has.
    """
    numbers = [match[2] for match in map(COUNTER.match, old.split("\n")) if match]
    if not numbers:
        raise ValueError(
            "docs/plan.md has no line `**Next milestone number: M<n>**`. Add it and commit it."
        )
    counter = rf"\g<1>{numbers[0]}\g<3>"
    return "\n".join(COUNTER.sub(counter, line) for line in template.split("\n"))
