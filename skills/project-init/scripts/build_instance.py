"""Build the files of a new project from the skill's `assets/` folder.

Writes the same files in every project (INIT-001, DEC-026): `CLAUDE.md` (all the sections of the
golden master `assets/CLAUDE_GOLDEN.md`), README.md, the docs, the skills, the settings, the git
hook, `.gitattributes` (LF line ends) and the scripts of Sherpa. It writes no file for a
language: no rules file, no tool config and no starting folder for the code or the tests. The
design of the project selects those (point 1).
Does NOT edit the master. Never overwrites an existing file unless --force is given. The project
name is the name of the TARGET folder unless --name is given.

`config/sherpa.json` holds the settings of sherpa (RUN-31): `test_writer`, the AI that writes the
tests (--test-writer, default claude) with the model and effort recommended for it, and
`test_processes`, the processes that run the tests (4).

Usage:
    python build_instance.py TARGET --purpose "Does X"
    python build_instance.py TARGET --test-writer codex
    python build_instance.py TARGET --dry-run
"""

import argparse
import json
import re
import shutil
from pathlib import Path

# The files of assets/ that get their {{placeholders}} filled.
RENDERED = ("README.md", "docs/spec.md", "docs/design.md", "docs/plan.md")
# The files of assets/ that a project gets as they are, with the skills and the scripts.
COPIED = (
    ".claude/settings.json",
    ".gitattributes",
    ".githooks/pre-commit",
    ".gitignore",
    "docs/releases.md",
    "docs/unapproved-ideas.md",
    "docs/workflow.html",
    "docs/workflow.md",
)
# The folders of a project, and what each one holds. The installer makes no folder for the code or
# the tests: the design changes their rows for its language and makes them (point 1).
FOLDERS = {
    "src/": "All source code.",
    "tests/": "The tests of the levels `unit`, `e2e` and `ui`, and the `live` checks that no "
    "milestone runs.",
    "docs/": "The workflow (text and diagram), the spec, the design, the plan, the unapproved "
    "ideas and the releases.",
    "config/": "`sherpa.json`: the AI that writes the tests, and the processes that run them. "
    "`.env` holds the secrets, if the project has some, and git ignores it.",
    "scripts/": "The scripts of Sherpa: `check.py` and `spec_coverage.py` (the checks), "
    "`dashboard.py`, `release.py`, `run-check.sh` (it starts `check.py` for the hooks), and "
    "`sherpa/` (the modules that the scripts share).",
    ".claude/": "The Claude Code settings, with the hooks, the skills of the workflow, and in "
    "`plugins/build/` the skills of a build session.",
    ".githooks/": "`pre-commit`: it refuses a commit unless the checks passed.",
}


def assets_dir() -> Path:
    """Return the skill's assets/ folder (this script is in the skill's scripts/ folder)."""
    return Path(__file__).resolve().parent.parent / "assets"


def test_writers() -> dict[str, tuple[str, str]]:
    """Map each AI that can write the tests to its recommended model and effort.

    From the vendor docs of November 21, 2026; check the names before a release, because they
    change. Claude takes the model and effort of each row of the plan, so it names none. The
    model ID of Antigravity holds its effort.
    """
    return {
        "claude": ("", ""),
        "antigravity": ("gemini-4-neon-high", "high"),
        "codex": ("gpt-6.2-astra", "high"),
        "copilot": ("gpt-6.2-astra", "high"),
    }


def sherpa_config(writer: str) -> str:
    """Render `config/sherpa.json`: the test writer with its model and effort, and the processes.

    `test_processes` is 4, the only value measured in a project: with 4 processes, a full check
    went from 16 to 17 minutes to 8.6 to 10.4 minutes (RUN-31).
    `check_budget_minutes` has no number (USER-35b): the user sets the budget of a full check
    when runs on more than one project give one. Until then, the dashboard shows no check in red.
    """
    model, effort = test_writers()[writer]
    settings = {
        "test_writer": {"writer": writer, "model": model, "effort": effort},
        "test_processes": 4,
        "check_budget_minutes": None,
    }
    return json.dumps(settings, indent=2) + "\n"


def files_below(folder: str) -> list[str]:
    """Return each file below a folder of assets/, as a path below assets/, with no cache."""
    root = assets_dir() / folder
    files = (p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return sorted(p.relative_to(assets_dir()).as_posix() for p in files)


def copied_files() -> list[str]:
    """Return the asset files that a project gets as they are.

    These are the settings, the docs, the skills, the plugin of the build sessions and the scripts.
    """
    skills = [*files_below(".claude/skills"), *files_below(".claude/plugins/build")]
    return [*COPIED, *skills, *files_below("scripts")]


def folder_table() -> str:
    """Render the folders of a project as a Markdown table.

    The installer makes no `src/` and no `tests/`: the design changes their rows, and the first
    milestone makes them.
    """
    lines = ["| Path | Holds |", "| --- | --- |"]
    lines += [f"| `{path}` | {holds} |" for path, holds in FOLDERS.items()]
    return "\n".join(lines)


def default_fills(name: str) -> dict[str, str]:
    """Return a value for every placeholder: the name and the folders, else TBD."""
    return {
        "{{PROJECT_NAME}}": name,
        "{{PURPOSE}}": "TBD",
        "{{STACK}}": "TBD",
        "{{TEST_COMMAND}}": "python scripts/check.py",
        "{{RUN_COMMAND}}": "TBD",
        "{{SETUP}}": "TBD",
        "{{PROJECT_RULES}}": "none yet",
        "{{DIRECTORY_STRUCTURE}}": folder_table(),
    }


def fill(text: str, fills: dict[str, str]) -> str:
    """Replace every {{placeholder}} that has a value."""
    for placeholder, value in fills.items():
        text = text.replace(placeholder, value)
    return text


def claude_md(golden: Path) -> str:
    """Render CLAUDE.md: each `##` section of the golden file, without the HTML comments.

    Args:
        golden: Path to the golden CLAUDE.md.

    Returns:
        The text of CLAUDE.md, with its placeholders still in it.
    """
    text = golden.read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->[ \t]*\n?", "", text, flags=re.DOTALL)
    body = text[text.index("\n## ") + 1 :]
    return "# CLAUDE.md\n\n" + re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"


def plan_outputs(target: Path, fills: dict[str, str]) -> dict[Path, str]:
    """Return every generated file (path to text): CLAUDE.md, README and the docs."""
    assets = assets_dir()
    outputs = {target / "CLAUDE.md": fill(claude_md(assets / "CLAUDE_GOLDEN.md"), fills)}
    for relative in RENDERED:
        text = (assets / relative).read_text(encoding="utf-8")
        outputs[target / relative] = fill(text, fills)
    return outputs


def write_text(path: Path, text: str, force: bool, dry_run: bool) -> str:
    """Write one file unless it exists (or this is a dry run). Return a status word."""
    if path.exists() and not force:
        return "skipped (exists)"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        # LF on every machine: the shell scripts among these fail with CRLF endings.
        path.write_text(text, encoding="utf-8", newline="\n")
    return "would write" if dry_run else "written"


def copy_file(source: Path, path: Path, force: bool, dry_run: bool) -> str:
    """Copy one file unless it exists (or this is a dry run). Return a status word."""
    if path.exists() and not force:
        return "skipped (exists)"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
    return "would copy" if dry_run else "copied"


def parse_args() -> argparse.Namespace:
    """Read the command-line options. A TARGET is needed."""
    parser = argparse.ArgumentParser(
        description="Build the files of a new project from the golden templates.",
        allow_abbrev=False,
    )
    parser.add_argument("target", type=Path, help="the project folder to write into")
    parser.add_argument("--name", default="", help="project name (default: the TARGET folder name)")
    parser.add_argument("--purpose", default="", help="fills {{PURPOSE}}")
    parser.add_argument(
        "--test-writer",
        default="claude",
        choices=sorted(test_writers()),
        help="the AI that writes the tests (default: claude)",
    )
    parser.add_argument("--stack", default="", help="fills {{STACK}}")
    parser.add_argument("--test-command", default="", help="fills {{TEST_COMMAND}}")
    parser.add_argument("--run-command", default="", help="fills {{RUN_COMMAND}}")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    parser.add_argument("--dry-run", action="store_true", help="list what would be written")
    return parser.parse_args()


def fills_from(args: argparse.Namespace) -> dict[str, str]:
    """Return the placeholder values: defaults, overridden by what the command line gave."""
    fills = default_fills(args.name or args.target.resolve().name)
    given = {
        "{{PURPOSE}}": args.purpose,
        "{{STACK}}": args.stack,
        "{{TEST_COMMAND}}": args.test_command,
        "{{RUN_COMMAND}}": args.run_command,
    }
    fills.update({key: value for key, value in given.items() if value})
    return fills


def build_project(args: argparse.Namespace) -> None:
    """Write every file of a new project, and print what happened to each file."""
    assets = assets_dir()
    outputs = plan_outputs(args.target, fills_from(args))
    outputs[args.target / "config" / "sherpa.json"] = sherpa_config(args.test_writer)
    for path, text in outputs.items():
        print(f"{write_text(path, text, args.force, args.dry_run):18} {path}")
    for relative in copied_files():
        path = args.target / relative
        print(f"{copy_file(assets / relative, path, args.force, args.dry_run):18} {path}")


def main() -> int:
    """Build the files of the project, and print what happened to each file."""
    build_project(parse_args())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
