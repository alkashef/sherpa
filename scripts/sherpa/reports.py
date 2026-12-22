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
RECORD_END: Final = "end_of_record"
LINE_END: Final = re.compile(r"\r\n|\r|\n")


@dataclass(frozen=True)
class CaseResult:
    """The result of one test: its name, its state, its message, its class and its text."""

    name: str
    state: str  # passed, failed, error or skipped
    message: str
    classname: str = ""  # such as `tests.test_calc`: with the name, it tells two tests apart
    text: str = ""  # the text of the element of the state, such as a traceback


def local_name(element: ET.Element) -> str:
    """Return the tag of an element without its namespace, or "" for a comment or an instruction."""
    tag = element.tag
    return tag.rpartition("}")[2] if isinstance(tag, str) else ""


def case_result(case: ET.Element) -> CaseResult:
    """Return the result of one `testcase` element."""
    name, classname = case.get("name", ""), case.get("classname", "")
    for tag, state in STATES:
        child = next((item for item in case if local_name(item) == tag), None)
        if child is not None:
            text = (child.text or "").strip()
            message = child.get("message") or text
            return CaseResult(name, state, message.strip(), classname, text)
    return CaseResult(name, "passed", "", classname)


def case_results(report: Path) -> list[CaseResult]:
    """Return the result of each test of a JUnit XML report, in the order of the report.

    The root can be `testsuites` or one `testsuite`. A report that is missing, empty, cut short,
    not XML, with an encoding that Python does not know, or XML with no `testcase` gives an empty
    list. A namespace or a prefix on a tag does not matter (DEC-019).
    """
    try:
        # The report is the output of a local test command of the project, not data from outside.
        root = ET.parse(report).getroot()
    except (OSError, ET.ParseError, LookupError, ValueError):
        return []
    return [case_result(case) for case in root.iter() if local_name(case) == "testcase"]


def lcov_lines(report: Path) -> list[str]:
    """Return the lines of an LCOV report, or none if the file cannot be read.

    A line ends at LF, CR or CRLF only (DEC-019), so that a file name can hold another break. A
    UTF-8 byte order mark at the start is not a part of the first line (DEC-018).
    """
    try:
        text = report.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError:
        return []
    return LINE_END.split(text)


def to_int(text: str) -> int | None:
    """Return the number that the text gives in ASCII digits only, or None for another text.

    A sign, an underscore or a digit of another script is not a value of LCOV (DEC-018).
    """
    digits = text.strip()
    return int(digits) if digits.isascii() and digits.isdigit() else None


def listed_lines(report: Path) -> dict[str, dict[int, int]]:
    """Return each line that the LCOV report lists in a `DA` record, by file and line number.

    A line has the sum of its counts, also when the sum is 0: the report lists each line that can
    run, and a line with the count 0 did not run. The file name is as the LCOV file writes it. A
    file that the report gives in more than one record adds the counts of each line. A `DA` line
    after `end_of_record` and before the next `SF` belongs to no file (DEC-120).
    """
    listed: dict[str, dict[int, int]] = {}
    current: dict[int, int] | None = None
    for line in lcov_lines(report):
        if line.startswith(FILE):
            current = listed.setdefault(line.removeprefix(FILE).strip(), {})
        elif line.strip() == RECORD_END:
            current = None
        elif line.startswith(LINE) and current is not None:
            number, _, rest = line.removeprefix(LINE).partition(",")
            count = to_int(rest.split(",")[0])  # a third value is a checksum
            if (at := to_int(number)) is not None and count is not None:
                current[at] = current.get(at, 0) + count  # a repeated file adds its counts
    return listed


def covered_lines(report: Path) -> dict[str, dict[int, int]]:
    """Return the lines that a test ran, by file and line number, with their counts.

    These are the lines of `listed_lines` with a count of 1 or more. Each file of the report is in
    the result, also a file with no line that ran.
    """
    return {
        name: {line: count for line, count in counts.items() if count >= 1}
        for name, counts in listed_lines(report).items()
    }


def branch_records(report: Path) -> list[dict[str, list[int | None]]]:
    """Return the `BRF` and `BRH` values of each record, in the order of the report.

    A record starts at the start of the file, at `SF` or after `end_of_record`. A value that is not
    a number is None.
    """
    records: list[dict[str, list[int | None]]] = [{BRANCHES_FOUND: [], BRANCHES_HIT: []}]
    for line in lcov_lines(report):
        if line.startswith(FILE) or line.strip() == RECORD_END:
            records.append({BRANCHES_FOUND: [], BRANCHES_HIT: []})
        for prefix in (BRANCHES_FOUND, BRANCHES_HIT):
            if line.startswith(prefix):
                records[-1][prefix].append(to_int(line.removeprefix(prefix)))
    return records


def record_branches(record: dict[str, list[int | None]]) -> tuple[int, int] | None:
    """Return the branches found and hit of one record, or None if they do not agree.

    A record has one `BRF` and one `BRH`, with `BRH` not above `BRF`, or none of the two.
    """
    found, hit = record[BRANCHES_FOUND], record[BRANCHES_HIT]
    if not found and not hit:
        return 0, 0
    if len(found) != 1 or len(hit) != 1 or found[0] is None or hit[0] is None:
        return None
    return (found[0], hit[0]) if hit[0] <= found[0] else None


def branch_share(report: Path) -> float | None:
    """Return the share of the branches that a test ran: all `BRH` over all `BRF`.

    It gives None if the report has no branch, is missing or empty, or has a record whose `BRF`
    and `BRH` do not agree (DEC-018).
    """
    totals = [record_branches(record) for record in branch_records(report)]
    if any(total is None for total in totals):
        return None
    found = sum(total[0] for total in totals if total is not None)
    hit = sum(total[1] for total in totals if total is not None)
    return hit / found if found else None
