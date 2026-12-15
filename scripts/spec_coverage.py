"""Check the plan of the rebuild: its blocks, its references and its tests.

The runner of the rebuild (scripts/milestones-runner.py) calls it. It is not the spec_coverage.py
that a new project gets: that one is in skills/project-init/assets/scripts/. Here a milestone names
each of its tests, and the name of a test starts with the ID of its requirement.

Run:
    python scripts/spec_coverage.py --consistency
        Each row has one block with all entries, the spec and the design have each ID of its Refs,
        and each requirement of its Refs has a test.
    python scripts/spec_coverage.py M<n> [--root FOLDER]
        Each test that the block of the milestone names is in tests/.
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
ENTRIES: Final = ("Refs", "Owner", "Tests first", "Build", "Gate")
ROW: Final = re.compile(r"^\|\s*\*\*M(\d+)\*\*", re.MULTILINE)
BLOCK: Final = re.compile(r"^### M(\d+)\b.*?(?=^#{1,3} |\Z)", re.MULTILINE | re.DOTALL)
TEST_NAME: Final = re.compile(r"`(test_\w+)`")
ID: Final = re.compile(r"\b[A-Z]+-\d{3}\b")
REQUIREMENT_ROW: Final = re.compile(r"^\| ((?!EX-)[A-Z]+-\d{3}) \|", re.MULTILINE)
TEST_OF: Final = re.compile(r"test_([a-z]+)_(\d{3})_")
DECIDED: Final = re.compile(r"^\| (DEC-\d{3}) \| Decided \|", re.MULTILINE)


def read(root: Path, name: str) -> str:
    """Return the text of a file of docs/, or '' when it is missing."""
    path = root / "docs" / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def blocks_of(plan: str) -> dict[int, str]:
    """Return the block of each milestone of the plan, by its number."""
    return {int(match[1]): match[0] for match in BLOCK.finditer(plan)}


def entry(block: str, label: str) -> str:
    """Return the text of one entry of a block, up to the next entry or the next empty line."""
    match = re.search(rf"^- \*\*{label}:\*\*(.*?)(?=^- \*\*|^\s*$|\Z)", block, re.M | re.S)
    return match[1].strip() if match else ""


def reference_problems(root: Path, number: int, refs: str, tests: str) -> list[str]:
    """Return each ID of Refs that no document has, and each requirement that has no test."""
    named = set(ID.findall(refs))
    decisions = {name for name in named if name.startswith("DEC-")}
    requirements = named - decisions
    known = set(REQUIREMENT_ROW.findall(read(root, "spec.md")))
    known |= set(DECIDED.findall(read(root, "design.md")))
    tested = {f"{area.upper()}-{digits}" for area, digits in TEST_OF.findall(tests)}
    problems = [f"Refs names {name}, which no document has." for name in sorted(named - known)]
    problems += [f"no test has the ID {name}." for name in sorted(requirements - tested)]
    problems += [
        f"a test has the ID {name}, not in Refs." for name in sorted(tested - requirements)
    ]
    if not requirements:
        problems.append("Refs names no requirement.")
    return [f"M{number}: {problem}" for problem in problems]


def block_problems(root: Path, number: int, block: str) -> list[str]:
    """Return the missing entries of a block, and the problems of its references."""
    missing = [label for label in ENTRIES if not entry(block, label)]
    problems = [f"M{number}: the block has no entry {label}." for label in missing]
    tests = " ".join(TEST_NAME.findall(entry(block, "Tests first")))
    return problems + reference_problems(root, number, entry(block, "Refs"), tests)


def consistency_problems(root: Path) -> list[str]:
    """Return each problem of the plan against its own table and the two other documents."""
    plan = read(root, "plan.md")
    rows, blocks = {int(number) for number in ROW.findall(plan)}, blocks_of(plan)
    problems = [f"M{number}: the table has a row, but no block." for number in rows - set(blocks)]
    problems += [f"M{number}: a block, but no row in the table." for number in set(blocks) - rows]
    for number, block in blocks.items():
        problems += block_problems(root, number, block)
    names = Counter(
        name for block in blocks.values() for name in TEST_NAME.findall(entry(block, "Tests first"))
    )
    return problems + [f"{name}: two milestones name it." for name, n in names.items() if n > 1]


def missing_tests(root: Path, number: int) -> list[str]:
    """Return each test of the milestone's block that no file of tests/ defines."""
    block = blocks_of(read(root, "plan.md")).get(number)
    if block is None:
        return [f"M{number}: docs/plan.md has no block."]
    files = [path.read_text(encoding="utf-8") for path in (root / "tests").rglob("*.py")]
    defined = {name for text in files for name in re.findall(r"^\s*def (test_\w+)\(", text, re.M)}
    named = TEST_NAME.findall(entry(block, "Tests first"))
    return [f"M{number}: no test has the name {name}." for name in named if name not in defined]


def main(argv: list[str] | None = None) -> int:
    """Print each problem. Return 1 when there is one."""
    parser = argparse.ArgumentParser(description="Check the plan of the rebuild of sherpa.")
    parser.add_argument("milestone", nargs="?", type=lambda text: int(text.strip("Mm")))
    parser.add_argument("--consistency", action="store_true", help="check the whole plan")
    parser.add_argument("--root", type=Path, default=ROOT, help="the folder with docs/ and tests/")
    args = parser.parse_args(argv)
    if args.consistency == (args.milestone is not None):
        parser.error("give a milestone such as M3, or --consistency.")
    if args.consistency:
        problems = consistency_problems(args.root)
    else:
        problems = missing_tests(args.root, args.milestone)
    print("\n".join(problems) if problems else "No problem.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
