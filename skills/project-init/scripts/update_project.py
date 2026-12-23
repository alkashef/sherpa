"""Update a project that has an older Sherpa: the release that it has, and the refusal.

The update refuses while the tree has a change, the plan has an open milestone or a run works, and
it changes no file (SUPD-001, DEC-177). It runs from the installed skill, which is the new release,
and uses the package `sherpa` of that release (DEC-170, DEC-182).

This version does not update the files yet: with no refusal, it names the release of the project,
changes nothing and ends with exit code 1.

Usage:
    python update_project.py [FOLDER] [--releases FILE]

FOLDER is the root of the project (default: the current folder). FILE holds the hashes of each
release (default: releases.json next to this script, DEC-175).
"""

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from project_files import SECTION_KEY, read_git, text_hash

# The package `sherpa` of the release that the update installs (DEC-182).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "assets" / "scripts"))

from sherpa import documents, guard

RELEASES = Path(__file__).resolve().with_name("releases.json")
VERSION_FILE = "scripts/sherpa/VERSION"
PLAN_TABLE = "Milestones at a glance"
STOPPED = 1  # the exit code of an update that changed nothing


# The release of the project (DEC-176).


def _named_release(path: Path, known: Mapping[str, Mapping[str, str]]) -> str:
    """Return the release on the first line of the file VERSION, when it is a known one."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    release = lines[0].strip() if lines else ""
    if release not in known:
        raise ValueError(f"{VERSION_FILE} names the release '{release}', which is not known.")
    return release


def _equal_files(folder: Path, hashes: Mapping[str, str]) -> int:
    """Return the number of files of the project that are equal to the file of a release."""
    return sum(
        1
        for name, digest in hashes.items()
        if not name.startswith(SECTION_KEY)
        and (folder / name).is_file()
        and text_hash((folder / name).read_bytes()) == digest
    )


def _age(release: str) -> tuple[int, ...]:
    """Return the parts of a release `YYYY.MM.DD[.N]` as numbers: the newer one is larger."""
    return tuple(int(part) for part in release.split(".") if part.isdigit())


def project_release(folder: Path, known: Mapping[str, Mapping[str, str]]) -> str:
    """Return the release of Sherpa that the project has (DEC-176).

    Args:
        folder: The root of the project.
        known: The hashes of the files of each release.

    Raises:
        ValueError: The release is not known, or no file of the project is equal to a release.
    """
    if (folder / VERSION_FILE).is_file():
        return _named_release(folder / VERSION_FILE, known)
    # A project of the old workflow has no file VERSION: most of its files are those of its release.
    counts = {release: _equal_files(folder, hashes) for release, hashes in known.items()}
    best = max(counts, key=lambda release: (counts[release], _age(release)), default="")
    if not counts.get(best):
        raise ValueError(
            f"the project has no {VERSION_FILE}, and no file of it is equal to a file of a release."
        )
    return best


# The refusal (DEC-177).


def _changes(folder: Path) -> str:
    """Return the refusal for a tree with a change, or an empty text."""
    lines = read_git(folder, "status", "--porcelain", "--untracked-files=normal").splitlines()
    if not lines:
        return ""
    names = ", ".join(line[3:] for line in lines[:5])
    return f"the tree has changes that are not in a commit: {names}. Commit or stash them first."


def _milestone_name(row: Mapping[str, str]) -> str:
    """Return the number of the milestone of a row, such as `M3`, or else its cell."""
    cell = row.get("Milestone", "")
    number = re.search(r"\bM\d+\b", cell)
    return number[0] if number else cell


def _open_milestones(folder: Path) -> str:
    """Return the refusal for a plan with a milestone, or an empty text.

    A built milestone leaves the plan, so each row is an open one, also a row that stays.
    """
    rows = documents.table(folder, "plan", PLAN_TABLE)
    if not rows:
        return ""
    names = ", ".join(_milestone_name(row) for row in rows)
    return f"the plan has open milestones: {names}. Finish or remove them first."


def _working_run(folder: Path) -> str:
    """Return the refusal for a run that works in the project, or an empty text."""
    pid = guard.working_runner(folder)
    if pid is None:
        return ""
    return f"a run works in the project (process {pid}). Wait for its end, or stop it."


def refusals(folder: Path) -> list[str]:
    """Return each reason why the update cannot start, and [] when it can. It changes no file.

    Raises:
        ValueError: git or the plan cannot be read.
    """
    if not (folder / ".git").exists():
        return [f"{folder} is not the root of a git repository."]
    found = (_changes(folder), _open_milestones(folder), _working_run(folder))
    return [reason for reason in found if reason]


# The command line.


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(
        description="Update the Sherpa of a project.", allow_abbrev=False
    )
    parser.add_argument(
        "folder", type=Path, nargs="?", default=Path.cwd(), help="default: current folder"
    )
    parser.add_argument(
        "--releases", type=Path, default=RELEASES, help="the hashes of each release"
    )
    args = parser.parse_args(argv)
    args.folder = args.folder.resolve()
    return args


def stop(step: str, cause: object) -> int:
    """Print why the update stopped, and return its exit code."""
    print(f"Stopped: {step}: {cause}")
    return STOPPED


def release_of(args: argparse.Namespace) -> str:
    """Return the release of the project, from the file of the releases of the command line."""
    known: dict[str, dict[str, str]] = json.loads(args.releases.read_text(encoding="utf-8"))
    return project_release(args.folder, known)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the update, or name the release of the project. Nothing changes."""
    args = parse_args(argv)
    try:
        if found := refusals(args.folder):
            return stop("start", " ".join(found))
    except (OSError, ValueError) as error:
        return stop("start", error)
    try:
        release = release_of(args)
    except (OSError, ValueError) as error:
        return stop("release", error)
    return stop(
        "update",
        f"the project has Sherpa {release}. This script cannot update the files yet. "
        "Nothing has changed.",
    )


if __name__ == "__main__":
    raise SystemExit(main())
