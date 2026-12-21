"""scripts/release.py, as a new project gets it: the proofs, then the steps of a release (M24).

REL-001 (EX-075), REL-002 (EX-076) and REL-003 (EX-077), points 43 and 47, and DEC-152. The level
is `e2e`, with real git and the fake `gh` (docs/design.md, section 5.2).

A sample project is a real git repository with the shipped scripts. `main` is on a local bare
remote. The branch `version/v1` has two commits after `main`, and the package `dist/app.json` is a
file of the root that git ignores. The spec has PAY-001 to PAY-003 and NFR-001. The Tools table has
the rows `build` and `publish`: a small tool outside the project, which logs each call with the
SHA-256 of the package. Its `build` writes a new package, so a release that builds again does not
publish the package that passed.

A test writes the records of the last run into `.claude/logs/run.jsonl`, as the runner and the
dashboard do: the records `proof` of the three groups for the commit of the version (DEC-152(1)),
with the IDs that a passed test names (NFR-001, PAY-001 and PAY-003), and a human test of PAY-002
that passed on the package. Then it starts `python scripts/release.py` in the project, as a person
does, with no `SHERPA_RUN`. The release gives no milestone: the archive, the versions of the
packages and the milestones in the commit titles of the old release left it.
"""

import hashlib
import json
import re
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from helpers import ASSETS, REPO, SHIPPED, TOOLS_HEADER, Sandbox, git_path, run
from release import release_problems

from sherpa.records import add, read

SCRIPT = Path("scripts") / "release.py"
TEMPLATE = ASSETS / "docs" / "releases.md"
HEADER = "| Version | Name | Date | Without |"
VERSION_BRANCH = "version/v1"
RUN_ID = "run-1"
PACKAGE_FILE = "dist/app.json"  # the Report cell of the row `build` (DEC-105(1))
PACKAGE = b'{"app": "pay", "build": 1}\n'  # the package that passed the checks
OLDER = b'{"app": "pay", "build": 0}\n'  # a package of an earlier build
REBUILT = b'{"app": "pay", "build": 2}\n'  # a new build after the checks
GROUPS = ("full checks", "hidden scenarios", "release checks")  # DEC-152(1)
TESTED = ("NFR-001", "PAY-001", "PAY-003")  # the requirements that a passed test names
HUMAN = "PAY-002"  # the requirement that only a human test proves
STEPS = "Open the page.\nPay 10 two times.\nThe page shows 20."
START = {"event": "start", "sherpa": "unreleased", "plugin": "7.0.2", "models": "sonnet"}
END = {**START, "event": "end"}
DAY_TAG = re.compile(r"v(\d{4})\.(\d{2})\.(\d{2})(?:\.\d+)?")
MILESTONE_ARGUMENT = re.compile(r"release\.py\s+(?:M\d|M<|<)")  # the old `release.py M<n>`
Fields = dict[str, str | int | float]
SPEC = """# Spec of Pay

## 1. Version

- **Name:** {name}
- **UI design:** no

## 5. Functional requirements

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| PAY-001 | When the user pays, Pay shall record the payment. | Point 1 | EX-001 |
| PAY-002 | When the user opens the page, Pay shall show the total. | Point 1 | EX-002 |
| PAY-003 | When the user pays, Pay shall print a receipt. | Point 1 | EX-003 |

## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |
| NFR-001 | Pay shall record a payment within 1 second. | Point 2 | A test |

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | PAY-001 | A payment of 10 | It is recorded |
| EX-002 | PAY-002 | Two payments of 10 | The total is 20 |
| EX-003 | PAY-003 | A payment of 10 | A receipt of 10 |
"""
PLAN = """# Plan

The milestones of the version, in their order.

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
"""
# The tool of the rows `build` and `publish`: `tool.py LOG ACTION PACKAGE`. Each call adds one JSON
# line to LOG with the action and the SHA-256 of the package after the call. `build` writes a new
# package first. The action `fail` ends with the exit code 1.
TOOL = """import hashlib
import json
import sys
from pathlib import Path

log, action, package = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
if action == "build":
    package.write_bytes(b"rebuilt by the release\\n")
digest = hashlib.sha256(package.read_bytes()).hexdigest() if package.is_file() else ""
with log.open("a", encoding="utf-8") as file:
    file.write(json.dumps({"action": action, "sha256": digest}) + "\\n")
sys.exit(1 if action == "fail" else 0)
"""


def sha256_of(data: bytes) -> str:
    """Return the checksum of a package: 64 lower-case hexadecimal digits."""
    return hashlib.sha256(data).hexdigest()


@dataclass
class Project:
    """A sample project on the branch of its version, the log of its tool, and the patch."""

    sandbox: Sandbox
    log: Path  # the calls of the rows `build` and `publish`, outside the project
    patch: pytest.MonkeyPatch

    @property
    def root(self) -> Path:
        """Return the root of the project."""
        return self.sandbox.folder

    def git(self, *args: str) -> str:
        """Run git in the project and return its output. Fail the test if git fails."""
        return self.sandbox.git(*args)

    def version(self, branch: str = VERSION_BRANCH) -> str:
        """Return the commit of the branch of the version: the last files."""
        return self.git("rev-parse", branch)

    def release(self, *args: str) -> tuple[int, str]:
        """Run `python scripts/release.py` in the project, and give its exit code and output."""
        script = self.root / SCRIPT
        assert script.is_file(), "the project has no scripts/release.py"
        done = run([sys.executable, str(script), *args], self.root, self.sandbox.env)
        return done.returncode, done.stdout + done.stderr

    def calls(self) -> list[dict[str, str]]:
        """Return each call of the tool of the rows `build` and `publish`, in order."""
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text("utf-8").splitlines()]

    def put(self, run_id: str, kind: str, **fields: str | int | float) -> None:
        """Add one record to the log of the project, as the run `run_id` writes it."""
        self.patch.setenv("SHERPA_RUN", run_id)
        add(self.root, kind, **fields)
        self.patch.delenv("SHERPA_RUN")

    def commit(self, name: str, text: str, message: str) -> str:
        """Write one file of the project, commit all the files, and give the commit."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-m", message)
        return self.git("rev-parse", "HEAD")

    def redesign(self, *, build: bool = True, publish: str = "publish") -> None:
        """Commit a design whose Tools table has the rows of `tools_design`, on the branch."""
        text = tools_design(self.root.parent / "tool.py", self.log, build=build, publish=publish)
        self.commit("docs/design.md", text, "Change the tools")


def tools_design(tool: Path, log: Path, *, build: bool = True, publish: str = "publish") -> str:
    """Give a design whose Tools table has the rows `build` and `publish` of the tool.

    With `build` false, the table has no row `build`. `publish` is the action of the row `publish`.
    """
    programs = (Path(sys.executable), tool, log)
    command = " ".join(f'"{path.as_posix()}"' for path in programs)
    rows = f"| build | {command} build {PACKAGE_FILE} | | {PACKAGE_FILE} |\n" if build else ""
    rows += f"| publish | {command} {publish} {PACKAGE_FILE} | | |\n"
    return f"# Design of Pay\n\n## 2. Architecture\n\n### 2.6 Tools\n\n{TOOLS_HEADER}{rows}\n"


def write_files(sandbox: Sandbox) -> Path:
    """Write the scripts, the documents and the tool of the sample. Give the log of the tool."""
    root, outside = sandbox.folder, sandbox.folder.parent
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(SHIPPED, root / "scripts", ignore=ignore)
    tool, log = outside / "tool.py", outside / "tool.jsonl"
    tool.write_text(TOOL, encoding="utf-8")
    texts = {
        ".gitignore": ".claude/logs/\ndist/\n__pycache__/\n",
        "docs/spec.md": SPEC.format(name="v1"),
        "docs/design.md": tools_design(tool, log),
        "docs/plan.md": PLAN,
        "docs/releases.md": TEMPLATE.read_text(encoding="utf-8"),
    }
    for name, text in texts.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return log


@pytest.fixture
def project(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A project whose `main` is on the remote, and whose version has two commits and a package.

    The log of the run is empty: each test writes the records that it needs.
    """
    made = Project(sandbox, write_files(sandbox), monkeypatch)
    made.git("init", "-b", "main")
    made.git("remote", "add", "origin", str(sandbox.remote))
    made.git("add", "-A")
    made.git("commit", "-m", "Start")
    made.git("push", "-u", "origin", "main")
    made.git("switch", "-c", VERSION_BRANCH)
    made.commit("src/pay.py", "PAYMENTS = []\n", "Record a payment")
    made.commit("src/total.py", "TOTAL = 0\n", "Show the total")
    (made.root / "dist").mkdir()
    (made.root / PACKAGE_FILE).write_bytes(PACKAGE)
    return made


def proofs(project: Project, missing: str, checksum: str, branch: str) -> list[Fields]:
    """Give the records `proof` of the last run, with no proof of `missing`.

    `missing` is a group, or an ID that no passed test names. The hidden scenarios that are
    missing ran before the last commit (EX-075).
    """
    head = project.version(branch)
    tested = ", ".join(each for each in TESTED if each != missing)
    made: list[Fields] = [
        {"name": name, "commit": head, "sha256": checksum, "requirements": tested}
        for name in GROUPS
        if name != missing
    ]
    if missing == "hidden scenarios":
        before = project.git("rev-parse", f"{branch}~1")
        made.append({**made[0], "name": missing, "commit": before})
    return made


def prove(
    project: Project,
    missing: str = "",
    *,
    run_id: str = RUN_ID,
    package: bytes = PACKAGE,
    branch: str = VERSION_BRANCH,
    extra: Sequence[tuple[str, Fields]] = (),
    checksum: str | None = None,
    human: bool = True,
    ended: bool = True,
) -> None:
    """Write the records of a run that ended with each proof of the release but `missing`.

    `missing` can also be `checksum` (a new build after the checks) or PAY-002 (the human test
    passed on an older package). `extra` are more records of the run. `checksum` is the `sha256`
    of the proofs and of the answer: `""` with no command `build`, else the SHA-256 of `package`.
    With `human` false, the run has no human test of PAY-002. With `ended` false, the run has no
    record `run` with the event `end`.
    """
    checksum = sha256_of(package) if checksum is None else checksum
    (project.root / PACKAGE_FILE).write_bytes(package)
    project.put(run_id, "run", **START)
    for fields in proofs(project, missing, checksum, branch):
        project.put(run_id, "proof", **fields)
    if human:
        project.put(run_id, "human", requirement=HUMAN, state="open", steps=STEPS, sha256="")
    for kind, fields in extra:
        project.put(run_id, kind, **fields)
    if ended:
        project.put(run_id, "run", **END)
    if human:
        tested = sha256_of(OLDER) if missing == HUMAN else checksum
        project.put(run_id, "human", requirement=HUMAN, state="passed", steps=STEPS, sha256=tested)
    if missing == "checksum":
        (project.root / PACKAGE_FILE).write_bytes(REBUILT)


def remote_git(project: Project, *args: str) -> str:
    """Run git on the bare remote and return its output. Fail the test if git fails."""
    command = [git_path(), "--git-dir", str(project.sandbox.remote), *args]
    done = run(command, env=project.sandbox.env)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def remote_tags(project: Project) -> list[str]:
    """Return the tags of the remote."""
    return remote_git(project, "tag", "--list").split()


def is_in(project: Project, commit: str, target: str) -> bool:
    """Tell if the commit is the target or a commit before it, in the git of the project."""
    command = [git_path(), "merge-base", "--is-ancestor", commit, target]
    return run(command, project.root, project.sandbox.env).returncode == 0


def table_rows(text: str) -> list[dict[str, str]]:
    """Return each row of the first table of a Markdown text, by the name of its column."""
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    assert len(lines) >= 2, f"the text has no table:\n{text}"
    cells = [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]
    return [dict(zip(cells[0], row, strict=True)) for row in cells[2:]]


def released_rows(project: Project) -> list[dict[str, str]]:
    """Return the rows of docs/releases.md in `main` of the remote."""
    return table_rows(remote_git(project, "show", "main:docs/releases.md"))


def state(project: Project) -> tuple[str, ...]:
    """Return what a release changes: the branches, the tags, the remote, the tree, the records."""
    return (
        project.git("rev-parse", "--abbrev-ref", "HEAD"),
        project.git("rev-parse", "main"),
        project.git("tag", "--list"),
        project.sandbox.remote_head(),
        remote_git(project, "tag", "--list"),
        project.git("status", "--porcelain"),
        str(read(project.root, "published")),
    )


def check_refused(project: Project, args: Sequence[str] = (), code: int = 1) -> str:
    """Start the release, which must end with the code, and change nothing. Give its output."""
    before = state(project)
    ended, output = project.release(*args)
    assert ended == code, output
    assert state(project) == before, output
    assert project.calls() == [], "the release ran the command `build` or `publish`"
    return output


def check_released(project: Project, days: set[date], branch: str = VERSION_BRANCH) -> str:
    """The remote has the release of the version on one of the days: give its tag.

    `main` of the remote holds the commit of the version. docs/releases.md of `main` has one row
    with the name of the version and the day, and the remote has the tag of its Version, which
    names a commit of `main` that holds the version.
    """
    main, version = project.sandbox.remote_head(), project.version(branch)
    assert main == project.git("rev-parse", "main"), "the push did not send `main`"
    assert is_in(project, version, main), "`main` of the remote does not hold the version"
    name = branch.removeprefix("version/")
    rows = [row for row in released_rows(project) if row.get("Name") == name]
    assert len(rows) == 1, released_rows(project)
    assert rows[0].get("Date") in {f"{day:%Y-%m-%d}" for day in days}, rows
    tag = f"v{rows[0].get('Version')}"
    assert tag in remote_tags(project), (tag, remote_tags(project))
    match = DAY_TAG.fullmatch(tag)
    assert match is not None, tag
    assert date(*(int(part) for part in match.groups()[:3])) in days, tag
    assert is_in(project, version, tag), "the tag does not hold the version"
    assert is_in(project, tag, main), "the tag names no commit of `main`"
    return tag


def published(project: Project) -> list[str]:
    """Return the checksum of each call of `publish`, in order."""
    return [call["sha256"] for call in project.calls() if call["action"] == "publish"]


# --- REL-001: no release with no proof ------------------------------------------------------------


@pytest.mark.parametrize("missing", [*GROUPS, "checksum", "PAY-001", HUMAN])
def test_rel_001_release_refuses_each_missing_proof(project: Project, missing: str) -> None:
    # Point 43 and DEC-152(2): one case for each proof of the release. The full checks and the
    # release checks have no record `proof`. The hidden scenarios ran before the last commit
    # (EX-075). The package was built again after the checks, so its checksum is not the one that
    # passed. No passed test names PAY-001. The human test of PAY-002 passed on an older package.
    # The list has one line, which names the missing proof, and the release changes nothing.
    prove(project, missing)

    problems = release_problems(project.root, ())

    assert len(problems) == 1, problems
    assert missing.lower() in problems[0].lower(), problems
    output = check_refused(project)
    assert problems[0] in output, output


def test_rel_001_human_test_of_an_older_run_does_not_prove_new_files(project: Project) -> None:
    # Point 43 and DEC-152(2), with no command `build`: each answer has the checksum `""`. The
    # human test of PAY-002 passed in the first run. Then the version gets a new commit, and the
    # last run proves it with no human test of PAY-002. The answer of the older run is for other
    # files, so it does not prove PAY-002: the list has one line, which names PAY-002.
    project.redesign(build=False)
    prove(project, checksum="")
    assert release_problems(project.root, ()) == []
    project.commit("src/total.py", "TOTAL = 1\n", "Change the total")
    prove(project, run_id="run-2", checksum="", human=False)

    problems = release_problems(project.root, ())

    assert len(problems) == 1, problems
    assert HUMAN in problems[0], problems
    assert problems[0] in check_refused(project)


def test_rel_001_proofs_of_a_run_that_did_not_end_count_not(project: Project) -> None:
    # DEC-152(2): a proof counts only when its run has a record `run` with the event `end`.
    prove(project, ended=False)

    problems = release_problems(project.root, ())

    for group in GROUPS:
        assert any(group in line.lower() for line in problems), (group, problems)
    check_refused(project)


CAUSE_LIST = """# Unapproved ideas

## Causes from the runs

- usage-limit (count 1): run-1, record 3. The usage limit ended a build session. Change: none yet.
"""


def test_rel_001_proofs_count_below_a_commit_of_the_cause_list_alone(project: Project) -> None:
    # DEC-165(8): the run review commits the cause list after the proofs of the commit of the
    # version. A later commit that changes only docs/unapproved-ideas.md keeps the proofs; a
    # commit that changes another file ends them.
    prove(project)
    project.commit("docs/unapproved-ideas.md", CAUSE_LIST, f"Run review of {RUN_ID}")

    assert release_problems(project.root, ()) == []

    project.commit("src/total.py", "TOTAL = 1\n", "Change the total")
    problems = release_problems(project.root, ())

    for group in GROUPS:
        assert any(group in line.lower() for line in problems), (group, problems)
    check_refused(project)


def test_rel_001_proofs_of_an_older_run_count_not(project: Project) -> None:
    # DEC-152(2): a proof counts only when it is a record of the last run. The first run proved
    # the version, and a later run ended with no proof.
    prove(project)
    project.put("run-2", "run", **START)
    project.put("run-2", "run", **END)

    problems = release_problems(project.root, ())

    for group in GROUPS:
        assert any(group in line.lower() for line in problems), (group, problems)
    check_refused(project)


def test_rel_001_without_an_id_that_the_spec_has_not_refuses(project: Project) -> None:
    # DEC-152(2): an ID of `--without` that is not a requirement of the spec gives a line.
    prove(project)

    problems = release_problems(project.root, ("PAY-009",))

    assert len(problems) == 1, problems
    assert "PAY-009" in problems[0], problems
    assert "PAY-009" in check_refused(project, ["--without", "PAY-009"])


def test_rel_001_review_findings_do_not_refuse_a_release(project: Project) -> None:
    # Point 43: the reviews, the use of the software and the mutation score give evidence, not a
    # proof. A finding of a review and of the use that stays, its decision and a mutant that
    # survived refuse nothing.
    finding: Fields = {
        "fault": "quality",
        "text": "The total repeats the loop of the payments.",
        "requirement": "",
        "module": "src/total.py",
        "stays": True,
    }
    extra: list[tuple[str, Fields]] = [
        ("fault", {**finding, "source": "review"}),
        ("fault", {**finding, "source": "use"}),
        ("decision", {"milestone": 0, "decision": "keep it", "reason": "r", "cost": "c"}),
        ("mutant", {"file": "src/total.py", "line": 1, "state": "survived"}),
    ]
    prove(project, extra=extra)

    assert release_problems(project.root, ()) == []
    code, output = project.release()
    assert code == 0, output
    assert published(project) == [sha256_of(PACKAGE)]


def test_rel_001_change_that_is_not_committed_refuses_the_release(project: Project) -> None:
    # DEC-152(2): the proofs are for the committed files of the version. A file that is not
    # committed is not in the last files, so the release refuses it, with its path.
    prove(project)
    (project.root / "notes.txt").write_text("not committed\n", encoding="utf-8")

    problems = release_problems(project.root, ())

    assert len(problems) == 1, problems
    assert "notes.txt" in problems[0], problems
    check_refused(project)


@pytest.mark.parametrize("spec", ["# Spec\n", SPEC.format(name="<name>")])
def test_a_spec_that_names_no_version_stops_the_release(project: Project, spec: str) -> None:
    # DEC-152(2): the name of the version gives its branch. A spec with no name has no version.
    project.commit("docs/spec.md", spec, "No version name")
    prove(project)

    check_refused(project)


def test_a_missing_releases_file_or_table_stops_the_release(project: Project) -> None:
    # DEC-152(2): the row of the release needs the table of docs/releases.md.
    project.commit("docs/releases.md", "# Releases\n", "Remove the table")
    prove(project)
    assert "releases.md" in check_refused(project)
    project.git("rm", "docs/releases.md")
    project.git("commit", "-m", "Remove the releases file")
    prove(project, run_id="run-2")
    assert "releases.md" in check_refused(project)


@pytest.mark.parametrize("args", [["M2"], ["--without"]])
def test_a_milestone_argument_is_a_usage_error(project: Project, args: list[str]) -> None:
    # The plan of M24: the command is `python scripts/release.py [--without ID ...]`, with no
    # milestone.
    prove(project)
    check_refused(project, args, code=2)


# --- REL-002: a release without a requirement -----------------------------------------------------


def test_rel_002_without_records_the_id_in_the_row(project: Project) -> None:
    # EX-076: no test or human test proves PAY-003, so the release refuses. With `--without
    # PAY-003` it releases, the row of the release has PAY-003 in the cell Without, and the
    # requirement stays in the spec.
    prove(project, "PAY-003")
    assert "PAY-003" in check_refused(project)

    code, output = project.release("--without", "PAY-003")

    assert code == 0, output
    rows = released_rows(project)
    assert [row.get("Without") for row in rows] == ["PAY-003"], rows
    assert "| PAY-003 |" in remote_git(project, "show", "main:docs/spec.md")


def test_rel_002_template_has_the_column_without_and_names_the_command() -> None:
    # The plan of M24: the template names the command with no milestone, and the row of a release
    # has the cell Without (DEC-152(4)).
    text = TEMPLATE.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "# Releases"
    assert lines[-2:] == [HEADER, "| --- | --- | --- | --- |"]
    assert "python scripts/release.py" in text
    assert "--without" in text
    assert MILESTONE_ARGUMENT.search(text) is None, text


SKILLS = (  # the skill /sherpa of a project, and the skill that starts a project
    ASSETS / ".claude" / "skills" / "sherpa" / "SKILL.md",
    REPO / "skills" / "project-init" / "SKILL.md",
)


@pytest.mark.parametrize("path", SKILLS)
def test_rel_002_skills_name_the_command_with_no_milestone(path: Path) -> None:
    # The plan of M24: the skill /sherpa of a project and the skill that starts a project name the
    # command `python scripts/release.py [--without ID ...]`, with no milestone.
    assert path.is_file(), path
    text = path.read_text(encoding="utf-8")
    assert "scripts/release.py" in text
    assert "--without" in text
    assert MILESTONE_ARGUMENT.search(text) is None, MILESTONE_ARGUMENT.search(text)


# --- REL-003: the steps of the release ------------------------------------------------------------


def test_rel_003_release_publishes_the_package_that_passed(project: Project) -> None:
    # Point 43 and DEC-152(4): with each proof, the release publishes the package that passed, and
    # does not build it again. It merges the version into `main`, tags it with the date, pushes
    # it, and adds the row of the release, with `none` in the cell Without.
    prove(project)
    days = {date.today()}

    code, output = project.release()

    days.add(date.today())
    assert code == 0, output
    assert [call["action"] for call in project.calls()] == ["publish"]
    assert published(project) == [sha256_of(PACKAGE)]
    assert [record["sha256"] for record in read(project.root, "published")] == published(project)
    check_released(project, days)
    assert len(remote_tags(project)) == 1, remote_tags(project)
    assert [row.get("Without") for row in released_rows(project)] == ["none"]


def fail_the_push(project: Project) -> None:
    """Start the release with a remote that does not exist: it publishes, and its push fails.

    The remote gets no commit and no tag.
    """
    start = project.sandbox.remote_head()
    project.git("remote", "set-url", "origin", str(project.root.parent / "no-remote.git"))
    code, output = project.release()
    assert code == 1, output
    assert published(project) == [sha256_of(PACKAGE)], output
    assert (project.sandbox.remote_head(), remote_tags(project)) == (start, [])


def test_rel_003_second_call_after_a_failed_push_does_not_publish_again(project: Project) -> None:
    # EX-077: the push fails, and the human starts the command again. The first call published
    # the package. The second call finds each step that is done, does the push, and publishes
    # nothing: the package is published one time, with one tag and one row.
    prove(project)
    days = {date.today()}
    fail_the_push(project)

    project.git("remote", "set-url", "origin", str(project.sandbox.remote))
    code, output = project.release()

    days.add(date.today())
    assert code == 0, output
    assert published(project) == [sha256_of(PACKAGE)]
    check_released(project, days)
    assert len(released_rows(project)) == 1, released_rows(project)
    assert len(remote_tags(project)) == 1, remote_tags(project)


def test_rel_003_second_release_of_a_version_is_refused(project: Project) -> None:
    # Point 43: one release ends one version. A new commit of the released version, with its
    # proofs, gets no second release: no publish, no tag and no push.
    prove(project)
    code, output = project.release()
    assert code == 0, output
    project.git("switch", VERSION_BRANCH)
    project.commit("src/fix.py", "FIXED = True\n", "Fix the total")
    prove(project, run_id="run-2", package=REBUILT)
    before = (published(project), remote_tags(project), project.sandbox.remote_head())

    code, output = project.release()

    assert code == 1, output
    assert (published(project), remote_tags(project), project.sandbox.remote_head()) == before


def test_rel_003_second_release_on_the_same_day_gets_2(project: Project) -> None:
    # DEC-152(4): the version is the date. The release of the next version on the same day gets
    # `.2`, and each version has its own row.
    prove(project)
    days = {date.today()}
    assert project.release()[0] == 0
    project.git("switch", "-c", "version/v2", "main")
    project.commit("docs/spec.md", SPEC.format(name="v2"), "Version v2")
    prove(project, run_id="run-2", package=REBUILT, branch="version/v2")

    code, output = project.release()

    days.add(date.today())
    assert code == 0, output
    first, second = check_released(project, days), check_released(project, days, "version/v2")
    assert second == f"{first}.2" or second[:11] != first[:11], (first, second)
    assert published(project) == [sha256_of(PACKAGE), sha256_of(REBUILT)]


def release_with_no_build(project: Project) -> None:
    """Remove the row `build`, prove v1 with the checksum `""`, and release it: one publish."""
    project.redesign(build=False)
    prove(project, checksum="")
    code, output = project.release()
    assert code == 0, output
    assert [call["action"] for call in project.calls()] == ["publish"]


def test_rel_003_with_no_command_build_each_version_is_published(project: Project) -> None:
    # Point 43 and DEC-152(4), with no command `build`: each version has the checksum `""`, so the
    # checksum alone does not tell that the package of v2 is published. The release of v1 publishes
    # it one time. The push of v2 fails, and the human starts the command again: v2 is published
    # one time too, and the second call publishes nothing.
    days = {date.today()}
    release_with_no_build(project)
    project.git("switch", "-c", "version/v2", "main")
    project.commit("docs/spec.md", SPEC.format(name="v2"), "Version v2")
    prove(project, run_id="run-2", branch="version/v2", checksum="")
    project.git("remote", "set-url", "origin", str(project.root.parent / "no-remote.git"))
    code, output = project.release()
    assert code == 1, output
    assert [call["action"] for call in project.calls()] == ["publish", "publish"], output

    project.git("remote", "set-url", "origin", str(project.sandbox.remote))
    code, output = project.release()

    days.add(date.today())
    assert code == 0, output
    assert [call["action"] for call in project.calls()] == ["publish", "publish"], output
    check_released(project, days, "version/v2")


def test_rel_003_failed_publish_stops_before_the_merge(project: Project) -> None:
    # DEC-152(4): a step that fails ends with the exit code 1 and does no later step. The command
    # of the row `publish` fails: no record `published`, no merge, no tag and no push.
    project.redesign(publish="fail")
    prove(project)
    main, remote = project.git("rev-parse", "main"), project.sandbox.remote_head()

    code, output = project.release()

    assert code == 1, output
    assert [call["action"] for call in project.calls()] == ["fail"], output
    assert read(project.root, "published") == [], output
    assert project.git("rev-parse", "main") == main, output
    assert not is_in(project, project.version(), "main"), output
    assert project.git("tag", "--list") == "", output
    assert (project.sandbox.remote_head(), remote_tags(project)) == (remote, []), output
