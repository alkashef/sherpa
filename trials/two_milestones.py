"""Make the small project of the human test of M17: two milestones for one real run.

Run it with the Python of the run, which has pytest and pytest-cov, and do not call conda:

    python trials/two_milestones.py C:/temp/two-milestones

The folder must not exist, or be empty. The script sets the folder up with the installer of the
skill (`init_project.py --no-github`), and then writes:

- an approved spec of the version `v1`: CALC-001 (the total of two numbers) and CALC-002 (the
  product of two numbers), each with one example, and a reason for each part of the launch
  checklist;
- an approved design whose Tools table uses only the tools of the environment of the run, with the
  full path of this Python. It installs nothing: the row `install` is `not applicable`;
- a plan of two milestones that do not depend on each other;
- a local bare repository, `<folder>-remote.git` next to the folder, as the remote `origin`.

Then `python scripts/milestones-runner.py` in the folder runs the two milestones. The script is a
part of the rig: it is not in the skill, and no project gets it.
"""

import argparse
import importlib
import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INSTALLER = REPO / "skills" / "project-init" / "scripts" / "init_project.py"
PURPOSE = "Gives the total and the product of two numbers."
PYTHON = Path(sys.executable).as_posix()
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
CHECKLIST = "".join(
    f"| {part} | not applicable | The trial is a small library with no {part.lower()}. |\n"
    for part in LAUNCH_PARTS
)
SPEC = f"""# Spec — two-milestones

The trial project of the human test of M17 of Sherpa.

## 1. Version

- **Name:** v1
- **UI design:** no
- **In scope:**
  - The total and the product of two whole numbers.
- **Out of scope:**
  - Each other operation.

## 2. Purpose

A developer adds two whole numbers or multiplies them in Python code.

**Measured by:** the two acceptance examples pass.

## 3. Roles and glossary

- **The developer:** the person who calls the functions.

## 4. User scenarios

### Compute

- **Start:** the developer has two whole numbers.
- **Main path:** the developer calls the function, and gets the result.
- **Failure:** none: each pair of whole numbers has a result.

## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| CALC-001 | When the developer gives two whole numbers, the library shall give their total. | Purpose | EX-001 |
| CALC-002 | When the developer gives two whole numbers, the library shall give their product. | Purpose | EX-002 |

## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | CALC-001 | The numbers 1 and 3 | 4 |
| EX-002 | CALC-002 | The numbers 2 and 3 | 6 |

## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| The numbers are whole numbers. | The purpose | A fraction needs another type. |

### 8.2 Open questions

None.

## 9. Launch checklist

| Part | Requirements | Reason |
| --- | --- | --- |
{CHECKLIST}
## 10. Review and approval

- The trial script approves the spec.
"""
ABSENT = "not applicable: the trial has no such tool"
UNIT = (
    f'"{PYTHON}" -m pytest -q -p no:cacheprovider --junitxml=.reports/unit.xml --cov=src '
    "--cov-report=lcov:.reports/unit.lcov {files}"
)
TOOL_ROWS = (
    ("install", "not applicable: the trial uses the tools of the environment of the run", "", ""),
    ("versions", f'"{PYTHON}" -m pip freeze --all', "", ""),
    ("test-files", "not applicable: a list of files", "tests/*.py", ""),
    ("locked-files", "not applicable: a list of files", "pytest.ini", ""),
    ("missing-part", r"ModuleNotFoundError\|ImportError\|cannot import name", "", ""),
    ("wrong-result", "AssertionError", "", ""),
    ("real-services", "not applicable: the trial calls no service", "", ""),
    ("unit", UNIT, "src/*.py, tests/test_*.py", ".reports/unit.xml"),
    ("coverage", "not applicable: the unit command writes it", "", ".reports/unit.lcov"),
)
OTHER_TOOLS = (
    "fix",
    "lint",
    "complexity",
    "format",
    "types",
    "boundaries",
    "duplicates",
    "e2e",
    "ui",
    "live",
    "random",
    "dependencies",
    "secrets",
    "security",
    "build",
    "install-package",
    "start",
    "update",
    "publish",
)
TOOLS = "".join(
    f"| {' | '.join(row)} |\n"
    for row in (*TOOL_ROWS, *((name, ABSENT, "", "") for name in OTHER_TOOLS))
)
DESIGN = f"""# Design — two-milestones

How to build what `spec.md` says. If this file and the spec disagree, the spec wins.

## 1. Decisions

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Decided | Python 3.12, with the standard library only. The tests use the tools of the environment of the run. | The trial installs nothing. |

## 2. Architecture

### 2.1 Components

- `src/total.py`: the total of two whole numbers.
- `src/product.py`: the product of two whole numbers.

### 2.2 Directory structure

| Folder | Holds |
| --- | --- |
| `src/` | The code: one module for each function. |
| `tests/` | The tests: one file for each module. |

### 2.3 Settings

| Setting | Default | Meaning |
| --- | --- | --- |

### 2.4 Module boundaries

| Module | May import |
| --- | --- |
| `src/total.py` | none |
| `src/product.py` | none |

### 2.5 Approved parts

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |

### 2.6 Libraries

| Library | Why | How it is used |
| --- | --- | --- |

### 2.7 External services

| Service | Data it gets | Cost |
| --- | --- | --- |

### 2.8 Tools

`pytest.ini` puts `src/` on the path of the tests, so a test imports a module by its name, as
`from total import total`.

| Check | Command | Files | Report |
| --- | --- | --- | --- |
{TOOLS}
## 3. Data model

None: the functions keep no data.

## 4. Interfaces

- `src/total.py`: `def total(a: int, b: int) -> int` gives the total of `a` and `b`.
- `src/product.py`: `def product(a: int, b: int) -> int` gives the product of `a` and `b`.

## 5. Test levels

| Requirement | Level | Real part or fake |
| --- | --- | --- |
| CALC-001 | unit | None |
| CALC-002 | unit | None |

## 6. Open design questions

| ID | Question | Who decides | Blocks what |
| --- | --- | --- | --- |
"""
PLAN = """# Plan — two-milestones

The milestones of the version, in their order.

**Next milestone number: M3**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Total | The total of two numbers | sonnet | medium | no | open |
| **M2** Product | The product of two numbers | sonnet | medium | no | open |

## Milestones

### M1 — Total

- **Refs:** CALC-001, EX-001
- **Module:** `src/total.py`
- **Depends on:** none
- **Build:** Write `total` in `src/total.py`, as section 4 of the design says.

### M2 — Product

- **Refs:** CALC-002, EX-002
- **Module:** `src/product.py`
- **Depends on:** none
- **Build:** Write `product` in `src/product.py`, as section 4 of the design says.
"""
PYTEST_INI = "[pytest]\npythonpath = src\ntestpaths = tests\n"
IGNORED = "\n# The reports of the tests of the trial\n.reports/\n.coverage\n.pytest_cache/\n"


def run(command: list[str], folder: Path) -> str:
    """Run a command in the folder with no shell, and give its output. Exit when it fails."""
    done = subprocess.run(  # noqa: S603 (git, the installer and the scripts of the project)
        command,
        cwd=folder,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode != 0:
        raise SystemExit(f"error: `{' '.join(command)}` failed:\n{done.stdout}{done.stderr}")
    return done.stdout


def git(folder: Path, *args: str) -> str:
    """Run git in the folder, and give its output. Exit when it fails."""
    return run(["git", *args], folder)


def write(folder: Path, name: str, text: str) -> None:
    """Write a text file of the project with LF line ends, as the project stores it."""
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def check_tools() -> None:
    """Exit when the Python of the run has no pytest or no pytest-cov: the tests need them."""
    for module in ("pytest", "pytest_cov"):
        if importlib.util.find_spec(module) is None:
            raise SystemExit(f"error: {PYTHON} has no {module}. Use the Python of the run.")


def install(folder: Path, remote: Path) -> None:
    """Make the folder, and set it up with the installer of the skill, with no GitHub."""
    if remote.exists():
        raise SystemExit(f"error: {remote} exists. Delete it and the folder, then run again.")
    folder.mkdir(parents=True, exist_ok=True)
    options = ["--folder", str(folder), "--no-github", "--purpose", PURPOSE]
    run([sys.executable, str(INSTALLER), *options], folder)


def write_documents(folder: Path) -> None:
    """Write the spec, the design, the plan, the config of pytest and the ignore rules."""
    for name, text in (
        ("docs/spec.md", SPEC),
        ("docs/design.md", DESIGN),
        ("docs/plan.md", PLAN),
        ("pytest.ini", PYTEST_INI),
    ):
        write(folder, name, text)
    ignore = folder / ".gitignore"
    write(folder, ".gitignore", ignore.read_text(encoding="utf-8") + IGNORED)


def commit(folder: Path) -> None:
    """Commit the documents. The fast checks pass first, so the commit hook has its pass."""
    run([sys.executable, "scripts/check.py", "--fast"], folder)
    git(folder, "add", "--all")
    git(folder, "commit", "--quiet", "-m", "Spec, design and plan of the trial")


def approve(folder: Path) -> None:
    """Approve the spec and then the design, as the buttons of the dashboard do (DEC-037)."""
    sys.path.insert(0, str(folder / "scripts"))
    documents = importlib.import_module("sherpa.documents")
    documents.approve(folder, "spec")
    documents.approve(folder, "design")


def add_remote(folder: Path, remote: Path) -> None:
    """Make a local bare repository, make it the remote `origin`, and push `main` to it."""
    run(["git", "init", "--quiet", "--bare", "-b", "main", str(remote)], folder)
    git(folder, "remote", "add", "origin", remote.as_posix())
    git(folder, "push", "--quiet", "-u", "origin", "main")


def main() -> int:
    """Make the trial project in the folder of the command line."""
    parser = argparse.ArgumentParser(description="Make the project of the human test of M17.")
    parser.add_argument("folder", type=Path, help="a new folder, such as C:/temp/two-milestones")
    folder = parser.parse_args().folder.resolve()
    remote = folder.with_name(f"{folder.name}-remote.git")
    check_tools()
    install(folder, remote)
    write_documents(folder)
    commit(folder)
    approve(folder)
    add_remote(folder, remote)
    print(f"The trial is in {folder}, with the remote {remote}.")
    print("Next: in that folder, run `python scripts/milestones-runner.py`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
