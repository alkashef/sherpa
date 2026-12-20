"""The git work of the build lane: branches, commits and merges of sherpa/repository.py (M16).

LANE-001 and docs/design.md, section 3.6: the runner writes each commit of a milestone, with the
trailers `Sherpa-Run`, `Sherpa-Milestone`, `Sherpa-Module` and `Sherpa-Refs`, on the branch
`milestone/M<n>`, and merges it into the branch of the version, `version/<name>`. The name of the
version is the entry Name of the spec (DEC-088). A sample project of tests/helpers.py
(`make_lane_project`) is a real git repository on the branch `main`. The worktree of this module is
in tests/test_mutants.py (M15).

LANE-002 and point 35 (M34, DEC-096): a milestone that stays again with the same reason gives a
commit with no change. Then `commit_milestone` makes no commit and gives the commit of the version.
"""

import re
from pathlib import Path

import pytest
from helpers import CheckProject, make_lane_project, without_error

from sherpa.documents import milestones
from sherpa.repository import commit_milestone, merge_milestone, start_milestone, start_version

RUN = "run-m16-repository"
VERSION = "version/v1"  # the name of the version in the spec of the sample project is `v1`
ID = re.compile(r"\b[A-Z]+-\d{3}\b")
TOTAL_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers."""\n'
    "    return a + b\n"
)
TOTAL_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_numbers() -> None:\n"
    "    # EX-001: the numbers 1 and 3 give 4.\n"
    "    assert total(1, 3) == 4\n"
)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CheckProject:
    """A committed sample project of the build lane, with the git and the run of the test."""
    sample = make_lane_project(tmp_path)
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "PATH"):
        monkeypatch.setenv(name, sample.env[name])
    monkeypatch.setenv("SHERPA_RUN", RUN)
    return sample


def trailers(project: CheckProject, commit: str) -> dict[str, list[str]]:
    """Return the trailers of a commit: each key with its values, in order."""
    text = project.git("log", "-1", "--format=%(trailers:only,unfold)", commit)
    found: dict[str, list[str]] = {}
    for line in text.splitlines():
        key, _, value = line.partition(":")
        found.setdefault(key.strip(), []).append(value.strip())
    return found


def check_trailers(project: CheckProject, commit: str) -> None:
    """The commit has the four trailers of M1: the run, the milestone, its module, its ID."""
    found = trailers(project, commit)
    assert found.get("Sherpa-Run") == [RUN], found
    assert found.get("Sherpa-Milestone") in (["M1"], ["1"]), found
    assert found.get("Sherpa-Module") == ["src/total.py"], found
    assert "CALC-001" in ID.findall(" ".join(found.get("Sherpa-Refs", []))), found


def test_lane_001_commit_has_the_four_trailers(project: CheckProject) -> None:
    # Section 3.6: the commit of M1 is the head of its branch, with the work of M1 and the four
    # trailers. The merge puts the commit into the version and deletes the branch of M1.
    root = project.root
    [total, _] = milestones(root)
    start_version(root)
    start_milestone(root, 1)
    project.write("src/total.py", TOTAL_CODE)
    project.write("tests/test_calc_001.py", TOTAL_TEST)

    commit = commit_milestone(root, total)

    assert project.git("rev-parse", commit) == project.git("rev-parse", "milestone/M1")
    check_trailers(project, commit)
    assert project.git_run("cat-file", "-e", f"{commit}:src/total.py").returncode == 0
    merge_milestone(root, 1)
    assert project.git_run("merge-base", "--is-ancestor", commit, VERSION).returncode == 0
    assert project.git("branch", "--list", "milestone/M1") == ""


def test_lane_002_commit_with_no_change_makes_no_commit(project: CheckProject) -> None:
    # Point 35 (M34, DEC-096): M1 stays again with the same reason, so the files of its commit are
    # the files of the version. `commit_milestone` raises no exception, makes no commit, and gives
    # the commit of the version, which does not move. The merge then adds nothing: the version
    # keeps its commit and is the current branch, and the branch of M1 is gone.
    root = project.root
    [total, _] = milestones(root)
    start_version(root)
    start_milestone(root, 1)
    before = project.git("rev-parse", VERSION)

    commit = without_error(lambda: commit_milestone(root, total), "commit_milestone")

    assert project.git("rev-parse", commit) == before
    assert project.git("rev-parse", VERSION) == before
    without_error(lambda: merge_milestone(root, 1), "merge_milestone")
    assert project.git("rev-parse", VERSION) == before
    assert project.git("branch", "--show-current") == VERSION
    assert project.git("branch", "--list", "milestone/M1") == ""
