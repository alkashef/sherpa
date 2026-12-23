"""Update a project that has an older Sherpa to the release of the installed skill.

It runs from the installed skill, which is the new release, and uses the package `sherpa` of that
release (DEC-170, DEC-182). In order:

1. It refuses while the tree has a change, the plan has an open milestone or a run works (SUPD-001,
   DEC-177).
2. It compares each file that Sherpa owns, and each section of CLAUDE.md, with the release that the
   project has. When the project changed one, it prints one line `ASK: <path> | <release>` for each
   one, and changes nothing (SUPD-002). Run it again with an answer for each one: --keep PATH (the
   project keeps its change) or --take PATH (the project gets the part of the new release).
3. It puts the files of the new release into a separate worktree. There, it also converts the spec,
   the design and the plan of a project of the old workflow (SUPD-005, DEC-181), runs the fast
   checks, commits and pushes. Only then the branch of the project moves to the commit, so a step
   that fails changes no file of the project (SUPD-003, DEC-179).

Usage:
    python update_project.py [FOLDER] [--keep PATH ...] [--take PATH ...] [--releases FILE]

FOLDER is the root of the project (default: the current folder). FILE holds the hashes of each
release (default: releases.json next to this script, DEC-175). The exit code is 0 after an update,
1 when a step stopped it (`Stopped: <step>: <cause>`), and 3 for open questions.
"""

import argparse
import contextlib
import json
import re
import shutil
import sys
import tempfile
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from build_instance import default_fills, fill
from project_files import (
    EXECUTABLES,
    GOLDEN,
    OWNED_PARTS,
    RULES,
    SECTION_KEY,
    check_place,
    golden_text,
    read_git,
    release_hashes,
    run,
    sections,
    split_sections,
    text_hash,
    text_of,
)

# The package `sherpa` of the release that the update installs (DEC-182).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "assets" / "scripts"))

from check import CheckError, printable
from convert_docs import (
    OLD_WORKFLOW,
    convert_design,
    convert_plan,
    convert_spec,
    lost_requirements,
    project_name,
)

from sherpa import documents, guard, new_tests

ASSETS = Path(__file__).resolve().parent.parent / "assets"
RELEASES = Path(__file__).resolve().with_name("releases.json")
VERSION_FILE = "scripts/sherpa/VERSION"
PLAN_TABLE = "Milestones at a glance"
WORKTREE_PREFIX = "sherpa-update-"  # the start of the name of the folder of a worktree
REMOTE = "origin"
SPEC = "docs/spec.md"
# The old workflow wrote the name of the project into these files, so no row of releases.json has
# them (DEC-175), and nothing tells if the project changed one.
FILLED_FILES = ("scripts/milestones-runner.py", "scripts/run-check.sh")
CONVERSIONS = {SPEC: convert_spec, "docs/design.md": convert_design, "docs/plan.md": convert_plan}
STOPPED = 1  # the exit codes of an update that changed nothing
OPEN_QUESTIONS = 3


class UpdateError(Exception):
    """A step of the update failed. The message gives the step and the cause."""


@contextlib.contextmanager
def step(name: str) -> Iterator[None]:
    """Name the step in the message of an error of the block.

    Raises:
        UpdateError: The block raised an error of git, of a file or of a value.
    """
    try:
        yield
    except (OSError, ValueError, CheckError) as error:
        raise UpdateError(f"{name}: {error}") from error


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


# The parts that the project changed (DEC-178).


@dataclass(frozen=True)
class Release:
    """The parts of the new release that a project gets."""

    version: str
    hashes: dict[str, str]  # as a row of releases.json, but only the parts that Sherpa owns
    files: dict[str, bytes]
    rules: dict[str, str]  # each section of CLAUDE.md, also one that the builder fills
    templates: dict[str, str]  # the spec, the design and the plan, with their placeholders


def _is_owned(name: str) -> bool:
    """Return True for a file that Sherpa owns, and for a section of CLAUDE.md."""
    return name.startswith((*OWNED_PARTS, SECTION_KEY))


def new_release(assets: Path, project: str) -> Release:
    """Return the release of an `assets/` folder, for a project with this name."""
    hashes = {name: value for name, value in release_hashes(assets).items() if _is_owned(name)}
    names = [name for name in hashes if not name.startswith(SECTION_KEY)]
    golden = golden_text((assets / GOLDEN).read_text(encoding="utf-8"))
    return Release(
        version=(assets / VERSION_FILE).read_text(encoding="utf-8").strip(),
        hashes=hashes,
        files={name: (assets / name).read_bytes() for name in names},
        rules=sections(fill(golden, default_fills(project))),
        templates={name: (assets / name).read_text(encoding="utf-8") for name in CONVERSIONS},
    )


def _section_hashes(rules: Path) -> dict[str, str]:
    """Return the hash of each section of the CLAUDE.md of a project, by its key."""
    if not rules.is_file():
        return {}
    bodies: dict[str, list[str]] = {}
    for heading, body in split_sections(text_of(RULES, rules.read_bytes()))[1]:
        bodies.setdefault(heading, []).append(body)
    # Two sections with one heading are a change of the project: together they have another hash.
    return {
        f"{SECTION_KEY}{heading}": text_hash("\n\n".join(parts).encode("utf-8"))
        for heading, parts in bodies.items()
    }


def _own_hashes(folder: Path, names: Iterable[str]) -> dict[str, str]:
    """Return the hash of each named file that the project has, and of each section of CLAUDE.md."""
    files = [name for name in names if not name.startswith(SECTION_KEY)]
    found = {n: text_hash((folder / n).read_bytes()) for n in files if (folder / n).is_file()}
    return found | _section_hashes(folder / RULES)


def changed_files(folder: Path, old: Mapping[str, str]) -> list[str]:
    """Return each file that Sherpa owns, and each section of CLAUDE.md, that the project changed.

    A file that the project removed is a change too. A section that is not there is a change only
    when the release put each section into CLAUDE.md: the old workflow, which had no file VERSION,
    put some of them into rules files.

    Args:
        folder: The root of the project.
        old: The hashes of the release that the project has.
    """
    own = _own_hashes(folder, old)
    has_each_section = VERSION_FILE in old and (folder / RULES).is_file()
    changed = [name for name in sorted(old) if _is_owned(name) and own.get(name) != old[name]]
    return [
        name
        for name in changed
        if name in own or has_each_section or not name.startswith(SECTION_KEY)
    ]


@dataclass(frozen=True)
class Job:
    """An update that can start: the project, its release, the new one, and what the human keeps."""

    folder: Path
    branch: str
    version: str  # the release of the project
    old: Mapping[str, str]  # the hashes of that release
    new: Release
    keep: Collection[str]


def questions(job: Job) -> list[str]:
    """Return the path of each part that the human must decide (SUPD-002).

    These are the changes of the project, and each part of the project in the place of a new part
    of Sherpa. A part that is already as in the new release is no question. The file VERSION is
    none, because the project must hold the new version (SUPD-004), and neither is a section that
    the builder filled, because it stays. In a project of the old workflow, FILLED_FILES are none:
    they get the text of the new release.
    """
    old, new = job.old, job.new
    own = _own_hashes(job.folder, old.keys() | new.hashes.keys())
    in_its_place = {name for name in new.hashes if name in own and name not in old}
    if job.version in OLD_WORKFLOW:
        in_its_place -= set(FILLED_FILES)
    filled = {f"{SECTION_KEY}{heading}" for heading in new.rules} - new.hashes.keys()
    found = {*changed_files(job.folder, old), *in_its_place} - filled - {VERSION_FILE}
    return sorted(name for name in found if own.get(name) != new.hashes.get(name))


def open_questions(found: Sequence[str], keep: Collection[str], take: Collection[str]) -> list[str]:
    """Return the questions that have no answer.

    Raises:
        ValueError: A path has two answers, or an answer names no question.
    """
    if both := sorted(set(keep) & set(take)):
        raise ValueError(f"these paths have the answers --keep and --take: {', '.join(both)}")
    if unknown := sorted({*keep, *take} - set(found)):
        raise ValueError(f"these answers name no changed file: {', '.join(unknown)}")
    return [name for name in found if name not in keep and name not in take]


# The files of the new release, in the worktree (DEC-178).


def _git(folder: Path, *args: str) -> str:
    """Run a git command that can change something, and return its output.

    Raises:
        ValueError: git failed.
    """
    result = run([shutil.which("git") or "git", *args], folder)
    if result.returncode != 0:
        raise ValueError(f"`git {args[0]}` failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def _new_rules(job: Job, text: str) -> str:
    """Return the text of CLAUDE.md with the sections of the new release.

    A section of the project, one that the builder filled and one that the human keeps stay as they
    are. A new section goes at the end.
    """
    new = job.new
    left = {h: body for h, body in new.rules.items() if f"{SECTION_KEY}{h}" not in job.keep}
    first, own = split_sections(text)
    parts = [first]
    for heading, body in own:
        key = f"{SECTION_KEY}{heading}"
        of_sherpa = key in new.hashes or (key in job.old and heading not in new.rules)
        new_body = left.pop(heading, "")
        parts.append(new_body if of_sherpa and key not in job.keep else body)
    return "\n\n".join(part for part in (*parts, *left.values()) if part) + "\n"


def _with_line_ends(text: str, own: bytes) -> bytes:
    """Return the content of a file with the line ends that the file of the project has."""
    return (text.replace("\n", "\r\n") if b"\r\n" in own else text).encode("utf-8")


def _files_to_write(job: Job) -> dict[str, bytes]:
    """Return the path and the new content of each file that the update writes."""
    files = {name: data for name, data in job.new.files.items() if name not in job.keep}
    rules = job.folder / RULES
    if rules.is_file():
        own = rules.read_bytes()
        files[RULES] = _with_line_ends(_new_rules(job, text_of(RULES, own)), own)
    return files


def _remove_files(job: Job, tree: Path) -> None:
    """Remove each file of the old release that the new release does not have."""
    for name in job.old:
        stays = name in job.new.files or name in job.keep or not name.startswith(OWNED_PARTS)
        if not stays and (tree / name).is_file():
            check_place(tree, name)
            (tree / name).unlink()


def _put_files(job: Job, tree: Path) -> None:
    """Put the files of the new release into the worktree, and stage them."""
    _remove_files(job, tree)
    files = _files_to_write(job)
    for name, data in files.items():
        check_place(tree, name)
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_bytes(data)
    _git(tree, "add", "--all")
    # With --force, because the .gitignore of the project can ignore a file of Sherpa.
    _git(tree, "add", "--force", "--", *files)
    if scripts := [name for name in EXECUTABLES if name in files]:
        _git(tree, "update-index", "--chmod=+x", *scripts)


# The documents of the old workflow, in the worktree (DEC-181).


def _converted(job: Job, name: str, old: str) -> str:
    """Return the text of a document in the format of the new release.

    Raises:
        ValueError: The document cannot be converted, or the new spec loses a requirement.
    """
    fills = default_fills(project_name(old, job.folder.name))
    new = CONVERSIONS[name](old, fill(job.new.templates[name], fills))
    if name == SPEC and (lost := lost_requirements(old, new)):
        raise ValueError(f"the new {SPEC} does not have the same text for {', '.join(lost)}.")
    return new


def _convert_documents(job: Job, tree: Path) -> None:
    """Convert the spec, the design and the plan of the project. A missing one stays missing."""
    for name in CONVERSIONS:
        check_place(tree, name)
        if (tree / name).is_file():
            own = (tree / name).read_bytes()
            text = _converted(job, name, text_of(name, own))
            (tree / name).write_bytes(_with_line_ends(text, own))


# The worktree, the checks and the commit (DEC-179).


def _remove_worktree(folder: Path, tree: Path) -> None:
    """Remove a worktree of an update, and its record in git."""
    # A link to a dependency folder goes first, so that nothing removes the files behind it.
    for path in tree.iterdir() if tree.is_dir() else ():
        if path.is_symlink() or path.is_junction():
            path.unlink()
    with contextlib.suppress(ValueError):
        _git(folder, "worktree", "remove", "--force", str(tree))
    shutil.rmtree(tree, ignore_errors=True)
    with contextlib.suppress(ValueError):
        _git(folder, "worktree", "prune")


def _remove_stopped(folder: Path) -> None:
    """Remove each worktree that an update left when its machine stopped, and no other one."""
    lines = read_git(folder, "worktree", "list", "--porcelain").splitlines()
    trees = [Path(line.removeprefix("worktree ")) for line in lines if line.startswith("worktree ")]
    for tree in trees[1:]:  # the first one is the main worktree
        if tree.name.startswith(WORKTREE_PREFIX) and tree.resolve() != folder.resolve():
            _remove_worktree(folder, tree)


@contextlib.contextmanager
def _worktree(folder: Path) -> Iterator[Path]:
    """Give a worktree of HEAD in a new temporary folder, and remove it at the end."""
    with step("worktree"):
        _remove_stopped(folder)
        tree = Path(tempfile.mkdtemp(prefix=WORKTREE_PREFIX)).resolve()
    try:
        with step("worktree"):
            _git(folder, "worktree", "add", "--quiet", "--detach", str(tree), "HEAD")
        yield tree
    finally:
        _remove_worktree(folder, tree)


def _run_checks(tree: Path) -> None:
    """Run the fast checks of the new release in the worktree.

    Raises:
        ValueError: A check failed. The message names each one.
    """
    done = run([sys.executable, str(tree / "scripts" / "check.py"), "--fast"], tree)
    if done.returncode == 0:
        return
    print(printable(done.stderr.strip(), sys.stderr), file=sys.stderr)
    lines = [line.split() for line in done.stdout.splitlines()]
    names = ", ".join(words[1] for words in lines if len(words) > 1 and words[0] == "failed")
    raise ValueError(f"the fast checks failed: {names or done.stderr.strip()}")


def _commit(job: Job, tree: Path) -> str:
    """Commit the staged files of the worktree, and return the commit."""
    with step("commit"):
        subject = f"Update Sherpa to {job.new.version}"
        body = f"The project had Sherpa {job.version}."
        _git(tree, "commit", "--quiet", "--message", subject, "--message", body)
        return _git(tree, "rev-parse", "HEAD")


def _checked_commit(job: Job, tree: Path) -> str:
    """Run the fast checks in the worktree, commit it, and return the commit.

    A design with no row in the table Tools has no check: a project of the old workflow has none
    before its design step. The worktree gets links to the dependency folders of the project, such
    as `node_modules`, as each worktree of a run does (DEC-081). They stay until the commit,
    because the commit hook reads the versions of the tools again.
    """
    with step("checks"):
        table = documents.tools(tree)
        if not table:
            return _commit(job, tree)
        with new_tests.dependency_links(job.folder, tree, table):
            _run_checks(tree)
            return _commit(job, tree)


def _publish(job: Job, commit: str) -> None:
    """Push the commit to the branch of the remote, then move the branch of the project to it."""
    # The push comes first, so that a push that fails leaves no change in the project.
    if REMOTE in read_git(job.folder, "remote").split():
        with step("push"):
            _git(job.folder, "push", "--quiet", REMOTE, f"{commit}:refs/heads/{job.branch}")
    with step("merge"):
        _git(job.folder, "merge", "--ff-only", "--quiet", commit)


# The steps of the update.


@dataclass(frozen=True)
class Request:
    """What the human asks for: the project, the answers, the new release and the known ones."""

    folder: Path
    keep: Collection[str]
    take: Collection[str]
    assets: Path = ASSETS
    releases: Path = RELEASES


def _current_branch(folder: Path) -> str:
    """Return the branch of the project.

    Raises:
        ValueError: The update cannot start.
    """
    if found := refusals(folder):
        raise ValueError(" ".join(found))
    branch = read_git(folder, "branch", "--show-current").strip()
    if not branch:
        raise ValueError("git is on no branch. Change to a branch first.")
    return branch


def _job_of(request: Request) -> Job:
    """Return the update of the request. It changes no file.

    Raises:
        UpdateError: The update cannot start, or a release is not known.
    """
    folder = request.folder
    with step("start"):
        branch = _current_branch(folder)
    with step("release"):
        known: dict[str, dict[str, str]] = json.loads(request.releases.read_text(encoding="utf-8"))
        version = project_release(folder, known)
        new = new_release(request.assets, folder.name)
        if new.version not in known:  # the next update would not know the release of the project
            raise ValueError(f"the new release '{new.version}' is not in {request.releases}.")
    return Job(folder, branch, version, known[version], new, request.keep)


def _run_job(job: Job) -> None:
    """Make the update in a worktree, and move the project to it at the end."""
    with _worktree(job.folder) as tree:
        if job.version in OLD_WORKFLOW:
            with step("documents"):
                _convert_documents(job, tree)
        with step("files"):
            _put_files(job, tree)
        _publish(job, _checked_commit(job, tree))


def _run_request(request: Request) -> int:
    """Do the steps of the update, and return the exit code.

    Raises:
        UpdateError: A step failed. The files of the project are as before.
    """
    job = _job_of(request)
    if job.version == job.new.version:
        print(f"The project already has Sherpa {job.version}. Nothing has changed.")
        return 0
    with step("answers"):
        found = questions(job)
        left = open_questions(found, request.keep, request.take)
    for name in left:
        print(f"ASK: {name} | {job.version}")
    if left:
        return OPEN_QUESTIONS
    _run_job(job)
    print(f"Updated Sherpa from {job.version} to {job.new.version}")
    return 0


def _exit_code(request: Request) -> int:
    """Run the update. When it stops, print the step and the cause on one line."""
    try:
        return _run_request(request)
    except UpdateError as error:
        print(printable(f"Stopped: {' '.join(str(error).split())}", sys.stdout))
        return STOPPED


def update(
    folder: Path, keep: Collection[str], take: Collection[str], *, assets: Path | None = None
) -> int:
    """Update the project to the new release, and return the exit code (SUPD-002 to SUPD-005).

    Args:
        folder: The root of the project.
        keep: The paths of the `ASK:` lines whose change the project keeps.
        take: The paths of the `ASK:` lines that get the part of the new release.
        assets: The `assets/` folder of the new release (default: that of this skill).
    """
    return _exit_code(Request(folder.resolve(), keep, take, assets or ASSETS))


# The command line.


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(
        description="Update the Sherpa of a project.", allow_abbrev=False
    )
    parser.add_argument(
        "folder", type=Path, nargs="?", default=Path.cwd(), help="default: current folder"
    )
    for option, winner in (("--keep", "the project"), ("--take", "the new release")):
        text = f"{winner} wins this path of an ASK line (more than one is possible)"
        parser.add_argument(option, action="append", default=[], metavar="PATH", help=text)
    parser.add_argument(
        "--releases", type=Path, default=RELEASES, help="the hashes of each release"
    )
    args = parser.parse_args(argv)
    args.folder = args.folder.resolve()
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """Update the project of the command line, and return the exit code."""
    args = parse_args(argv)
    return _exit_code(Request(args.folder, args.keep, args.take, releases=args.releases))


if __name__ == "__main__":
    raise SystemExit(main())
