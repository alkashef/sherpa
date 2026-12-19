"""The folder of a test session, and the change of the tests that it gives.

TEST-001 and TEST-002, by points 20 and 22, DEC-011 and DEC-073. `make_folder` makes a new folder
below the temporary folder of the system. It holds the spec, the design, the test files and the
locked files of a commit, the files of Sherpa that a test session needs, and the tests of the
earlier changes. It holds no code, no plan and no git history. `read_change` gives the test files
that the session changed, added or deleted. The change stays outside the project until the build
lane gives it to `apply_change`, which joins it with the test files of the project.
"""

import os
import shutil
import tempfile
import threading
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Final

import check

from sherpa import documents
from sherpa.sessions import ROLE_SKILLS

DOCUMENTS: Final = ("docs/spec.md", "docs/design.md")
SHERPA_FILES: Final = (".claude/settings.json", "scripts/")  # the guard of the session needs them
SKILLS: Final = ".claude/skills"
FOLDER_PREFIX: Final = "sherpa-tests-"
FILE_MODES: Final = ("100644", "100755")  # a file of git: no link and no submodule
HEADER_PARTS: Final = 3  # the object ID, the type and the size of an object of `cat-file --batch`


@dataclass(frozen=True)
class ChangedTests:
    """The test files that one test session changed (None: deleted), with the commit of its folder.

    `before` holds the bytes of each of these files in the folder as `make_folder` made it (None:
    the file was not there). `apply_change` joins the change from it (DEC-073).
    """

    milestone: int
    base: str
    files: dict[str, bytes | None]
    before: dict[str, bytes | None] = field(default_factory=dict)


@dataclass(frozen=True)
class Made:
    """A folder as `make_folder` made it: the patterns of its test files, these files, the root."""

    patterns: tuple[str, ...]
    tests: dict[str, bytes]
    root: Path  # its ignore rules leave the generated files out of a change


_MADE: dict[str, Made] = {}
_LOCK: Final = threading.Lock()


def relative_path(name: str) -> PurePosixPath:
    """Return a path below a folder, with `/`.

    Raises:
        ValueError: If the path is empty, absolute, or leads out of the folder.
    """
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or ".." in path.parts or ":" in name or "\\" in name:
        raise ValueError(f"The path {name!r} is not a relative path below the folder.")
    return path


def put(folder: Path, name: str, data: bytes | None) -> None:
    """Write the bytes into a file below the folder, or delete the file when the bytes are None."""
    target = folder.joinpath(*relative_path(name).parts)
    if data is None:
        target.unlink(missing_ok=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def blobs(root: Path, names: Iterable[str]) -> list[bytes | None]:
    """Return the bytes of each git object, such as `<commit>:<path>`, or None when it is missing.

    One `git cat-file --batch` reads all of them, so the call changes nothing in the project.
    """
    names = list(names)
    if not names:
        return []
    request = "".join(f"{name}\n" for name in names).encode("utf-8", errors="surrogateescape")
    return batch_objects(check.git(root, "cat-file", "--batch", stdin=request), len(names))


def batch_objects(output: bytes, count: int) -> list[bytes | None]:
    """Return the bytes of each blob of a `git cat-file --batch` output, or None for another one."""
    found: list[bytes | None] = []
    start = 0
    for _ in range(count):
        end = output.index(b"\n", start)
        header = output[start:end].split()
        start = end + 1
        if len(header) != HEADER_PARTS or not header[2].isdigit():  # `<name> missing`
            found.append(None)
            continue
        size = int(header[2])
        found.append(output[start : start + size] if header[1] == b"blob" else None)
        start += size + 1
    return found


def committed_files(root: Path, commit: str) -> dict[str, str]:
    """Return each file of the commit, with no link and no submodule: its path and its object ID."""
    listing = check.git(root, "ls-tree", "-r", "-z", "--full-tree", commit)
    files: dict[str, str] = {}
    for entry in filter(None, listing.split(b"\0")):
        info, _, path = entry.partition(b"\t")
        mode, kind, object_id = info.decode("ascii").split()
        if kind == "blob" and mode in FILE_MODES:
            files[path.decode("utf-8", errors="surrogateescape")] = object_id
    return files


def copy_files(root: Path, folder: Path, files: Mapping[str, str]) -> None:
    """Write the files of the commit into the folder, by their object IDs."""
    names = sorted(files)
    for name, data in zip(names, blobs(root, (files[name] for name in names)), strict=True):
        put(folder, name, data)


def test_patterns(folder: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return the patterns of the test files and of the locked files of the design in the folder.

    Raises:
        ValueError: If the Tools table is wrong, or it has no row `test-files` with files.
    """
    table = documents.tools(folder)
    tests = table.get(check.TEST_FILES)
    if tests is None or not tests.files:
        raise ValueError("The Tools table of docs/design.md has no row test-files with files.")
    locked = table.get(check.LOCKED_FILES)
    return tests.files, locked.files if locked else ()


def session_patterns(tests: tuple[str, ...], locked: tuple[str, ...]) -> tuple[str, ...]:
    """Return the patterns of the files of a test session, but the documents."""
    skills = tuple(f"{SKILLS}/{name}/" for name in sorted(ROLE_SKILLS["test"]))
    return (*tests, *locked, *SHERPA_FILES, *skills)


def files_of(folder: Path, patterns: tuple[str, ...]) -> dict[str, bytes]:
    """Return each file below the folder that matches the patterns, with its bytes. No link."""
    found: dict[str, bytes] = {}
    for top, _, names in os.walk(folder):
        for name in names:
            path = Path(top, name)
            relative = path.relative_to(folder).as_posix()
            if not path.is_symlink() and path.is_file() and check.matches(relative, patterns):
                found[relative] = path.read_bytes()
    return found


def fill_folder(root: Path, folder: Path, commit: str, earlier: Sequence[ChangedTests]) -> Made:
    """Write the files of the commit and of the earlier changes, and return the folder as made.

    Raises:
        ValueError: If the folder is in the root.
    """
    if folder.is_relative_to(root.resolve()):
        raise ValueError(f"The temporary folder {folder} is in the project.")
    files = committed_files(root, commit)
    copy_files(root, folder, {name: files[name] for name in DOCUMENTS if name in files})
    tests, locked = test_patterns(folder)
    patterns = session_patterns(tests, locked)
    chosen = {name: object_id for name, object_id in files.items() if check.matches(name, patterns)}
    copy_files(root, folder, chosen)
    for change in earlier:
        for name, data in change.files.items():
            put(folder, name, data)
    return Made(tests, files_of(folder, tests), root)


def make_folder(root: Path, commit: str, earlier: Sequence[ChangedTests]) -> Path:
    """Make the folder of a test session from a commit and the earlier changes (TEST-001).

    The folder is new, below `tempfile.gettempdir()` and outside the root. It has the spec, the
    design, the test files and the locked files of the commit, not the working files of the root.
    Then it has the files of each earlier change, in their order, so a later change of one file
    wins. It has no code, no plan and no git history. The call changes nothing in the root.

    Raises:
        ValueError: If the design of the commit has no row `test-files`, or a path is wrong.
        check.CheckError: If git cannot read the commit.
    """
    folder = Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX)).resolve()
    try:
        made = fill_folder(Path(root), folder, commit, earlier)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    with _LOCK:
        _MADE[str(folder)] = made
    return folder


def discard(folder: Path) -> None:
    """Remove a folder that `make_folder` made, and its record. Another folder stays as it is."""
    key = str(Path(folder).resolve())
    with _LOCK:
        made = _MADE.pop(key, None)
    if made is not None:
        shutil.rmtree(key, ignore_errors=True)


def ignored(root: Path, names: Sequence[str]) -> set[str]:
    """Return the names that the ignore rules of the root exclude, such as `__pycache__/`.

    Raises:
        check.CheckError: If git fails.
    """
    if not names:
        return set()
    request = b"".join(name.encode("utf-8", errors="surrogateescape") + b"\0" for name in names)
    args = ("check-ignore", "--no-index", "-z", "--stdin")
    done = check.run_git(root, *args, stdin=request, codes=(0, 1))  # 1: no name is ignored
    return set(check.names_of(done.stdout))


def read_change(folder: Path, milestone: int, commit: str) -> ChangedTests:
    """Return the test files that the session changed, added or deleted in its folder (TEST-002).

    A test file is a file that the row `test-files` selects. A change of another file of the folder
    is not in the result, and neither is a new file that the ignore rules of the root exclude.

    Raises:
        ValueError: If `make_folder` did not make the folder.
    """
    with _LOCK:
        made = _MADE.get(str(Path(folder).resolve()))
    if made is None:
        raise ValueError(f"The folder {folder} is not a folder of a test session.")
    now = files_of(Path(folder).resolve(), made.patterns)
    files: dict[str, bytes | None] = {
        name: data for name, data in now.items() if made.tests.get(name) != data
    }
    for name in ignored(made.root, [name for name in files if name not in made.tests]):
        del files[name]
    files.update({name: None for name in made.tests if name not in now})
    before = {name: made.tests.get(name) for name in files}
    return ChangedTests(milestone, commit, dict(sorted(files.items())), before)


def merged(root: Path, ours: bytes, base: bytes, theirs: bytes) -> bytes | None:
    """Return the join of two changes of one base with `git merge-file`, or None on a conflict.

    Raises:
        check.CheckError: If git fails (an exit code above 127).
    """
    with tempfile.TemporaryDirectory(prefix=FOLDER_PREFIX) as temp:
        paths = [Path(temp, name) for name in ("ours", "base", "theirs")]
        for path, data in zip(paths, (ours, base, theirs), strict=True):
            path.write_bytes(data)
        done = check.run_git(root, "merge-file", "-p", *map(str, paths), codes=range(128))
    return done.stdout if done.returncode == 0 else None


def joined(
    root: Path, current: bytes | None, base: bytes | None, new: bytes | None
) -> tuple[bool, bytes | None]:
    """Return if a file of the root joins with the change, and its bytes after the join.

    None as bytes is no file. A deletion of a changed file, or two different new files, do not
    join. A file that does not join keeps its bytes.
    """
    if current == base:
        return True, new
    if current == new:
        return True, current
    if current is None or base is None or new is None:
        return False, current
    result = merged(root, current, base, new)
    return result is not None, current if result is None else result


def bases_of(root: Path, change: ChangedTests) -> dict[str, bytes | None]:
    """Return the base of each file of the change: the folder as made, else the commit.

    Raises:
        ValueError: If a path of the change is not a relative path below the root, or a link in the
            root leads it out of the root.
    """
    names = sorted(change.files)
    inside = Path(root).resolve()
    for name in names:
        if not Path(root).joinpath(*relative_path(name).parts).resolve().is_relative_to(inside):
            raise ValueError(f"A link in the root leads the path {name!r} out of the root.")
    missing = [name for name in names if name not in change.before]
    committed = blobs(root, (f"{change.base}:{name}" for name in missing))
    bases = dict(zip(missing, committed, strict=True))
    return {name: change.before[name] if name in change.before else bases[name] for name in names}


def apply_change(root: Path, change: ChangedTests) -> list[str]:
    """Apply the change to the working files of the root, and return the files that do not join.

    A file of the root that is equal to its base gets the new bytes, or goes away. Else
    `git merge-file` joins the two changes. A file that does not join keeps its bytes, with no
    conflict marks (TEST-002, DEC-073). A path that is a folder in the root, or that has a file
    among its parents in the root, does not join (DEC-075).

    Raises:
        ValueError: If a path of the change is not a relative path below the root, or a link in the
            root leads it out of the root. No file changes then.
    """
    root = Path(root)
    refused: list[str] = []
    for name, base in bases_of(root, change).items():
        path = relative_path(name)
        target = root.joinpath(*path.parts)
        blocked = any(root.joinpath(*parent.parts).is_file() for parent in path.parents)
        if blocked or (target.exists() and not target.is_file()):
            refused.append(name)
            continue
        current = target.read_bytes() if target.is_file() else None
        joins, data = joined(root, current, base, change.files[name])
        if not joins:
            refused.append(name)
        elif data != current:
            put(root, name, data)
    return refused
