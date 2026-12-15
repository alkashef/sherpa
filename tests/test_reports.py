"""Tests of sherpa/reports.py: JUnit XML and LCOV reports (TOOL-002, EX-009, DEC-003, DEC-018)."""

from pathlib import Path

import pytest

from sherpa.reports import CaseResult, branch_share, case_results, covered_lines

# The form of pytest: `testsuites` holds one `testsuite`, and a `classname` goes with each name.
PYTEST_REPORT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites name="pytest tests"><testsuite name="pytest" errors="1" failures="1" skipped="1" \
tests="4"><testcase classname="tests.test_sync" name="test_sync_001_adds" time="0.001"/>\
<testcase classname="tests.test_sync" name="test_sync_002_fails" time="0.002">\
<failure message="assert 1 == 2">def test_sync_002_fails():\n&gt; assert 1 == 2</failure>\
</testcase><testcase classname="tests.test_sync" name="test_sync_003_errors" time="0">\
<error message="failed on setup with &quot;KeyError: 'folder'&quot;">trace</error></testcase>\
<testcase classname="tests.test_sync" name="test_sync_004_skips" time="0">\
<skipped type="pytest.skip" message="no network">tests/test_sync.py:9: no network</skipped>\
</testcase></testsuite></testsuites>
"""

# The form of a Java tool: `testsuite` is the root, a name has an accent, a skip has no message.
JAVA_REPORT = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.example.SyncTest" tests="4" failures="1" errors="1" skipped="1">
  <testcase name="sync001AddsAccentÉ" classname="com.example.SyncTest" time="0.01"/>
  <testcase name="sync002Fails" classname="com.example.SyncTest" time="0.02">
    <failure message="expected:&lt;3&gt; but was:&lt;4&gt;" type="AssertionError">stack</failure>
  </testcase>
  <testcase name="sync003Errors" classname="com.example.SyncTest" time="0.03">
    <error type="IOException">stack of the error</error>
  </testcase>
  <testcase name="sync004Skips" classname="com.example.SyncTest" time="0">
    <skipped/>
  </testcase>
</testsuite>
"""

# The name, the state and a text of the message that each test of the two reports must give.
# A text of "" is in each message: the Java error and skip have no message in their report.
PYTHON_CASES = [
    ("test_sync_001_adds", "passed", ""),
    ("test_sync_002_fails", "failed", "assert 1 == 2"),
    ("test_sync_003_errors", "error", "KeyError"),
    ("test_sync_004_skips", "skipped", "no network"),
]
JAVA_CASES = [
    ("sync001AddsAccentÉ", "passed", ""),
    ("sync002Fails", "failed", "expected:<3> but was:<4>"),
    ("sync003Errors", "error", ""),
    ("sync004Skips", "skipped", ""),
]

LCOV_REPORT = """TN:
SF:src/reader.py
FN:3,read
FNDA:2,read
FNF:1
FNH:1
DA:3,2
DA:4,7
DA:5,0
DA:6,1,5d41402abc4b2a76b9719d911017c592
BRDA:4,0,0,3
BRDA:4,0,1,4
LF:4
LH:3
BRF:2
BRH:2
end_of_record
TN:
SF:src/writer.py
DA:1,1
DA:2,0
DA:3,0
BRDA:2,0,0,1
BRDA:2,0,1,-
BRDA:2,1,0,-
BRDA:2,1,1,-
BRDA:3,0,0,-
BRDA:3,0,1,1
LF:3
LH:1
BRF:6
BRH:2
end_of_record
"""

LCOV_WITHOUT_BRANCH = """TN:
SF:src/reader.py
DA:1,1
DA:2,0
LF:2
LH:1
end_of_record
"""

LCOV_WITH_ZERO_BRANCH = """TN:
SF:src/reader.py
DA:1,1
LF:1
LH:1
BRF:0
BRH:0
end_of_record
"""


def state_of(results: list[CaseResult], name: str) -> CaseResult:
    """Give the one result whose name holds `name`. The tools differ in the form of a name."""
    found = [result for result in results if name in result.name]
    assert len(found) == 1, f"{name}: {[result.name for result in results]}"
    return found[0]


def write_report(folder: Path, name: str, text: str) -> Path:
    """Write a report with the bytes of UTF-8, as a tool does, and give its path."""
    path = folder / name
    path.write_bytes(text.encode("utf-8"))
    return path


def test_tool_002_case_results_read_each_state(tmp_path: Path) -> None:
    """EX-009: a passed, a failed and a skipped test give three results, and an error one more.

    The two reports come from two tools with a different form.
    """
    python = case_results(write_report(tmp_path, "python.xml", PYTEST_REPORT))
    java = case_results(write_report(tmp_path, "java.xml", JAVA_REPORT))

    assert len(python) == len(PYTHON_CASES)
    for name, state, text in PYTHON_CASES:
        found = state_of(python, name)
        assert (found.state, text in found.message) == (state, True), name

    assert len(java) == len(JAVA_CASES)
    for name, state, text in JAVA_CASES:
        found = state_of(java, name)
        assert (found.state, text in found.message) == (state, True), name


def test_tool_002_covered_lines_and_branch_share_come_from_lcov(tmp_path: Path) -> None:
    """The lines with a count come from `DA`, and the share of branches comes from all files."""
    report = write_report(tmp_path, "lcov.info", LCOV_REPORT)

    # A line that no test ran is not a covered line (DEC-018). The name stays as the file has it.
    assert covered_lines(report) == {
        "src/reader.py": {3: 2, 4: 7, 6: 1},
        "src/writer.py": {1: 1},
    }
    # 4 branches ran of 8 branches: the total, and not the mean of the shares of the two files.
    assert branch_share(report) == pytest.approx(4 / 8)

    # A report with no branch: the share is None, and the lines still come.
    no_branch = write_report(tmp_path, "no-branch.info", LCOV_WITHOUT_BRANCH)
    assert branch_share(no_branch) is None
    assert covered_lines(no_branch) == {"src/reader.py": {1: 1}}
    assert branch_share(write_report(tmp_path, "zero.info", LCOV_WITH_ZERO_BRANCH)) is None
    assert branch_share(write_report(tmp_path, "empty.info", "")) is None
    assert branch_share(tmp_path / "missing.info") is None


@pytest.mark.parametrize(
    "text",
    [
        "Ran 3 tests, 1 failed.\n",
        "",
        PYTEST_REPORT[: len(PYTEST_REPORT) // 2],
        '<?xml version="1.0"?><html><body><p>not a report</p></body></html>',
        '<?xml version="1.0"?><testsuites><testsuite name="empty" tests="0"/></testsuites>',
        None,
    ],
    ids=["text", "empty", "cut short", "xml of another kind", "no test", "no file"],
)
def test_tool_002_report_that_is_not_xml_has_no_result(tmp_path: Path, text: str | None) -> None:
    """A report with no test gives no result, and no error: the check decides what it means."""
    report = tmp_path / "report.xml"
    if text is not None:
        write_report(tmp_path, "report.xml", text)

    assert case_results(report) == []
