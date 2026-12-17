"""scripts/spec_coverage.py, as a new project gets it: the problems of the spec, and consistency.

Each test writes a small docs/spec.md, and for `--consistency` also docs/design.md and docs/plan.md,
into a temporary folder and runs the script on it with --root. The mode `M<n>` and the list of the
states of an ID left in M8: the gate and the release read the reports of the tests in their place.
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest
from helpers import ASSETS, build, run

SCRIPT = ASSETS / "scripts" / "spec_coverage.py"
SPEC = """# Spec

## 4. Functional requirements

| ID | EARS requirement | Priority | Status |
| --- | --- | --- | --- |
| PAY-001 | When a clerk records a payment, the system shall lower the balance. | Must | Confirmed |
| PAY-002 | If the payment is too high, then the system shall refuse it. | Must | Confirmed |
| PAY-003 | The system shall print a receipt. | Could | Withdrawn |

## 5. Non-functional requirements

| ID | EARS requirement | Priority | Status |
| --- | --- | --- | --- |
| NFR-001 | The system shall answer within 2 seconds. | Should | Confirmed |

## 6. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result | Reviewed by |
| --- | --- | --- | --- | --- |
| EX-001 | PAY-001 | A balance of 1,000 and a payment of 400 | A balance of 600 | The clerk |
| EX-002 | PAY-002 | A balance of 100 and a payment of 400 | A refusal | Withdrawn |
"""
# The design in the form of docs/design.md, sections 3.1 and 3.2 (M8): the decisions, and the
# tables Approved parts, Tools and Test levels, each below a heading with its name.
TOOLS_HEADER = "| Check | Command | Files | Report |\n| --- | --- | --- | --- |\n"
DESIGN = (
    """# Design

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-004 | Decided | A SQLite file holds the balances. | PAY-001 needs a local store. |

## 2. Architecture

### 2.5 Approved parts

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |

### 2.6 Tools

"""
    + TOOLS_HEADER
    + """
## 5. Test design

### 5.1 Test levels

| Requirement | Level | Real part or fake |
| --- | --- | --- |
| PAY-001, PAY-002 | unit | A SQLite file |
| NFR-001 | e2e | A local server |

## 6. Open design questions

| ID | Question | Who decides | Blocks what |
| --- | --- | --- | --- |
"""
)
# The plan in the form of docs/design.md, sections 3.2 and 3.3 (M8).
PLAN = """# Plan

The order of the work.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Pay | A clerk records a payment | sonnet | medium | no | open |
| **M2** Speed | The answer is fast | sonnet | medium | yes | open |

## Milestones

### M1 — Pay

- **Refs:** PAY-001, PAY-002, EX-001, DEC-004
- **Module:** `src/payments/record.py`
- **Depends on:** none
- **Build:** add `record_payment`.

### M2 — Speed

- **Refs:** NFR-001
- **Module:** `src/payments/record.py`
- **Depends on:** PAY-001
- **Build:** keep the balances in memory.
- **Human test:** time one answer on the machine of the user.
"""
NFR_LEVEL_ROW = "| NFR-001 | e2e | A local server |"
CONSISTENT = "The spec, the design and the plan are consistent."
# All the names of the Tools table (docs/design.md, section 3.1).
TOOL_NAMES = (
    "install",
    "versions",
    "test-files",
    "locked-files",
    "missing-part",
    "real-services",
    "fix",
    "lint",
    "complexity",
    "format",
    "types",
    "boundaries",
    "duplicates",
    "unit",
    "e2e",
    "ui",
    "live",
    "random",
    "coverage",
    "dependencies",
    "secrets",
    "security",
    "build",
    "install-package",
    "start",
    "update",
    "publish",
)
TOOL_CELLS = {
    "install": "python install.py | | ",
    "lint, complexity": "python lint.py {files} | src/*.py | ",
    "unit": "python unit.py | tests/*.py | .reports/unit.xml",
    "test-files": "not applicable: a list of files | tests/*.py | ",
    "missing-part": "ModuleNotFoundError | | ",
    "real-services": "PAY_REAL=1 | | ",
}


def project(root: Path, plan: str = PLAN, *, spec: str = SPEC, design: str | None = None) -> Path:
    """Write the spec and a plan under root, and return root.

    It writes docs/design.md only when it gets a design.
    """
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "spec.md").write_text(spec, encoding="utf-8")
    (root / "docs" / "plan.md").write_text(plan, encoding="utf-8")
    if design is not None:
        (root / "docs" / "design.md").write_text(design, encoding="utf-8")
    return root


def coverage(root: Path, *args: str) -> tuple[int, list[str]]:
    """Run the script on root and return its exit code and its output lines."""
    result = run([sys.executable, str(SCRIPT), *args, "--root", str(root)])
    return result.returncode, (result.stdout + result.stderr).splitlines()


def consistency(root: Path) -> tuple[int, list[str]]:
    """Run the script with --consistency on root and return its exit code and its output lines."""
    return coverage(root, "--consistency")


def naming(lines: list[str], name: str) -> list[str]:
    """Return the lines of the output that name an ID or a part."""
    return [line for line in lines if name in line]


def design_with_tools(names: tuple[str, ...]) -> str:
    """Return DESIGN with one Tools row for these names. `lint` and `complexity` share a row."""
    keys = [name for name in names if name not in {"lint", "complexity"}]
    shared = [name for name in ("lint", "complexity") if name in names]
    if shared == ["lint", "complexity"]:
        keys.insert(keys.index("format") if "format" in keys else 0, "lint, complexity")
    else:
        keys.extend(shared)
    default = "not applicable: the sample has no such tool | | "
    rows = "".join(f"| {key} | {TOOL_CELLS.get(key, default)} |\n" for key in keys)
    return DESIGN.replace(TOOLS_HEADER, TOOLS_HEADER + rows, 1)


def test_consistent_documents_pass(tmp_path: Path) -> None:
    code, lines = consistency(project(tmp_path, design=DESIGN))
    assert code == 0
    assert lines == [CONSISTENT]


def test_a_new_project_is_consistent(tmp_path: Path) -> None:
    build(tmp_path / "my-app")
    command = [sys.executable, "scripts/spec_coverage.py", "--consistency"]
    result = run(command, tmp_path / "my-app")
    assert result.returncode == 0, result.stdout
    assert result.stdout.splitlines() == [CONSISTENT]


def test_plan_003_consistency_refuses_an_unknown_dependency(tmp_path: Path) -> None:
    """EX-024: a milestone depends on PAY-009, which the spec does not have."""
    plan = PLAN.replace("- **Depends on:** PAY-001", "- **Depends on:** PAY-001, PAY-009")
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, lines
    assert naming(lines, "PAY-009"), lines
    # Only the unknown ID is a problem: PAY-001 is a requirement of the spec.
    assert [line for line in lines if "PAY-009" not in line] == [], lines
    # The same in the first block, where `none` was.
    plan = PLAN.replace("- **Depends on:** none", "- **Depends on:** PAY-009")
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, lines
    assert naming(lines, "PAY-009"), lines


@pytest.mark.parametrize(
    ("entry", "line"),
    [
        ("Refs", "- **Refs:** PAY-001, PAY-002, EX-001, DEC-004"),
        ("Depends on", "- **Depends on:** PAY-001"),
    ],
)
def test_plan_003_consistency_refuses_an_unknown_id_on_an_unindented_continuation_line(
    tmp_path: Path, entry: str, line: str
) -> None:
    """Review of M8 (EX-024): an unknown ID on a continuation line of an entry is a problem.

    A line with no indent below an entry, with no blank line between, continues the entry. The
    ID on it is checked as on the first line of the entry.
    """
    plan = PLAN.replace(line, f"{line},\nPAY-009, EX-001", 1)
    assert f"{line},\nPAY-009, EX-001\n- **" in plan, plan
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, (entry, lines)
    assert CONSISTENT not in lines, (entry, lines)
    assert naming(lines, "PAY-009"), (entry, lines)
    assert [found for found in lines if "PAY-009" not in found] == [], (entry, lines)


@pytest.mark.parametrize("heading", ["### M1: Pay", "### M1 - Pay", "### M1 Pay", "### M1—Pay"])
def test_plan_003_consistency_refuses_a_milestone_heading_it_cannot_read(
    tmp_path: Path, heading: str
) -> None:
    """Review of M8: a block is `### M<n> — <title>` (section 3.3).

    A block with another heading is not dropped with no message: its dependencies would go
    unchecked, and a dependency on PAY-009, which the spec does not have, would pass (EX-024).
    The script either reads the block and names PAY-009, or names the heading of M1 that it
    cannot read. Both refuse the documents.
    """
    plan = PLAN.replace("### M1 — Pay", heading, 1)
    plan = plan.replace("- **Depends on:** none", "- **Depends on:** PAY-009", 1)
    assert heading in plan
    assert "- **Depends on:** PAY-009" in plan
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, lines
    assert CONSISTENT not in lines, lines
    assert naming(lines, "PAY-009") or naming(lines, "M1"), lines


def test_plan_003_consistency_refuses_the_heading_of_the_finding(tmp_path: Path) -> None:
    """`### M1: Pay` is not the heading of section 3.3, and the script reports it by its number."""
    plan = PLAN.replace("### M1 — Pay", "### M1: Pay", 1)
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, lines
    assert CONSISTENT not in lines, lines
    assert naming(lines, "M1"), lines


def test_plan_003_consistency_refuses_a_row_of_the_table_with_no_block(tmp_path: Path) -> None:
    """Review of M8: each row of Milestones at a glance has its block below Milestones."""
    row = "| **M2** Speed | The answer is fast | sonnet | medium | yes | open |"
    plan = PLAN.replace(row, row + "\n| **M3** Tax | Tax a payment | sonnet | low | no | open |")
    assert "**M3** Tax" in plan
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1, lines
    assert CONSISTENT not in lines, lines
    assert naming(lines, "M3"), lines
    assert [line for line in lines if "M3" not in line] == [], lines


def test_plan_003_consistency_refuses_a_tools_table_with_a_missing_check(tmp_path: Path) -> None:
    """A Tools table with a row names each check of section 3.1. One with no row is no problem."""
    root = project(tmp_path, design=DESIGN)
    code, lines = consistency(root)
    assert (code, lines) == (0, [CONSISTENT])
    design = root / "docs" / "design.md"
    design.write_text(design_with_tools(TOOL_NAMES), encoding="utf-8")
    code, lines = consistency(root)
    assert (code, lines) == (0, [CONSISTENT])

    # `install` is a part of `install-package`, but not the same check.
    for missing in ("lint", "unit", "install", "publish"):
        names = tuple(name for name in TOOL_NAMES if name != missing)
        design.write_text(design_with_tools(names), encoding="utf-8")
        code, lines = consistency(root)
        assert code == 1, (missing, lines)
        assert naming(lines, missing), (missing, lines)
        assert [line for line in lines if missing not in line] == [], (missing, lines)


def test_plan_003_consistency_refuses_a_tools_table_with_no_check_column(tmp_path: Path) -> None:
    # Review of M8: a table whose first column is `Name` lists every check, but `documents.tools`
    # refuses it (DEC-019). The consistency check must show the fault, not read another column.
    design = design_with_tools(TOOL_NAMES).replace(
        TOOLS_HEADER, TOOLS_HEADER.replace("| Check |", "| Name |", 1), 1
    )
    assert "| Name | Command | Files | Report |" in design
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1, lines
    assert CONSISTENT not in lines, lines
    assert naming(lines, "Check"), lines


UNIT_ROW = f"| unit | {TOOL_CELLS['unit']} |"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (UNIT_ROW, UNIT_ROW + "\n| lint | python lint2.py | src/*.py |  |"),
        (UNIT_ROW, "| unit |  | tests/*.py | .reports/unit.xml |"),
        (UNIT_ROW, "| unit | not applicable: | tests/*.py | .reports/unit.xml |"),
        (UNIT_ROW, UNIT_ROW + "\n|  | python extra.py | src/*.py |  |"),
    ],
    ids=["lint in two rows", "empty command", "no reason", "empty check cell"],
)
def test_plan_003_consistency_refuses_a_tools_table_that_tools_refuses(
    tmp_path: Path, old: str, new: str
) -> None:
    # Review of M8: `documents.tools` refuses these tables with `ValueError` (DEC-017, DEC-019).
    # The consistency check shows the same fault as one problem, and does not pass.
    design = design_with_tools(TOOL_NAMES)
    assert old in design, design
    design = design.replace(old, new, 1)
    assert new in design
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1, lines
    assert CONSISTENT not in lines, lines
    assert lines, lines


@pytest.mark.parametrize("name", ["PAY-009", "NFR-009"])
def test_the_table_of_test_levels_names_only_rows_of_the_spec(tmp_path: Path, name: str) -> None:
    # The first cell of a row names the requirement, also when the row gives no level.
    design = DESIGN.replace(NFR_LEVEL_ROW, NFR_LEVEL_ROW + f"\n| {name} | | A fake |")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1
    assert lines == [
        f"docs/design.md names {name}, which is not a requirement row of docs/spec.md."
    ]


def test_a_text_of_the_design_that_looks_like_an_id_is_no_problem(tmp_path: Path) -> None:
    # Only the first cell of a row of the table Test levels names a requirement of the design.
    design = DESIGN.replace(NFR_LEVEL_ROW, "| NFR-001 | e2e | A server with AES-256 |")
    design += "\nThe file hash is SHA-256. Dates are ISO-8601. See PAY-009, EX-009 and DEC-009.\n"
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 0, lines
    assert lines == [CONSISTENT]


def test_a_requirement_that_no_row_defines_is_a_problem(tmp_path: Path) -> None:
    # A real run: a requirement written in a list item ("- Colors (UI-001): ...") had no row, so
    # no coverage check saw it, and it never got a test.
    spec = SPEC.replace(
        "## 5. Non-functional requirements",
        "- Colors and fonts (UI-001): navy for the top bar.\n\n## 5. Non-functional requirements",
    )
    code, lines = consistency(project(tmp_path, spec=spec, design=DESIGN))
    assert code == 1
    assert lines == [
        "docs/spec.md names UI-001, but no table row of docs/spec.md defines it: write it as a "
        "row of the requirements table."
    ]


def test_a_code_span_or_a_standard_name_in_the_spec_is_no_problem(tmp_path: Path) -> None:
    spec = SPEC + "\nUse `AREA-NNN` IDs, for example `ABC-001`. Hash: SHA-256. Dates: ISO-8601.\n"
    code, lines = consistency(project(tmp_path, spec=spec, design=DESIGN))
    assert code == 0, lines
    assert lines == [CONSISTENT]


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("PAY-009", "a requirement row of docs/spec.md"),
        ("DEC-009", "a decision row of docs/design.md"),
        ("EX-009", "an acceptance example row of docs/spec.md"),
    ],
)
def test_the_refs_of_a_block_name_only_rows(tmp_path: Path, name: str, kind: str) -> None:
    plan = PLAN.replace("- **Refs:** NFR-001", f"- **Refs:** NFR-001, {name}")
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 1
    assert lines == [f"docs/plan.md names {name}, which is not {kind}."]


@pytest.mark.parametrize("status", ["Proposed", "`Proposed`"])
def test_a_proposed_decision_in_the_refs_is_a_problem(tmp_path: Path, status: str) -> None:
    # RUN-11: in the fourth real run a build session committed a flow of user data that only a
    # Proposed decision named. The design is approved only when no decision is Proposed.
    design = DESIGN.replace("| DEC-004 | Decided |", f"| DEC-004 | {status} |")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1
    assert lines == [
        "docs/plan.md names DEC-004 in the Refs of milestone M1, but DEC-004 is Proposed in "
        "docs/design.md. The user must confirm it as Decided with /write-design first."
    ]


def test_a_proposed_decision_that_no_refs_name_is_no_problem(tmp_path: Path) -> None:
    row = "| DEC-004 | Decided | A SQLite file holds the balances. | PAY-001 needs a local store. |"
    design = DESIGN.replace(row, row + "\n| DEC-005 | Proposed | A cache. | Auto-decided in M1. |")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 0, lines


def test_an_id_in_another_place_of_the_plan_is_no_problem(tmp_path: Path) -> None:
    # Not checked: the Build and the Human test of a block, and a line outside the blocks.
    plan = PLAN.replace(
        "add `record_payment`.", "add `record_payment` (SHA-256, PAY-009, DEC-009)."
    )
    plan = plan.replace("on the machine of the user.", "on the machine of the user (EX-009).")
    plan = plan.replace(
        "The order of the work.", "The order of the work. PAY-009, EX-009 and DEC-009 are text."
    )
    code, lines = consistency(project(tmp_path, plan=plan, design=DESIGN))
    assert code == 0, lines


def test_a_withdrawn_row_of_the_spec_is_still_a_row(tmp_path: Path) -> None:
    design = DESIGN.replace(NFR_LEVEL_ROW, NFR_LEVEL_ROW + "\n| PAY-003 | unit | None |")
    plan = PLAN.replace("- **Refs:** NFR-001", "- **Refs:** NFR-001, PAY-003, EX-002")
    code, lines = consistency(project(tmp_path, plan=plan, design=design))
    assert code == 0, lines


def test_each_requirement_needs_a_test_level_in_the_design(tmp_path: Path) -> None:
    # PAY-003 is withdrawn: it has no row in the table and needs none.
    design = DESIGN.replace(NFR_LEVEL_ROW + "\n", "")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1
    assert len(lines) == 1, lines
    assert lines[0].startswith("NFR-001 has no test level"), lines


def test_a_test_level_is_unit_e2e_ui_or_live(tmp_path: Path) -> None:
    design = DESIGN.replace("| NFR-001 | e2e |", "| NFR-001 | manual |")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1
    assert lines[0].startswith("NFR-001 has no test level")
    design = DESIGN.replace("| PAY-001, PAY-002 | unit |", "| `PAY-001` and `PAY-002` | `ui` |")
    design = design.replace("| NFR-001 | e2e |", "| NFR-001 | live |")
    (tmp_path / "docs" / "design.md").write_text(design, encoding="utf-8")
    code, lines = consistency(tmp_path)
    assert code == 0, lines


def test_the_level_is_in_the_second_cell_of_a_row(tmp_path: Path) -> None:
    design = DESIGN.replace(NFR_LEVEL_ROW, "| NFR-001 | | A live server |")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 1
    assert lines[0].startswith("NFR-001 has no test level")


def test_the_levels_are_in_the_table_below_the_heading_test_levels(tmp_path: Path) -> None:
    # The table has its name as its heading (docs/design.md, section 3.2), with or without a number.
    design = DESIGN.replace("### 5.1 Test levels", "### Test levels")
    code, lines = consistency(project(tmp_path, design=design))
    assert code == 0, lines
    design = DESIGN.replace("### 5.1 Test levels", "### 5.1 Levels")
    (tmp_path / "docs" / "design.md").write_text(design, encoding="utf-8")
    code, lines = consistency(tmp_path)
    assert code == 1
    # The table below another heading gives no level, so each requirement has none.
    for name in ("PAY-001", "PAY-002", "NFR-001"):
        assert [line for line in naming(lines, name) if "no test level" in line], (name, lines)


def test_each_problem_is_on_its_own_line(tmp_path: Path) -> None:
    design = DESIGN.replace(NFR_LEVEL_ROW, "| PAY-009 | unit | A SQLite file |")
    plan = PLAN.replace("DEC-004", "DEC-009")
    plan = plan.replace("- **Refs:** NFR-001", "- **Refs:** NFR-009, EX-009")
    code, lines = consistency(project(tmp_path, plan=plan, design=design))
    assert code == 1
    assert lines[:4] == [
        "docs/design.md names PAY-009, which is not a requirement row of docs/spec.md.",
        "docs/plan.md names NFR-009, which is not a requirement row of docs/spec.md.",
        "docs/plan.md names EX-009, which is not an acceptance example row of docs/spec.md.",
        "docs/plan.md names DEC-009, which is not a decision row of docs/design.md.",
    ]
    assert len(lines) == 5, lines
    assert lines[4].startswith("NFR-001 has no test level"), lines


def test_a_missing_design_is_a_problem(tmp_path: Path) -> None:
    root = project(tmp_path)
    code, lines = consistency(root)
    assert code == 1
    assert lines == [f"docs/design.md is missing in {root.resolve()}."]


def test_each_missing_file_is_a_problem_and_stops_the_other_checks(tmp_path: Path) -> None:
    # Without the spec, each ID of the design would be a problem. The script reports only the files.
    root = project(tmp_path, design=DESIGN)
    (root / "docs" / "spec.md").unlink()
    (root / "docs" / "plan.md").unlink()
    code, lines = consistency(root)
    assert code == 1
    assert lines == [
        f"docs/spec.md is missing in {root.resolve()}.",
        f"docs/plan.md is missing in {root.resolve()}.",
    ]


OPEN_QUESTIONS = """
## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| Clerks use one till. | The interview | Two tills need a lock. |

### 8.2 Open questions

| Question | What it blocks |
| --- | --- |
{rows}
## 9. Review and approval
"""


def approve_by_hash(root: Path, approval: str) -> None:
    """Write docs/approvals.json for the spec on disk (APPR-001, DEC-006, DEC-038).

    `current`: the row has the hash of the spec text (LF line ends, DEC-037). `stale`: the row has
    the hash of another text, so the spec has a change with no approval. `none`: no file.
    """
    if approval == "none":
        return
    text = (root / "docs" / "spec.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    approved = text if approval == "current" else text + "\nAnother text.\n"
    digest = hashlib.sha256(approved.encode("utf-8")).hexdigest()
    row = {"sha256": digest, "text": approved}
    (root / "docs" / "approvals.json").write_bytes(json.dumps({"spec": row}).encode("utf-8"))


QUESTION_ROW = "| May a clerk undo a payment? | PAY-002 |\n"


@pytest.mark.parametrize(
    "case",
    [
        # An approval is the hash only (DEC-006): a row of docs/approvals.json with the hash of the
        # text of the spec. The line `Status: Approved` is no approval.
        ("Draft", "current", QUESTION_ROW, True),
        ("Approved", "current", QUESTION_ROW, True),
        ("Draft", "stale", QUESTION_ROW, False),
        ("Draft", "none", QUESTION_ROW, False),
        ("Approved", "none", QUESTION_ROW, False),
        ("`Approved`", "none", QUESTION_ROW, False),
        ("Draft", "stale", "", False),
        ("Draft", "current", "", False),
        ("Draft", "current", "|  |  |\n", False),
    ],
)
def test_an_approved_spec_defers_no_open_question(
    tmp_path: Path, case: tuple[str, str, str, bool]
) -> None:
    # The case is the status line, the approval, the rows of the table and the refusal.
    status, approval, rows, refused = case
    # Each stage asks for all its input before the next one starts (USER-29). An assumption is
    # a stated fact, not a question, so its table does not count.
    spec = f"# Spec\n\nStatus: {status}\n" + SPEC.removeprefix("# Spec\n")
    spec += OPEN_QUESTIONS.format(rows=rows)
    root = project(tmp_path, spec=spec, design=DESIGN)
    approve_by_hash(root, approval)
    code, lines = consistency(root)
    problem = (
        "docs/spec.md is approved, and its table Open questions has 1 row(s). Ask the user each "
        "question, and record the answer in the spec. Nothing is deferred."
    )
    assert (code, problem in lines) == ((1, True) if refused else (0, False))


# --- `--spec` (M7: SPEC-001, SPEC-002, SPEC-003) ---------------------------------------------
# A spec in the form of docs/spec.md of Sherpa: requirement tables with the column Example, the
# table Acceptance examples, the table Launch checklist and the table Open questions. The script
# reads only docs/spec.md for `--spec`, so these tests write no plan and no tests.

PARTS = (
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
# Two parts have requirements. The others are `not applicable`, each with its reason.
CHECKLIST = {part: ("not applicable", f"One till, so {part.lower()} is no part.") for part in PARTS}
CHECKLIST["Capacity and performance"] = ("NFR-001", "")
CHECKLIST["Messages and failures"] = ("PAY-001, PAY-002", "")
PAY_001_ROW = (
    "| PAY-001 | When a clerk records a payment, the system shall lower the balance. "
    "| Point 7 | EX-001 |\n"
)
PAY_002_ROW = (
    "| PAY-002 | If the payment is too high, then the system shall refuse it. "
    "| Point 7 | EX-002 |\n"
)
NFR_001_ROW = "| NFR-001 | The system shall answer within 2 seconds. | Point 6 | A timed test |\n"
EX_001_ROW = "| EX-001 | PAY-001 | A balance of 1,000 and a payment of 400 | A balance of 600 |\n"
EX_002_ROW = "| EX-002 | PAY-002 | A balance of 100 and a payment of 400 | A refusal |\n"
NO_QUESTION = "None.\n"
ONE_QUESTION = (
    "| Question | What it blocks |\n| --- | --- |\n| May a clerk undo a payment? | PAY-002 |\n"
)
NO_QUESTION_ROW = "| Question | What it blocks |\n| --- | --- |\n|  |  |\n"
SPEC_FORM = """# Spec of Pay

## 1. Version

- **Name:** v1
- **In scope:**
  - Payments.

## 3. Launch checklist

| Part | Requirements | Reason |
| --- | --- | --- |
{checklist}
## 5. Functional requirements

### 5.1 Payments

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
{functional}
## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |
{nonfunctional}
## 7. Acceptance examples

| ID | Requirement | Situation and input | Expected result |
| --- | --- | --- | --- |
{examples}
## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| Clerks use one till. | The interview | Two tills need a lock. |

### 8.2 Open questions

{questions}
## 9. Review and approval

- Not approved.
"""


def spec_text(
    *,
    checklist: dict[str, tuple[str, str]] | None = None,
    functional: str = PAY_001_ROW + PAY_002_ROW,
    nonfunctional: str = NFR_001_ROW,
    examples: str = EX_001_ROW + EX_002_ROW,
    questions: str = NO_QUESTION,
) -> str:
    """Return a spec in the form above. With no argument it is complete."""
    rows = CHECKLIST if checklist is None else checklist
    table = "".join(f"| {part} | {req} | {reason} |\n" for part, (req, reason) in rows.items())
    return SPEC_FORM.format(
        checklist=table,
        functional=functional,
        nonfunctional=nonfunctional,
        examples=examples,
        questions=questions,
    )


def spec_check(root: Path, text: str) -> tuple[int, list[str]]:
    """Write the spec below root, run `--spec` on it, and return the exit code and the lines."""
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "spec.md").write_text(text, encoding="utf-8")
    return coverage(root, "--spec")


def test_spec_001_functional_requirement_with_no_example(tmp_path: Path) -> None:
    # EX-017: PAY-001 has no row in Acceptance examples (and no example in its row).
    functional = PAY_001_ROW.replace("EX-001", "") + PAY_002_ROW
    code, lines = spec_check(tmp_path, spec_text(functional=functional, examples=EX_002_ROW))
    assert code == 1, lines
    assert naming(lines, "PAY-001"), lines
    # Only the faulty requirement is named: PAY-002 has its example, and NFR-001 needs none.
    assert naming(lines, "PAY-002") == [], lines
    assert naming(lines, "NFR-001") == [], lines
    # An NFR needs no example, also when it is the only one of the version.
    extra = "| NFR-002 | The system shall keep the payments of 3 years. | Point 6 | A test |\n"
    code, lines = spec_check(tmp_path, spec_text(nonfunctional=NFR_001_ROW + extra))
    assert code == 0, lines


def test_spec_001_withdrawn_rows_need_no_example_and_give_none(tmp_path: Path) -> None:
    # DEC-028: a withdrawn requirement needs no example.
    receipt = "| PAY-003 | The system shall print a receipt. | Point 7 |  | Withdrawn |\n"
    code, lines = spec_check(tmp_path, spec_text(functional=PAY_001_ROW + PAY_002_ROW + receipt))
    assert code == 0, lines
    # DEC-028: a withdrawn example is not an example. PAY-001 keeps only a withdrawn one.
    withdrawn = EX_001_ROW.replace(" |\n", " | Withdrawn |\n")
    code, lines = spec_check(tmp_path, spec_text(examples=withdrawn + EX_002_ROW))
    assert code == 1, lines
    assert naming(lines, "PAY-001"), lines
    assert naming(lines, "PAY-002") == [], lines


def test_spec_002_launch_part_with_no_row(tmp_path: Path) -> None:
    # Each of the ten parts has a row. Without the row of Monitoring, the spec has a gap.
    rows = {part: cells for part, cells in CHECKLIST.items() if part != "Monitoring"}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 1, lines
    assert naming(lines, "Monitoring"), lines
    assert naming(lines, "Capacity and performance") == [], lines
    # The same holds for the last part of the list.
    last = "Data after a crash and an update"
    rows = {part: cells for part, cells in CHECKLIST.items() if part != last}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 1, lines
    assert naming(lines, last), lines


def test_spec_002_not_applicable_with_no_reason(tmp_path: Path) -> None:
    # EX-018: Monitoring is `not applicable` with an empty reason.
    rows = {**CHECKLIST, "Monitoring": ("not applicable", "")}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 1, lines
    assert naming(lines, "Monitoring"), lines
    assert naming(lines, "Security") == [], lines
    # A part with no requirement and no reason is the same gap.
    rows = {**CHECKLIST, "Security": ("", "")}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 1, lines
    assert naming(lines, "Security"), lines


def test_spec_002_launch_part_with_a_reason_or_an_unknown_requirement(tmp_path: Path) -> None:
    # With a reason, `not applicable` is an answer.
    # DEC-028: the row must name a requirement of the spec. PAY-999 is not one of them.
    rows = {**CHECKLIST, "Security": ("PAY-999", "")}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 1, lines
    assert naming(lines, "Security"), lines
    assert naming(lines, "Monitoring") == [], lines
    rows = {**CHECKLIST, "Monitoring": ("not applicable", "The software has no server.")}
    code, lines = spec_check(tmp_path, spec_text(checklist=rows))
    assert code == 0, lines


def test_spec_003_id_that_is_there_two_times(tmp_path: Path) -> None:
    # EX-019: two rows have the ID PAY-001, in one table or in two tables.
    copy = "| PAY-001 | The system shall print a receipt. | Point 7 | EX-001 |\n"
    code, lines = spec_check(tmp_path, spec_text(functional=PAY_001_ROW + PAY_002_ROW + copy))
    assert code == 1, lines
    assert naming(lines, "PAY-001"), lines
    assert naming(lines, "PAY-002") == [], lines
    other = "| PAY-001 | The system shall answer within 2 seconds. | Point 6 | A test |\n"
    code, lines = spec_check(tmp_path, spec_text(nonfunctional=NFR_001_ROW + other))
    assert code == 1, lines
    assert naming(lines, "PAY-001"), lines


def test_spec_003_withdrawn_row_and_example_with_a_used_id(tmp_path: Path) -> None:
    # DEC-028: a withdrawn row still counts for a duplicate ID.
    ghost = "| PAY-001 | The system shall print a receipt. | Point 7 |  | Withdrawn |\n"
    code, lines = spec_check(tmp_path, spec_text(functional=PAY_001_ROW + PAY_002_ROW + ghost))
    assert code == 1, lines
    assert naming(lines, "PAY-001"), lines
    assert naming(lines, "PAY-002") == [], lines
    # An example has an ID too.
    twice = "| EX-001 | PAY-002 | A situation | A result |\n"
    code, lines = spec_check(tmp_path, spec_text(examples=EX_001_ROW + EX_002_ROW + twice))
    assert code == 1, lines
    assert naming(lines, "EX-001"), lines


def test_spec_003_open_question(tmp_path: Path) -> None:
    code, lines = spec_check(tmp_path, spec_text(questions=ONE_QUESTION))
    assert code == 1, lines
    # The line names the part, or the question.
    assert [line for line in lines if "open question" in line.lower() or "undo a payment" in line]
    # A table with no row, and a row with no text, are no open question.
    header_only = "| Question | What it blocks |\n| --- | --- |\n"
    for questions in (NO_QUESTION_ROW, header_only):
        code, lines = spec_check(tmp_path, spec_text(questions=questions))
        assert code == 0, lines


def test_spec_001_complete_spec_has_no_problem(tmp_path: Path) -> None:
    code, lines = spec_check(tmp_path, spec_text())
    assert code == 0, lines


def table_cells(line: str) -> list[str]:
    """Return the cells of one row of a Markdown table, with the spaces cut."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def test_spec_002_new_spec_template_has_the_ten_launch_parts(tmp_path: Path) -> None:
    result = build(tmp_path / "my-app")
    assert result.returncode == 0, result.stderr
    lines = (tmp_path / "my-app" / "docs" / "spec.md").read_text(encoding="utf-8").splitlines()
    header = ["Part", "Requirements", "Reason"]
    starts = [i for i, line in enumerate(lines) if table_cells(line) == header]
    assert len(starts) == 1, "docs/spec.md of a new project has no table Launch checklist."
    parts = []
    for line in lines[starts[0] + 2 :]:
        if not line.startswith("|"):
            break
        parts.append(table_cells(line)[0])
    assert len(parts) == 10, parts
    assert set(parts) == set(PARTS), parts
