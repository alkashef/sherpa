"""The runner of a project: the run of the milestones, and the question gate.

With no option, the runner is the run (`run_version`, M17): the start checks, then the two lanes of
`sherpa.lanes`. It works in the root of the project: the folder where the command runs. It makes
the ID of the run (`SHERPA_RUN`), keeps the machine awake, and writes its process ID to
`.claude/logs/runner.lock`, which the guard reads (GUARD-004). While that lock names another
runner that works, a start changes nothing and ends with exit code 1 (DEC-104). It continues from
the branch of the version after a crash (RUN-001, DEC-009), and it changes no branch but the
version and the branches of the milestones (RUN-002). The terminal gets one line for each step,
and the last line has the number of stops.

`--questions` is the question gate (GATE-001, DEC-067). It starts a fresh session that lists each
probable cause of a stop, and it prints the `QUESTION` lines of that session, one for each line. A
version of fix milestones only has no new requirement, so it needs no gate (DEC-010): the option
then starts no session and prints nothing. A person starts the option from `/write-plan`, so it
needs no `SHERPA_RUN`.
"""

import argparse
import ctypes
import io
import os
import secrets
import sys
import time
from collections.abc import Sequence
from pathlib import Path

import check

from sherpa import guard, lanes, records, repository, start_checks
from sherpa.documents import Milestone, milestones, read_plan
from sherpa.sessions import ask_questions

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INTERRUPTED = 130
STATES = (lanes.PASSED, lanes.FAILED, lanes.WAITS)  # the states of a milestone at the end
# The flags of SetThreadExecutionState that keep the machine awake while the runner works.
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
AWAKE = (
    "The run keeps the machine awake until it ends. Keep the lid open: a closed lid still makes "
    "the machine sleep."
)


def needs_gate(plan: list[Milestone]) -> bool:
    """Return True when the version has a new requirement (DEC-010, DEC-067).

    A plan with no milestone needs the gate. A plan whose milestones each fix an earlier one
    needs none.
    """
    return not plan or any(not milestone.fixes for milestone in plan)


def run_questions(root: Path) -> int:
    """Print the QUESTION lines of a fresh session, or nothing for a version of fixes only.

    Returns:
        The exit code: 0, also when the session gives no question, and 1 when the plan cannot be
        read or the session fails (the text of the fault goes to the error output).
    """
    try:
        read_plan(root)  # a missing or unreadable plan is a fault, not a plan with no milestone
        if not needs_gate(milestones(root)):
            return EXIT_OK
        lines = ask_questions(root)
    except (OSError, RuntimeError, ValueError) as error:
        sys.stderr.write(f"{error}\n")
        return EXIT_FAILED
    for line in lines:
        sys.stdout.write(f"{line}\n")
    return EXIT_OK


# The machine and the lock (moved from the runner of the rebuild).


def keep_awake(on: bool) -> None:
    """Keep the machine awake while the runner works, on Windows.

    The flag holds while this thread lives, so Windows ends it also after a crash.
    """
    if sys.platform == "win32":
        flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
        ctypes.windll.kernel32.SetThreadExecutionState(flags)


def write_lock(root: Path) -> None:
    """Write the process ID of the runner to `.claude/logs/runner.lock` (GUARD-004).

    The guard refuses an edit in a chat while this process lives.
    """
    path = root / guard.RUNNER_LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{os.getpid()}\n", encoding="utf-8")


def remove_lock(root: Path) -> None:
    """Delete the lock when it holds the ID of this process, and not the ID of another run."""
    path = root / guard.RUNNER_LOCK
    try:
        if path.read_text(encoding="utf-8").strip() == str(os.getpid()):
            path.unlink()
    except OSError:
        return


# The start of a run (START-001, RUN-001, DEC-009).


def current_branch(root: Path) -> str:
    """Return the branch that HEAD names, or "" when HEAD names no branch."""
    done = check.run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD", codes=(0, 1))
    return done.stdout.decode("utf-8", errors="replace").strip()


def recover(root: Path) -> None:
    """After a crash in a milestone, put the root back on the branch of the version (DEC-009).

    HEAD on `milestone/M<n>` is the work of the runner that did not pass its gate. Its changes and
    its new files go away, so the milestone starts again from its tests. Another branch, and the
    files of a person, do not change.
    """
    if not current_branch(root).startswith(repository.MILESTONE_PREFIX):
        return
    version = f"{repository.VERSION_PREFIX}{repository.version_name(root)}"
    if repository.has_branch(root, version):
        check.git(root, "checkout", "--quiet", "--force", version)
        check.git(root, "clean", "--force", "-d", "--quiet")


def enter_version(root: Path) -> list[str]:
    """Check out the branch of the version, and make it from HEAD when it is not there (RUN-001).

    A root with uncommitted files stays as it is: the start checks name each file. Give a line for
    each problem that stops the start, such as a spec with no name of the version.
    """
    try:
        recover(root)
        if check.git(root, "status", "--porcelain", "--untracked-files=all").strip():
            return []
        check.git(root, "checkout", "--quiet", repository.start_version(root))
    except (check.CheckError, ValueError) as error:
        return [f"The branch of the version cannot be checked out: {error}"]
    return []


def start_lines(root: Path) -> list[str]:
    """Go to the branch of the version, and give all the problems of the start (START-001)."""
    problems = enter_version(root)
    return list(dict.fromkeys([*problems, *start_checks.start_problems(root)]))


# The run (RUN-001, RUN-002, point 20).


def new_run_id() -> str:
    """Return a new ID of a run: the time of its start and a random part."""
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"


def counted(number: int, noun: str) -> str:
    """Return a number with its noun, such as "1 stop" or "0 stops"."""
    return f"{number} {noun}{'' if number == 1 else 's'}"


def last_line(outcomes: Sequence[lanes.Outcome], stops: int) -> str:
    """Return the last line of a run: the milestones by their state, and the number of stops."""
    states = [outcome.state for outcome in outcomes]
    parts = (f"{states.count(state)} {state}" for state in STATES)
    return f"The run ended: {', '.join(parts)}, and {counted(stops, 'stop')}."


def run_lanes(root: Path) -> list[lanes.Outcome]:
    """Run the two lanes. An error that nobody expects is a record `stop` and no outcome."""
    began = time.monotonic()
    try:
        return lanes.run_milestones(root)
    except Exception as error:  # noqa: BLE001 (the run ends with a stop, not a traceback alone)
        lanes.stopped(root, "the run", error, began)
        return []


def run_started(root: Path) -> int:
    """Run the milestones after the start checks passed, and give the exit code."""
    run = os.environ[repository.RUN_VARIABLE]
    records.add(root, "run", event="start")
    outcomes = run_lanes(root)
    records.add(root, "run", event="end")
    stops = len(records.read(root, "stop", run))
    lanes.say(last_line(outcomes, stops))
    return EXIT_OK if stops == 0 else EXIT_FAILED


def _run_locked(root: Path) -> int:
    """Run the start checks, then the milestones, while the lock names this runner."""
    lanes.say(AWAKE)
    problems = start_lines(root)
    for problem in problems:
        lanes.say(f"Problem: {problem}")
    if problems:
        lanes.say(f"The run does not start: {counted(len(problems), 'problem')}, 0 stops.")
        return EXIT_FAILED
    return run_started(root)


def run_version(root: Path) -> int:
    """Run the version: the start checks, then the two lanes, and give the exit code.

    The exit code is 0 for a run with no stop, and 1 for a run with a stop or a start problem. In
    the order of DEC-098(7), the start first puts the root back on the branch of the version after
    a crash in a milestone (DEC-009), and checks out that branch, or makes it from HEAD (RUN-001).
    Then a start problem stops the start: the run starts no session and adds no record
    (START-001). When the lock names another runner that works, the start changes no file, no
    branch and no lock, so the guard still refuses an edit in a chat (GUARD-004, DEC-104). A lock
    whose process started after the lock was written names no runner that works.
    """
    root = Path(root)
    other = guard.working_runner(root)
    if other is not None and other != os.getpid():
        lanes.say(f"Another run works in this project (process {other}). This run does not start.")
        return EXIT_FAILED
    os.environ[repository.RUN_VARIABLE] = new_run_id()
    write_lock(root)
    keep_awake(on=True)
    try:
        return _run_locked(root)
    finally:
        keep_awake(on=False)
        remove_lock(root)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line: no option for the run, or `--questions`."""
    parser = argparse.ArgumentParser(description="Run the milestones of the project.")
    parser.add_argument(
        "--questions",
        action="store_true",
        help="print the QUESTION lines of the question gate, with the causes of a stop",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the run, or the option of the command line, in the folder where the command runs."""
    arguments = parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # the lines of a session hold any text
            stream.reconfigure(encoding="utf-8")
    if arguments.questions:
        return run_questions(Path.cwd())
    try:
        return run_version(Path.cwd())
    except KeyboardInterrupt:
        sys.stderr.write("Interrupted. The next start continues from the branch of the version.\n")
        return EXIT_INTERRUPTED


if __name__ == "__main__":
    sys.exit(main())
