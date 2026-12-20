"""The live checks after the last milestone: each `live` test with the fake and with the service.

M19, LIVE-001, point 30 and DEC-111(3). The command `live` runs two times: with the fakes, and with
the real services. The setting `NAME=value` of the row `real-services` selects the real services.
In the run with the fakes, that setting is empty, also when the environment of the runner has it.
A test whose state differs between the two runs gives a fault of the fake. A test that fails in the
two runs gives a fault of the code.

A real service is used only under the budget ceiling of its row in the table Approved parts of the
design. A service with an empty Ceiling, or no service in that table, gives a fault that names it,
and no command runs: the human must give the ceiling.
"""

from pathlib import Path
from typing import Final

import check

from sherpa import documents
from sherpa.documents import Tool
from sherpa.faults import Fault
from sherpa.package import KIND, TOOL_KIND, CasesRun, case_name, row, run_cases, tail

LIVE: Final = "live"
REAL_SERVICES: Final = "real-services"
PARTS: Final = "Approved parts"
SERVICE: Final = "service"
WRONG_FAKE: Final = "wrong fake"
GAP: Final = "spec gap"  # a fault of the documents that only the human can repair
MISSING: Final = "missing"  # the state of a test that one of the two runs does not have


def real_setting(table: dict[str, Tool]) -> tuple[str, str] | None:
    """Return the name and the value of the setting of the row `real-services`, or None."""
    name, equals, value = row(table, REAL_SERVICES).command.partition("=")
    name = name.strip()
    if not equals or not name.isidentifier():
        return None
    return name, value.strip()


def ceiling_faults(root: Path) -> list[Fault]:
    """Return a fault for each service of Approved parts with no ceiling, or for no service."""
    parts = documents.table(root, "design", PARTS)
    services = [part for part in parts if part.get("Kind", "").strip().lower() == SERVICE]
    if not services:
        text = f"The table {PARTS} has no service, so no ceiling bounds the live tests."
        return [Fault(GAP, text, LIVE)]
    return [
        Fault(GAP, f"The service {part.get('Part', '').strip()} has no ceiling in {PARTS}.", LIVE)
        for part in services
        if not part.get("Ceiling", "").strip()
    ]


def proof_faults(ran: CasesRun, where: str) -> list[Fault]:
    """Return one fault for a run of the live tests with no test that ran (CHK-003), or []."""
    if all(case.state == "skipped" for case in ran.cases):  # also no case at all
        text = f"The live tests {where} gave no report with a test that ran (CHK-003)."
        return [Fault(TOOL_KIND, f"{text}\n{tail(ran.output)}".strip(), LIVE)]
    return []


def compared(fake: CasesRun, real: CasesRun) -> list[Fault]:
    """Compare the state of each test with the fake and with the service, and give the faults.

    Two different states give a fault of the fake. A test that fails two times gives a fault of
    the code. A test that passes two times gives none.
    """
    before = {case_name(case): case.state for case in fake.cases}
    after = {case_name(case): case.state for case in real.cases}
    faults = []
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name, MISSING), after.get(name, MISSING)
        if old != new:
            text = f"The live test {name} is {old} with the fake and {new} with the service."
            faults.append(Fault(WRONG_FAKE, text, LIVE))
        elif old in check.BAD_CASES:
            text = f"The live test {name} is {old} with the fake and with the service."
            faults.append(Fault(KIND, text, LIVE))
    return faults


def live_faults(root: Path) -> list[Fault]:
    """Run each `live` test with the fakes and with the real services, and compare (LIVE-001).

    A project with no command `live` gives []. With no setting in the row `real-services`, or with a
    service that has no ceiling, no command runs, and the faults name the gap (DEC-111).

    Raises:
        ValueError: If the Tools table cannot be read.
    """
    root = Path(root)
    table = documents.tools(root)
    tool = row(table, LIVE)
    if not tool.command:
        return []
    setting = real_setting(table)
    if setting is None:
        text = f"The row {REAL_SERVICES} has no setting NAME=value, so no live test can run."
        return [Fault(GAP, text, LIVE)]
    gaps = ceiling_faults(root)
    if gaps:
        return gaps
    name, value = setting
    fake = run_cases(root, tool, {name: ""})
    real = run_cases(root, tool, {name: value})
    unproved = proof_faults(fake, "with the fakes") + proof_faults(real, "with the services")
    return unproved or compared(fake, real)
