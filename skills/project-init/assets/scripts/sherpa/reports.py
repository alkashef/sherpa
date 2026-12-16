"""Read the reports of a test command: JUnit XML for the results, LCOV for the coverage (TOOL-002).

A report that is missing, empty, cut short or of another kind gives no result and raises no error
(DEC-018): the check decides what that means. This module imports no other module of Sherpa.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Final

# The child of a `testcase` that sets its state. A `testcase` with none of them has passed.
STATES: Final = (("failure", "failed"), ("error", "error"), ("skipped", "skipped"))
FILE: Final = "SF:"
LINE: Final = "DA:"
BRANCHES_FOUND: Final = "BRF:"
BRANCHES_HIT: Final = "BRH:"
LINE_END: Final = re.compile(r"\r\n|\r|\n")


@dataclass(frozen=True)
class CaseResult:
    """The result of one test: its name, its state and the message of its report."""

    name: str
    state: str  # passed, failed, error or skipped
    message: str


def local_name(element: ET.Element) -> str:
    """Return the tag of an element without its namespace, or "" for a comment or an instruction."""
    tag = element.tag
    return tag.rpartition("}")[2] if isinstance(tag, str) else ""


def case_result(case: ET.Element) -> CaseResult:
    """Return the result of one `testcase` element."""
    for tag, state in STATES:
        child = next((item for item in case if local_name(item) == tag), None)
        if child is not None:
            message = child.get("message") or (child.text or "")
            return CaseResult(case.get("name", ""), state, message.strip())
    return CaseResult(case.get("name", ""), "passed", "")


def case_results(report: Path) -> list[CaseResult]:
    """Return the result of each test of a JUnit XML report, in the order of the report.

    The root can be `testsuites` or one `testsuite`. A report that is missing, empty, cut short,
    not XML, with an encoding that Python does not know, or XML with no `testcase` gives an empty
    list. A namespace or a prefix on a tag does not matter (DEC-019).
    """
    try:
        root = ET.parse(report).getroot()  # noqa: S314 - a report of a local test command
    except (OSError, ET.ParseError, LookupError, ValueError):
        return []
    return [case_result(case) for case in root.iter() if local_name(case) == "testcase"]


def lcov_lines(report: Path) -> list[str]:
    """Return the lines of an LCOV report, or none if the file cannot be read.

    A line ends at LF, CR or CRLF only (DEC-019), so that a file name can hold another break.
    """
    try:
        text = report.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return []
    return LINE_END.split(text)


def to_int(text: str) -> int | None:
    """Return the whole number in the text, or None if it is not one."""
    try:
        return int(text.strip())
    except ValueError:
        return None


def covered_lines(report: Path) -> dict[str, dict[int, int]]:
    """Return the lines that a test ran, by file and line number, with their counts.

    A line with a count of 0 is not a covered line. The file name is as the LCOV file writes it.
    A file that the report gives in more than one record gets the sum of the counts of each line.
    """
    covered: dict[str, dict[int, int]] = {}
    current: dict[int, int] | None = None
    for line in lcov_lines(report):
        if line.startswith(FILE):
            current = covered.setdefault(line.removeprefix(FILE).strip(), {})
        elif line.startswith(LINE) and current is not None:
            number, _, rest = line.removeprefix(LINE).partition(",")
            count = to_int(rest.split(",")[0])  # a third value is a checksum
            if (at := to_int(number)) is not None and count is not None and count >= 1:
                current[at] = current.get(at, 0) + count  # a repeated file adds its counts
    return covered


def total_of(report: Path, prefix: str) -> int:
    """Return the sum of the values of all the lines that start with the prefix."""
    lines = [line for line in lcov_lines(report) if line.startswith(prefix)]
    values = [to_int(line.removeprefix(prefix)) for line in lines]
    return sum(value for value in values if value is not None)


def branch_share(report: Path) -> float | None:
    """Return the share of the branches that a test ran: all `BRH` over all `BRF`.

    It gives None if the report has no branch, or is missing or empty.
    """
    found = total_of(report, BRANCHES_FOUND)
    return total_of(report, BRANCHES_HIT) / found if found else None
