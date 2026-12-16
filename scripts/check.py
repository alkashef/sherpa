"""Run the checks of sherpa itself: the linters and the type checks, then the suite.

The commit hook (.githooks/pre-commit) and the runner of the rebuild (scripts/milestones-runner.py)
call it. It is not the check.py that a new project gets: that one is in
skills/project-init/assets/scripts/.

The static checks run at the same time. The suite runs only when all of them pass. A full pass
saves the hash of the files and of the installed packages in .claude/logs/tested.txt, and a call
with a saved hash runs nothing. docs/ is not in the hash, because no check reads that folder.

Run:
    python scripts/check.py
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
LOGS: Final = Path(".claude/logs")
TESTED: Final = LOGS / "tested.txt"
STARTED: Final = LOGS / "check-started.txt"  # the runner reads its time as the start of the checks
KEPT_HASHES: Final = 20
SKILL: Final = "skills/project-init"
CODE: Final = ("scripts", f"{SKILL}/scripts", f"{SKILL}/assets/scripts")
STATIC_CHECKS: Final = {
    "ruff check": ("ruff", "check", *CODE, "tests"),
    "ruff format": ("ruff", "format", "--check", *CODE),
    "mypy scripts": ("mypy", "scripts"),
    "mypy skill": ("mypy", *CODE[1:]),
    # As the runner checks the tests with no code: a fault that it cannot see there must not stop
    # the build, which may not change a test.
    "mypy tests": ("mypy", "--disable-error-code", "no-any-return", "tests"),
}


def clean_environment() -> dict[str, str]:
    """Return the environment without the git variables of a hook, which would reach the tests."""
    return {name: text for name, text in os.environ.items() if not name.startswith("GIT_")}


def run(command: Sequence[str], extra: dict[str, str] | None = None) -> tuple[int, str]:
    """Run a command in the repository; return its exit code and its output."""
    done = subprocess.run(
        list(command),
        cwd=ROOT,
        env={**clean_environment(), **(extra or {})},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return done.returncode, f"{done.stdout}{done.stderr}".strip()


def files_tree() -> str:
    """Return the git tree of all files but docs/, also the uncommitted ones, or '' with no git."""
    git = shutil.which("git")
    if git is None:
        return ""
    with tempfile.TemporaryDirectory() as folder:
        extra = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        steps = (
            [git, "read-tree", "HEAD"],
            [git, "add", "-A"],
            [git, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", "docs"],
        )
        if any(run(step, extra)[0] for step in steps):
            return ""
        code, tree = run([git, "write-tree"], extra)
    return tree if code == 0 else ""


def input_hash() -> str:
    """Return the hash of the files and of the installed packages, or '' when git cannot tell."""
    tree = files_tree()
    if not tree:
        return ""
    packages = run([sys.executable, "-m", "pip", "freeze", "--all"])[1]
    return hashlib.sha256("\n".join((tree, sys.version, packages)).encode("utf-8")).hexdigest()


def saved_hashes() -> list[str]:
    """Return the hashes of the last full passes, the oldest first."""
    path = ROOT / TESTED
    return path.read_text(encoding="utf-8").split() if path.is_file() else []


def save_hash(passed: str) -> None:
    """Add the hash of a full pass to the saved ones."""
    (ROOT / LOGS).mkdir(parents=True, exist_ok=True)
    kept = [*saved_hashes(), passed][-KEPT_HASHES:]
    (ROOT / TESTED).write_text("\n".join(kept) + "\n", encoding="utf-8")


def mark_start() -> None:
    """Write the file whose time tells the runner when the full checks started."""
    (ROOT / LOGS).mkdir(parents=True, exist_ok=True)
    if not (ROOT / STARTED).is_file():
        (ROOT / STARTED).write_text("", encoding="utf-8")


def printable(text: str) -> str:
    """Return the text with an escape for each character that the console cannot encode.

    A Windows console can use a code page such as cp1252, and a tool output can hold any character.
    """
    encoding = sys.stdout.encoding or "utf-8"
    return text.encode(encoding, errors="backslashreplace").decode(encoding)


def report(name: str, code: int, output: str) -> bool:
    """Print the line of a check, and its output when it failed. Return True when it passed."""
    print(f"{'passed' if code == 0 else 'failed':<9}{name}")
    if code:
        print(printable(output))
    return code == 0


def static_checks_pass() -> bool:
    """Run the static checks at the same time, and report each one."""
    with ThreadPoolExecutor() as pool:
        commands = [[sys.executable, "-m", *command] for command in STATIC_CHECKS.values()]
        results = list(pool.map(run, commands))
    return all([report(name, *done) for name, done in zip(STATIC_CHECKS, results, strict=True)])


def untimed_pass() -> tuple[str, ...]:
    """Return the options of pytest for the suite. The runner uses them for the older tests."""
    return ("-n", "auto")


def run_timed(paths: Sequence[str] = ()) -> None:
    """Do nothing: sherpa has no timed test. The runner calls it after the older tests."""
    del paths


def power_source() -> str:
    """Return `unknown`: the runner then gives no warning about the battery."""
    return "unknown"


def main() -> int:
    """Run the checks that the saved hashes do not cover. Return 0 when all of them pass."""
    before = input_hash()
    if before and before in saved_hashes():
        print("passed   all checks (the same files and packages passed before)")
        return 0
    mark_start()
    if not static_checks_pass():
        print("skipped  the suite (a static check failed)")
        return 1
    if not report("the suite", *run([sys.executable, "-m", "pytest", "-q", *untimed_pass()])):
        return 1
    if before and input_hash() == before:
        save_hash(before)
    return 0


if __name__ == "__main__":
    sys.exit(main())
