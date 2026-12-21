"""What a fault is: a problem that a check after the last milestone finds (M18).

A fault has a kind, a text and a source: the check or the step that found it. A later step of the
run makes fix milestones from the faults. A package that does not build, install or start is a
fault with the name of its row of the Tools table as its source (PKG-002, DEC-105).
"""

from dataclasses import dataclass

from sherpa.mutants import Mutant


@dataclass(frozen=True)
class Fault:
    """One fault: its kind, its text and its source, and what it names, if anything.

    `requirement` and `module` are "" when the fault names none. `mutant` is only for a missing
    test: the mutant that no test kills. `error` is true only for an error that stops the checks
    after the round of fixes: then no group of checks gets a proof (DEC-158(2), DEC-160).
    """

    kind: str
    text: str
    source: str
    requirement: str = ""
    module: str = ""
    mutant: Mutant | None = None
    error: bool = False
