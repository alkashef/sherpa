"""Release the last files of a version: first the proofs, then the steps (M24, DEC-152).

The human starts it after the run report, with no milestone:

    python scripts/release.py [--without ID ...]

It uses no AI session. The version is the Name of section 1 of docs/spec.md, and the last files
are the commit of the branch `version/<name>`.

1. The proofs (REL-001, point 43). The last run must have a record `proof` for the last files of
   each group: the full checks, the hidden scenarios and the release checks. The proofs must have
   one checksum, and it must be the checksum of the package now. Each requirement of the spec must
   be in the name of a passed test of a proof, or have a human test that passed on that package.
   With no package file, the checksum is `""` for all files, so only a human test of the last
   run counts (DEC-155). `--without ID` releases with no proof of that requirement, and the row
   of the release records the ID (REL-002). A finding of a review or of the use of the software,
   a decision and a mutant that survived refuse nothing: they give evidence, not a proof. With a
   missing proof, the script prints the list, ends with the exit code 1, and changes nothing.
2. The steps (REL-003). It publishes the package that passed (the command of the row `publish`),
   merges the version into `main`, adds the row of the release to docs/releases.md, tags the
   commit of `main` with the date, and pushes `main` and the tag. Each step first looks if it is
   done, so a second call after a failure continues and does not publish again. The publish is
   done when a record `published` has the checksum and the commit of the version (DEC-154).

A step that fails prints its reason and ends with the exit code 1. A bad argument ends with 2.
"""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final

import check

from sherpa import commands, documents, records, repository, run_report, run_review
from sherpa.version_checks import requirement_ids

ROOT: Final = Path(__file__).resolve().parent.parent
GROUPS: Final = run_report.PROOF_GROUPS  # DEC-152(1)
MAIN: Final = "main"
REMOTE: Final = "origin"
RELEASES: Final = "docs/releases.md"
IDEAS: Final = run_review.IDEAS.as_posix()  # the cause list, which the run review commits alone
RELEASES_TITLE: Final = "Releases"  # the heading above the table of the releases
COLUMNS: Final = ["Version", "Name", "Date", "Without"]
BUILD: Final = "build"
PUBLISH: Final = "publish"
NO_FILE: Final = "no package file"  # the checksum of a package file that is not there
NONE: Final = "none"  # the cell Without of a release with no `--without`
RELEASE_TAGS: Final = "v[0-9]*"
SHORT: Final = 7  # the characters of a short commit ID
TAIL: Final = 2000  # the characters of the output of a failed command that the reason keeps
EXIT_OK: Final = 0
EXIT_STOPPED: Final = 1


class StepError(Exception):
    """A step of the release failed. A second call continues after the steps that are done."""


@dataclass(frozen=True)
class Release:
    """What one release is: the version, the last files, the package that passed, the IDs."""

    name: str  # the Name of the version in docs/spec.md
    commit: str  # the commit of the branch of the version: the last files
    sha256: str  # the checksum of the package that passed, or "" with no command `build`
    without: tuple[str, ...]  # the IDs of `--without`, sorted


# --- what the release reads -----------------------------------------------------------------------


def text_of(root: Path, *args: str) -> str:
    """Run git in the root and return its output as text, with no spaces at its ends.

    Raises:
        check.CheckError: If git fails.
    """
    return check.git(root, *args).decode("utf-8", errors="replace").strip()


def is_in(root: Path, commit: str, target: str) -> bool:
    """Tell if the commit is the target or a commit before it."""
    done = check.run_git(root, "merge-base", "--is-ancestor", commit, target, codes=(0, 1, 128))
    return done.returncode == 0


def table_rows(lines: list[str]) -> list[dict[str, str]]:
    """Return the rows of the table of the releases, by the name of its column."""
    found = documents.find(lines, RELEASES_TITLE)
    return [dict(zip(found.header, row, strict=True)) for _, row in found.rows]


def main_rows(root: Path) -> list[dict[str, str]]:
    """Return the rows of docs/releases.md of the branch `main`, or none when it has no file."""
    done = check.run_git(root, "show", f"{MAIN}:{RELEASES}", codes=(0, 128))
    if done.returncode != 0:
        return []
    return table_rows(done.stdout.decode("utf-8-sig", errors="replace").splitlines())


def package_checksum(root: Path) -> str:
    """Return the checksum of the package now: the one of `run_report.package_checksum` (DEC-155).

    A row `build` with a command whose file is not there gives a value that no proof has.
    """
    row = documents.tools(root).get(BUILD)
    if row is not None and row.command and not (row.report and (root / row.report).is_file()):
        return NO_FILE
    return run_report.package_checksum(root)


def _same_files(root: Path, commit: str) -> list[str]:
    """Return the commit, then each commit below it while the one above changes only the cause list.

    The run review commits `docs/unapproved-ideas.md` alone after the proofs (DEC-165), so the
    proofs of a commit below such a commit hold for it too. The newest commit comes first.
    """
    found = [commit]
    while True:
        parents = text_of(root, "rev-list", "--parents", "--max-count=1", found[-1]).split()[1:]
        if len(parents) != 1:
            return found
        changed = text_of(root, "diff", "--name-only", parents[0], found[-1]).splitlines()
        if changed != [IDEAS]:
            return found
        found.append(parents[0])


def counted_proofs(root: Path, commit: str) -> list[dict[str, Any]]:
    """Return the records `proof` that count: of the last run, which ended, for the last files.

    They are the proofs of the newest commit of `_same_files` that has one.
    """
    run = run_report.last_run(root)
    if not run or not run_report.run_ended(root):
        return []
    proofs = records.read(root, "proof", run)
    for same in _same_files(root, commit):
        found = [record for record in proofs if record.get("commit") == same]
        if found:
            return found
    return []


def one_checksum(proofs: list[dict[str, Any]]) -> str | None:
    """Return the checksum of the proofs when they have one, else None."""
    sums = {str(record.get("sha256", "")) for record in proofs}
    return sums.pop() if len(sums) == 1 else None


def human_passed(root: Path, sha256: str | None) -> set[str]:
    """Return each requirement whose last human test on the package `sha256` passed.

    With the checksum `""` (no package file), the checksum does not tell which files the human
    tested, so only the records of the last run count (DEC-154).
    """
    last: dict[str, str] = {}
    run = run_report.last_run(root) if sha256 == "" else ""
    for record in records.read(root, "human", run):
        if sha256 is not None and record.get("sha256") == sha256:
            for name in documents.ids_in([str(record.get("requirement", ""))]):
                last[name] = str(record.get("state", ""))
    return {name for name, state in last.items() if state == "passed"}


# --- the proofs (REL-001, REL-002) ----------------------------------------------------------------


def file_problems(root: Path) -> list[str]:
    """Return the problems of the files: docs/releases.md, the branch `main` and the changes."""
    lines: list[str] = []
    path = documents.path_of(root, "releases")
    if not path.is_file():
        lines.append(f"{RELEASES} is not there. Put the file of the template back.")
    elif documents.find(path.read_text("utf-8-sig").splitlines(), RELEASES_TITLE).header != COLUMNS:
        lines.append(f"{RELEASES} has no table with the columns {', '.join(COLUMNS)}.")
    if not repository.has_branch(root, MAIN):
        lines.append(f"The project has no branch {MAIN}.")
    status = check.git(root, "status", "--porcelain").decode("utf-8", errors="replace")
    for change in status.splitlines():  # `XY path`: two signs of the state, a space, the path
        lines.append(f"{change[3:]} is not committed. The proofs are for the committed files.")
    return lines


def unknown_ids(root: Path, without: Sequence[str]) -> list[str]:
    """Return a problem for each ID of `--without` that is not a requirement of the spec."""
    known = requirement_ids(root)
    return [
        f"--without {name}: docs/spec.md has no requirement {name}."
        for name in without
        if name not in known
    ]


def group_problems(proofs: list[dict[str, Any]], commit: str) -> list[str]:
    """Return a problem for each group of checks with no proof that counts."""
    names = {record.get("name") for record in proofs}
    return [
        f"{group}: the last run has no proof that they passed on the last files "
        f"(commit {commit[:SHORT]})."
        for group in GROUPS
        if group not in names
    ]


def checksum_problems(root: Path, proofs: list[dict[str, Any]]) -> list[str]:
    """Return a problem when the package now is not the one package that the proofs name."""
    sha256 = one_checksum(proofs)
    if sha256 is None:
        return ["checksum: the proofs of the last run do not name one package."]
    if sha256 != package_checksum(root):
        return [
            "checksum: the package now is not the package that passed the checks. "
            "Run the checks again on this package."
        ]
    return []


def requirement_problems(
    root: Path, proofs: list[dict[str, Any]], without: Sequence[str]
) -> list[str]:
    """Return a problem for each requirement with no passed test and no passed human test."""
    tested = set(documents.ids_in([str(record.get("requirements", "")) for record in proofs]))
    proved = tested | human_passed(root, one_checksum(proofs))
    return [
        f"{name}: no test and no human test passed on the last files. "
        f"Add `--without {name}` to release with no proof of it."
        for name in sorted(requirement_ids(root))
        if name not in proved and name not in without
    ]


def proof_problems(root: Path, name: str, without: Sequence[str]) -> list[str]:
    """Return the problems of the proofs of the last files of the version `name`."""
    branch = f"{repository.VERSION_PREFIX}{name}"
    if not repository.has_branch(root, branch):
        return [f"The branch {branch} of the version is not there."]
    commit = repository.commit_of(root, branch)
    lines: list[str] = []
    if any(row.get("Name") == name for row in main_rows(root)) and not is_in(root, commit, MAIN):
        lines.append(
            f"Version {name} has a release. One release ends a version: a fix after it goes "
            "into the next version."
        )
    proofs = counted_proofs(root, commit)
    lines += group_problems(proofs, commit)
    lines += checksum_problems(root, proofs)
    return lines + requirement_problems(root, proofs, without)


def release_problems(root: Path, without: Sequence[str]) -> list[str]:
    """Return one line for each missing proof of the release, or [] when it can go on (REL-001).

    Args:
        root: The root of the project.
        without: The requirement IDs of `--without`, which need no proof (REL-002).

    Returns:
        The problems. Each line names what is missing: a group of checks, the checksum, a
        requirement ID, a file that is not committed, or a file of the release.
    """
    try:
        lines = [*file_problems(root), *unknown_ids(root, without)]
        try:
            name = repository.version_name(root)
        except ValueError as error:
            return [*lines, str(error)]
        return lines + proof_problems(root, name, without)
    except (OSError, ValueError, check.CheckError) as error:
        return [f"The release cannot read the project: {error}"]


# --- the steps (REL-003) --------------------------------------------------------------------------


def release_of(root: Path, without: Sequence[str]) -> Release:
    """Return the release of the last files, after `release_problems` found no problem."""
    name = repository.version_name(root)
    commit = repository.commit_of(root, f"{repository.VERSION_PREFIX}{name}")
    sha256 = one_checksum(counted_proofs(root, commit)) or ""
    return Release(name, commit, sha256, tuple(sorted(set(without))))


def publish(root: Path, release: Release) -> None:
    """Run the command of the row `publish` one time for the package, and record it.

    The step is done when the log has a record `published` with the checksum of the package and
    the commit of the version (DEC-154): with no package file, each version has the checksum
    `""`. The release never builds the package again.

    Raises:
        StepError: If the command fails.
    """
    done = records.read(root, "published")
    if any(r.get("sha256") == release.sha256 and r.get("commit") == release.commit for r in done):
        print("Publish: done before.")
        return
    row = documents.tools(root).get(PUBLISH)
    if row is None or not row.command:
        print("Publish: the row publish has no command, so the release publishes nothing.")
        return
    ran = commands.run(row.command, root, check.CHECK_SECONDS)
    if ran.code != 0 or ran.timed_out:
        raise StepError(f"Publish failed (exit code {ran.code}):\n{ran.output[-TAIL:]}")
    records.add(root, "published", sha256=release.sha256, commit=release.commit)
    print("Publish: done.")


def merge(root: Path, release: Release) -> None:
    """Check out `main`, and merge the branch of the version into it with a merge commit.

    The step is done when the commit of the version is in `main`.

    Raises:
        StepError: If git cannot merge. The merge stops, `main` stays as it was, and the root
            goes back to the branch of the version, so a second call reads its spec (DEC-155).
    """
    check.git(root, "checkout", "--quiet", MAIN)
    if is_in(root, release.commit, MAIN):
        print(f"Merge: {MAIN} has the version before.")
        return
    branch = f"{repository.VERSION_PREFIX}{release.name}"
    done = check.run_git(root, "merge", "--no-ff", "--no-edit", branch, codes=range(256))
    if done.returncode != 0:
        check.run_git(root, "merge", "--abort", codes=range(256))
        check.run_git(root, "checkout", "--quiet", branch, codes=range(256))
        error = done.stderr.decode("utf-8", errors="replace").strip()
        raise StepError(f"git cannot merge {branch} into {MAIN}: {error}")
    print(f"Merge: {branch} is in {MAIN}.")


def free_version(root: Path, day: date) -> str:
    """Return the version of a release on the day: YYYY.MM.DD, with `.2`, `.3` for a used tag."""
    base = day.strftime("%Y.%m.%d")
    tags = set(text_of(root, "tag", "--list").split())
    version, count = base, 1
    while f"v{version}" in tags:
        count += 1
        version = f"{base}.{count}"
    return version


def row_text(release: Release, version: str, day: date) -> str:
    """Return the row of the release: Version, Name, Date and Without."""
    cells = [version, release.name, day.isoformat(), ", ".join(release.without) or NONE]
    return "| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |"


def table_end(lines: list[str]) -> int:
    """Return the index after the last line of the table of the releases."""
    start = documents.section(lines, RELEASES_TITLE).start
    index = next(i for i in range(start, len(lines)) if lines[i].lstrip().startswith("|"))
    while index < len(lines) and lines[index].lstrip().startswith("|"):
        index += 1
    return index


def add_row(root: Path, release: Release, day: date) -> str:
    """Add the row of the release to docs/releases.md of `main`, commit it, and give its Version.

    The step is done when the table of `main` has a row with the name of the version.

    Raises:
        StepError: If git refuses the commit (`commit_row`).
    """
    for row in main_rows(root):
        if row.get("Name") == release.name:
            print(f"Row: {RELEASES} has the release before.")
            return row.get("Version", "")
    version = free_version(root, day)
    path = documents.path_of(root, "releases")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    lines.insert(table_end(lines), row_text(release, version, day))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    commit_row(root, version)
    print(f"Row: the release {version} is in {RELEASES}.")
    return version


def commit_row(root: Path, version: str) -> None:
    """Commit docs/releases.md alone, with the message `Release <version>`.

    Raises:
        StepError: If git refuses the commit. The file then gets back its text.
    """
    try:
        check.git(root, "add", "--", RELEASES)
        check.git(root, "commit", "--quiet", "-m", f"Release {version}", "--", RELEASES)
    except check.CheckError as error:
        check.run_git(root, "reset", "--quiet", "--", RELEASES, codes=range(256))
        check.run_git(root, "checkout", "--", RELEASES, codes=range(256))
        raise StepError(str(error)) from error


def add_tag(root: Path, version: str) -> str:
    """Tag the commit of `main` as v<version>, and give the tag.

    The step is done when a tag `v[0-9]*` names that commit.
    """
    head = repository.commit_of(root, MAIN)
    named = text_of(root, "tag", "--points-at", head, "--list", RELEASE_TAGS).split()
    tag = f"v{version}"
    if named:
        print(f"Tag: {MAIN} has a tag before.")
        return tag if tag in named else named[0]
    check.git(root, "tag", "--annotate", "-m", f"Release {version}", tag, head)
    print(f"Tag: {tag}.")
    return tag


def push(root: Path, tag: str) -> None:
    """Push `main` and the tag to origin. A push that has nothing new changes nothing.

    Raises:
        StepError: If the push fails.
    """
    done = check.run_git(root, "push", "--quiet", REMOTE, MAIN, tag, codes=range(256))
    if done.returncode != 0:
        error = done.stderr.decode("utf-8", errors="replace").strip()
        raise StepError(
            f"The push failed: {error}\nStart the release again: it continues with the push."
        )
    print(f"Push: {MAIN} and {tag} are on {REMOTE}.")


def run_steps(root: Path, release: Release, day: date) -> None:
    """Do the steps of the release in their order: publish, merge, row, tag and push."""
    publish(root, release)
    merge(root, release)
    version = add_row(root, release, day)
    push(root, add_tag(root, version))


# --- the command line -----------------------------------------------------------------------------


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the command line: only `--without ID`. Another argument ends with the exit code 2."""
    parser = argparse.ArgumentParser(
        description="Release the last files of the version, when the last run proved them."
    )
    parser.add_argument(
        "--without",
        action="extend",
        nargs="+",
        default=[],
        metavar="ID",
        help="a requirement to release with no proof; the row of the release records it",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Refuse the release with a list, or do its steps. Return the exit code."""
    without = sorted(set(parse_args(argv).without))
    problems = release_problems(ROOT, without)
    if problems:
        print("The release is refused. These proofs are missing:")
        for line in problems:
            print(f"- {line}")
        return EXIT_STOPPED
    try:
        run_steps(ROOT, release_of(ROOT, without), date.today())
    except (StepError, OSError, ValueError, check.CheckError) as error:
        print(f"The release stopped: {error}")
        return EXIT_STOPPED
    print("The release is done.")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
