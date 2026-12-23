"""init_project.py end to end, against a fake gh and a local bare repository as the remote.

INIT-002 (M6): the installer makes the git repository and the GitHub repository, and no
environment (point 17, DEC-001).

ADOPT-002 and ADOPT-003 (M45): the start in a repository that has commits and no Sherpa
(DEC-170 to DEC-173). M50: a section that both have gets the lines of Sherpa, and a later line of
Sherpa that overrides an attribute of the repository is a question.
"""

import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import project_files
import pytest
from helpers import ASSETS, Sandbox, make_sandbox, without_error

ENVIRONMENT_MARKS = ("pyvenv.cfg", "conda-meta", "node_modules")

# The start in an existing repository (M45). The parts of Sherpa that a test expects come from a new
# project that the same script makes with the same name and the same options.
SETTINGS = ".claude/settings.json"
CONFIG = "config/sherpa.json"
LOCAL = ("--no-github", "--purpose", "Counts sheep")
CODE = {"add.py": "import sys\n\nprint(int(sys.argv[1]) + int(sys.argv[2]))\n"}
FORCE_PUSH = "Bash(git push --force *)"  # the rule of EX-089
SWITCH = "Bash(git switch main)"  # a rule of the list `allow` of Sherpa
OWN_SPEC = "# The flock\n\nEach sheep counts one time.\n"
OWN_RULE = "Push with force when the branch is yours."
OWN_CLAUDE_MD = f"# Rules of the flock\n\n{OWN_RULE}\n\nCount each sheep one time.\n"
# Two small files of Sherpa for a merge in the process of the test. Each has a section Security.
SMALL_SHERPA = {
    "CLAUDE.md": "# demo\n\n## Security\n\nKeep each secret out of git.\n\n## Testing\n\nRun it.\n",
    "README.md": "# demo\n\n## Security\n\nTell the owner.\n\n## Start\n\nRun `python add.py`.\n",
}
FIRST_WORDS = "This rule of the project comes before the rule of Sherpa"  # DEC-172


def existing_repository(sandbox: Sandbox, files: dict[str, str], branch: str = "main") -> None:
    """Make the folder a repository with one commit: a script and these files, with no Sherpa."""
    sandbox.git("init", "-b", branch)
    for name, text in (CODE | files).items():
        path = sandbox.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", "The code")


def new_project(tmp_path: Path) -> Path:
    """Make a new project in another sandbox, and return its folder: the parts of Sherpa."""
    root = tmp_path / "new"
    root.mkdir()
    fresh = make_sandbox(root)
    result = fresh.init(*LOCAL)
    assert result.returncode == 0, result.stderr
    return fresh.folder


def started(sandbox: Sandbox, *answers: str) -> None:
    """Start Sherpa in the repository, and check that it ends well and commits each change."""
    result = sandbox.init(*LOCAL, *answers)
    assert result.returncode == 0, result.stdout + result.stderr
    assert sandbox.git("status", "--porcelain") == ""


def state(sandbox: Sandbox) -> dict[str, bytes]:
    """Return the bytes of each file outside .git, the settings of git, and each ref."""
    root = sandbox.folder
    files = [p for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts]
    found = {p.relative_to(root).as_posix(): p.read_bytes() for p in files}
    found[".git/config"] = (root / ".git" / "config").read_bytes()
    found["refs"] = sandbox.git("for-each-ref").encode()
    return found


def conflicts(result: subprocess.CompletedProcess[str]) -> list[tuple[str, str, str]]:
    """Return the path, the line and the rule of each line `CONFLICT:` of the output."""
    found = []
    for text in result.stdout.splitlines():
        if text.startswith("CONFLICT: "):
            path, line, rule = text.removeprefix("CONFLICT: ").split(" | ", 2)
            found.append((path.strip(), line.strip(), rule.strip()))
    return found


def asked(sandbox: Sandbox, *answers: str) -> list[tuple[str, str, str]]:
    """Start Sherpa, check that it asks and changes nothing, and return the conflicts."""
    before = state(sandbox)
    result = sandbox.init(*LOCAL, *answers)
    assert result.returncode == 3, result.stdout + result.stderr
    assert state(sandbox) == before
    return conflicts(result)


def lines_of(path: Path) -> list[str]:
    """Return the lines of a text file that are not blank."""
    assert path.is_file(), path
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def json_of(path: Path) -> dict[str, Any]:
    """Return the object of a JSON file."""
    assert path.is_file(), path
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return value


def sections_of(text: str) -> dict[str, str]:
    """Return the heading of each `## ` section of a Markdown text with the text of the section."""
    parts = re.split(r"(?m)^(?=## )", text)[1:]
    return {part.splitlines()[0]: part.strip() for part in parts}


def missing_lines(shipped: str, merged: str) -> list[str]:
    """Return the lines of a section of Sherpa that the merged section does not have."""
    present = merged.splitlines()
    return [line for line in shipped.splitlines() if line.strip() and line not in present]


def merge_of(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch, sherpa: dict[str, str]
) -> project_files.Merge:
    """Merge these files of Sherpa into the repository with no answer, and write nothing.

    The merge runs in the process of the test, so the coverage has its lines and TEST-003 can
    change them. A script that a test starts gives the coverage no line.
    """
    for name in ("PATH", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        monkeypatch.setenv(name, sandbox.env[name])
    parts = {name: text.encode("utf-8") for name, text in sherpa.items()}
    before = state(sandbox)
    merge = without_error(
        lambda: project_files.merge_files(sandbox.folder, parts, (), ()), "merge_files"
    )
    assert state(sandbox) == before
    return merge


def check_markdown(own: str, sherpa: str, merged: str) -> None:
    """Check that the text of the repository stays, and that each section of Sherpa is there."""
    assert merged.startswith(own.rstrip())
    mine, shipped, found = sections_of(own), sections_of(sherpa), sections_of(merged)
    headings = [line for line in merged.splitlines() if line.startswith("## ")]
    assert sorted(headings) == sorted(set(shipped) | set(mine))  # each heading one time
    for heading, section in shipped.items():
        if heading in mine:
            assert found[heading].startswith(mine[heading]), heading
            assert missing_lines(section, found[heading]) == [], heading
        else:
            assert found[heading] == section, heading


def attribute(sandbox: Sandbox, name: str, path: str) -> str:
    """Return the value that git gives an attribute of a path in the repository."""
    return sandbox.git("check-attr", name, "--", path).rsplit(": ", 1)[1]


def settings_with(kind: str, rule: str) -> dict[str, str]:
    """Return the `.claude/settings.json` of a repository with one rule in the list `kind`."""
    return {SETTINGS: json.dumps({"permissions": {kind: [rule]}}, indent=2) + "\n"}


@pytest.mark.parametrize("text", ["build/\n", "build/", "build/\r\n"], ids=["lf", "no-end", "crlf"])
def test_adopt_002_ex_088_gitignore_keeps_its_line(
    sandbox: Sandbox, tmp_path: Path, text: str
) -> None:
    """EX-088: `.gitignore` still has `build/`, and also has the lines of Sherpa."""
    existing_repository(sandbox, {".gitignore": text})
    started(sandbox)
    merged = lines_of(sandbox.folder / ".gitignore")
    assert merged[0] == "build/"
    shipped = lines_of(new_project(tmp_path) / ".gitignore")
    assert shipped
    assert [line for line in shipped if line not in merged] == []


def test_adopt_002_line_that_both_have_is_there_one_time(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {".gitignore": "dashboard.html\nbuild/\n"})
    started(sandbox)
    merged = lines_of(sandbox.folder / ".gitignore")
    assert merged[:2] == ["dashboard.html", "build/"]
    assert merged.count("dashboard.html") == 1
    assert ".claude/dashboard.json" in merged


def test_adopt_002_gitattributes_keeps_its_line(sandbox: Sandbox, tmp_path: Path) -> None:
    existing_repository(sandbox, {".gitattributes": "*.sheep binary\n"})
    started(sandbox)
    merged = lines_of(sandbox.folder / ".gitattributes")
    assert merged[0] == "*.sheep binary"
    shipped = lines_of(new_project(tmp_path) / ".gitattributes")
    assert shipped
    assert [line for line in shipped if line not in merged] == []


def test_adopt_002_markdown_keeps_its_text_and_gets_the_sections(
    sandbox: Sandbox, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `## Security` is also a section of the CLAUDE.md of Sherpa: the text of the repository stays,
    # and the lines of Sherpa come after it.
    own = {
        "CLAUDE.md": "# Rules of the flock\n\n## Security\n\nKeep the gate closed.\n",
        "README.md": "# The flock\n\nThe sheep of the north.\n",
    }
    existing_repository(sandbox, own)
    merge = merge_of(sandbox, monkeypatch, SMALL_SHERPA)
    assert merge.conflicts == ()
    assert set(merge.files) == set(own)
    for name, text in own.items():
        check_markdown(text, SMALL_SHERPA[name], merge.files[name].decode("utf-8"))
    started(sandbox)
    fresh = new_project(tmp_path)
    for name, text in own.items():
        merged = (sandbox.folder / name).read_text(encoding="utf-8")
        check_markdown(text, (fresh / name).read_text(encoding="utf-8"), merged)


def test_adopt_002_each_section_that_both_have_gets_the_lines_of_sherpa(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    # The repository has each heading of the CLAUDE.md of Sherpa, with one line of its own.
    shipped = sections_of((new_project(tmp_path) / "CLAUDE.md").read_text(encoding="utf-8"))
    assert "## Testing" in shipped
    mine = {heading: f"{heading}\n\nThe flock has rule {n}." for n, heading in enumerate(shipped)}
    own = "# Rules of the flock\n\n" + "\n\n".join(mine.values()) + "\n"
    existing_repository(sandbox, {"CLAUDE.md": own})
    started(sandbox)
    merged = (sandbox.folder / "CLAUDE.md").read_text(encoding="utf-8")
    found = sections_of(merged)
    headings = [line for line in merged.splitlines() if line.startswith("## ")]
    assert headings == list(shipped)  # each heading one time, in the order of the repository
    for heading, section in shipped.items():
        assert found[heading].startswith(mine[heading]), heading
        assert missing_lines(section, found[heading]) == [], heading


def test_adopt_002_lines_of_sherpa_go_to_the_end_of_the_section_that_both_have(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    # The section Testing of the repository has a line of its own and one line of Sherpa.
    shipped = sections_of((new_project(tmp_path) / "CLAUDE.md").read_text(encoding="utf-8"))
    both = next(line for line in shipped["## Testing"].splitlines()[1:] if line.strip())
    testing = f"## Testing\n\nRun `python add.py 1 2`.\n\n{both}"
    flock = "## Flock\n\nCount each sheep one time."
    existing_repository(sandbox, {"CLAUDE.md": f"# Rules\n\n{testing}\n\n{flock}\n"})
    started(sandbox)
    merged = (sandbox.folder / "CLAUDE.md").read_text(encoding="utf-8")
    found = sections_of(merged)
    assert found["## Testing"].startswith(testing)
    assert missing_lines(shipped["## Testing"], found["## Testing"]) == []
    assert found["## Testing"].splitlines().count(both) == 1
    # The next section of the repository comes after them, with no change.
    assert list(found)[:2] == ["## Testing", "## Flock"]
    assert found["## Flock"] == flock
    assert merged.splitlines().count("## Testing") == 1


def test_adopt_002_settings_keep_each_rule_and_get_those_of_sherpa(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    stop = [{"hooks": [{"type": "command", "command": "python add.py 1 2"}]}]
    own = {
        "model": "opus",
        "permissions": {"allow": ["Bash(make *)", SWITCH]},
        "hooks": {"Stop": stop},
    }
    existing_repository(sandbox, {SETTINGS: json.dumps(own)})
    started(sandbox)
    merged, shipped = (json_of(p / SETTINGS) for p in (sandbox.folder, new_project(tmp_path)))
    assert merged["model"] == "opus"
    assert merged["hooks"] == shipped["hooks"] | {"Stop": stop}
    allow = merged["permissions"]["allow"]
    assert allow.count(SWITCH) == 1
    assert sorted(allow) == sorted([*shipped["permissions"]["allow"], "Bash(make *)"])
    for kind in ("ask", "deny"):
        assert sorted(merged["permissions"][kind]) == sorted(shipped["permissions"][kind]), kind


def test_adopt_002_config_keeps_its_key_and_gets_the_missing_ones(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {CONFIG: '{"flock": "north", "test_processes": 4}\n'})
    started(sandbox)
    assert json_of(sandbox.folder / CONFIG) == {
        "flock": "north",
        "test_processes": 4,
        "test_writer": {"writer": "claude", "model": "", "effort": ""},
        "check_budget_minutes": None,
    }


def test_adopt_002_one_commit_on_the_current_branch_is_pushed(sandbox: Sandbox) -> None:
    # DEC-173: the commit `Start Sherpa` on the current branch, the hook, and the push to `origin`.
    existing_repository(sandbox, {".gitignore": "build/\n"}, branch="trunk")
    sandbox.git("remote", "add", "origin", str(sandbox.remote))
    first = sandbox.git("rev-parse", "HEAD")
    result = sandbox.init("--purpose", "Counts sheep")
    assert result.returncode == 0, result.stdout + result.stderr
    assert sandbox.git("branch", "--show-current") == "trunk"
    assert sandbox.git("rev-parse", "HEAD~1") == first
    assert sandbox.git("log", "-1", "--format=%s") == "Start Sherpa"
    assert sandbox.git("config", "core.hooksPath").endswith(".githooks")
    pushed = sandbox.git("ls-remote", "origin", "refs/heads/trunk")
    assert pushed.split() == [sandbox.git("rev-parse", "HEAD"), "refs/heads/trunk"]
    assert sandbox.gh_calls() == []


def test_adopt_002_other_files_stay_and_those_of_sherpa_come(
    sandbox: Sandbox, tmp_path: Path
) -> None:
    # A file of the project in a folder of Sherpa, with a name that Sherpa does not have.
    own = {"scripts/shear.py": "print('wool')\n", "docs/flock.md": "# Flock\n"}
    existing_repository(sandbox, own)
    started(sandbox)
    for name, text in (CODE | own).items():
        assert (sandbox.folder / name).read_bytes() == text.encode(), name
    fresh = new_project(tmp_path)
    files = [p.relative_to(fresh) for p in fresh.rglob("*") if p.is_file()]
    shipped = {p.as_posix() for p in files if ".git" not in p.parts}
    assert "scripts/milestones-runner.py" in shipped
    assert set(sandbox.git("ls-files").splitlines()) == shipped | set(CODE | own)


def test_adopt_002_changed_tree_is_refused(sandbox: Sandbox) -> None:
    # DEC-170, DEC-173: the message names the command that repairs it, and no file changes.
    existing_repository(sandbox, {".gitignore": "build/\n"})
    (sandbox.folder / "add.py").write_bytes(b"print('not finished')\n")
    before = state(sandbox)
    result = sandbox.init(*LOCAL)
    assert result.returncode == 1, result.stdout + result.stderr
    assert re.search(r"git (add|commit|stash)\b", result.stderr), result.stderr
    assert "already has commits" not in result.stderr  # the cause is the change, not the commits
    assert state(sandbox) == before


def test_adopt_003_ex_089_force_push_rule_is_a_question(sandbox: Sandbox) -> None:
    """EX-089: Sherpa asks which rule stays, and no file has changed."""
    existing_repository(sandbox, settings_with("allow", FORCE_PUSH))
    found = asked(sandbox)
    assert {(path, line) for path, line, _ in found} == {(SETTINGS, FORCE_PUSH)}
    # The question names the rule of Sherpa that refuses the command.
    denied = json_of(ASSETS / SETTINGS)["permissions"]["deny"]
    for _, _, rule in found:
        assert [name for name in denied if name in rule], rule


def test_adopt_003_take_removes_the_rule_of_the_repository(sandbox: Sandbox) -> None:
    existing_repository(sandbox, settings_with("allow", FORCE_PUSH))
    started(sandbox, "--take", f"{SETTINGS}|{FORCE_PUSH}")
    merged = json_of(sandbox.folder / SETTINGS)["permissions"]
    shipped = json_of(ASSETS / SETTINGS)["permissions"]
    assert FORCE_PUSH not in merged["allow"]
    assert sorted(merged["deny"]) == sorted(shipped["deny"])


def test_adopt_003_keep_removes_the_rule_of_sherpa(sandbox: Sandbox) -> None:
    existing_repository(sandbox, settings_with("allow", FORCE_PUSH))
    rules = [rule for _, _, rule in asked(sandbox)]
    started(sandbox, "--keep", f"{SETTINGS}|{FORCE_PUSH}")
    merged = json_of(sandbox.folder / SETTINGS)["permissions"]
    assert FORCE_PUSH in merged["allow"]
    # A rule of `deny` wins over `allow`, so the rule that the question named does not stay.
    denied = json_of(ASSETS / SETTINGS)["permissions"]["deny"]
    refused = [name for name in denied if any(name in rule for rule in rules)]
    assert refused
    assert sorted(merged["deny"]) == sorted(set(denied) - set(refused))


@pytest.mark.parametrize("kind", ["deny", "ask"])
def test_adopt_003_rule_that_sherpa_allows_is_a_question(sandbox: Sandbox, kind: str) -> None:
    existing_repository(sandbox, settings_with(kind, SWITCH))
    assert {(path, line) for path, line, _ in asked(sandbox)} == {(SETTINGS, SWITCH)}


@pytest.mark.parametrize(("answer", "value"), [("--keep", 8), ("--take", 4)], ids=["keep", "take"])
def test_adopt_003_other_value_of_a_key_is_a_question(
    sandbox: Sandbox, answer: str, value: int
) -> None:
    existing_repository(sandbox, {CONFIG: '{"test_processes": 8}\n'})
    [(path, line, _)] = asked(sandbox)
    assert path == CONFIG
    started(sandbox, answer, f"{path}|{line}")
    assert json_of(sandbox.folder / CONFIG)["test_processes"] == value


@pytest.mark.parametrize(("answer", "count"), [("--keep", 0), ("--take", 1)], ids=["keep", "take"])
def test_adopt_003_ignore_line_that_hides_a_tracked_file_is_a_question(
    sandbox: Sandbox, answer: str, count: int
) -> None:
    # Sherpa ignores `dashboard.html`, and git of the repository tracks a file with that name.
    page = {"dashboard.html": "<p>Sheep</p>\n", ".gitignore": "build/\n"}
    existing_repository(sandbox, page)
    [(path, line, rule)] = asked(sandbox)
    assert path == ".gitignore"
    assert "dashboard.html" in rule
    started(sandbox, answer, f"{path}|{line}")
    merged = lines_of(sandbox.folder / ".gitignore")
    assert merged.count("dashboard.html") == count
    assert {"build/", ".claude/dashboard.json"} <= set(merged)
    assert "dashboard.html" in sandbox.git("ls-files").splitlines()


def test_adopt_003_other_attributes_of_a_pattern_are_a_question(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    rules = [line for line in lines_of(ASSETS / ".gitattributes") if not line.startswith("#")]
    line = f"{rules[0].split()[0]} flock=north"
    # Sherpa has no line for the second pattern, so only the first line is a question.
    existing_repository(sandbox, {".gitattributes": f"{line}\n*.wool merge=union\n"})
    merge = merge_of(sandbox, monkeypatch, {".gitattributes": f"{rules[0]}\n"})
    assert {(item.path, item.line) for item in merge.conflicts} == {(".gitattributes", line)}
    assert [item.rule for item in merge.conflicts if rules[0] not in item.rule] == []
    assert {(path, own) for path, own, _ in asked(sandbox)} == {(".gitattributes", line)}


@pytest.mark.parametrize(
    "line",
    ["*.ps1 text eol=crlf", "*.ps1 eol=crlf", "*.sheep -text", "flock/*.txt eol=crlf"],
    ids=["both", "eol", "text", "folder"],
)
def test_adopt_003_attribute_that_a_later_line_of_sherpa_overrides_is_a_question(
    sandbox: Sandbox, line: str
) -> None:
    # Sherpa adds `* text=auto eol=lf` below the line, and in git the later line wins.
    existing_repository(sandbox, {".gitattributes": f"{line}\n"})
    found = asked(sandbox)
    assert {(path, own) for path, own, _ in found} == {(".gitattributes", line)}
    shipped = [text for text in lines_of(ASSETS / ".gitattributes") if not text.startswith("#")]
    for _, _, rule in found:
        assert [text for text in shipped if text in rule], rule


def test_adopt_003_only_the_attribute_with_another_value_is_a_question(sandbox: Sandbox) -> None:
    # Sherpa gives `*.md` the same `eol`, and it has no line for the attribute `merge` of `*.wool`.
    own = "*.md eol=lf\n*.ps1 text eol=crlf\n*.wool merge=union\n"
    existing_repository(sandbox, {".gitattributes": own})
    expected = {(".gitattributes", "*.ps1 text eol=crlf")}
    assert {(path, line) for path, line, _ in asked(sandbox)} == expected


@pytest.mark.parametrize(
    ("answer", "text", "eol"),
    [("--keep", "set", "crlf"), ("--take", "auto", "lf")],
    ids=["keep", "take"],
)
def test_adopt_003_answer_decides_the_attribute_that_git_uses(
    sandbox: Sandbox, answer: str, text: str, eol: str
) -> None:
    line = "*.ps1 text eol=crlf"
    existing_repository(sandbox, {".gitattributes": f"{line}\n"})
    assert {(path, own) for path, own, _ in asked(sandbox)} == {(".gitattributes", line)}
    started(sandbox, answer, f".gitattributes|{line}")
    assert attribute(sandbox, "text", "shear.ps1") == text
    assert attribute(sandbox, "eol", "shear.ps1") == eol
    if answer == "--keep":
        assert line in lines_of(sandbox.folder / ".gitattributes")


def test_adopt_003_take_moves_a_whole_file(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {"docs/spec.md": OWN_SPEC})
    assert {(path, line) for path, line, _ in asked(sandbox)} == {("docs/spec.md", "*")}
    started(sandbox, "--take", "docs/spec.md|*")
    moved = sandbox.folder / "docs" / "reference" / "before-sherpa" / "docs" / "spec.md"
    assert moved.is_file()
    assert moved.read_bytes() == OWN_SPEC.encode()
    spec = (sandbox.folder / "docs" / "spec.md").read_text(encoding="utf-8")
    assert spec.startswith("# Spec — demo\n")


def test_adopt_003_keep_of_a_whole_file_stops_the_start(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {"docs/spec.md": OWN_SPEC})
    before = state(sandbox)
    result = sandbox.init(*LOCAL, "--keep", "docs/spec.md|*")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "docs/spec.md" in result.stderr
    assert state(sandbox) == before


def test_adopt_003_same_text_is_no_question(sandbox: Sandbox, tmp_path: Path) -> None:
    # Section 8 of the design, case 6: CRLF line ends give no false question. docs/plan.md does not
    # make the folder a project of Sherpa (DEC-170).
    plan = (new_project(tmp_path) / "docs" / "plan.md").read_text(encoding="utf-8")
    existing_repository(sandbox, {"docs/plan.md": plan.replace("\n", "\r\n")})
    started(sandbox)
    assert (sandbox.folder / "docs" / "plan.md").read_text(encoding="utf-8") == plan


def test_adopt_003_open_question_changes_nothing(sandbox: Sandbox) -> None:
    # Two conflicts: the first run names each one, and one answer is not sufficient.
    existing_repository(sandbox, settings_with("allow", FORCE_PUSH) | {"docs/spec.md": OWN_SPEC})
    both = {(SETTINGS, FORCE_PUSH), ("docs/spec.md", "*")}
    assert {(path, line) for path, line, _ in asked(sandbox)} == both
    rest = asked(sandbox, "--take", "docs/spec.md|*")
    assert {(path, line) for path, line, _ in rest} == {(SETTINGS, FORCE_PUSH)}


def test_adopt_003_settings_that_do_not_parse_change_nothing(sandbox: Sandbox) -> None:
    # Section 8 of the design, case 8: a conflict or a stop, never a silent change.
    existing_repository(sandbox, {SETTINGS: '{"permissions": \n'})
    before = state(sandbox)
    result = sandbox.init(*LOCAL)
    assert result.returncode in {1, 3}, result.stdout + result.stderr
    assert SETTINGS in result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert state(sandbox) == before


def test_adopt_003_take_removes_a_line_of_claude_md(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {"CLAUDE.md": OWN_CLAUDE_MD})
    started(sandbox, "--take", f"CLAUDE.md|{OWN_RULE}")
    text = (sandbox.folder / "CLAUDE.md").read_text(encoding="utf-8")
    assert OWN_RULE not in text
    assert text.startswith("# Rules of the flock\n")
    assert "Count each sheep one time." in text.splitlines()


def test_adopt_003_keep_puts_a_line_of_claude_md_first(sandbox: Sandbox) -> None:
    existing_repository(sandbox, {"CLAUDE.md": OWN_CLAUDE_MD})
    started(sandbox, "--keep", f"CLAUDE.md|{OWN_RULE}")
    text = (sandbox.folder / "CLAUDE.md").read_text(encoding="utf-8")
    assert text.startswith(OWN_CLAUDE_MD.rstrip())
    project = sections_of(text).get("## Project", "")
    assert OWN_RULE in project
    assert FIRST_WORDS in project


def test_adopt_003_skill_asks_the_human_about_each_conflict() -> None:
    # DEC-172: the script prints the questions, and the skill asks them and gives the answers.
    skill = ASSETS.parent / "SKILL.md"
    assert skill.is_file(), skill
    text = skill.read_text(encoding="utf-8")
    assert [word for word in ("CONFLICT:", "--keep", "--take") if word not in text] == []


# The start in a new project.


def test_init_002_init_makes_no_environment(sandbox: Sandbox) -> None:
    """EX-002: a machine with conda. The repository is pushed, and no environment is new."""
    result = sandbox.init("--purpose", "Counts sheep")
    assert result.returncode == 0, result.stderr
    # The git repository and the GitHub repository.
    assert sandbox.git("rev-list", "--count", "HEAD") == "1"
    assert [call[:2] for call in sandbox.gh_calls()].count(["repo", "create"]) == 1
    assert sandbox.remote_head() == sandbox.git("rev-parse", "HEAD")
    # No environment: conda is never called, and the folder holds no environment.
    assert sandbox.conda_calls() == []
    marks = [p for p in sandbox.folder.rglob("*") if p.name in ENVIRONMENT_MARKS]
    assert marks == []
    assert sandbox.git("status", "--porcelain") == ""


def test_new_project_is_committed_and_pushed(sandbox: Sandbox) -> None:
    result = sandbox.init("--purpose", "Counts sheep")
    assert result.returncode == 0, result.stderr
    assert sandbox.git("rev-list", "--count", "HEAD") == "1"
    assert sandbox.git("branch", "--show-current") == "main"
    assert sandbox.git("status", "--porcelain") == ""
    assert sandbox.remote_head() == sandbox.git("rev-parse", "HEAD")


def test_repository_is_created_private_with_the_purpose(sandbox: Sandbox) -> None:
    sandbox.init("--purpose", "Counts sheep")
    created = [call for call in sandbox.gh_calls() if call[:2] == ["repo", "create"]]
    expected = ["demo", "--source", ".", "--remote", "origin", "--private"]
    assert created == [["repo", "create", *expected, "--description", "Counts sheep"]]


def test_public_flag_creates_a_public_repository(sandbox: Sandbox) -> None:
    result = sandbox.init("--public")
    assert result.returncode == 0, result.stderr
    created = [call for call in sandbox.gh_calls() if call[:2] == ["repo", "create"]]
    assert len(created) == 1
    assert "--public" in created[0]
    assert "--private" not in created[0]


def test_no_github_stays_local_without_gh(sandbox: Sandbox) -> None:
    sandbox.remove_gh()
    result = sandbox.init("--no-github")
    assert result.returncode == 0, result.stderr
    assert "none (local git only)" in result.stdout
    assert sandbox.git("remote") == ""
    assert sandbox.git("rev-list", "--count", "HEAD") == "1"


def test_remote_url_pushes_without_gh(sandbox: Sandbox) -> None:
    sandbox.remove_gh()
    result = sandbox.init("--remote-url", str(sandbox.remote))
    assert result.returncode == 0, result.stderr
    assert sandbox.git("remote", "get-url", "origin") == str(sandbox.remote)
    assert sandbox.remote_head() == sandbox.git("rev-parse", "HEAD")


def test_existing_empty_repository_is_used(sandbox: Sandbox) -> None:
    sandbox.git("init", "-b", "master")
    result = sandbox.init()
    assert result.returncode == 0, result.stderr
    assert sandbox.git("branch", "--show-current") == "main"
    assert sandbox.git("rev-list", "--count", "HEAD") == "1"


def test_existing_origin_is_pushed_to_without_gh(sandbox: Sandbox) -> None:
    sandbox.git("init")
    sandbox.git("remote", "add", "origin", str(sandbox.remote))
    result = sandbox.init()
    assert result.returncode == 0, result.stderr
    assert sandbox.gh_calls() == []
    assert sandbox.remote_head() == sandbox.git("rev-parse", "HEAD")


def test_failed_push_says_how_to_finish(sandbox: Sandbox, tmp_path: Path) -> None:
    sandbox.env["FAKE_GH_REMOTE"] = str(tmp_path / "missing.git")
    result = sandbox.init()
    assert result.returncode == 1
    assert "The project is committed locally" in result.stderr
    assert sandbox.git("rev-list", "--count", "HEAD") == "1"


def nothing(_: Sandbox) -> None:
    """Leave the sandbox as it is."""


def holds_a_file(sandbox: Sandbox) -> None:
    """Put a file in the project folder."""
    (sandbox.folder / "notes.txt").write_text("x", encoding="utf-8")


def has_commits(sandbox: Sandbox) -> None:
    """Make the folder a repository with one commit (of a file in .claude, which is allowed)."""
    sandbox.git("init")
    (sandbox.folder / ".claude").mkdir()
    (sandbox.folder / ".claude" / "notes.md").write_text("x", encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", "first")


def has_origin(sandbox: Sandbox) -> None:
    """Make the folder a repository with an `origin` remote."""
    sandbox.git("init")
    sandbox.git("remote", "add", "origin", str(sandbox.remote))


def gh_state(state: str) -> Callable[[Sandbox], None]:
    """Return a setup that makes the fake gh answer as logged out, or with the name taken."""

    def setup(sandbox: Sandbox) -> None:
        sandbox.env["FAKE_GH_STATE"] = state

    return setup


REFUSALS = [
    (holds_a_file, [], "already holds notes.txt"),
    (has_commits, [], "already has commits"),
    (nothing, ["--name", "bad name"], "may hold only letters"),
    (Sandbox.forget_identity, [], "git has no user.name"),
    (Sandbox.remove_gh, [], "`gh` is not installed"),
    (gh_state("logged-out"), [], "gh auth login"),
    (gh_state("taken"), [], "github.com/tester/demo already exists"),
    (has_origin, ["--remote-url", "https://example.com/x.git"], "Drop --remote-url"),
]
REFUSAL_IDS = [
    "folder-not-empty",
    "has-commits",
    "bad-name",
    "no-git-identity",
    "no-gh",
    "gh-logged-out",
    "name-taken",
    "origin-and-remote-url",
]


@pytest.mark.parametrize(("setup", "options", "message"), REFUSALS, ids=REFUSAL_IDS)
def test_refusal_changes_nothing(
    sandbox: Sandbox, setup: Callable[[Sandbox], None], options: list[str], message: str
) -> None:
    setup(sandbox)
    before = sandbox.snapshot()
    result = sandbox.init(*options)
    assert result.returncode == 1
    assert message in result.stderr
    assert sandbox.snapshot() == before
    assert [call for call in sandbox.gh_calls() if call[:2] == ["repo", "create"]] == []


def test_the_chosen_test_writer_reaches_the_project(sandbox: Sandbox) -> None:
    result = sandbox.init("--no-github", "--test-writer", "antigravity")
    assert result.returncode == 0, result.stderr
    config = (sandbox.folder / "config" / "sherpa.json").read_text(encoding="utf-8")
    assert '"writer": "antigravity"' in config
    assert "config/sherpa.json" in sandbox.git("show", "--name-only", "--format=", "HEAD")
