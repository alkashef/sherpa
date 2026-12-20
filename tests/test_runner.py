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
"""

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
from test_lanes import PRODUCT_CODE, PRODUCT_FILE, PRODUCT_TEST, TOTAL_CODE, TOTAL_FILE, TOTAL_TEST

from sherpa.documents import Milestone, approve, milestones
from sherpa.records import add, read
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
