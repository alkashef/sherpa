"""Check the documents: the gaps of the spec, and the consistency of the spec, design and plan.

A requirement ID (AREA-NNN, such as PAY-001, or NFR-NNN) is the first cell of a table row of
docs/spec.md. An acceptance example (EX-NNN) is also a row of docs/spec.md. Its second cell cites
its requirement IDs. Acceptance examples and design decisions (DEC-NNN) are not requirements. A
row with a cell `Withdrawn` is skipped. The gate and the release read the reports of the tests to
know which requirement has a test, so this script lists no state of an ID.

The script has two modes. It only reads files.

- With `--consistency`, it compares docs/spec.md, docs/design.md and docs/plan.md (PLAN-003). It
  prints each problem on its own line, and exits with 1 when it finds one. It checks an ID only in
  the places below, so a text such as "SHA-256" in the design is not an ID. The problems:
  - One of the three files is missing. The other checks then do not run.
  - A heading of level 3 below the heading Milestones of the plan is not `### M<n> - <title>`
    (a hyphen, an en dash or an em dash), so its block is not read. Or a row of the table
    "Milestones at a glance" has no block (DEC-033).
  - The Refs or the Depends on entry of a milestone block names a requirement ID, an acceptance
    example or a design decision that is not a row of the spec or of the design (DEC-034). A
    line with no indent right below the text of an entry is a part of the entry.
  - The first cell of a row of the design's table "Test levels" names a requirement ID that is
    not a row of the spec.
  - The Refs entry of a milestone block names a design decision whose Status is `Proposed`. The
    design is approved only when no decision is `Proposed`, and a milestone builds only from an
    approved design. Only the user confirms a decision.
  - The table "Tools" of the design has a row, and a check of the design of Sherpa (section 3.1)
    is in no row. A table with no row is no problem: a new project has no tool before its plan
    step (DEC-034).
  - A requirement ID of the spec has no test level. The design's table "Test levels" gives the
    level. The first cell of a row names the requirement IDs, and the second cell names `unit`,
    `e2e`, `ui` or `live`. A withdrawn requirement needs no level.
  - The spec names a requirement ID (AREA-NNN, three digits) that no table row of the spec
    defines, such as a requirement written in a list item. No coverage check sees it, so it
    would never get a test (a real run). An ID in a `code` span, and a standard name such as
    SHA-256, do not count.
  - The spec is approved (its hash is in docs/approvals.json, or it has `Status: Approved`) and
    its table "Open questions" has a row. Each stage asks the user for all its input before the
    next one starts, so the spec defers no question (USER-29).

  For these checks, a withdrawn row of the spec is still a row.
- With `--spec`, it reads only docs/spec.md. It prints each gap on its own line, and exits with 1
  when it finds one. The gaps (SPEC-001, SPEC-002, SPEC-003):
  - A functional requirement (an ID that is not an `NFR`) that no acceptance example cites.
  - A part of the ten of the table "Launch checklist" that has no row, or a row with no
    requirement of the spec and no reason. `not applicable` needs its reason.
  - An ID that two rows of the spec have.
  - A row in the table "Open questions", approved or not.

Run:
    python scripts/spec_coverage.py (--consistency | --spec) [--root FOLDER]
"""

import argparse
import logging
import re
import sys
from collections import Counter
from pathlib import Path

from sherpa import documents

logger = logging.getLogger("spec_coverage")

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = Path("docs") / "spec.md"
DESIGN_PATH = Path("docs") / "design.md"
PLAN_PATH = Path("docs") / "plan.md"

# The IDs of docs/spec.md and docs/design.md that are not requirements: acceptance examples and
# design decisions. Every other ID that starts a table row of the spec is one.
EXAMPLE_PREFIX = "EX"
DECISION_PREFIX = "DEC"
OTHER_PREFIXES = (EXAMPLE_PREFIX, DECISION_PREFIX)
REQUIREMENT_SHAPE = re.compile(r"^[A-Z][A-Z0-9]*-\d{3}$")  # AREA-NNN: three digits
STANDARD_NAMES = ("AES", "CVE", "ECMA", "IEC", "ISO", "RFC", "RSA", "SHA", "UTF")
CODE_SPAN = re.compile(r"`[^`\n]*`")
SPEC_ID = documents.ANY_ID
SPEC_ROW = re.compile(rf"^\|\s*({documents.ANY_ID.pattern})\s*\|")
WITHDRAWN = "withdrawn"
PROPOSED = "proposed"
STATUS_CELL = 1  # the cells of a decision row: ID, Status, Decision, Why

# The design's table "Test levels" gives each requirement a test level, in the second cell of a
# row (the design of Sherpa, section 3.2).
TEST_LEVELS = "Test levels"
TEST_LEVEL = re.compile(r"\b(?:unit|e2e|ui|live)\b", re.IGNORECASE)

# The design's table "Tools" names each of these checks in its column Check, when it has a row (the
# design of Sherpa, section 3.1, and DEC-034).
TOOLS = "Tools"
CHECK_COLUMN = "Check"
CHECK_NAMES = (
    *("install", "versions", "test-files", "locked-files", "missing-part", "real-services"),
    *("fix", "lint", "complexity", "format", "types", "boundaries", "duplicates"),
    *("unit", "e2e", "ui", "live", "random", "coverage"),
    *("dependencies", "secrets", "security"),
    *("build", "install-package", "start", "update", "publish"),
)

# The spec's table "Open questions" is in section 8.2. The Status line is near the top of the spec.
OPEN_QUESTIONS = "Open questions"
APPROVED_STATUS = re.compile(r"^Status:\s*`?Approved`?\s*$", re.IGNORECASE)

# The table "Launch checklist" of the spec has one row for each of these ten parts (SPEC-002).
LAUNCH_CHECKLIST = "Launch checklist"
LAUNCH_PARTS = (
    "Capacity and performance",
    "Reliability and failover",
    "Monitoring",
    "Security",
    "External dependencies",
    "Release and rollback",
    "Messages and failures",
    "Input and machine of the user",
    "Operation for years",
    "Data after a crash and an update",
)
NON_FUNCTIONAL_PREFIX = "NFR"  # an NFR needs no acceptance example

# What a named ID must be. Each text ends the message of a consistency problem.
REQUIREMENT_ROW = "a requirement row of docs/spec.md"
EXAMPLE_ROW = "an acceptance example row of docs/spec.md"
DECISION_ROW = "a decision row of docs/design.md"

EXIT_OK = 0
EXIT_INCONSISTENT = 1


def read_lines(path: Path) -> list[str]:
    """Return the lines of a UTF-8 file, or no lines when the file does not exist."""
    if not path.is_file():
        return []
    return path.read_text(encoding="utf-8-sig").splitlines()


def unique(ids: list[str]) -> list[str]:
    """Return the IDs in their order, without duplicates."""
    return list(dict.fromkeys(ids))


def prefix_of(spec_id: str) -> str:
    """Return the part of an ID before its number: PAY for PAY-001."""
    return spec_id.split("-")[0]


def is_requirement(spec_id: str) -> bool:
    """Tell whether an ID is a requirement: not an example or a design decision."""
    return prefix_of(spec_id) not in OTHER_PREFIXES


def named_ids(text: str) -> list[str]:
    """Return every ID that a text names, in their order, without duplicates."""
    return unique(SPEC_ID.findall(text))


def requirement_ids(text: str) -> list[str]:
    """Return the requirement IDs that a text names, in their order, without duplicates."""
    return [spec_id for spec_id in named_ids(text) if is_requirement(spec_id)]


def ids_with_prefix(text: str, prefix: str) -> list[str]:
    """Return the IDs with one prefix, such as EX or DEC, that a text names."""
    return [spec_id for spec_id in named_ids(text) if prefix_of(spec_id) == prefix]


def id_rows(lines: list[str]) -> list[list[str]]:
    """Return the cells of each table row whose first cell is an ID."""
    return [documents.cells(line) for line in lines if SPEC_ROW.match(line)]


def _table_cells(lines: list[str], title: str) -> list[list[str]]:
    """Return the cells of each row of the table below the heading (`documents.find`)."""
    return [row for _, row in documents.find(lines, title).rows]


def is_withdrawn(cells: list[str]) -> bool:
    """Tell whether one cell of a table row is `Withdrawn`."""
    return WITHDRAWN in [cell.lower() for cell in cells]


def spec_ids_of(spec_lines: list[str]) -> list[str]:
    """Return the ID of each requirement row of the spec, without withdrawn rows."""
    rows = [cells for cells in id_rows(spec_lines) if not is_withdrawn(cells)]
    return unique([cells[0] for cells in rows if is_requirement(cells[0])])


def examples_of(spec_lines: list[str]) -> dict[str, list[str]]:
    """Return the requirement IDs that each acceptance example of the spec cites, by example ID.

    An acceptance example is a table row whose first cell is an EX ID. Its second cell holds the
    requirement IDs. A withdrawn row is skipped.
    """
    rows = [cells for cells in id_rows(spec_lines) if not is_withdrawn(cells)]
    return {
        cells[0]: requirement_ids(cells[1])
        for cells in rows
        if prefix_of(cells[0]) == EXAMPLE_PREFIX
    }


# The entries of one milestone block of the plan (`documents.entries`), with its number.
Block = tuple[int, dict[str, list[str]]]


def milestone_blocks(root: Path) -> list[Block]:
    """Return the entries of each milestone block of the plan, in the order of the file.

    The plan is read as `documents.milestones` reads it (`documents.blocks_of`, `entries`).
    """
    lines = documents.read_plan(root).lines
    return [
        (block.number, documents.entries(lines[block.start + 1 : block.end]))
        for block in documents.blocks_of(lines)
    ]


def _form_problems(lines: list[str]) -> list[str]:
    """Return a problem for each heading or row of the plan whose block is not read (DEC-033).

    A heading of level 3 below Milestones that is not the heading of a block is a problem, and a
    row of Milestones at a glance with no block is a problem. Only a heading
    `### M<n> - <title>` (a hyphen, an en dash or an em dash) starts a block. A block with another
    heading is not read, and its IDs would go unchecked.

    Args:
        lines: The lines of the plan.
    """
    headings = set(documents.heading_lines(lines))
    problems = [
        f"{PLAN_PATH.as_posix()} has the heading '{lines[index].strip()}' below Milestones, which "
        "is not the heading of a milestone block: '### M<n> - <title>'."
        for index in documents.section(lines, documents.BLOCKS_TITLE)
        if index in headings and not documents.BLOCK_HEADING.match(lines[index])
    ]
    numbers = {block.number for block in documents.blocks_of(lines)}
    return problems + [
        f"{PLAN_PATH.as_posix()} has the row of M{number} in {documents.GLANCE}, but no block "
        f"'### M{number} - <title>' below Milestones."
        for number in sorted(documents.glance_rows(lines))
        if number not in numbers
    ]


def entry_text(block: Block, label: str) -> str:
    """Return the text of the `- **<label>:**` entry of a block, with its nested items."""
    return " ".join(block[1].get(label, []))


def missing_files(root: Path) -> list[str]:
    """Return a problem for each of the spec, the design and the plan that root does not hold."""
    paths = (SPEC_PATH, DESIGN_PATH, PLAN_PATH)
    return [
        f"{path.as_posix()} is missing in {root}." for path in paths if not (root / path).is_file()
    ]


def unknown_names(source: Path, named: list[str], rows: list[str], kind: str) -> list[str]:
    """Return a problem for each named ID that is not the ID of a row.

    Args:
        source: The file that names the IDs.
        named: The IDs that the file names.
        rows: The ID of each table row that a named ID can be.
        kind: What a named ID must be, for the message.
    """
    return [
        f"{source.as_posix()} names {name}, which is not {kind}."
        for name in named
        if name not in rows
    ]


def entry_texts(blocks: list[Block], label: str) -> str:
    """Return the text of the `- **<label>:**` entry of every milestone block, as one text."""
    return " ".join(entry_text(block, label) for block in blocks)


def plan_problems(blocks: list[Block], spec_rows: list[str], design_rows: list[str]) -> list[str]:
    """Return a problem for each ID in a fixed place of the plan that is not the ID of a row.

    The Refs and the Depends on entries of a block name requirement IDs, acceptance examples and
    design decisions. Each is checked by its kind (PLAN-003, DEC-034).

    Args:
        blocks: The entries of each milestone block of the plan.
        spec_rows: The ID of each table row of the spec.
        design_rows: The ID of each table row of the design.
    """
    text = f"{entry_texts(blocks, 'Refs')} {entry_texts(blocks, 'Depends on')}"
    requirement_rows = [row for row in spec_rows if is_requirement(row)]
    examples = ids_with_prefix(text, EXAMPLE_PREFIX)
    decisions = ids_with_prefix(text, DECISION_PREFIX)
    problems = unknown_names(PLAN_PATH, requirement_ids(text), requirement_rows, REQUIREMENT_ROW)
    problems += unknown_names(PLAN_PATH, examples, spec_rows, EXAMPLE_ROW)
    return problems + unknown_names(PLAN_PATH, decisions, design_rows, DECISION_ROW)


def proposed_decisions(design_lines: list[str]) -> list[str]:
    """Return the ID of each decision row of the design whose Status is `Proposed`."""
    return [
        cells[0]
        for cells in id_rows(design_lines)
        if prefix_of(cells[0]) == DECISION_PREFIX
        and len(cells) > STATUS_CELL
        and cells[STATUS_CELL].strip("`* ").lower() == PROPOSED
    ]


def proposed_problems(blocks: list[Block], proposed: list[str]) -> list[str]:
    """Return a problem for each `Proposed` decision that the Refs of a milestone block name.

    Args:
        blocks: The entries of each milestone block of the plan.
        proposed: The ID of each decision of the design whose Status is `Proposed`.
    """
    return [
        f"{PLAN_PATH.as_posix()} names {name} in the Refs of milestone M{block[0]}, but {name} is "
        f"Proposed in {DESIGN_PATH.as_posix()}. The user must confirm it as Decided with "
        "/write-design first."
        for block in sorted(blocks, key=lambda block: block[0])
        for name in ids_with_prefix(entry_text(block, "Refs"), DECISION_PREFIX)
        if name in proposed
    ]


def level_rows(design_lines: list[str]) -> list[list[str]]:
    """Return the cells of each row of the design's table "Test levels"."""
    return _table_cells(design_lines, TEST_LEVELS)


def tools_problems(root: Path, design_lines: list[str]) -> list[str]:
    """Return a problem for each check that a Tools table with a row names in no row (DEC-034).

    A table with a row that lacks a column of `documents.tools` is one problem: `tools` refuses it
    (DEC-019). Each other table that `tools` refuses is one problem too, with the reason of `tools`
    (DEC-036).
    """
    found = documents.find(design_lines, TOOLS)
    if not found.rows:
        return []
    missing = [column for column in documents.TOOLS_COLUMNS if column not in found.header]
    if missing:
        return [
            f"The table Tools of {DESIGN_PATH.as_posix()} has no column {', '.join(missing)}: "
            f"its columns are {', '.join(documents.TOOLS_COLUMNS)}."
        ]
    try:
        documents.tools(root)
    except ValueError as error:
        return [f"The table Tools of {DESIGN_PATH.as_posix()} is refused: {error}"]
    column = found.header.index(CHECK_COLUMN)
    named = {name for _, row in found.rows for name in documents.names_in(row[column])}
    return [
        f"The table Tools of {DESIGN_PATH.as_posix()} has no row for the check {name}: add one "
        "with its command, or with `not applicable: <reason>`."
        for name in CHECK_NAMES
        if name not in named
    ]


def design_problems(levels: list[list[str]], spec_rows: list[str]) -> list[str]:
    """Return a problem for each requirement ID of the table Test levels that the spec lacks.

    Args:
        levels: The cells of each row of the table Test levels. The first cell names the IDs.
        spec_rows: The ID of each table row of the spec.
    """
    named = requirement_ids(" ".join(cells[0] for cells in levels))
    return unknown_names(DESIGN_PATH, named, spec_rows, REQUIREMENT_ROW)


def leveled_ids(levels: list[list[str]]) -> set[str]:
    """Return the requirement IDs that a row of the table Test levels gives a level."""
    ids: set[str] = set()
    for cells in levels:
        if len(cells) > 1 and TEST_LEVEL.search(cells[1]):
            ids.update(requirement_ids(cells[0]))
    return ids


def level_problems(spec_ids: list[str], levels: list[list[str]]) -> list[str]:
    """Return a problem for each requirement ID of the spec that has no test level in the design."""
    leveled = leveled_ids(levels)
    return [
        f"{spec_id} has no test level (unit, e2e, ui or live) in the table Test levels "
        f"of {DESIGN_PATH.as_posix()}."
        for spec_id in spec_ids
        if spec_id not in leveled
    ]


def open_question_rows(spec_lines: list[str]) -> list[list[str]]:
    """Return the cells of each body row of the spec's table "Open questions".

    The header row and the separator row are left out, and so is a row with no text.
    """
    return _table_cells(spec_lines, OPEN_QUESTIONS)


def open_question_problems(spec_lines: list[str], approved_by_hash: bool = False) -> list[str]:
    """Return a problem when the spec is approved and its table "Open questions" has a row.

    The spec is approved when `approved_by_hash` is true (its hash is in docs/approvals.json), or
    when it has the line `Status: Approved`.
    """
    approved = approved_by_hash or any(APPROVED_STATUS.match(line.strip()) for line in spec_lines)
    count = len(open_question_rows(spec_lines))
    if not approved or count == 0:
        return []
    return [
        f"{SPEC_PATH.as_posix()} is approved, and its table Open questions has {count} row(s). "
        "Ask the user each question, and record the answer in the spec. Nothing is deferred."
    ]


def undefined_problems(spec_lines: list[str], spec_rows: list[str]) -> list[str]:
    """Return a problem for each requirement ID that the spec names and no table row defines."""
    defined = set(spec_rows)
    text = CODE_SPAN.sub(" ", "\n".join(spec_lines))
    return [
        f"docs/spec.md names {spec_id}, but no table row of docs/spec.md defines it: write it "
        "as a row of the requirements table."
        for spec_id in requirement_ids(text)
        if spec_id not in defined
        and REQUIREMENT_SHAPE.match(spec_id)
        and prefix_of(spec_id) not in STANDARD_NAMES
    ]


def example_problems(spec_lines: list[str]) -> list[str]:
    """Return a problem for each functional requirement that no acceptance example cites."""
    cited = {spec_id for cited_ids in examples_of(spec_lines).values() for spec_id in cited_ids}
    return [
        f"{spec_id} has no acceptance example: add a row to the table Acceptance examples."
        for spec_id in spec_ids_of(spec_lines)
        if prefix_of(spec_id) != NON_FUNCTIONAL_PREFIX and spec_id not in cited
    ]


def duplicate_problems(spec_lines: list[str]) -> list[str]:
    """Return a problem for each ID that more than one row of the spec has, withdrawn rows too."""
    counts = Counter(cells[0] for cells in id_rows(spec_lines))
    return [
        f"{SPEC_PATH.as_posix()} has the ID {spec_id} in {count} rows: an ID is in one row only."
        for spec_id, count in counts.items()
        if count > 1
    ]


def launch_problems(root: Path, spec_ids: list[str]) -> list[str]:
    """Return a problem for each launch part with no row, or with no requirement and no reason.

    Args:
        root: The project folder.
        spec_ids: The requirement IDs of the spec. A part names at least one of them, or gives a
            reason (`not applicable` alone is no reason).
    """
    rows = {
        row.get("Part", "").strip().lower(): row
        for row in documents.table(root, "spec", LAUNCH_CHECKLIST)
    }
    problems: list[str] = []
    for part in LAUNCH_PARTS:
        row = rows.get(part.lower())
        if row is None:
            problems.append(f"The table Launch checklist has no row for {part}.")
            continue
        named = requirement_ids(row.get("Requirements", ""))
        if not row.get("Reason", "").strip() and not set(named) & set(spec_ids):
            problems.append(
                f"Launch checklist, {part}: no requirement of the spec and no reason. Name a "
                "requirement ID, or write `not applicable` with its reason."
            )
    return problems


def question_problems(spec_lines: list[str]) -> list[str]:
    """Return a problem for each row of the table Open questions."""
    return [
        f"{SPEC_PATH.as_posix()} has an open question: {next(cell for cell in cells if cell)}"
        for cells in open_question_rows(spec_lines)
    ]


def spec_problems(root: Path) -> list[str]:
    """Return each gap of docs/spec.md under root (SPEC-001, SPEC-002 and SPEC-003).

    A missing spec is the only gap that it returns. A withdrawn requirement needs no example.
    """
    if not (root / SPEC_PATH).is_file():
        return [f"{SPEC_PATH.as_posix()} is missing in {root}."]
    spec_lines = read_lines(root / SPEC_PATH)
    problems = example_problems(spec_lines)
    problems += launch_problems(root, spec_ids_of(spec_lines))
    problems += duplicate_problems(spec_lines)
    return problems + question_problems(spec_lines)


def consistency_problems(root: Path) -> list[str]:
    """Return each problem between the spec, the design and the plan under root.

    A missing file is the only problem that it returns, because the other checks need all three.
    """
    missing = missing_files(root)
    if missing:
        return missing
    spec_lines = read_lines(root / SPEC_PATH)
    design_lines = read_lines(root / DESIGN_PATH)
    blocks = milestone_blocks(root)
    spec_rows = [cells[0] for cells in id_rows(spec_lines)]
    design_rows = [cells[0] for cells in id_rows(design_lines)]
    levels = level_rows(design_lines)
    problems = design_problems(levels, spec_rows)
    problems += _form_problems(documents.read_plan(root).lines)
    problems += plan_problems(blocks, spec_rows, design_rows)
    problems += proposed_problems(blocks, proposed_decisions(design_lines))
    problems += undefined_problems(spec_lines, spec_rows)
    problems += open_question_problems(
        spec_lines, documents.is_approved(root, "spec")
    ) + tools_problems(root, design_lines)
    return unique(problems + level_problems(spec_ids_of(spec_lines), levels))


def check_consistency(root: Path) -> int:
    """Log each problem between the spec, the design and the plan. Fail when there is one."""
    problems = consistency_problems(root)
    for problem in problems:
        logger.error("%s", problem)
    if problems:
        return EXIT_INCONSISTENT
    logger.info("The spec, the design and the plan are consistent.")
    return EXIT_OK


def check_spec(root: Path) -> int:
    """Log each gap of the spec. Fail when there is one."""
    problems = spec_problems(root)
    for problem in problems:
        logger.error("%s", problem)
    if problems:
        return EXIT_INCONSISTENT
    logger.info("The spec has no gap.")
    return EXIT_OK


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line: --consistency or --spec, and an optional root folder."""
    parser = argparse.ArgumentParser(
        description="Compare the spec, the design and the plan, or find the gaps of the spec."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--consistency",
        action="store_true",
        help="check that the IDs of the spec, the design and the plan agree",
    )
    mode.add_argument(
        "--spec",
        action="store_true",
        help="find the gaps of the spec: an example, a launch part, a duplicate ID, a question",
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="the folder that holds docs/")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Compare the documents, or find the gaps of the spec. Return the exit code."""
    arguments = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    root = arguments.root.resolve()
    if arguments.consistency:
        return check_consistency(root)
    return check_spec(root)


if __name__ == "__main__":
    sys.exit(main())
