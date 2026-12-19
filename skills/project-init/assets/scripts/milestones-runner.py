"""The runner of a project. Until the run is built (M17), it has one option: `--questions`.

`--questions` is the question gate (GATE-001, DEC-067). It starts a fresh session that lists each
probable cause of a stop, and it prints the `QUESTION` lines of that session, one for each line. A
version of fix milestones only has no new requirement, so it needs no gate (DEC-010): the option
then starts no session and prints nothing. The root of the project is the folder where the command
runs, and a person starts the option from `/write-plan`, so it needs no `SHERPA_RUN`.
"""

import argparse
import io
import sys
from pathlib import Path

from sherpa.documents import Milestone, milestones, read_plan
from sherpa.sessions import ask_questions

EXIT_OK = 0
EXIT_FAILED = 1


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


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line: the one option `--questions`."""
    parser = argparse.ArgumentParser(description="Run the milestones of the project.")
    parser.add_argument(
        "--questions",
        action="store_true",
        help="print the QUESTION lines of the question gate, with the causes of a stop",
    )
    arguments = parser.parse_args(argv)
    if not arguments.questions:
        parser.error("the run of the milestones is not built yet: use --questions")
    return arguments


def main(argv: list[str] | None = None) -> int:
    """Run the option of the command line, in the folder where the command runs."""
    parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # the lines of a session hold any text
            stream.reconfigure(encoding="utf-8")
    return run_questions(Path.cwd())


if __name__ == "__main__":
    sys.exit(main())
