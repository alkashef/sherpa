"""The run of scripts/milestones-runner.py (`run_version`), and the live table of the dashboard.

M17: RUN-001 (EX-055), RUN-002 (EX-056), START-003 (EX-041) and DASH-002 (EX-007), points 17, 18,
20 and 35, DEC-009 and DEC-097. A sample project of tests/helpers.py (`make_run_project`) is a real
git repository on the branch `main`, with the shipped scripts, documents that pass the start
checks, and a plan of two milestones with no dependency: M1 (CALC-001, the total) and M2 (CALC-003,
the product). A test approves the spec and the design, and starts the runner of the project
(`python scripts/milestones-runner.py`) in the project, as a person does. The fakes of `claude`
and `gh` are first on the PATH. The fake `claude` plays each session in the state `session-steps`:
a test session acts by the requirement in its prompt, and the n-th build session does the n-th
build step.

The live table is a part of the page of `dashboard.py`. Its test reads the page as text (section
5.2 of the design), from records that the test writes.

The review of M17 adds four cases. LANE-002 with START-003 (DEC-099, DEC-100): a fix of the start
whose build sessions fail ends as `failed` with no commit and no stop. GUARD-004: a second start
while a run works changes nothing. RUN-001: after a crash that follows `first_fix`, the next start
continues, also when the lock names a process that started after the lock was written (DEC-101).

M42 adds REL-001 (EX-075), point 43, DEC-152(1) and DEC-155(1): the proofs of a release. A whole
run of the sample has the row `random`, the workflow `clean.yml` and an empty table of releases,
and `main` is on a local bare remote that the fake `gh` knows. The clean machine of the fake gives
the JUnit report that a test chooses. After the checks after the last milestone, and again after
the round of fixes, the runner adds one record `proof` for each group of checks (`full checks`,
`hidden scenarios`, `release checks`) with no fault that is left, with the commit of `HEAD`, the
checksum of `run_report.package_checksum` and the requirement IDs of the passed cases. The sample
has no row `e2e` or `ui` with a command, so the hidden scenarios do not apply and pass, and it has
no command `build`, so the checksum is that of no package. The review of M42 adds a sample with the
package of tests/sample_package.py (as tests/test_package.py has it) and the hidden scenario of
CALC-001 (as tests/test_scenarios.py has it): the proofs have the SHA-256 of the package file, and
a package with no `app/total.txt` leaves a fault in the group `hidden scenarios`. A last case
runs the runner of that sample through a driver whose `package.update_faults` raises after the
round of fixes (no real local part raises there): no group gets a proof of the round's commit.

M43 runs the runner of the package sample through a driver whose `scenarios.write_scenarios`
raises an error that nobody expects (DEC-143(3)): the run has no proof of the group `hidden
scenarios`, and the release names that group. The same sample with no row `e2e` or `ui` has no
scenario to write, and it keeps the proof of each group. A project with a row `e2e` but no command
`build`, run through the same driver, keeps the proof of `hidden scenarios` (DEC-161).
"""

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

import pytest
from helpers import (
    CALC,
    FAKE_CLAUDE,
    FAKE_GH,
    REPO,
    CheckProject,
    Process,
    Sandbox,
    git_path,
    make_run_project,
    path_without_real_tools,
    run,
    shim,
)
from release import release_problems
from test_lanes import (
    PRODUCT_CODE,
    PRODUCT_FILE,
    PRODUCT_TEST,
    TOTAL_CODE,
    TOTAL_FILE,
    TOTAL_TEST,
)

from sherpa.documents import Milestone, approve, milestones
from sherpa.records import add, read
from sherpa.run_report import package_checksum
from sherpa.start_checks import start_problems

VERSION = "version/v1"  # the name of the version in the spec of the sample project is `v1`
RUNNER = Path("scripts") / "milestones-runner.py"
CLAUDE_NAMES = ("claude.exe", "claude.cmd", "claude.bat", "claude.ps1", "claude")
RUN_LIMIT = 600.0  # seconds: the longest time that a test lets a run work until a mark
M2_BUILD = "m2-build.mark"  # the file that the build session of M2 writes at its start
RELEASE = "release.mark"  # the file that lets the build session of M2 end
BUG = CALC.replace("return a + b", "return a - b")  # a fault of the code: `test_add` fails
Step = dict[str, Any]
# A test session acts by the requirement in its prompt (point 22), and the test lane can give the
# fix of the start a test session too. The test sessions of M1 and of M2 write their tests.
TEST_STEPS: list[Step] = [
    {"changes": {TOTAL_FILE: TOTAL_TEST}, "when": "CALC-001"},
    {"changes": {PRODUCT_FILE: PRODUCT_TEST}, "when": "CALC-003"},
]
TOTAL_BUILD: Step = {"changes": {"src/total.py": TOTAL_CODE}}
PRODUCT_BUILD: Step = {"changes": {"src/product.py": PRODUCT_CODE}}
# A time on the page: seconds, minutes or hours, or `m:ss`.
TIME = re.compile(r"\b\d+\s*(?:s|sec|seconds|min|m|h)\b|\b\d+:\d{2}\b", re.IGNORECASE)


@dataclass
class Run:
    """A sample project of a run, and the folder where the fakes log."""

    project: CheckProject
    logs: Path

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.project.root

    def script(self) -> Path:
        """Return the runner of the project. Fail the test if the project has none."""
        path = self.root / RUNNER
        assert path.is_file(), "the project has no scripts/milestones-runner.py"
        return path

    def start(self) -> subprocess.CompletedProcess[str]:
        """Run `python scripts/milestones-runner.py` in the project until it ends."""
        return run([sys.executable, str(self.script())], self.root)

    def sessions(self, role: str = "") -> list[dict[str, Any]]:
        """Return the record of each session of this role, or of each role with '', in order."""
        path = self.logs / "claude-sessions.jsonl"
        if not path.is_file():
            return []
        records = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
        return [record for record in records if role in ("", record.get("role"))]

    def in_version(self, name: str) -> str | None:
        """Return the text of a file in the branch of the version, or None if it is not there."""
        done = self.project.git_run("show", f"{VERSION}:{name}")
        return done.stdout if done.returncode == 0 else None

    def version_plan(self, folder: Path) -> list[Milestone]:
        """Return the milestones of the plan of the branch of the version."""
        text = self.in_version("docs/plan.md")
        assert text is not None, "the version has no plan"
        (folder / "docs").mkdir(parents=True)
        (folder / "docs" / "plan.md").write_text(text, encoding="utf-8")
        return milestones(folder)

    def ended(self) -> list[tuple[int, str]]:
        """Return the milestone and the state of each record `milestone`, in order."""
        return [(record["milestone"], record["state"]) for record in read(self.root, "milestone")]


def path_without_claude() -> list[str]:
    """Return the PATH folders, minus each one that holds a real `claude`, `gh` or `conda`."""
    return [
        folder
        for folder in path_without_real_tools()
        if not any((Path(folder) / name).exists() for name in CLAUDE_NAMES)
    ]


def use_fakes(
    tmp_path: Path, project: CheckProject, patch: pytest.MonkeyPatch, steps: dict[str, list[Step]]
) -> None:
    """Put the fakes first on the PATH, and set git, the steps of the fake and the temp folder.

    The runner makes the ID of its run, so no SHERPA_RUN is set. The home folder is below tmp_path
    too: from M22, the runner writes the hidden scenarios below it at the start of a run (DEC-131).
    """
    shim(tmp_path / "bin", "claude", FAKE_CLAUDE)
    shim(tmp_path / "bin", "gh", FAKE_GH)
    for name in ("fake", "temp", "home"):
        (tmp_path / name).mkdir(exist_ok=True)
    temp = str(tmp_path / "temp")
    home = str(tmp_path / "home")
    folders = [str(tmp_path / "bin"), str(Path(sys.executable).parent), *path_without_claude()]
    values = {
        "PATH": os.pathsep.join(folders),
        "GIT_CONFIG_GLOBAL": project.env["GIT_CONFIG_GLOBAL"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "FAKE_CLAUDE_LOG": str(tmp_path / "fake" / "claude.log"),
        "FAKE_CLAUDE_STATE": "session-steps",
        "FAKE_CLAUDE_STEPS": json.dumps(steps),
        "FAKE_GH_LOG": str(tmp_path / "fake" / "gh.log"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "TMP": temp,
        "TEMP": temp,
        "TMPDIR": temp,
        "USERPROFILE": home,
        "HOME": home,
    }
    for name, value in values.items():
        patch.setenv(name, value)
    patch.delenv("SHERPA_RUN", raising=False)
    patch.setattr(tempfile, "tempdir", temp)


def make_run(
    tmp_path: Path, patch: pytest.MonkeyPatch, builds: list[Step], bug: bool = False
) -> Run:
    """Make a sample project with approved documents, and the fakes with these build steps.

    With bug, `main` has a commit with a wrong sum in `src/calc.py`, so a `unit` test fails.
    """
    project = make_run_project(tmp_path)
    use_fakes(tmp_path, project, patch, {"test": TEST_STEPS, "build": builds})
    if bug:
        project.write("src/calc.py", BUG)
        project.commit("A wrong sum")
    approve(project.root, "spec")
    approve(project.root, "design")
    return Run(project, tmp_path / "fake")


def check_both_built(made: Run, folder: Path) -> None:
    """The version has the code and the tests of M1 and M2, and its plan has no milestone."""
    for name, text in {
        "src/total.py": TOTAL_CODE,
        TOTAL_FILE: TOTAL_TEST,
        "src/product.py": PRODUCT_CODE,
        PRODUCT_FILE: PRODUCT_TEST,
    }.items():
        assert made.in_version(name) == text, name
    assert made.version_plan(folder) == []
    assert made.project.git("branch", "--list", "milestone/*") == ""


# --- RUN-002: `main` and the remote ---------------------------------------------------------------


@dataclass(frozen=True)
class Ended:
    """A run of two milestones that ended, with the facts from before and after it."""

    made: Run
    done: subprocess.CompletedProcess[str]
    main: tuple[str, str]  # the commit of `main` before and after the run
    remote: tuple[dict[str, str], dict[str, str]]  # the branches of the remote, before and after


def remote_branches(remote: Path) -> dict[str, str]:
    """Return each branch of a bare repository with its commit."""
    form = "--format=%(refname:short) %(objectname)"
    done = run([git_path(), "--git-dir", str(remote), "for-each-ref", form, "refs/heads"])
    assert done.returncode == 0, done.stderr
    pairs = [line.split() for line in done.stdout.splitlines() if line.strip()]
    return {name: commit for name, commit in pairs}


def add_remote(made: Run, remote: Path) -> None:
    """Make a bare repository, make it the remote `origin`, and push `main` to it."""
    done = run([git_path(), "init", "--bare", "-b", "main", str(remote)])
    assert done.returncode == 0, done.stderr
    made.project.git("remote", "add", "origin", str(remote))
    made.project.git("push", "origin", "main")


@pytest.fixture(scope="module")
def two_milestones(tmp_path_factory: pytest.TempPathFactory) -> Ended:
    """One run of two milestones that pass, on a project whose `main` is on a local remote.

    The fake `gh` knows the remote, so the clean machine of the release checks (M20) finds the run
    of the pushed version at once.
    """
    tmp_path = tmp_path_factory.mktemp("two-milestones")
    with pytest.MonkeyPatch.context() as patch:
        made = make_run(tmp_path, patch, [TOTAL_BUILD, PRODUCT_BUILD])
        remote = tmp_path / "remote.git"
        add_remote(made, remote)
        patch.setenv("FAKE_GH_REMOTE", str(remote))
        main, branches = made.project.git("rev-parse", "main"), remote_branches(remote)
        done = made.start()
        after = (made.project.git("rev-parse", "main"), remote_branches(remote))
    return Ended(made, done, (main, after[0]), (branches, after[1]))


def check_ran(ended: Ended, folder: Path) -> None:
    """The run ended with the exit code 0, and the version has the two milestones."""
    done = ended.done
    assert done.returncode == 0, done.stdout + done.stderr
    assert ended.made.ended() == [(1, "passed"), (2, "passed")]
    check_both_built(ended.made, folder)


def test_run_002_main_does_not_change(two_milestones: Ended, tmp_path: Path) -> None:
    # EX-056: a run of two milestones. `main` is the same commit before and after the run, and the
    # branch of the version has the two milestones. The terminal shows one line for each step, and
    # the last line says 0 stops.
    check_ran(two_milestones, tmp_path)
    before, after = two_milestones.main
    assert after == before
    lines = [line for line in two_milestones.done.stdout.splitlines() if line.strip()]
    assert lines, "the run printed nothing"
    assert re.search(r"\b0 stops\b", lines[-1], re.IGNORECASE), lines[-1]


def test_run_002_remote_gets_no_main_and_no_milestone_branch(
    two_milestones: Ended, tmp_path: Path
) -> None:
    # Point 18: the run does not change `main` of the remote, and it pushes no branch of a
    # milestone. Only the branch of the version may go to the remote, for a clean machine (M19).
    check_ran(two_milestones, tmp_path)
    before, after = two_milestones.remote
    assert after.get("main") == before["main"], after
    assert [name for name in after if name.startswith("milestone/")] == [], after
    assert set(after) <= {"main", VERSION}, after


# --- RUN-001: a run after a kill ------------------------------------------------------------------


def wait_for_mark(mark: Path, runner: subprocess.Popen[bytes], output: Path) -> None:
    """Wait until the fake writes the mark while the runner works. Fail if the runner ends first."""
    end = time.monotonic() + RUN_LIMIT
    while not mark.exists():
        text = output.read_text("utf-8", errors="replace") if output.is_file() else ""
        assert runner.poll() is None, f"the runner ended before the mark {mark.name}: {text}"
        assert time.monotonic() < end, f"no mark {mark.name} after {RUN_LIMIT} seconds: {text}"
        time.sleep(0.05)


def stop_in_the_build(
    made: Run, runner: subprocess.Popen[bytes], output: Path
) -> tuple[Process, str]:
    """Wait for the build session of M2, read the lock of the runner, and kill the runner.

    Give the build session, which still works, and the text of the lock.
    """
    wait_for_mark(made.logs / M2_BUILD, runner, output)
    session = Process(int(made.sessions("build")[-1]["pid"]))
    lock = made.root / ".claude" / "logs" / "runner.lock"
    text = lock.read_text("utf-8") if lock.is_file() else ""
    runner.kill()
    runner.wait(timeout=60)
    return session, text


def start_runner(made: Run, output: Path) -> subprocess.Popen[bytes]:
    """Start the runner of the project, with its output in a file, and do not wait for it."""
    with output.open("wb") as sink:
        return subprocess.Popen(
            [sys.executable, str(made.script())],
            cwd=made.root,
            stdout=sink,
            stderr=subprocess.STDOUT,
        )


def let_end(session: Process) -> None:
    """Fail if the session does not end soon after its release, and free its handle."""
    try:
        assert session.ended(60), "the build session of M2 did not end after its release"
    finally:
        session.close()


def kill_in_the_build_of_m2(made: Run, output: Path) -> None:
    """Start the runner, and kill it while the build session of M2 works, as a machine stops.

    The lock of the runner holds its process ID while it works. After the kill, the build session
    of M2 gets its release and ends with no change, so nothing works in the project.
    """
    runner = start_runner(made, output)
    try:
        session, lock = stop_in_the_build(made, runner, output)
    finally:
        (made.logs / RELEASE).write_text("", encoding="utf-8")
        runner.kill()
        runner.wait(timeout=60)
    let_end(session)
    assert lock.split()[:1] == [str(runner.pid)], f"the lock of the runner: {lock!r}"


def check_second_start(made: Run) -> None:
    """The second start built only M2, and it started M2 again from its tests.

    M1 got one build session in the two runs. After the build session of M2 that the kill stopped,
    the first session is the test session of M2, and one build session follows.
    """
    sessions = made.sessions()
    builds = [session for session in sessions if session["role"] == "build"]
    assert len(builds) == 3, [session["role"] for session in sessions]
    later = sessions[sessions.index(builds[1]) + 1 :]
    assert later, "the second start started no session"
    assert later[0]["role"] == "test", [session["role"] for session in later]
    assert "CALC-003" in later[0]["prompt"], later[0]["prompt"]
    assert [session["role"] for session in later].count("build") == 1


def test_run_001_run_after_a_kill_keeps_the_merged_milestones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-055: the machine stops in the build session of M2. The test kills the runner while that
    # session works: M1 is in the version, and M2 is not. The next start continues from the branch
    # of the version (DEC-009): the commit of M1 stays in the version, M1 gets no new session, and
    # M2 starts again from its tests. The run ends with the two milestones in the version.
    hang: Step = {"changes": {}, "mark": M2_BUILD, "after": RELEASE, "within": RUN_LIMIT}
    made = make_run(tmp_path, monkeypatch, [TOTAL_BUILD, hang, PRODUCT_BUILD])

    kill_in_the_build_of_m2(made, tmp_path / "first-run.txt")
    assert made.in_version("src/total.py") == TOTAL_CODE
    assert made.in_version("src/product.py") is None
    kept = made.project.git("rev-parse", VERSION)
    done = made.start()

    assert done.returncode == 0, done.stdout + done.stderr
    ancestor = made.project.git_run("merge-base", "--is-ancestor", kept, VERSION)
    assert ancestor.returncode == 0, "the commit of M1 left the version"
    check_second_start(made)
    assert made.ended() == [(1, "passed"), (2, "passed")]
    check_both_built(made, tmp_path / "plan")


# The runner of a project, run in this process until the first clean branch of a milestone. There
# the process ends at once with the exit code 3, as a machine that stops: no `finally` and no
# thread runs after it. The arguments are the runner and a mark, which first gets the number of
# that milestone. The build lane calls `build_milestone` or `start_milestone` (docs/design.md,
# section 4) for a milestone before its clean branch, so the process ends after `first_fix`.
CRASH = """import os
import runpy
import sys
from pathlib import Path

RUNNER, MARK = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

from sherpa import lanes, repository

ORIGINALS = [repository.start_milestone, lanes.build_milestone]


def crash(*args, **named):
    values = [*args[1:], *(value for key, value in named.items() if key != "root")]
    number = getattr(values[0], "id", values[0]) if values else 0
    MARK.write_text(str(number), encoding="utf-8")
    os._exit(3)


for name, module in list(sys.modules.items()):
    if name == "sherpa" or name.startswith("sherpa."):
        for key, value in list(vars(module).items()):
            if any(value is original for original in ORIGINALS):
                setattr(module, key, crash)
runpy.run_path(str(RUNNER), run_name="__main__")
"""
CRASHED = 3  # the exit code of CRASH at the first clean branch


def run_to_the_end(command: list[str], cwd: Path, output: Path) -> subprocess.Popen[bytes]:
    """Run the command with its output in a file, wait until it ends, and give the process."""
    with output.open("wb") as sink:
        process = subprocess.Popen(command, cwd=cwd, stdout=sink, stderr=subprocess.STDOUT)
    try:
        process.wait(timeout=RUN_LIMIT)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=60)
    return process


def crash_at_the_first_clean_branch(made: Run, folder: Path) -> subprocess.Popen[bytes]:
    """Run the runner with CRASH until the first clean branch, and give the process that ended.

    Fail if the process did not end there, or if that milestone is M1 or M2: then the first
    milestone of the run is not a fix of the start. The caller keeps the process until the test
    ends, so Windows does not give its ID, which the lock still names, to a new process.
    """
    driver, mark, output = folder / "crash_runner.py", folder / "crash.mark", folder / "crash.txt"
    driver.write_text(CRASH, encoding="utf-8")
    command = [sys.executable, str(driver), str(made.script()), str(mark)]
    process = run_to_the_end(command, made.root, output)
    text = output.read_text("utf-8", errors="replace")
    assert process.returncode == CRASHED, f"the run did not stop at a clean branch: {text}"
    assert mark.is_file(), text
    assert mark.read_text("utf-8").strip() not in ("1", "2"), "the first milestone is no fix"
    return process


def test_run_001_start_after_a_crash_after_the_fix_of_the_start_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review of M17 (DEC-009, DEC-099): one `unit` test fails before the run, so `first_fix` adds
    # the fix of the start to the plan. The machine stops after `first_fix`, at the clean branch of
    # the fix, before its build session: HEAD is on the branch of the version, which recover does
    # not touch. The next start continues, as in EX-041: no start problem names `docs/plan.md`, and
    # the fix, M1 and M2 pass in this order, each with one build session.
    repair: Step = {"changes": {"src/calc.py": CALC}}
    made = make_run(tmp_path, monkeypatch, [repair, TOTAL_BUILD, PRODUCT_BUILD], bug=True)
    crashed = crash_at_the_first_clean_branch(made, tmp_path)

    done = made.start()

    assert done.returncode == 0, done.stdout + done.stderr
    check_fix_then_both(made, tmp_path / "plan")
    assert crashed.returncode == CRASHED


def check_fix_then_both(made: Run, folder: Path) -> None:
    """The fix of the start, M1 and M2 passed in this order, each with one build session."""
    ended = made.ended()
    assert len(ended) == 3, ended
    fix = ended[0][0]
    assert fix not in (1, 2), ended
    assert ended == [(fix, "passed"), (1, "passed"), (2, "passed")]
    assert len(made.sessions("build")) == 3
    assert made.in_version("src/calc.py") == CALC
    check_both_built(made, folder)


def reuse_the_lock(root: Path, dead: int, pid: int) -> None:
    """Put this process ID in place of the dead runner in its lock, as Windows gives the ID again.

    The rest of the text of the lock stays. The lock was written one hour back, as before a
    restart, so the process of the ID started after the lock was written.
    """
    lock = root / ".claude" / "logs" / "runner.lock"
    assert lock.is_file(), "the crash left no lock"
    text = lock.read_text("utf-8")
    assert text.split()[:1] == [str(dead)], f"the lock of the runner: {text!r}"
    written = lock.stat().st_mtime - 3600
    lock.write_text(text.replace(str(dead), str(pid), 1), encoding="utf-8")
    os.utime(lock, (written, written))


def start_with_a_newer_process(made: Run, dead: int) -> subprocess.CompletedProcess[str]:
    """Give the ID of the dead runner in the lock to a new process that works, and start the runner.

    Fail if that process ended during the run: then the lock named no process that works.
    """
    newer = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"])
    try:
        reuse_the_lock(made.root, dead, newer.pid)
        done = made.start()
        assert newer.poll() is None, "the process of the lock ended during the run"
    finally:
        newer.kill()
        newer.wait(timeout=60)
    return done


def test_run_001_lock_of_a_process_that_started_later_does_not_stop_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review of M17 (DEC-101): the machine stops after `first_fix`, and the lock still names the
    # runner that died. After a restart, Windows gives that process ID to another process, which
    # works. That process started after the lock was written, so it is not the runner of the lock,
    # and no run works: the next start continues as after the crash, and the fix, M1 and M2 pass.
    repair: Step = {"changes": {"src/calc.py": CALC}}
    made = make_run(tmp_path, monkeypatch, [repair, TOTAL_BUILD, PRODUCT_BUILD], bug=True)
    crashed = crash_at_the_first_clean_branch(made, tmp_path)

    done = start_with_a_newer_process(made, crashed.pid)

    assert done.returncode == 0, done.stdout + done.stderr
    check_fix_then_both(made, tmp_path / "plan")


# --- GUARD-004: a second start while a run works --------------------------------------------------


def in_the_build_of_m1(made: Run) -> None:
    """Leave the project as a run leaves it while the build session of M1 works.

    The branch of the version is there, HEAD is on `milestone/M1`, and the session has written the
    code of M1, which git does not track yet.
    """
    made.project.git("branch", VERSION)
    made.project.git("checkout", "-b", "milestone/M1")
    made.project.write("src/total.py", TOTAL_CODE)


def write_lock(root: Path, pid: int) -> Path:
    """Write the lock of the runner with this process ID, as a run that works does, and give it."""
    lock = root / ".claude" / "logs" / "runner.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(f"{pid}\n", encoding="utf-8")
    return lock


def project_files(root: Path) -> dict[str, bytes]:
    """Return the bytes of each file of the project, with no file of `.git`."""
    paths = [path for path in root.rglob("*") if path.is_file()]
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in paths
        if ".git" not in path.relative_to(root).parts
    }


def changed_files(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """Return each file that is new, gone or different, in order."""
    names = before.keys() | after.keys()
    return sorted(name for name in names if before.get(name) != after.get(name))


def head_and_branches(made: Run) -> tuple[str, str, str]:
    """Return the branch of HEAD, the commit of HEAD, and each branch with its commit."""
    git = made.project.git
    branches = git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
    return git("symbolic-ref", "-q", "HEAD"), git("rev-parse", "HEAD"), branches


@pytest.fixture
def live_pid() -> Iterator[int]:
    """The process ID of a process that works: it stands in for the runner of a run."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    yield child.pid
    child.kill()
    child.wait(timeout=60)


def test_guard_004_second_start_while_a_run_works_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, live_pid: int
) -> None:
    # Review of M17: a run works in the build session of M1, and its lock names a process that
    # works. A second start of the runner refuses to start, with the exit code 1, before it writes
    # the lock. It does not check out the version over the work of the build, the lock still names
    # the first run (so the guard still refuses an edit in a chat), and no session starts: the
    # lock, HEAD, the branches and the files stay as they were.
    made = make_run(tmp_path, monkeypatch, [TOTAL_BUILD, PRODUCT_BUILD])
    in_the_build_of_m1(made)
    lock = write_lock(made.root, live_pid)
    files, state = project_files(made.root), head_and_branches(made)

    done = made.start()

    assert done.returncode == 1, done.stdout + done.stderr
    assert lock.read_text("utf-8") == f"{live_pid}\n"
    assert head_and_branches(made) == state
    assert changed_files(files, project_files(made.root)) == []
    assert made.sessions() == []


# --- START-003: the fix of the start --------------------------------------------------------------


def test_start_003_fix_of_the_start_is_built_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-041: one `unit` test fails before the run, because `src/calc.py` of `main` gives a wrong
    # sum. The run starts, and the first milestone that it builds is the fix of the start: its
    # build session repairs the sum. Then M1 and M2 pass, in the order of the plan, each on the
    # repaired code. The first build step is the repair, so a run that builds M1 first fails M1.
    repair: Step = {"changes": {"src/calc.py": CALC}}
    made = make_run(tmp_path, monkeypatch, [repair, TOTAL_BUILD, PRODUCT_BUILD], bug=True)

    done = made.start()

    assert done.returncode == 0, done.stdout + done.stderr
    ended = made.ended()
    assert len(ended) == 3, ended
    fix = ended[0][0]
    assert fix not in (1, 2), ended
    assert ended == [(fix, "passed"), (1, "passed"), (2, "passed")]
    assert made.in_version("src/calc.py") == CALC
    check_both_built(made, tmp_path / "plan")


def version_milestones(made: Run) -> list[str]:
    """Return the trailer `Sherpa-Milestone` of each commit of the version that `main` lacks."""
    text = made.project.git("log", "--format=%B", f"main..{VERSION}")
    return re.findall(r"^Sherpa-Milestone:\s*(\S+)", text, flags=re.MULTILINE)


def check_failed_fix(made: Run) -> int:
    """The first record `milestone` is a fix that failed with its reason, then M1 and M2 passed.

    Give the number of the fix.
    """
    records = read(made.root, "milestone")
    assert len(records) == 3, records
    fix = int(records[0]["milestone"])
    assert fix not in (1, 2), records
    assert made.ended() == [(fix, "failed"), (1, "passed"), (2, "passed")]
    assert str(records[0].get("reason", "")).strip(), records[0]
    return fix


def test_lane_002_fix_of_the_start_that_fails_two_times_gives_no_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-041 and EX-049 (review of M17, DEC-099, DEC-100): one `unit` test fails before the run,
    # and each build session of the fix of the start ends with an error. After its two tries, the
    # fix ends as `failed` with its reason, and the version gets no commit of it: the fast checks
    # of the version still fail, so the commit hook would refuse it (CHK-002), and `first_fix` adds
    # the fix again at the next start. The run has no stop. The build session of M1 repairs the sum
    # with the total, so M1 and M2 pass, and the run ends with the exit code 0. A stop shows only
    # its cause here: its reason can hold the error text of the runner.
    failure: Step = {"changes": {}, "report": "The work stops here.", "code": 1}
    total: Step = {"changes": {"src/calc.py": CALC, "src/total.py": TOTAL_CODE}}
    made = make_run(tmp_path, monkeypatch, [failure, failure, total, PRODUCT_BUILD], bug=True)

    done = made.start()

    causes = [str(record.get("cause", "")) for record in read(made.root, "stop")]
    assert causes == [], f"the run has a stop with the cause {causes}"
    assert done.returncode == 0, done.stdout + done.stderr
    fix = check_failed_fix(made)
    assert f"M{fix}" not in version_milestones(made)
    assert len(made.sessions("build")) == 4
    built = {"src/calc.py": CALC, "src/total.py": TOTAL_CODE, "src/product.py": PRODUCT_CODE}
    for name, text in built.items():
        assert made.in_version(name) == text, name
    assert made.version_plan(tmp_path / "plan") == []


# --- DASH-002: the live table ---------------------------------------------------------------------

Fields = dict[str, str | int | float]
START: Fields = {"event": "start", "sherpa": "unreleased", "plugin": "7.0.2", "models": "sonnet"}
END: Fields = {**START, "event": "end"}
SESSION: Fields = {"state": "finished", "tokens": 3250, "model": "sonnet"}
FAILED_M1: Fields = {
    "milestone": 1,
    "state": "failed",
    "tries": 2,
    "seconds": 777,
    "reason": "The gate failed two times.",
}
PASSED_M1: Fields = {"milestone": 1, "state": "passed", "tries": 1, "seconds": 125, "reason": ""}
# The records of two runs, in order: the run, the kind and the fields. In the run before, M1
# failed after 777 seconds. In the run that works now, M1 passed after 125 seconds, and M2 is in
# its build session (DEC-097: a record `step` when a session of a milestone starts).
RECORDS: list[tuple[str, str, Fields]] = [
    ("run-before", "run", START),
    ("run-before", "step", {"milestone": 1, "step": "test"}),
    ("run-before", "step", {"milestone": 1, "step": "build"}),
    ("run-before", "milestone", FAILED_M1),
    ("run-before", "run", END),
    ("run-now", "run", START),
    ("run-now", "step", {"milestone": 1, "step": "test"}),
    ("run-now", "session", {"milestone": 1, "role": "test", "seconds": 40, **SESSION}),
    ("run-now", "step", {"milestone": 2, "step": "test"}),
    ("run-now", "step", {"milestone": 1, "step": "build"}),
    ("run-now", "session", {"milestone": 2, "role": "test", "seconds": 50, **SESSION}),
    ("run-now", "session", {"milestone": 1, "role": "build", "seconds": 80, **SESSION}),
    ("run-now", "milestone", PASSED_M1),
    ("run-now", "step", {"milestone": 2, "step": "build"}),
]


def page_html(sandbox: Sandbox) -> str:
    """Run the dashboard of the project with --out, and return the page."""
    out = sandbox.folder.parent / "page.html"
    done = run([sys.executable, "scripts/dashboard.py", "--out", str(out)], sandbox.folder)
    assert done.returncode == 0, done.stderr
    assert out.is_file(), "the dashboard wrote no page"
    return out.read_text("utf-8")


def milestone_rows(page: str) -> list[str]:
    """Return the visible text of each row of a table of the page that names M1 or M2."""
    rows = re.findall(r"<tr\b.*?</tr>", page, flags=re.DOTALL | re.IGNORECASE)
    texts = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split()) for row in rows]
    return [text for text in texts if re.search(r"\bM[12]\b", text)]


def shows_seconds(text: str, seconds: int) -> bool:
    """Tell if the text shows the time as seconds (`125 s`), as `2:05`, or as `2 min 5 s`."""
    minutes, rest = divmod(seconds, 60)
    forms = (
        rf"\b{seconds}\s*(?:s|sec|seconds)\b",
        rf"\b{minutes}:{rest:02d}\b",
        rf"\b{minutes}\s*(?:min|m)\s*0?{rest}\s*(?:s|sec|seconds)\b",
    )
    return any(re.search(form, text, re.IGNORECASE) for form in forms)


def write_records(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Add the records of RECORDS to the log of the project, each one with its run.

    The lock of the runner names this process, which works: a run works while the page is made.
    """
    for run_id, kind, fields in RECORDS:
        monkeypatch.setenv("SHERPA_RUN", run_id)
        add(root, kind, **fields)
    monkeypatch.delenv("SHERPA_RUN")
    lock = root / ".claude" / "logs" / "runner.lock"
    lock.write_text(f"{os.getpid()}\n", encoding="utf-8")


def rows_of(rows: list[str], name: str) -> list[str]:
    """Return the rows that name the milestone, such as `M1`. Fail if there is none."""
    found = [row for row in rows if re.search(rf"\b{name}\b", row)]
    assert found, f"no row names {name}: {rows}"
    return found


def test_dash_002_live_table_shows_each_milestone_from_the_records(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-007: one milestone passed and one is in its build session. The page has a row of each,
    # with its state and its time: M1 `passed` with its 125 seconds, and M2 in its `build` with a
    # time. The table is of the run that works now: no row shows M1 as it was in the run before.
    done = sandbox.init("--no-github")
    assert done.returncode == 0, done.stderr
    write_records(sandbox.folder, monkeypatch)

    rows = milestone_rows(page_html(sandbox))

    for row in rows_of(rows, "M1"):
        assert "passed" in row.lower(), row
        assert "failed" not in row.lower(), row
        assert shows_seconds(row, 125), row
    for row in rows_of(rows, "M2"):
        assert "build" in row.lower(), row
        assert "passed" not in row.lower(), row
        assert TIME.search(row), row
    assert not shows_seconds(" ".join(rows), 777), rows


# --- the trial of the human test ------------------------------------------------------------------


def use_trial_fakes(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give this process and its children the variables of the sandbox, with the fake `claude`.

    The PATH has the fakes first, then the Python of the run.
    """
    shim(sandbox.fake_bin, "claude", FAKE_CLAUDE)
    path = [str(sandbox.fake_bin), str(Path(sys.executable).parent), sandbox.env["PATH"]]
    sandbox.env["PATH"] = os.pathsep.join(path)
    sandbox.env["FAKE_CLAUDE_LOG"] = str(sandbox.folder.parent / "claude.log")
    for name in ("PATH", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "FAKE_CLAUDE_LOG"):
        monkeypatch.setenv(name, sandbox.env[name])
    for name in ("FAKE_GH_LOG", "FAKE_GH_REMOTE", "CONDA_EXE", "CONDA_LOG"):
        monkeypatch.setenv(name, sandbox.env[name])


def test_start_001_trial_of_two_milestones_has_no_start_problem(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The plan of M17: `trials/two_milestones.py <folder>` makes the project of the human test with
    # the installer (`--no-github`). With the fakes, the start checks find no problem in it. The
    # spec names the version `v1`, the plan has two milestones with no dependency, the remote is a
    # local bare repository, and nothing calls conda.
    script = REPO / "trials" / "two_milestones.py"
    assert script.is_file(), script
    use_trial_fakes(sandbox, monkeypatch)
    folder = tmp_path / "two-milestones"

    done = run([sys.executable, str(script), str(folder)], tmp_path)

    assert done.returncode == 0, done.stdout + done.stderr
    monkeypatch.chdir(folder)
    assert start_problems(folder) == []
    check_trial(folder)
    assert sandbox.conda_calls() == []


def check_trial(folder: Path) -> None:
    """The spec names `v1`, the plan has two milestones with no dependency, the remote is bare."""
    plan = milestones(folder)
    assert len(plan) == 2, plan
    assert [each.depends_on for each in plan] == [(), ()], plan
    spec = (folder / "docs" / "spec.md").read_text("utf-8")
    assert re.search(r"\*\*Name:\*\*\s*v1\b", spec), spec
    origin = run([git_path(), "remote", "get-url", "origin"], folder).stdout.strip()
    assert origin, "the trial has no remote `origin`"
    bare = run([git_path(), "--git-dir", origin, "rev-parse", "--is-bare-repository"], folder)
    assert bare.stdout.strip() == "true", (origin, bare.stderr)


# --- REL-001: the proofs of a release (M42) -------------------------------------------------------

GROUPS = ("full checks", "hidden scenarios", "release checks")  # the names of DEC-152(1)
STAYS = (True, "true")  # the value `stays` of a record `fault` that is left after the round
NO_TOOL = "not applicable: the sample has no such tool"  # the cell of `run_design` with no tool
NO_RANDOM = f"| random | {NO_TOOL} |  |  |\n"
NO_SECURITY = f"| security | {NO_TOOL} |  |  |\n"
CLEAN_WORKFLOW = ".github/workflows/clean.yml"
# The workflow of the clean machine, as the plan step writes it (DEC-012, DEC-112(5)). The fake
# `gh` plays its runs.
CLEAN_YML = """name: clean
on:
  push:
    branches: ["version/**"]
jobs:
  clean:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python scripts/check.py --clean
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: clean-reports
          path: .reports/random.xml
"""
# The table of releases with no release yet: the columns of DEC-153(2).
RELEASES = """# Releases

| Version | Name | Date | Without |
| --- | --- | --- | --- |
"""
# The cases of the clean machine, each with the message of its failure or "". A passed case of
# CALC-003 runs there, so the release checks prove CALC-003.
CLEAN_PASSED = {"test_add": "", "test_calc_003_product_of_two_numbers": ""}
CLEAN_PLAIN = {"test_add": "", "test_same": ""}  # passed cases that name no requirement
LOCAL_TEST = "test_reads_the_notes_of_the_developer"  # it passes only on the developer's machine
CLEAN_FAILED = {"test_add": "", LOCAL_TEST: "FileNotFoundError: C:/Users/developer/notes.txt"}
TWO_STEPS: dict[str, list[Step]] = {"test": TEST_STEPS, "build": [TOTAL_BUILD, PRODUCT_BUILD]}


def clean_report(cases: dict[str, str]) -> str:
    """Return the JUnit XML report of the clean machine with these cases. "" is a passed case."""
    body = ""
    for name, message in cases.items():
        failure = f"<failure message={quoteattr(message)}/>" if message else ""
        body += f'<testcase classname="tests.test_calc" name={quoteattr(name)}>{failure}</testcase>'
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n'
        f'<testsuite name="random" tests="{len(cases)}">{body}</testsuite>\n'
    )


def with_random_row(design: str) -> str:
    """Give the design with a command in the row `random`: that of `unit`, with its own reports."""
    assert NO_RANDOM in design, design
    unit = next(line for line in design.splitlines() if line.startswith("| unit |"))
    random = unit.replace("| unit |", "| random |").replace(".reports/unit.", ".reports/random.")
    return design.replace(NO_RANDOM, random + "\n")


def make_proof_run(
    tmp_path: Path,
    patch: pytest.MonkeyPatch,
    steps: dict[str, list[Step]],
    cases: dict[str, str],
    *,
    plan: str = "",
) -> Run:
    """Make a sample project of a whole run with the plan `plan` (with none, M1 and M2), the row
    `random`, `clean.yml` and an empty table of releases. Put the fakes in place with these steps,
    and let the clean machine give a report of these cases."""
    project = make_run_project(tmp_path, plan=plan)
    use_fakes(tmp_path, project, patch, steps)
    design = (project.root / "docs" / "design.md").read_text(encoding="utf-8")
    project.write("docs/design.md", with_random_row(design))
    project.write(CLEAN_WORKFLOW, CLEAN_YML)
    project.write("docs/releases.md", RELEASES)
    project.commit("The clean machine and the table of releases")
    report = tmp_path / "clean.xml"
    report.write_text(clean_report(cases), encoding="utf-8")
    patch.setenv("FAKE_GH_REMOTE", str(tmp_path / "remote.git"))
    patch.setenv("FAKE_GH_JUNIT", str(report))
    return Run(project, tmp_path / "fake")


def start_proof_run(made: Run) -> subprocess.CompletedProcess[str]:
    """Approve the spec and the design, push `main` to the local remote, and run the runner of the
    project until it ends."""
    approve(made.root, "spec")
    approve(made.root, "design")
    add_remote(made, made.logs.parent / "remote.git")
    return made.start()


def last_proofs(root: Path) -> list[dict[str, Any]]:
    """Return each record `proof` of the last run (the run of the last record `run`), in order."""
    runs = read(root, "run")
    assert runs, "the log has no record `run`"
    last = runs[-1].get("run")
    return [record for record in read(root, "proof") if record.get("run") == last]


def left_faults(root: Path) -> list[dict[str, Any]]:
    """Return each record `fault` that is left after the round: a question."""
    return [record for record in read(root, "fault") if record.get("stays") in STAYS]


@dataclass(frozen=True)
class Proved:
    """A whole run of two milestones with no fault that is left, and the output of its runner."""

    made: Run
    done: subprocess.CompletedProcess[str]

    def output(self) -> str:
        """Return the output of the runner, for the message of a failed assertion."""
        return self.done.stdout + self.done.stderr


@pytest.fixture(scope="module")
def proved_run(tmp_path_factory: pytest.TempPathFactory) -> Proved:
    """One run of M1 and M2 that pass, whose checks after the last milestone find no fault: the
    full checks pass, no hidden scenario applies, and the clean machine passes CLEAN_PASSED."""
    tmp_path = tmp_path_factory.mktemp("proved-run")
    with pytest.MonkeyPatch.context() as patch:
        made = make_proof_run(tmp_path, patch, TWO_STEPS, CLEAN_PASSED)
        return Proved(made, start_proof_run(made))


def check_no_fault_left(ran: Proved) -> None:
    """The run ended with the exit code 0, M1 and M2 passed, and no fault is left."""
    assert ran.done.returncode == 0, ran.output()
    assert ran.made.ended() == [(1, "passed"), (2, "passed")], ran.output()
    assert left_faults(ran.made.root) == [], f"{read(ran.made.root, 'fault')}\n{ran.output()}"


def test_rel_001_checks_that_pass_give_a_proof_for_each_group(proved_run: Proved) -> None:
    # DEC-152(1) and DEC-155(1): after the checks after the last milestone, the last run has one
    # record `proof` for each group. Each one names the commit of `HEAD` that the checks read (the
    # commit of the version) and the checksum of `run_report.package_checksum`. `requirements` is
    # the requirement IDs that the names of the passed cases of the group hold, sorted and joined
    # with `, `: the `unit` tests of the total and the product, no hidden scenario (no row `e2e`
    # or `ui` applies, so the group passes with no case), and the case of CALC-003 on the clean
    # machine.
    check_no_fault_left(proved_run)
    root = proved_run.made.root
    proofs = last_proofs(root)
    assert sorted(str(proof.get("name")) for proof in proofs) == sorted(GROUPS), proofs
    head = proved_run.made.project.git("rev-parse", VERSION)
    checksum = package_checksum(root)
    for proof in proofs:
        assert proof.get("commit") == head, (head, proof)
        assert proof.get("sha256") == checksum, (checksum, proof)
    found = {str(proof["name"]): proof.get("requirements") for proof in proofs}
    assert found == {
        "full checks": "CALC-001, CALC-003",
        "hidden scenarios": "",
        "release checks": "CALC-003",
    }


def test_rel_001_release_of_a_run_with_its_proofs_is_not_refused(proved_run: Proved) -> None:
    # REL-001 with DEC-152(2) and DEC-155(2): a run with no fault that is left gives the proofs of
    # its three groups for the commit of the version, and they prove CALC-001 and CALC-003. The
    # last record `run` has the event `end`, the tree has no change, and the table of releases has
    # no row. So the release finds no problem.
    check_no_fault_left(proved_run)

    problems = release_problems(proved_run.made.root, [])

    assert problems == [], f"{problems}\n{last_proofs(proved_run.made.root)}"


# --- REL-001 with a package and a hidden scenario (the review of M42) ---

SAMPLE_PACKAGE = Path(__file__).resolve().with_name("sample_package.py")
PACKAGE_FILE = "dist/app.json"  # the Report cell of the row `build` names the package (DEC-105(1))
# The app of the package with its manifest and config, and an `e2e` and a `ui` test of the project
# that pass on it. The package tool installs and starts it (config `ok`).
PACKAGE_APP = {
    "app/main.txt": "Hello from the app\n",
    "app/config.txt": "ok\n",
    "tests/e2e_main.py": 'NEEDS = "app/main.txt"\n',
    "tests/ui_main.py": 'NEEDS = "app/main.txt"\n',
}
PACKAGE_MANIFEST = "app/main.txt\napp/config.txt\n"
# The hidden scenario of CALC-001 (EX-001: the numbers 1 and 3 give 4). The row `e2e` selects it,
# and its case `test_e2e_calc_001_total` passes when the installed app has `app/total.txt` with
# `total 4`.
SCENARIO_FILE = "tests/e2e_calc_001_total.py"
SCENARIO = 'NEEDS = "app/total.txt"\nHOLDS = "total 4"\n'
# The steps of the role `test`. The session that writes the scenarios names CALC-001 and CALC-003,
# so its key is CALC-001 and it does the first step of that key: the scenario. The test session of
# M1 does the second. Each later session of that key (the comparison of a failed scenario with the
# spec, and the test session of a fix milestone) changes nothing: the scenario is right, and the
# fix milestone gets no test, so its fault is left (DEC-140(1)).
PACKAGE_STEPS: dict[str, list[Step]] = {
    "test": [
        {"changes": {SCENARIO_FILE: SCENARIO}, "when": "CALC-001"},
        *TEST_STEPS,
        {"report": "The scenario follows CALC-001 and EX-001 of the spec.", "when": "CALC-001"},
    ],
    "build": [TOTAL_BUILD, PRODUCT_BUILD],
}


def package_tool(log: Path, *arguments: str) -> str:
    """Return a command of the Tools table that runs tests/sample_package.py with no shell."""
    programs = (Path(sys.executable), SAMPLE_PACKAGE, log)
    return " ".join([*(f'"{path.as_posix()}"' for path in programs), *arguments])


def with_package(design: str, log: Path, *, tests: bool = True) -> str:
    """Give the design with the rows of the package and of its `e2e` and `ui` tests in place of
    their `not applicable` rows. The package tool logs into the folder `log`. With no `tests`, the
    rows `e2e` and `ui` stay `not applicable`, so no hidden scenario is due."""
    e2e = package_tool(log, "check", "e2e", ".reports/e2e.xml", "{folder}", "{files}")
    ui = package_tool(log, "check", "ui", ".reports/ui.xml", "{folder}", "{files}")
    rows = {
        "build": (package_tool(log, "build", "app/MANIFEST", PACKAGE_FILE), "", PACKAGE_FILE),
        "install-package": (package_tool(log, "install", PACKAGE_FILE, "{folder}"), "", ""),
        "start": (package_tool(log, "start", "{folder}"), "", ""),
        "e2e": (e2e, "tests/e2e_*.py", ".reports/e2e.xml"),
        "ui": (ui, "tests/ui_*.py", ".reports/ui.xml"),
    }
    if not tests:
        rows = {name: row for name, row in rows.items() if name not in ("e2e", "ui")}
    for name, (command, files, report) in rows.items():
        absent = f"| {name} | {NO_TOOL} |  |  |\n"
        assert absent in design, design
        design = design.replace(absent, f"| {name} | {command} | {files} | {report} |\n")
    return design


def make_package_proof_run(tmp_path: Path, patch: pytest.MonkeyPatch, total: str) -> Run:
    """Make the project of a whole run of M1 and M2 (make_proof_run, with CLEAN_PASSED) with a
    package and the hidden scenario of CALC-001. `total` is the text of `app/total.txt` in the
    package, or "" for a package with no such file, so the scenario fails on it."""
    made = make_proof_run(tmp_path, patch, PACKAGE_STEPS, CLEAN_PASSED)
    add_package(made, tmp_path / "package.log.d", total)
    return made


def add_package(made: Run, log: Path, total: str, *, tests: bool = True) -> None:
    """Commit the rows of the package (its tool logs into the folder `log`), the app, and its `e2e`
    and `ui` tests. `total` is the text of `app/total.txt` in the package, or "" for none. With no
    `tests`, the project has no row `e2e` or `ui` with a command, and no `e2e` or `ui` test."""
    project = made.project
    design = (made.root / "docs" / "design.md").read_text(encoding="utf-8")
    project.write("docs/design.md", with_package(design, log, tests=tests))
    ignored = (made.root / ".gitignore").read_text(encoding="utf-8")
    project.write(".gitignore", f"{ignored.rstrip()}\ndist/\n")
    shipped = {name: text for name, text in PACKAGE_APP.items() if tests or name.startswith("app/")}
    app = {**shipped, "app/MANIFEST": PACKAGE_MANIFEST}
    if total:
        app.update({"app/total.txt": total, "app/MANIFEST": f"{PACKAGE_MANIFEST}app/total.txt\n"})
    for name, text in app.items():
        project.write(name, text)
    project.commit("The package of the app")


def test_rel_001_proofs_have_the_checksum_of_the_package_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-152(1), DEC-155(1) and DEC-157: with a command `build`, the `sha256` of each proof is the
    # SHA-256 of the file that the Report cell of the row `build` names (`dist/app.json`), not "".
    # The package has `app/total.txt` with `total 4`, so the hidden scenario of CALC-001 passes on
    # it, the group `hidden scenarios` proves CALC-001, and no group has a fault that is left.
    made = make_package_proof_run(tmp_path, monkeypatch, "total 4\n")

    ran = Proved(made, start_proof_run(made))

    check_no_fault_left(ran)
    package = made.root / PACKAGE_FILE
    assert package.is_file(), f"the run built no package\n{ran.output()}"
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    assert package_checksum(made.root) == digest
    proofs = last_proofs(made.root)
    names = sorted(str(proof.get("name")) for proof in proofs)
    assert names == sorted(GROUPS), f"{proofs}\n{ran.output()}"
    head = made.project.git("rev-parse", VERSION)
    for proof in proofs:
        assert (proof.get("commit"), proof.get("sha256")) == (head, digest), (head, digest, proof)
    hidden = [proof.get("requirements") for proof in proofs if proof["name"] == "hidden scenarios"]
    assert hidden == ["CALC-001"], proofs


# The source of the fault that is left in each group.
LEFT_SOURCE = {
    "full checks": "security",
    "hidden scenarios": "scenarios",
    "release checks": "clean",
}


def make_left_fault_run(tmp_path: Path, patch: pytest.MonkeyPatch, group: str) -> Run:
    """Make the project of a whole run of M1 and M2 whose checks after the last milestone leave a
    fault in the group. `full checks`: the scan `security` reads `config/settings.txt` and always
    fails. `release checks`: a test fails on the clean machine. Neither fault has a module, so the
    round builds no milestone for it, and it is left (DEC-139(1) and (5), DEC-143(1)). `hidden
    scenarios`: the package has no `app/total.txt`, so the hidden scenario of CALC-001 fails on it.
    The session of the comparison leaves the scenario, and the test session of the fix milestone
    writes no test, so the fault of the source `scenarios` is left (DEC-129(4), DEC-140(1))."""
    if group == "hidden scenarios":
        return make_package_proof_run(tmp_path, patch, "")
    cases = CLEAN_FAILED if group == "release checks" else CLEAN_PASSED
    made = make_proof_run(tmp_path, patch, TWO_STEPS, cases)
    if group == "full checks":
        project = made.project
        design = (made.root / "docs" / "design.md").read_text(encoding="utf-8")
        assert NO_SECURITY in design, design
        failing = f"| security | {project.tool('exit', 'security', '1')} | config/*.txt |  |\n"
        project.write("docs/design.md", design.replace(NO_SECURITY, failing))
        project.write("config/settings.txt", "level 1\n")
        project.commit("A scan that fails")
    return made


@pytest.mark.parametrize("group", GROUPS)
def test_rel_001_group_with_a_fault_that_is_left_gives_no_proof(
    group: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-152(1) and DEC-158(2): a group with a fault that is left gets no record `proof`, and each
    # other group still gets its proof. `full checks`: the scan `security` fails after the last
    # milestone. `hidden scenarios`: the scenario of CALC-001 fails on the package, and the fix
    # milestone of the round gets no test. `release checks`: LOCAL_TEST fails on the clean machine.
    # Each fault is a record `fault` that stays: a question of the run report.
    made = make_left_fault_run(tmp_path, monkeypatch, group)

    done = start_proof_run(made)

    output = done.stdout + done.stderr
    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert "unexpected-error" not in causes, output
    assert made.ended()[:2] == [(1, "passed"), (2, "passed")], output
    left = [each for each in left_faults(made.root) if each.get("source") == LEFT_SOURCE[group]]
    assert left, f"{read(made.root, 'fault')}\n{output}"
    names = {str(proof.get("name")) for proof in last_proofs(made.root)}
    assert group not in names, last_proofs(made.root)
    assert names == set(GROUPS) - {group}, f"{last_proofs(made.root)}\n{output}"


# --- REL-001 after the round of fixes ---

# A plan of one milestone: M1, the total. So the version checks have two reviews: of M1 and of the
# version (DEC-114, DEC-115(4)).
ONE_PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M1** Total | Total | sonnet | high | no | open |

## Milestones

### M1 — Total

- **Refs:** CALC-001, EX-001
- **Module:** `src/total.py`
- **Depends on:** none
- **Build:** Add the total of two numbers.
"""
PRODUCT_ROW = (
    "| CALC-003 | When the user gives two numbers, Calc shall give their product. | Point 1 | "
    "EX-003 |\n"
)
PRODUCT_EXAMPLE = "| EX-003 | CALC-003 | The numbers 2 and 3 | 6 |\n"
LEVELS = "| CALC-001, CALC-003 | unit | None |"  # the test levels of `run_design`
ONE_LEVEL = "| CALC-001 | unit | None |"
# The code of M1: the total, but 5 for the numbers 2 and 2. The test of M1 (1 and 3 give 4) passes.
TWO_AND_TWO_CODE = (
    '"""The total."""\n\n\n'
    "def total(a: int, b: int) -> int:\n"
    '    """Give the total of the two numbers."""\n'
    "    if a == b == 2:\n"
    "        return 5\n"
    "    return a + b\n"
)
TWO_FILE = "tests/test_calc_001_two.py"
# The test of the round: it fails on TWO_AND_TWO_CODE with a wrong result.
TWO_TEST = (
    "from total import total\n\n\n"
    "def test_calc_001_total_of_two_and_two() -> None:\n"
    "    # The numbers 2 and 2 give 4.\n"
    "    assert total(2, 2) == 4\n"
)
# A valid finding of CALC-001 (REV-003), in the form of docs/design.md, section 3.4.
TWO_FINDING = (
    "FINDING: CALC-001 | src/total.py:7 | The total of 2 and 2 is 5. | Add the two numbers."
)
# The test sessions of CALC-001: of M1, then of the fix milestone of the round. The build sessions:
# of M1, then of the fix milestone. The two reviews of the version checks find the fault, and the
# review of the round finds none.
ROUND_STEPS: dict[str, list[Step]] = {
    "test": [
        {"changes": {TOTAL_FILE: TOTAL_TEST}, "when": "CALC-001"},
        {"changes": {TWO_FILE: TWO_TEST}, "when": "CALC-001"},
    ],
    "build": [{"changes": {"src/total.py": TWO_AND_TWO_CODE}}, TOTAL_BUILD],
    "review": [{"report": TWO_FINDING}, {"report": TWO_FINDING}, {"report": "Done."}],
}


def replace_parts(project: CheckProject, name: str, parts: dict[str, str]) -> None:
    """Replace each part of a file of the project with its new text. Fail if a part is not there."""
    text = (project.root / name).read_text(encoding="utf-8")
    for old, new in parts.items():
        assert old in text, old
        text = text.replace(old, new)
    project.write(name, text)


def make_round_run(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make the project of a whole run of M1 alone, whose spec has only CALC-001, with the fakes of
    ROUND_STEPS and a clean machine that passes."""
    made = make_proof_run(tmp_path, patch, ROUND_STEPS, CLEAN_PLAIN, plan=ONE_PLAN)
    replace_parts(made.project, "docs/spec.md", {PRODUCT_ROW: "", PRODUCT_EXAMPLE: ""})
    replace_parts(made.project, "docs/design.md", {LEVELS: ONE_LEVEL})
    made.project.commit("Only the total")
    return made


def check_repaired(made: Run, output: str) -> None:
    """M1 passed, a fix milestone of the round passed, the version has the repair and the test of
    the round, and no fault is left."""
    ended = made.ended()
    assert ended[:1] == [(1, "passed")], output
    assert [state for number, state in ended if number > 1 and state == "passed"], output
    assert made.in_version("src/total.py") == TOTAL_CODE, output
    assert made.in_version(TWO_FILE) == TWO_TEST, output
    assert left_faults(made.root) == [], f"{read(made.root, 'fault')}\n{output}"


def test_rel_001_round_of_fixes_gives_the_proofs_of_its_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-152(1) with DEC-139: the reviews after M1 find that 2 and 2 give 5, so the round builds
    # a fix milestone of the total: a test of 2 and 2, and the repair. The checks after the round
    # pass. So, after the round, the last proof of each group names the commit of `HEAD` after
    # the round (the commit of the version, with the repair), not the commit that the checks
    # after the last milestone read. The full checks of the round keep the names of their passed
    # cases: they prove CALC-001.
    made = make_round_run(tmp_path, monkeypatch)

    done = start_proof_run(made)

    output = done.stdout + done.stderr
    check_repaired(made, output)
    head = made.project.git("rev-parse", VERSION)
    proofs = last_proofs(made.root)
    for group in GROUPS:
        named = [proof for proof in proofs if proof.get("name") == group]
        assert named, f"no proof of the {group}: {proofs}\n{output}"
        assert named[-1].get("commit") == head, (group, head, named)
    full = [proof for proof in proofs if proof.get("name") == "full checks"]
    assert full[-1].get("requirements") == "CALC-001", full


# --- REL-001 after a round whose checks raise ---

# The runner of a project, run in this process, whose `package.update_faults` raises
# `RuntimeError` once the root has the file of the test of the round: only in the checks after the
# round (`rows_again`), never after the last milestone. No real local part of the sample raises at
# that point. Each raise adds a line to the mark. The arguments are the runner, the mark and the
# file of the test of the round.
ROUND_ERROR = """import runpy
import sys
from pathlib import Path

RUNNER, MARK, AFTER = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

from sherpa import fixes, package

ORIGINAL = package.update_faults


def update_faults(*args, **named):
    root = Path(named.get("root", args[0] if args else Path.cwd()))
    if (root / AFTER).is_file():
        with MARK.open("a", encoding="utf-8") as mark:
            mark.write("update_faults\\n")
        raise RuntimeError("The update of the package stops: the folder is gone.")
    return ORIGINAL(*args, **named)


for name, module in list(sys.modules.items()):
    if name == "sherpa" or name.startswith("sherpa."):
        for key, value in list(vars(module).items()):
            if value is ORIGINAL:
                setattr(module, key, update_faults)
runpy.run_path(str(RUNNER), run_name="__main__")
"""
# ROUND_STEPS with a first test session of CALC-001 that writes the hidden scenario of CALC-001.
ROUND_PACKAGE_STEPS: dict[str, list[Step]] = {
    **ROUND_STEPS,
    "test": [PACKAGE_STEPS["test"][0], *ROUND_STEPS["test"]],
}


def make_round_package_run(tmp_path: Path, patch: pytest.MonkeyPatch) -> Run:
    """Make the project of make_round_run with the fakes of ROUND_PACKAGE_STEPS, and the package
    and the hidden scenario of CALC-001, which passes on it (`app/total.txt` holds `total 4`)."""
    made = make_proof_run(tmp_path, patch, ROUND_PACKAGE_STEPS, CLEAN_PLAIN, plan=ONE_PLAN)
    replace_parts(made.project, "docs/spec.md", {PRODUCT_ROW: "", PRODUCT_EXAMPLE: ""})
    replace_parts(made.project, "docs/design.md", {LEVELS: ONE_LEVEL})
    made.project.commit("Only the total")
    add_package(made, tmp_path / "package.log.d", "total 4\n")
    return made


def start_with_round_error(made: Run, folder: Path) -> str:
    """Approve the spec and the design, push `main` to the local remote, and run the runner with
    ROUND_ERROR until it ends. Give its output. Fail if `update_faults` did not raise."""
    approve(made.root, "spec")
    approve(made.root, "design")
    add_remote(made, folder / "remote.git")
    driver, mark, output = folder / "round_error.py", folder / "raised.mark", folder / "out.txt"
    driver.write_text(ROUND_ERROR, encoding="utf-8")
    command = [sys.executable, str(driver), str(made.script()), str(mark), TWO_FILE]
    run_to_the_end(command, made.root, output)
    text = output.read_text("utf-8", errors="replace")
    assert mark.is_file(), f"`update_faults` did not run after the round\n{text}"
    return text


def test_rel_001_round_error_gives_no_proof(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-152(1), DEC-143(2) and DEC-158(2) and (3): the sample of the round of fixes with the
    # package and the hidden scenario of CALC-001. The round repairs the total and builds the
    # package again, and then `update_faults` raises in the checks after the round. That error is
    # a fault of no group, so no group gets a proof of the commit of `HEAD` after the round: not
    # the full checks, not the release checks, and not the hidden scenarios. The proofs of the
    # checks after the last milestone stay, with their own commit.
    made = make_round_package_run(tmp_path, monkeypatch)

    text = start_with_round_error(made, tmp_path)

    ended = made.ended()
    assert ended[:1] == [(1, "passed")], text
    assert [state for number, state in ended if number > 1 and state == "passed"], text
    assert made.in_version("src/total.py") == TOTAL_CODE, text
    head = made.project.git("rev-parse", VERSION)
    proofs = last_proofs(made.root)
    after = [proof for proof in proofs if proof.get("commit") == head]
    assert after == [], f"a group has a proof after the error of the round: {after}\n{text}"
    before = {str(proof.get("name")) for proof in proofs}
    assert {"full checks", "release checks"} <= before, f"{proofs}\n{text}"


# --- REL-001 when the writing of the hidden scenarios stops (M43) ---

# The runner of a project, run in this process, whose `scenarios.write_scenarios` raises a
# `KeyError` at once: an error that nobody expects while the runner writes the hidden scenarios
# (DEC-143(3)), so the session writes no scenario. No real local part raises there. Each raise
# adds a line to the mark. The arguments are the runner and the mark.
SCENARIO_STOP = """import runpy
import sys
from pathlib import Path

RUNNER, MARK = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(RUNNER.parent))
sys.argv = [str(RUNNER)]

from sherpa import scenarios

ORIGINAL = scenarios.write_scenarios


def write_scenarios(*args, **named):
    with MARK.open("a", encoding="utf-8") as mark:
        mark.write("write_scenarios\\n")
    raise KeyError("the session of the hidden scenarios lost its folder")


for name, module in list(sys.modules.items()):
    if name == "sherpa" or name.startswith("sherpa."):
        for key, value in list(vars(module).items()):
            if value is ORIGINAL:
                setattr(module, key, write_scenarios)
runpy.run_path(str(RUNNER), run_name="__main__")
"""


def run_scenario_stop(made: Run, folder: Path) -> str:
    """Approve the spec and the design, push `main` to the local remote, and run the runner with
    SCENARIO_STOP until it ends. Give its output, with no line of an error."""
    approve(made.root, "spec")
    approve(made.root, "design")
    add_remote(made, folder / "remote.git")
    driver, mark, output = folder / "scenario_stop.py", folder / "stopped.mark", folder / "out.txt"
    driver.write_text(SCENARIO_STOP, encoding="utf-8")
    run_to_the_end([sys.executable, str(driver), str(made.script()), str(mark)], made.root, output)
    return without_errors(output.read_text("utf-8", errors="replace"))


def start_with_scenario_stop(made: Run, folder: Path) -> str:
    """run_scenario_stop, and fail if `write_scenarios` did not raise."""
    text = run_scenario_stop(made, folder)
    mark = folder / "stopped.mark"
    assert mark.is_file(), f"the runner did not write the hidden scenarios\n{text}"
    return text


# A line of the output of the runner that names an error or is a part of a traceback.
ERROR_LINE = re.compile(r"Error\b|Exception\b|Traceback|^\s+File \"|^\s*\^+\s*$")


def without_errors(text: str) -> str:
    """Return the output of the runner with no line of an error or of a traceback.

    The driver raises `KeyError` on purpose, and the runner can print it. A failed assertion
    that holds that text reads as an error of the test, not as a wrong result (TEST-003), so the
    messages of the test get the other lines only.
    """
    return "\n".join(line for line in text.splitlines() if not ERROR_LINE.search(line))


def test_rel_001_scenario_writer_that_stops_gives_no_hidden_scenarios_proof(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The rule of the build of M43: when `start_scenarios` stops, the run has no proof of the group
    # `hidden scenarios`, after the checks and after the round. The stop gives no fault, so the
    # round and DEC-143(3) do not change, and the stop stays a record `stop`. The release then
    # refuses and names the group. The sample of make_package_proof_run with `total 4`, but the
    # writing of the scenarios stops on an error that nobody expects, so no scenario is written.
    # Its test steps have no step of a scenario: no session writes one, so the test session of M1
    # gets the first step of CALC-001.
    made = make_proof_run(tmp_path, monkeypatch, TWO_STEPS, CLEAN_PASSED)
    add_package(made, tmp_path / "package.log.d", "total 4\n")

    text = start_with_scenario_stop(made, tmp_path)

    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert causes.count("unexpected-error") == 1, f"{causes}\n{text}"
    assert made.ended()[:2] == [(1, "passed"), (2, "passed")], text
    proofs = last_proofs(made.root)
    names = {str(proof.get("name")) for proof in proofs}
    assert {"full checks", "release checks"} <= names, f"{proofs}\n{text}"
    assert "hidden scenarios" not in names, f"{proofs}\n{text}"
    problems = release_problems(made.root, [])
    assert [line for line in problems if "hidden scenarios" in line], problems


def test_rel_001_package_with_no_scenario_to_write_keeps_its_hidden_scenarios_proof(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The rule of the build of M43: a stop of `start_scenarios` takes the proof of the group
    # `hidden scenarios`, but a package with no scenario to write, and a project with no command
    # `build`, still get the proof (DEC-158(2)). The package sample of make_package_proof_run with
    # no row `e2e` and no row `ui` that has a command, so no scenario is due and no session writes
    # one (DEC-129(7)). The last run has one record `proof` for each of the three groups.
    made = make_proof_run(tmp_path, monkeypatch, TWO_STEPS, CLEAN_PASSED)
    add_package(made, tmp_path / "package.log.d", "total 4\n", tests=False)

    ran = Proved(made, start_proof_run(made))

    check_no_fault_left(ran)
    assert (made.root / PACKAGE_FILE).is_file(), f"the run built no package\n{ran.output()}"
    causes = [record.get("cause") for record in read(made.root, "stop")]
    assert "unexpected-error" not in causes, ran.output()
    names = sorted(str(proof.get("name")) for proof in last_proofs(made.root))
    assert names == sorted(GROUPS), f"{last_proofs(made.root)}\n{ran.output()}"


# An `e2e` test of the project that passes on the files of the project, and names no requirement.
E2E_FILE = "tests/e2e_start.py"
E2E_TEST = "def test_e2e_the_project_starts():\n    assert True\n"


def with_e2e_row(design: str) -> str:
    """Give the design with a command in the row `e2e`: that of `unit`, with its own reports, on
    the files `tests/e2e_*.py`. The row `build` stays `not applicable`."""
    absent = f"| e2e | {NO_TOOL} |  |  |\n"
    assert absent in design, design
    unit = next(line for line in design.splitlines() if line.startswith("| unit |"))
    e2e = unit.replace("| unit |", "| e2e |").replace(".reports/unit.", ".reports/e2e.")
    e2e = e2e.replace("| src/*.py, tests/test_*.py |", "| tests/e2e_*.py |")
    assert "| tests/e2e_*.py | .reports/e2e.xml |" in e2e, e2e
    return design.replace(absent, e2e + "\n")


def test_rel_001_scenario_writer_that_stops_with_no_build_keeps_its_hidden_scenarios_proof(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-161 with DEC-158(2) and DEC-021: a project with no command `build` still gets the proof
    # of the group `hidden scenarios`, also when the writing of the scenarios stops on an error
    # that nobody expects: with no package, the hidden scenarios do not apply. The sample of
    # make_proof_run with a row `e2e` that has a command and a Files cell, and a passing `e2e`
    # test, but with no row `build`. The runner runs through SCENARIO_STOP. The last run has a
    # proof of `hidden scenarios`, and the release does not name that group.
    made = make_proof_run(tmp_path, monkeypatch, TWO_STEPS, CLEAN_PASSED)
    design = (made.root / "docs" / "design.md").read_text(encoding="utf-8")
    assert f"| build | {NO_TOOL} |  |  |\n" in design, design
    made.project.write("docs/design.md", with_e2e_row(design))
    made.project.write(E2E_FILE, E2E_TEST)
    made.project.commit("An e2e test with no package")

    text = run_scenario_stop(made, tmp_path)

    assert made.ended()[:2] == [(1, "passed"), (2, "passed")], text
    assert package_checksum(made.root) == "", text
    proofs = last_proofs(made.root)
    names = {str(proof.get("name")) for proof in proofs}
    assert "hidden scenarios" in names, f"{proofs}\n{text}"
    problems = release_problems(made.root, [])
    assert not [line for line in problems if "hidden scenarios" in line], problems
