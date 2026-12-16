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


LCOV_UNCOVERED_FILE = """TN:
SF:src/never.py
DA:1,0
DA:2,0
LF:2
LH:0
end_of_record
TN:
SF:src/reader.py
DA:1,1
end_of_record
"""

# One file in two records, as a merge of two runs gives it: the counts of a line add up.
LCOV_REPEATED_FILE = """TN:
SF:src/reader.py
DA:1,2
DA:2,0
DA:3,0
end_of_record
TN:
SF:src/other.py
DA:1,1
end_of_record
TN:
SF:src/reader.py
DA:1,3
DA:2,4
DA:4,1
end_of_record
"""


def test_tool_002_covered_lines_of_an_uncovered_file(tmp_path: Path) -> None:
    """DEC-018: a file with no line of a count of 1 or more has no covered line.

    The file may be absent or may have no line, but it never has a line.
    """
    result = covered_lines(write_report(tmp_path, "lcov.info", LCOV_UNCOVERED_FILE))

    assert result["src/reader.py"] == {1: 1}
    assert result.get("src/never.py", {}) == {}
    assert set(result) <= {"src/never.py", "src/reader.py"}


@pytest.mark.parametrize(
    "character",
    ["\u2028", "\u2029", "\x85", "\x0c", "\x0b", "\x1c"],
    ids=["U+2028", "U+2029", "U+0085", "U+000C", "U+000B", "U+001C"],
)
def test_tool_002_covered_lines_keep_a_file_name_with_another_break(
    tmp_path: Path, character: str
) -> None:
    """DEC-016, DEC-018: an LCOV line ends at LF, CR or CRLF only, so a name keeps its character."""
    name = f"src/a{character}b.py"
    records = [
        ["TN:", f"SF:{name}", "DA:1,1", "DA:2,0", "end_of_record"],
        ["TN:", "SF:src/c.py", "DA:5,3", "end_of_record"],
    ]
    text = "".join(line + "\n" for record in records for line in record)

    result = covered_lines(write_report(tmp_path, "lcov.info", text))

    assert result == {name: {1: 1}, "src/c.py": {5: 3}}


@pytest.mark.parametrize("line_end", ["\n", "\r", "\r\n"], ids=["LF", "CR", "CRLF"])
def test_tool_002_covered_lines_read_each_line_end_of_lcov(tmp_path: Path, line_end: str) -> None:
    """An LCOV report with LF, CR or CRLF line ends gives the same lines and the same share."""
    text = LCOV_REPORT.replace("\n", line_end)
    report = tmp_path / "lcov.info"
    report.write_bytes(text.encode("utf-8"))

    assert covered_lines(report) == {
        "src/reader.py": {3: 2, 4: 7, 6: 1},
        "src/writer.py": {1: 1},
    }
    assert branch_share(report) == pytest.approx(4 / 8)


def test_tool_002_covered_lines_add_the_counts_of_a_repeated_file(tmp_path: Path) -> None:
    """A second record of the same file adds to the counts of the first, not replacing them."""
    result = covered_lines(write_report(tmp_path, "lcov.info", LCOV_REPEATED_FILE))

    assert result["src/reader.py"] == {1: 5, 2: 4, 4: 1}
    assert result["src/other.py"] == {1: 1}


@pytest.mark.parametrize(
    "text",
    [
        "Ran 3 tests, 1 failed.\n",
        "",
        PYTEST_REPORT[: len(PYTEST_REPORT) // 2],
        '<?xml version="1.0"?><html><body><p>not a report</p></body></html>',
        '<?xml version="1.0"?><testsuites><testsuite name="empty" tests="0"/></testsuites>',
        None,
        '<?xml version="1.0" encoding="foo"?><testsuite name="x"><testcase name="a"/></testsuite>',
    ],
    ids=[
        "text",
        "empty",
        "cut short",
        "xml of another kind",
        "no test",
        "no file",
        "unknown encoding",
    ],
)
def test_tool_002_report_that_is_not_xml_has_no_result(tmp_path: Path, text: str | None) -> None:
    """A report with no test gives no result, and no error: the check decides what it means."""
    report = tmp_path / "report.xml"
    if text is not None:
        write_report(tmp_path, "report.xml", text)

    # A report that cannot be read must give no result. An error of any kind fails this test.
    try:
        results = case_results(report)
    except Exception as error:
        raise AssertionError(f"case_results raised {type(error).__name__}: {error}") from error
    assert results == []


NAMESPACED_JAVA_REPORT = JAVA_REPORT.replace(
    '<testsuite name="com.example', '<testsuite xmlns="http://x" name="com.example', 1
)
NAMESPACED_PYTEST_REPORT = PYTEST_REPORT.replace("<testsuites ", '<testsuites xmlns="http://x" ', 1)
PREFIXED_REPORT = """<?xml version="1.0" encoding="utf-8"?>
<j:testsuite xmlns:j="http://x" name="p"><j:testcase name="ok" classname="p"/>\
<j:testcase name="bad" classname="p"><j:failure message="boom">trace</j:failure></j:testcase>\
</j:testsuite>
"""


def test_tool_002_case_results_read_a_report_with_a_namespace(tmp_path: Path) -> None:
    """A report whose tags have a namespace is a valid report: its tests are not lost."""
    assert NAMESPACED_JAVA_REPORT != JAVA_REPORT
    assert NAMESPACED_PYTEST_REPORT != PYTEST_REPORT

    java = case_results(write_report(tmp_path, "java.xml", NAMESPACED_JAVA_REPORT))
    python = case_results(write_report(tmp_path, "python.xml", NAMESPACED_PYTEST_REPORT))

    assert len(java) == len(JAVA_CASES)
    for name, state, text in JAVA_CASES:
        found = state_of(java, name)
        assert (found.state, text in found.message) == (state, True), name
    assert len(python) == len(PYTHON_CASES)
    for name, state, text in PYTHON_CASES:
        found = state_of(python, name)
        assert (found.state, text in found.message) == (state, True), name


def test_tool_002_case_results_read_a_report_with_a_prefixed_namespace(tmp_path: Path) -> None:
    """A report whose tags carry a namespace prefix is a valid report: its tests are not lost."""
    prefixed = case_results(write_report(tmp_path, "prefixed.xml", PREFIXED_REPORT))
    assert len(prefixed) == 2
    assert state_of(prefixed, "ok").state == "passed"
    bad = state_of(prefixed, "bad")
    assert (bad.state, "boom" in bad.message) == ("failed", True)


@pytest.mark.parametrize(
    "value",
    ["1_0", "+3", "-2", "\N{ARABIC-INDIC DIGIT ONE}\N{ARABIC-INDIC DIGIT ZERO}", "0x5", "3.0"],
    ids=["underscore", "plus", "minus", "Arabic-Indic digits", "hex", "decimal"],
)
def test_tool_002_lcov_value_that_is_not_ascii_digits_is_not_a_number(
    tmp_path: Path, value: str
) -> None:
    """DEC-018: a value of `DA`, `BRF` or `BRH` is ASCII digits only; another value counts as none.

    A line with such a number or count is not a covered line. A record with such a branch value
    is not consistent, so the report has no share of branches.
    """
    text = (
        f"TN:\nSF:src/a.py\nDA:{value},3\nDA:2,{value}\nDA:5,1\nBRF:4\nBRH:2\nend_of_record\n"
        f"TN:\nSF:src/b.py\nDA:1,1\nBRF:{value}\nBRH:{value}\nend_of_record\n"
    )
    report = write_report(tmp_path, "lcov.info", text)

    assert covered_lines(report) == {"src/a.py": {5: 1}, "src/b.py": {1: 1}}
    assert branch_share(report) is None


def test_tool_002_lcov_line_after_end_of_record_belongs_to_no_file(tmp_path: Path) -> None:
    """DEC-018: `end_of_record` closes the record; a `DA` line after it, with no `SF`, is lost."""
    text = (
        "TN:\nSF:src/a.py\nDA:1,1\nend_of_record\nDA:2,5\nTN:\nSF:src/b.py\nDA:3,1\nend_of_record\n"
    )

    result = covered_lines(write_report(tmp_path, "lcov.info", text))

    assert result == {"src/a.py": {1: 1}, "src/b.py": {3: 1}}


def test_tool_002_lcov_report_with_a_byte_order_mark(tmp_path: Path) -> None:
    """DEC-018: a UTF-8 byte order mark, as Windows PowerShell 5.1 writes, does not lose a file."""
    report = tmp_path / "lcov.info"
    text = "SF:src/a.py\nDA:1,1\nDA:2,4\nBRF:2\nBRH:1\nend_of_record\n"
    report.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))

    assert covered_lines(report) == {"src/a.py": {1: 1, 2: 4}}
    assert branch_share(report) == pytest.approx(1 / 2)


@pytest.mark.parametrize(
    "second_record",
    [
        "BRF:2\nBRH:3\n",
        "BRH:2\n",
        "BRF:2\n",
        "BRF:2\nBRF:2\nBRH:1\n",
    ],
    ids=["hit above found", "hit with no found", "found with no hit", "found two times"],
)
def test_tool_002_branch_share_of_an_inconsistent_record_is_none(
    tmp_path: Path, second_record: str
) -> None:
    """DEC-018: a record whose `BRF` and `BRH` do not agree gives no share, not a wrong share.

    Each record has one `BRF` and one `BRH`, with `BRH` not above `BRF`, or none of the two.
    """
    text = (
        "TN:\nSF:src/a.py\nDA:1,1\nBRF:4\nBRH:2\nend_of_record\n"
        f"TN:\nSF:src/b.py\nDA:1,1\n{second_record}end_of_record\n"
    )

    assert branch_share(write_report(tmp_path, "lcov.info", text)) is None
