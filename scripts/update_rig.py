"""Put the last release of Sherpa in place of the rig, the tools that build Sherpa (point 49).

The release of Sherpa runs it (CLAUDE.md, Release):

    python scripts/update_rig.py             # the rig gets the files of the newest tag `v*`
    python scripts/update_rig.py --release [--without ID ...]   # release Sherpa first, then
                                                                 # update the rig

The rig is the part of a project that runs the workflow: `scripts/`, `.githooks/`, the settings,
the skills and the plugins of `.claude/`, and `docs/workflow.md` with its page. The script builds
a new project from the skill of the tag with `build_instance.py`, in a temporary folder. It copies
these parts into a second worktree of HEAD. A file of a part that the new project does not have
goes away, but `scripts/update_rig.py` stays. Then the fast checks run in the worktree
(`scripts/check.py --fast`). If they pass, the worktree commits, the branch moves to the commit
(fast-forward only), and git pushes the branch. If they fail, the branch does not change.

`--release` first asks `scripts/release.py` of the rig for the proofs of the last run (REL-001):
the full checks, the hidden scenarios, the release checks and each requirement, for HEAD, which
must be the last commit of the branch of the version. A missing proof refuses the release, with
the list, and changes nothing. `--without ID` releases with no proof of that requirement
(REL-002). Then it writes the date (`YYYY.MM.DD`, then `.2` for a second release of the same
day) into `skills/project-init/assets/scripts/sherpa/VERSION`, runs the fast checks, commits, and
tags the commit `v<version>`. It moves `main` to the commit (fast-forward only) and pushes the
branch, `main` and the tag in one push. Then it updates the rig. After a stop, a second call goes
on: a VERSION that HEAD already has is not committed again, a release tag on HEAD is not made
again, and the proofs are those of the commit below the commit of the version. A VERSION or a tag
on HEAD that is not that commit refuses the release.

Uncommitted files or a HEAD that is not on a branch stop each mode. The exit code is 0 when the
work is done, or 1 when a step stopped it, with the reason.
"""

import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
SKILL: Final = "skills/project-init"
VERSION_FILE: Final = f"{SKILL}/assets/scripts/sherpa/VERSION"
BUILD: Final = f"{SKILL}/scripts/build_instance.py"
PARTS: Final = (
    "scripts",
    ".githooks",
    ".claude/settings.json",
    ".claude/skills",
    ".claude/plugins",
    "docs/workflow.md",
    "docs/workflow.html",
)
KEPT: Final = frozenset({"scripts/update_rig.py"})  # a file of the rig that no release has
CHECK: Final = ("scripts/check.py", "--fast")
RELEASE_TAGS: Final = "v[0-9]*"
MAIN: Final = "main"
REMOTE: Final = "origin"
EXIT_OK: Final = 0
EXIT_STOPPED: Final = 1
DESCRIPTION: Final = "Put the last release of Sherpa in place of the rig."
# The proofs of the release of a project, without its own files: Sherpa has no docs/releases.md,
# because its release is a tag. It runs in `scripts/`, so `release` is the script of the rig.
PROOFS: Final = """\
import sys
import check
import release
from sherpa import repository
root, target, without = release.ROOT, sys.argv[1], sys.argv[2:]
try:
    name = repository.version_name(root)
    branch = f"{repository.VERSION_PREFIX}{name}"
    lines = release.unknown_ids(root, without)
    if not repository.has_branch(root, branch):
        lines.append(f"The branch {branch} of the version is not there.")
    elif repository.commit_of(root, branch) != repository.commit_of(root, "HEAD"):
        lines.append(f"HEAD is not the last commit of {branch}.")
    commit = repository.commit_of(root, target)
    proofs = release.counted_proofs(root, commit)
    lines += release.group_problems(proofs, commit)
    lines += release.checksum_problems(root, proofs)
    lines += release.requirement_problems(root, proofs, without)
except (OSError, ValueError, check.CheckError) as error:
    lines = [f"The release cannot read the proofs: {error}"]
print("\\n".join(lines))
"""


class RigError(Exception):
    """A step failed. The message says which step, and why."""


def program(name: str) -> str:
    """Return the full path of a program on the PATH.

    Raises:
        RigError: If the program is not on the PATH.
    """
    found = shutil.which(name)
    if found is None:
        raise RigError(f"{name} is not on the PATH.")
    return found


def run(command: Sequence[str], folder: Path, env: dict[str, str] | None = None) -> str:
    """Run a command in the folder with no shell, and return its output.

    Raises:
        RigError: If the command ends with an exit code that is not 0.
    """
    done = subprocess.run(
        list(command),
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode != 0:
        said = (done.stderr or done.stdout).strip()
        raise RigError(
            f"`{' '.join(command[1:3])}` failed with exit code {done.returncode}: {said}"
        )
    return done.stdout.strip()


def git(folder: Path, *args: str) -> str:
    """Run git in the folder, with the PATH of the checks, and return its output.

    The commit hook runs the command `versions` of the Tools table, so it must find the same
    `python` as the fast checks, or the hook finds no pass.

    Raises:
        RigError: If git fails.
    """
    return run([program("git"), *args], folder, check_env())


def check_env() -> dict[str, str]:
    """Return the variables of the checks: the folders of this Python first on the PATH.

    The commands of the Tools table call `python`, so they run in the environment of this script.
    """
    home = Path(sys.executable).parent
    first = [
        str(path) for path in (home, home / "Scripts", home / "Library" / "bin") if path.is_dir()
    ]
    return {**os.environ, "PATH": os.pathsep.join([*first, os.environ.get("PATH", "")])}


def run_checks(folder: Path) -> None:
    """Run the fast checks in the folder, and show their output.

    Raises:
        RigError: If a check fails.
    """
    command = [sys.executable, str(folder / CHECK[0]), *CHECK[1:]]
    done = subprocess.run(command, cwd=folder, env=check_env(), check=False)
    if done.returncode != 0:
        raise RigError(f"the fast checks failed in {folder} (exit code {done.returncode}).")


def current_branch(root: Path) -> str:
    """Return the branch of HEAD.

    Raises:
        RigError: If the tree has uncommitted files, or HEAD is not on a branch.
    """
    if git(root, "status", "--porcelain", "--untracked-files=all"):
        raise RigError("the tree has uncommitted files. Commit them or remove them first.")
    branch = git(root, "branch", "--show-current")
    if not branch:
        raise RigError("HEAD is not on a branch.")
    return branch


def release_tags(root: Path) -> list[str]:
    """Return the release tags, the newest first."""
    return git(root, "tag", "--list", RELEASE_TAGS, "--sort=-v:refname").split()


def newest_tag(root: Path) -> str:
    """Return the newest release tag.

    Raises:
        RigError: If the repository has no release tag.
    """
    tags = release_tags(root)
    if not tags:
        raise RigError("the repository has no release tag v<date>.")
    return tags[0]


def head_tag(root: Path) -> str | None:
    """Return the newest release tag of HEAD, or None: a release that stopped before its push."""
    tags = git(root, "tag", "--points-at", "HEAD", "--list", RELEASE_TAGS, "--sort=-v:refname")
    return tags.split()[0] if tags else None


def next_version(root: Path, today: date) -> str:
    """Return the version of a release today: the date, then `.2`, `.3` when it has a tag."""
    tags = set(release_tags(root))
    version, number = today.strftime("%Y.%m.%d"), 1
    while f"v{version}" in tags:
        number += 1
        version = f"{today:%Y.%m.%d}.{number}"
    return version


# The update of the rig.


def build_release(root: Path, tag: str, temp: Path) -> Path:
    """Build a new project from the skill of the tag, in the temporary folder, and return it.

    Raises:
        RigError: If git or the build fails.
    """
    archive, source, project = temp / "skill.zip", temp / "release", temp / "project"
    git(root, "archive", "--format=zip", f"--output={archive}", tag, SKILL)
    with zipfile.ZipFile(archive) as packed:
        packed.extractall(source)
    run([sys.executable, str(source / BUILD), str(project), "--name", root.name], temp)
    return project


def files_of(path: Path) -> list[Path]:
    """Return the file, or each file below the folder, or nothing when the path is not there."""
    if path.is_file():
        return [path]
    return sorted(item for item in path.rglob("*") if item.is_file()) if path.is_dir() else []


def replace_part(project: Path, tree: Path, part: str) -> None:
    """Put the part of the new project in place of the part of the tree, but keep KEPT."""
    for path in files_of(tree / part):
        if path.relative_to(tree).as_posix() not in KEPT:
            path.unlink()
    for path in files_of(project / part):
        target = tree / path.relative_to(project)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


@contextlib.contextmanager
def worktree(root: Path, temp: Path) -> Iterator[Path]:
    """Give a second worktree of HEAD in the temporary folder, and remove it at the end."""
    tree = temp / "rig"
    git(root, "worktree", "add", "--quiet", "--detach", str(tree), "HEAD")
    try:
        yield tree
    finally:
        with contextlib.suppress(RigError):
            git(root, "worktree", "remove", "--force", str(tree))
        with contextlib.suppress(RigError):
            git(root, "worktree", "prune")


def rig_commit(root: Path, tag: str) -> str | None:
    """Commit the rig of the tag in a second worktree, and return the commit.

    Give None when the rig is already the rig of the tag.

    Raises:
        RigError: If a step or a check fails. The branch then does not change.
    """
    with tempfile.TemporaryDirectory(prefix="rig-", ignore_cleanup_errors=True) as name:
        temp = Path(name)
        project = build_release(root, tag, temp)
        with worktree(root, temp) as tree:
            for part in PARTS:
                replace_part(project, tree, part)
            git(tree, "add", "--all")
            if not git(tree, "status", "--porcelain"):
                return None
            run_checks(tree)
            git(tree, "commit", "--quiet", "--message", f"Rig: Sherpa {tag}")
            return git(tree, "rev-parse", "HEAD")


def update(root: Path) -> int:
    """Put the rig of the newest release tag in place, commit it and push it.

    Raises:
        RigError: If a step or a check fails.
    """
    branch = current_branch(root)
    tag = newest_tag(root)
    commit = rig_commit(root, tag)
    if commit is None:
        print(f"The rig is already Sherpa {tag}.")
        return EXIT_OK
    git(root, "merge", "--ff-only", "--quiet", commit)
    git(root, "push", "--quiet", REMOTE, f"refs/heads/{branch}")
    print(f"The rig is now Sherpa {tag}: commit {commit[:7]} on {branch}, pushed.")
    return EXIT_OK


# The release of Sherpa.


def require_main_below(root: Path, branch: str) -> None:
    """Make sure that `main` can move to HEAD with a fast-forward.

    Raises:
        RigError: If `main` has a commit that HEAD does not have.
    """
    if branch == MAIN or not git(root, "branch", "--list", MAIN):
        return
    try:
        git(root, "merge-base", "--is-ancestor", MAIN, "HEAD")
    except RigError as error:
        raise RigError(
            f"{MAIN} has commits that {branch} does not have. Merge them first."
        ) from error


def publish_refs(root: Path, branch: str, tag: str) -> list[str]:
    """Move `main` to HEAD (fast-forward only), and return the refs to push."""
    refs = [f"refs/heads/{branch}"]
    if branch != MAIN:
        git(root, "fetch", "--quiet", ".", f"HEAD:refs/heads/{MAIN}")
        refs.append(f"refs/heads/{MAIN}")
    return [*refs, f"refs/tags/{tag}"]


def missing_proofs(root: Path, target: str, without: Sequence[str]) -> list[str]:
    """Return one line for each proof of the last run that the target lacks, or [] (REL-001).

    The target is HEAD, or the commit below the commit of the version after a release that
    stopped. HEAD must be the last commit of the branch of the version. `without` holds the
    requirements that need no proof (REL-002).

    Raises:
        RigError: If the check cannot run.
    """
    command = [sys.executable, "-c", PROOFS, target, *without]
    output = run(command, root / "scripts", check_env())
    return output.splitlines()


def has_version(root: Path, version: str) -> bool:
    """Tell if VERSION already holds the version: a release that stopped after its commit."""
    path = root / VERSION_FILE
    return path.is_file() and path.read_text(encoding="utf-8") == f"{version}\n"


def is_release_commit(root: Path, version: str) -> bool:
    """Tell if HEAD is the commit of the version that `commit_version` makes, and only that.

    It has one parent, it changes only VERSION, and its message is `Release Sherpa <version>`.
    """
    parents = git(root, "rev-list", "--parents", "--max-count=1", "HEAD").split()[1:]
    if len(parents) != 1:
        return False
    changed = git(root, "diff", "--name-only", "HEAD^", "HEAD").splitlines()
    subject = git(root, "log", "-1", "--format=%s")
    return changed == [VERSION_FILE] and subject == f"Release Sherpa {version}"


def proof_target(root: Path, version: str, tagged: bool) -> str:
    """Return the commit whose proofs the release needs: HEAD, or HEAD^ after a stop.

    A release that stopped after the commit of its version, or after its tag, has the proofs of
    the commit below it. A VERSION or a tag that another commit holds refuses the release, so that
    no commit skips the proofs.

    Raises:
        RigError: If HEAD has the version or a tag, but is not the commit of the version.
    """
    if not tagged and not has_version(root, version):
        return "HEAD"
    if is_release_commit(root, version):
        return "HEAD^"
    raise RigError(
        f"HEAD has the version {version} or a release tag, but it is not the commit "
        f"`Release Sherpa {version}` that changes only {VERSION_FILE}."
    )


def require_proofs(root: Path, target: str, without: Sequence[str]) -> None:
    """Refuse the release when a proof of the last run is missing.

    Raises:
        RigError: With the list of the missing proofs.
    """
    missing = missing_proofs(root, target, without)
    if missing:
        raise RigError(
            "the release is refused. These proofs are missing:\n"
            + "\n".join(f"- {line}" for line in missing)
        )


def commit_version(root: Path, version: str) -> None:
    """Write the version into VERSION, run the fast checks, and commit the file.

    When HEAD already has the version, such as after a release that stopped at its tag or its push,
    nothing changes, so that a second call goes on.

    Raises:
        RigError: If a check or git fails. VERSION then gets its text back.
    """
    if has_version(root, version):
        return
    path = root / VERSION_FILE
    path.write_text(f"{version}\n", encoding="utf-8", newline="\n")
    try:
        run_checks(root)
    except RigError:
        git(root, "checkout", "--", VERSION_FILE)
        raise
    git(root, "commit", "--quiet", "--message", f"Release Sherpa {version}", "--", VERSION_FILE)


def release(root: Path, today: date, without: Sequence[str] = ()) -> int:
    """Release Sherpa: the proofs, the version, the tag, `main`, the push, then the rig.

    A release that stopped after the commit of its version checks the proofs of the commit below
    it (`proof_target`).

    Raises:
        RigError: If a proof is missing, or a step or a check fails.
    """
    branch = current_branch(root)
    require_main_below(root, branch)
    tag = head_tag(root)
    version = next_version(root, today) if tag is None else tag.removeprefix("v")
    require_proofs(root, proof_target(root, version, tag is not None), without)
    if tag is None:
        tag = f"v{version}"
        commit_version(root, version)
        git(root, "tag", "--annotate", tag, "--message", f"Sherpa {version}")
    git(root, "push", "--atomic", "--quiet", REMOTE, *publish_refs(root, branch, tag))
    print(f"Sherpa {tag} is released: on {branch} and {MAIN}, pushed.")
    return update(root)


def main(argv: Sequence[str] | None = None) -> int:
    """Read the command line, then release and update, or only update."""
    parser = argparse.ArgumentParser(description=DESCRIPTION, allow_abbrev=False)
    parser.add_argument("--release", action="store_true", help="release Sherpa first")
    parser.add_argument(
        "--without",
        action="extend",
        nargs="+",
        default=[],
        metavar="ID",
        help="with --release: a requirement to release with no proof",
    )
    args = parser.parse_args(argv)
    if args.without and not args.release:
        parser.error("--without needs --release")
    without = sorted(set(args.without))
    try:
        return release(ROOT, date.today(), without) if args.release else update(ROOT)
    except RigError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return EXIT_STOPPED


if __name__ == "__main__":
    raise SystemExit(main())
