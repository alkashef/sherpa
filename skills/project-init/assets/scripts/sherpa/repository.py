"""Git for the runner: branches, commits, merges and worktrees.

M15 makes `worktree`: a separate, detached copy of one commit outside the project (MUT-001,
DEC-078). A mutant is always in such a worktree, never in the project, so no other check sees it.

M16 makes the branches, the commits and the merges of the build lane (LANE-001, section 3.6 of the
design). A version has the branch `version/<name>`, with the name of the spec (DEC-088), and a
milestone has the branch `milestone/M<n>` from the version. Only the runner commits, with the
trailers `Sherpa-Run`, `Sherpa-Milestone`, `Sherpa-Module` and `Sherpa-Refs`, and a merge is a
fast-forward, so the version gets no commit of a session and no commit with no trailers (point 18).
"""

import contextlib
import os
import re
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import check

from sherpa import documents
from sherpa.documents import Milestone

WORKTREE_PREFIX: Final = "sherpa-worktree-"
WORKTREE_NAME: Final = "work"  # the worktree is a new folder below a new temporary folder
VERSION_PREFIX: Final = "version/"
MILESTONE_PREFIX: Final = "milestone/M"
VERSION_TITLE: Final = "Version"  # the section of the spec with the entry Name (DEC-088)
NAME_ENTRY: Final = "Name"
RUN_VARIABLE: Final = "SHERPA_RUN"
RUN: Final = "Sherpa-Run"
MILESTONE: Final = "Sherpa-Milestone"
MODULE: Final = "Sherpa-Module"
REFS: Final = "Sherpa-Refs"
NONE: Final = "none"  # the value of a trailer with no value, such as the refs of a kept milestone
RECORD: Final = "\x1e"  # separates two commits in the output of `git log`
PART: Final = "\x1f"  # separates two trailers of one commit
NUMBER: Final = re.compile(r"M?(\d+)")


@contextlib.contextmanager
def worktree(root: Path, commit: str) -> Iterator[Path]:
    """Make a detached worktree of the commit outside the root, and give its folder.

    The folder is new, below `tempfile.gettempdir()`. At the end, also after an error, the folder
    and the record of the worktree in git go away. No branch of the root changes.

    Raises:
        check.CheckError: If git cannot make the worktree.
    """
    parent = Path(tempfile.mkdtemp(prefix=WORKTREE_PREFIX)).resolve()
    folder = parent / WORKTREE_NAME
    try:
        check.git(root, "worktree", "add", "--detach", "--quiet", str(folder), commit)
        yield folder
    finally:
        with contextlib.suppress(check.CheckError):
            check.git(root, "worktree", "remove", "--force", "--force", str(folder))
        shutil.rmtree(parent, ignore_errors=True)
        with contextlib.suppress(check.CheckError):
            check.git(root, "worktree", "prune")


def version_name(root: Path) -> str:
    """Return the name of the version: the entry Name of the section Version of the spec (DEC-088).

    Raises:
        ValueError: If `docs/spec.md` has no such entry, or the entry is empty or a placeholder.
    """
    path = documents.path_of(root, "spec")
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    part = [lines[index] for index in documents.section(lines, VERSION_TITLE)]
    names = documents.entries(part).get(NAME_ENTRY, [])
    name = documents.plain(names[0]) if names else ""
    if not name or name.startswith("<"):
        raise ValueError("docs/spec.md names no version: its section Version has no entry Name.")
    return name


def milestone_branch(number: int) -> str:
    """Return the name of the branch of a milestone, such as `milestone/M3`."""
    return f"{MILESTONE_PREFIX}{number}"


def current_branch(root: Path) -> str:
    """Return the branch that HEAD names, or "" when HEAD names no branch (DEC-169)."""
    done = check.run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", codes=(0, 1))
    return done.stdout.decode("utf-8", errors="replace").strip()


def has_branch(root: Path, branch: str) -> bool:
    """Tell if the root has this branch."""
    ref = f"refs/heads/{branch}"
    done = check.run_git(root, "rev-parse", "--verify", "--quiet", ref, codes=(0, 1))
    return done.returncode == 0


def commit_of(root: Path, name: str) -> str:
    """Return the commit ID of a branch or a commit.

    Raises:
        check.CheckError: If git knows no such commit.
    """
    peeled = name + "^{commit}"  # the commit, also for the name of a tag
    return check.git(root, "rev-parse", "--verify", peeled).decode("ascii").strip()


def start_version(root: Path) -> str:
    """Make the branch of the version from HEAD when the root does not have it, and give its name.

    The name is `version/<name>`, with the name of the spec (DEC-088). The call checks out no
    branch and changes no file, so a second call finds the branch and changes nothing.

    Raises:
        ValueError: If the spec names no version.
        check.CheckError: If git fails, such as for a name that cannot be the name of a branch.
    """
    branch = f"{VERSION_PREFIX}{version_name(root)}"
    if not has_branch(root, branch):
        check.git(root, "branch", "--quiet", branch, "HEAD")
    return branch


def start_milestone(root: Path, number: int) -> str:
    """Check out a clean branch `milestone/M<n>` from the version, and give the version commit.

    A branch of that name from before, such as that of an earlier try, starts again from the
    version. Each change of a tracked file goes away, and so does each file that git does not
    track and does not ignore, so no work of an earlier try stays (LANE-002). The files that git
    ignores stay, such as the log of the run and the tests that wait (DEC-088).

    Raises:
        ValueError: If the spec names no version.
        check.CheckError: If git fails.
    """
    base = commit_of(root, start_version(root))
    check.git(root, "checkout", "--quiet", "--force", "-B", milestone_branch(number), base)
    check.git(root, "clean", "--force", "-d", "--quiet")
    return base


def one_line(name: str, text: str) -> str:
    """Return the value of a trailer: the text, or `none` when it is empty.

    Raises:
        ValueError: If the text has a line end.
    """
    if documents.LINE_END.search(text):
        raise ValueError(f"The value of the trailer {name} has a line end.")
    return text.strip() or NONE


def commit_message(milestone: Milestone, run: str) -> str:
    """Return the message of the commit of a milestone, with its four trailers (section 3.6).

    The refs are the IDs that the commit builds: none for a milestone that stays.

    Raises:
        ValueError: If a value of a trailer has a line end.
    """
    ids = ", ".join((*milestone.requirements, *milestone.examples))
    title = f"M{milestone.id}: {milestone.title}" + (" (stays)" if milestone.stays else "")
    trailers = (
        (RUN, run),
        (MILESTONE, f"M{milestone.id}"),
        (MODULE, milestone.module),
        (REFS, ids),
    )
    lines = [f"{name}: {one_line(name, value)}" for name, value in trailers]
    return "\n".join([title.strip(), "", *lines]) + "\n"


def commit_milestone(root: Path, milestone: Milestone) -> str:
    """Commit each file of the root on `milestone/M<n>`, on top of the version, and give the commit.

    The commit has the four trailers of section 3.6. A commit that a session made on the branch
    does not stay: the branch first goes back to the commit of the version, with the files as they
    are, so the version gets only commits of the runner (point 18). The commit hook of the project
    runs, so the files need a pass of the fast checks.

    When the files are the files of the version, the call makes no commit and gives the commit of
    the version (DEC-096). An example is a milestone that stays again with the same reason and the
    same helpers. The branch then names the commit of the version, so the merge adds nothing.

    Raises:
        ValueError: If `SHERPA_RUN` has no value, or a value of a trailer has a line end.
        check.CheckError: If git fails, such as when the commit hook refuses the files.
    """
    run = os.environ.get(RUN_VARIABLE, "").strip()
    if not run:
        raise ValueError(f"{RUN_VARIABLE} has no value, so the commit cannot name its run.")
    message = commit_message(milestone, run)
    base = commit_of(root, start_version(root))
    branch = f"refs/heads/{milestone_branch(milestone.id)}"
    check.git(root, "update-ref", branch, base)  # the index and the files do not change
    check.git(root, "symbolic-ref", "HEAD", branch)
    check.git(root, "add", "--all")
    same = check.run_git(root, "diff", "--cached", "--quiet", base, codes=(0, 1))
    if same.returncode == 0:  # no file changed, so the version gets no commit
        return base
    check.git(root, "commit", "--quiet", "--file", "-", stdin=message.encode("utf-8"))
    return commit_of(root, "HEAD")


def merge_milestone(root: Path, number: int) -> None:
    """Merge `milestone/M<n>` into the version, check out the version, and delete the branch.

    The merge is a fast-forward: the version gets the commit of the runner, and no merge commit.

    Raises:
        ValueError: If the spec names no version.
        check.CheckError: If git fails, such as when the version is not below the milestone.
    """
    version = start_version(root)
    branch = milestone_branch(number)
    check.git(root, "checkout", "--quiet", version)
    check.git(root, "merge", "--quiet", "--ff-only", branch)
    check.git(root, "branch", "--quiet", "--delete", "--force", branch)


def built_by(root: Path, requirement: str) -> tuple[int, str]:
    """Return the milestone and the module of the last commit of HEAD whose refs name the ID.

    The trailers of the runner give them (section 3.6). A commit of a person, or of a milestone that
    stays, has no such ref. With no such commit, the result is `(0, "")`.

    Raises:
        check.CheckError: If git fails, such as in a repository with no commit.
    """
    keys = (MILESTONE, MODULE, REFS)
    form = RECORD + PART.join(f"%(trailers:key={key},valueonly)" for key in keys)
    output = check.git(root, "log", f"--format={form}", "HEAD").decode("utf-8", errors="replace")
    for entry in output.split(RECORD):
        parts = [part.strip() for part in entry.split(PART)]
        if len(parts) != len(keys) or requirement not in documents.ids_in(parts[2:]):
            continue
        number = NUMBER.fullmatch(parts[0])
        if number:
            return int(number[1]), "" if parts[1] == NONE else parts[1]
    return 0, ""
