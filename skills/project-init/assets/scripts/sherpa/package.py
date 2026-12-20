"""The package of a project: its build, its install and its start (M18, point 47).

PKG-001 to PKG-003, by DEC-105. The package is what the user gets. The command `build` of the Tools
table writes it, and the Report cell of that row names its file. `build_package` builds it, and
proves that it installs and starts: it runs `install-package` with `{folder}` set to a new
temporary folder outside the project, then `start` with the same `{folder}`. The first command that
fails gives a `Fault` with the name of its row. A start fails when its command ends with an exit
code that is not 0 within `START_WAIT` seconds. A start that still works then, such as a server,
started.

`installed` gives the folder of the installed and started package to the `e2e` and `ui` tests. It
refuses a package that has no proof: a package of another commit, a tracked file of the project
that differs from that commit, or a file that is missing or that changed after the build (PKG-003,
DEC-108). At the end, it stops each process of the start and removes the
folder (CMD-001).
"""

import contextlib
import hashlib
import shutil
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import check

from sherpa import commands, documents
from sherpa.documents import Tool
from sherpa.faults import Fault

START_WAIT = 10.0  # seconds: the wait for a start that fails; read at each call (DEC-105)
BUILD: Final = "build"
INSTALL: Final = "install-package"
START: Final = "start"
KIND: Final = "behavior"  # a package that does not build, install or start is a fault of the code
FOLDER_PREFIX: Final = "sherpa-package-"
REMOVE_TRIES: Final = 10  # Windows can keep a file of an ended process open for a short time
REMOVE_PAUSE: Final = 0.1  # seconds between two tries to remove the folder


@dataclass(frozen=True)
class Package:
    """A package that built, installed and started: its file, its SHA-256, and its commit.

    `sha256` is the SHA-256 of the bytes of the file as 64 lower-case hexadecimal digits, and
    `commit` is the commit of `HEAD` of the project at the build (DEC-105).
    """

    path: Path
    sha256: str
    commit: str


def file_hash(path: Path) -> str:
    """Return the SHA-256 of the bytes of a file, as 64 lower-case hexadecimal digits."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def head(root: Path) -> str:
    """Return the commit of `HEAD` of the project."""
    return check.git(root, "rev-parse", "HEAD").decode("ascii").strip()


def row(table: dict[str, Tool], name: str) -> Tool:
    """Return the row of a check, or a row with no command when the table has none."""
    return table.get(name) or Tool(name, "", (), "", "the Tools table has no such row")


def changed_files(root: Path) -> str:
    """Return the tracked files that differ from `HEAD`, as `git status` gives them, or ""."""
    status = check.git(root, "status", "--porcelain", "--untracked-files=no")
    return status.decode("utf-8", errors="replace").strip()


def setting(root: Path, folder: Path) -> dict[str, str]:
    """Return the variable of the installed package for a command, or none for the root."""
    return {} if folder == root else {check.PACKAGE_VARIABLE: str(folder)}


def fault_of(name: str, output: str, reason: str) -> Fault:
    """Return the fault of the command of a row: its output, and why it failed."""
    return Fault(KIND, f"{output.rstrip()}\nThe command {name} {reason}.".strip(), name)


def run_step(root: Path, name: str, tool: Tool, folder: Path) -> Fault | None:
    """Run the command of a row in the root, with the folder in `{folder}`, and give its fault.

    A row with no command does not apply, and gives no fault.
    """
    if not tool.command:
        return None
    command = check.expand(tool.command, root, [], folder)
    try:
        done = commands.run(command, root, check.CHECK_SECONDS, setting(root, folder))
    except OSError as error:
        return fault_of(name, "", f"did not start: {error}")
    if done.timed_out:
        return fault_of(name, done.output, f"did not end in {check.CHECK_SECONDS:.0f} seconds")
    if done.code:
        return fault_of(name, done.output, f"ended with exit code {done.code}")
    return None


def start_package(root: Path, tool: Tool, folder: Path) -> commands.Background | Fault | None:
    """Start the package that is installed in the folder, and give its processes or its fault.

    A start that ends with an exit code that is not 0 within START_WAIT seconds fails. A start that
    ends with 0, or that still works then, started (DEC-105). A row with no command gives None.
    """
    if not tool.command:
        return None
    command = check.expand(tool.command, root, [], folder)
    try:
        started = commands.Background(command, root, setting(root, folder))
    except OSError as error:
        return fault_of(START, "", f"did not start: {error}")
    try:
        started.ended(START_WAIT)
    except BaseException:
        started.stop()  # Ctrl+C stops the start with its caller
        raise
    if started.code() in (0, commands.NO_CODE):
        return started
    started.stop()
    reason = f"ended with exit code {started.code()} within {START_WAIT:g} seconds"
    return fault_of(START, started.output(), reason)


def install_and_start(
    root: Path, table: dict[str, Tool], folder: Path
) -> commands.Background | Fault | None:
    """Install the package in the folder and start it. Give its processes, or the first fault."""
    fault = run_step(root, INSTALL, row(table, INSTALL), folder)
    if fault is not None:
        return fault
    return start_package(root, row(table, START), folder)


def new_folder(root: Path) -> Path:
    """Make a new temporary folder outside the project, and give it."""
    base = Path(tempfile.gettempdir()).resolve()
    top = Path(root).resolve()
    if base == top or base.is_relative_to(top):
        base = top.parent
    return Path(tempfile.mkdtemp(prefix=FOLDER_PREFIX, dir=base))


def remove(folder: Path) -> None:
    """Remove the folder and its files. Try again for a short time while Windows keeps a file."""
    for _ in range(REMOVE_TRIES):
        try:
            shutil.rmtree(folder)
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(REMOVE_PAUSE)
        else:
            return
    shutil.rmtree(folder, ignore_errors=True)


def changed_fault(root: Path, name: str) -> Fault | None:
    """Give the fault of a command of a row that left a tracked file changed, or None (DEC-108)."""
    changed = changed_files(root)
    if changed:  # the package is not the package of the commit
        return fault_of(name, changed, "ran on tracked files that differ from HEAD")
    return None


def proof_fault(root: Path, table: dict[str, Tool]) -> Fault | None:
    """Install and start the package in a new folder, and give the first fault, or None.

    A row `install-package` with no command, or a command that leaves a tracked file changed,
    gives a fault of its row (DEC-109). Then stop each process of the start, and remove the folder.
    """
    install = row(table, INSTALL)
    if not install.command:  # the `e2e` and `ui` tests would run on an empty folder (PKG-001)
        return fault_of(INSTALL, "", "has no command, so the package installs nowhere")
    folder = new_folder(root)
    try:
        fault = run_step(root, INSTALL, install, folder) or changed_fault(root, INSTALL)
        if fault is not None:
            return fault
        started = start_package(root, row(table, START), folder)
        if isinstance(started, Fault):
            return started
        if started is not None:
            started.stop()
        return changed_fault(root, START)
    finally:
        remove(folder)


def build_package(root: Path) -> Package | Fault:
    """Build the package of the project, and prove that it installs and starts (PKG-002).

    The command `build` runs in the root, and the Report cell of its row names the package file.
    The first of the commands `build`, `install-package` and `start` that fails gives a fault with
    the name of its row and the output of the command, and no later command runs (DEC-105). A
    tracked file that differs from HEAD after `build`, `install-package` or `start` gives a fault
    of that row, and a row `install-package` with no command gives a fault of its row (DEC-109).

    Raises:
        ValueError: If the Tools table has no command `build`, or cannot be read.
    """
    root = Path(root)
    table = documents.tools(root)
    tool = row(table, BUILD)
    if not tool.command:
        raise ValueError("The Tools table has no command build, so the project has no package.")
    commit = head(root)
    path = root / tool.report
    if tool.report and path.is_file():
        path.unlink()  # the file of an earlier build is not the package of this commit (DEC-107)
    fault = run_step(root, BUILD, tool, root) or written_fault(root, tool, path)
    if fault is not None:
        return fault
    built = Package(path, file_hash(path), commit)
    return proof_fault(root, table) or built


def written_fault(root: Path, tool: Tool, path: Path) -> Fault | None:
    """Give the fault of a build that wrote no package, or that left a tracked file changed."""
    if not tool.report or not path.is_file():
        named = tool.report or "no file"
        return fault_of(BUILD, "", f"wrote no package: its Report cell names {named}")
    return changed_fault(root, BUILD)


def proof_problem(root: Path, package: Package) -> str:
    """Return why the package has no proof for the project now, or "" (PKG-003)."""
    now = head(root)
    if package.commit != now:
        return f"it is the package of the commit {package.commit}, and HEAD is {now}"
    if changed_files(root):
        return "a tracked file of the project differs from HEAD"
    if not package.path.is_file():
        return f"its file {package.path} is missing"
    if file_hash(package.path) != package.sha256:
        return f"its file {package.path} changed after the build"
    return ""


def started_in(root: Path, folder: Path) -> commands.Background | None:
    """Install the package in the folder and start it, and give the processes of the start.

    Raises:
        RuntimeError: If the package does not install or start.
    """
    started = install_and_start(root, documents.tools(root), folder)
    if not isinstance(started, Fault):
        return started
    raise RuntimeError(f"The package does not install or start: {started.text}")


@contextlib.contextmanager
def installed(root: Path, package: Package) -> Iterator[Path]:
    """Install the package in a new temporary folder, start it, and give the folder.

    At the end of the `with` block, also after an error, each process of the start and its child
    processes stop, and the folder goes away (CMD-001).

    Raises:
        ValueError: Before it runs a command, if the package has no proof: its commit is not HEAD,
            a tracked file differs from HEAD, or its file is missing or has another SHA-256
            (PKG-003, DEC-108).
        RuntimeError: If the package does not install or start.
    """
    root = Path(root)
    problem = proof_problem(root, package)
    if problem:
        raise ValueError(f"The package has no proof: {problem}. Build it again (PKG-003).")
    folder = new_folder(root)
    started: commands.Background | None = None
    try:
        started = started_in(root, folder)
        yield folder
    finally:
        if started is not None:
            started.stop()
        remove(folder)
