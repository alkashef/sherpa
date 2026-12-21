"""build_instance.py: the fixed list of files, what it leaves alone, and the CLAUDE.md line budget.

INIT-001, NFR-001 and NFR-002 (M6). A new project gets no file for a language: no module, no rules
file, no tool config and no conda environment (point 1, DEC-001).
"""

import json
import re
import sys
from pathlib import Path

from helpers import ASSETS, PLUGIN, SCRIPTS, Sandbox, build, run, text_files

SHARED_MODULES = ("commands.py", "documents.py", "records.py")
VERSION_FORM = re.compile(r"unreleased|\d{4}\.\d{2}\.\d{2}")  # the file `sherpa/VERSION` (point 49)
OLD_SCRIPTS = ("live_checks.py",)  # M19 makes a new one; the new runner is there since M12
# The words of NFR-001: the tools of a language, which no file of a new project names.
LANGUAGE_WORDS = ("pytest", "ruff", "mypy", "npm", "eslint", "tsc", "playwright", "conda")
# The fixed list of INIT-001 (DEC-045, which supersedes DEC-026 and adds the plugin of the role
# `build`): the files of a new project outside `scripts/`, `.claude/skills/` and
# `.claude/plugins/build/`. `scripts/` holds a copy of each file of `S`, `.claude/skills/` the
# skills, and `.claude/plugins/build/` a copy of each file of that folder of `A`.
FIXED_FILES = (
    ".claude/settings.json",
    ".gitattributes",
    ".githooks/pre-commit",
    ".gitignore",
    "CLAUDE.md",
    "README.md",
    "config/sherpa.json",
    "docs/design.md",
    "docs/plan.md",
    "docs/releases.md",
    "docs/spec.md",
    "docs/unapproved-ideas.md",
    "docs/workflow.html",
    "docs/workflow.md",
)
PROJECT_SKILLS = (
    "code-review-sherpa",
    "sherpa",
    "use-software",
    "write-design",
    "write-plan",
    "write-scenarios",
    "write-spec",
    "write-tests",
    "write-ui",
)
SKILLS_FOLDER = ".claude/skills/"
# A script of the new project that imports the shared modules, and names the folder of each one.
PROBE = """
import sherpa.commands
import sherpa.documents
import sherpa.records
from sherpa.commands import run
from sherpa.documents import table
from sherpa.records import add, read

for module in (sherpa.commands, sherpa.documents, sherpa.records):
    print(module.__file__)
"""


def all_files(root: Path) -> list[str]:
    """Return each file below root as a POSIX path, outside .git, sorted."""
    files = (p for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts)
    return sorted(p.relative_to(root).as_posix() for p in files)


def shipped_scripts() -> list[str]:
    """Return the path in a project of each file of `S`, with no cache of Python."""
    shipped = ASSETS / "scripts"
    files = [p for p in shipped.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    return sorted(f"scripts/{p.relative_to(shipped).as_posix()}" for p in files)


def plugin_files() -> list[str]:
    """Return the path in a project of each file of the plugin of the role build (M10)."""
    plugin = ASSETS / PLUGIN
    files = [p for p in plugin.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    return sorted(p.relative_to(ASSETS).as_posix() for p in files)


def fixed_list(files: list[str]) -> list[str]:
    """Return the fixed list of INIT-001 with the files of the skills that a project has.

    The files of a skill are free, but each one must be a file of that skill in `K`. The plugin of
    the role build is a copy of its folder in `A`, with each file.
    """
    skills = [name for name in files if name.startswith(SKILLS_FOLDER)]
    shipped = ASSETS / ".claude" / "skills"
    known = [name for name in skills if (shipped / name.removeprefix(SKILLS_FOLDER)).is_file()]
    return sorted([*FIXED_FILES, *shipped_scripts(), *known, *plugin_files()])


def test_init_001_new_project_has_no_file_for_a_language(sandbox: Sandbox, tmp_path: Path) -> None:
    """EX-001: a new folder with a name and a purpose gets the fixed list, and no other file."""
    result = sandbox.init("--purpose", "Counts sheep")
    assert result.returncode == 0, result.stderr
    files = all_files(sandbox.folder)
    assert files == fixed_list(files)
    skills = {name.split("/")[2] for name in files if name.startswith(SKILLS_FOLDER)}
    assert sorted(skills) == list(PROJECT_SKILLS)
    for skill in PROJECT_SKILLS:
        assert f"{SKILLS_FOLDER}{skill}/SKILL.md" in files, skill
    # Each file is committed.
    assert sorted(sandbox.git("ls-files").splitlines()) == files

    # The same list in every project: another name and another purpose.
    other = tmp_path / "other-app"
    assert build(other, "--purpose", "Sells bread").returncode == 0
    assert all_files(other) == files

    check_no_module_option(tmp_path)


def check_no_module_option(tmp_path: Path) -> None:
    """Check that no option of the installer selects a language or a module, and none writes."""
    for options in (["--with", "python"], ["--add", "python"], ["--list-modules"]):
        target = tmp_path / f"refused{options[0]}"
        refused = build(target, *options)
        assert refused.returncode != 0, options
        assert not target.exists() or list(target.iterdir()) == [], options


def test_nfr_001_new_project_names_no_language(tmp_path: Path) -> None:
    project = tmp_path / "my-app"
    result = build(project, "--purpose", "Counts sheep")
    assert result.returncode == 0, result.stderr
    files = all_files(project)
    assert files
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    found: dict[str, list[str]] = {}
    for name in files:
        # The path counts too: a file such as `ruff.toml` names its tool.
        text = name + "\n" + (project / name).read_bytes().decode("utf-8", errors="replace")
        named = sorted({match.group(1).lower() for match in pattern.finditer(text)})
        if named:
            found[name] = named
    assert found == {}


def test_nfr_002_built_claude_md_has_fewer_than_200_lines(tmp_path: Path) -> None:
    # CLAUDE.md loads in every session, and Anthropic advises keeping it under 200 lines. Every
    # line counts, blank ones too, because that is what the advice measures.
    project = tmp_path / "a-project-with-a-long-name"
    purpose = "Keeps the payments of each member of a club, and sends a reminder for each late one"
    result = build(project, "--purpose", purpose)
    assert result.returncode == 0, result.stderr
    claude_md = project / "CLAUDE.md"
    assert claude_md.is_file()
    lines = len(claude_md.read_text(encoding="utf-8").splitlines())
    assert lines < 200, f"CLAUDE.md has {lines} lines; the budget is under 200"


def test_no_placeholder_is_left(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    assert [name for name, text in text_files(tmp_path).items() if "{{" in text] == []


def test_name_and_purpose_reach_the_readme(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    readme = (tmp_path / "my-app" / "README.md").read_text(encoding="utf-8")
    assert "my-app" in readme
    assert "Counts sheep" in readme


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    result = build(tmp_path, "--dry-run")
    assert "would write" in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_second_run_keeps_existing_files(tmp_path: Path) -> None:
    build(tmp_path)
    (tmp_path / "README.md").write_text("mine", encoding="utf-8")
    result = build(tmp_path)
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "mine"
    assert all(line.startswith("skipped") for line in result.stdout.splitlines())


def test_force_overwrites_existing_files(tmp_path: Path) -> None:
    build(tmp_path)
    (tmp_path / "README.md").write_text("mine", encoding="utf-8")
    build(tmp_path, "--force")
    assert (tmp_path / "README.md").read_text(encoding="utf-8") != "mine"


def test_build_writes_the_project_skills(tmp_path: Path) -> None:
    build(tmp_path)
    for skill in PROJECT_SKILLS:
        assert (tmp_path / ".claude" / "skills" / skill / "SKILL.md").is_file()
    assert not (tmp_path / ".claude" / "skills" / "write-spec" / "assets" / "icon.svg").exists()
    assert not (tmp_path / ".claude" / "skills" / "find-bugs").exists()


def test_build_writes_a_draft_spec_and_no_inbox(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    docs = tmp_path / "my-app" / "docs"
    spec = (docs / "spec.md").read_text(encoding="utf-8")
    # APPR-001, DEC-037: the spec has no `Status` line; the hash of an approval is the approval.
    assert spec.startswith("# Spec — my-app\n")
    assert "Status: Draft" not in spec
    assert "Counts sheep" in spec
    assert not (docs / "inbox.md").exists()


def without_cause_list(text: str) -> str:
    """Give the text with no section "Causes from the runs", up to the next heading of its level.

    M37 (DEC-125): the file also holds that section, with the form of a line of the run review.
    """
    heading = re.search(r"(?m)^(#+)[ \t]+Causes from the runs[ \t]*$", text)
    if heading is None:
        return text
    following = re.compile(rf"(?m)^#{{1,{len(heading[1])}}}[ \t]").search(text, heading.end())
    return text[: heading.start()] + (text[following.start() :] if following else "")


def test_build_writes_an_empty_list_of_unapproved_ideas(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    ideas = (tmp_path / "my-app" / "docs" / "unapproved-ideas.md").read_text(encoding="utf-8")
    assert ideas.startswith("# Unapproved ideas\n")
    assert without_cause_list(ideas).rstrip().endswith("None yet.")
    # The purpose is a fact of the project, not an idea: nothing is filled in here.
    assert "Counts sheep" not in ideas


def test_the_test_writer_is_recorded_with_its_model(tmp_path: Path) -> None:
    build(tmp_path / "a")
    # RUN-31: config/sherpa.json holds each setting of sherpa.
    default = json.loads((tmp_path / "a" / "config" / "sherpa.json").read_text("utf-8"))
    assert default == {
        "test_writer": {"writer": "claude", "model": "", "effort": ""},
        "test_processes": 4,
        "check_budget_minutes": None,  # USER-35b: no number until the trial runs give one
    }
    assert not (tmp_path / "a" / "config" / "test-writer.json").exists()
    build(tmp_path / "b", "--test-writer", "codex")
    codex = json.loads((tmp_path / "b" / "config" / "sherpa.json").read_text("utf-8"))
    assert codex["test_writer"] == {"writer": "codex", "model": "gpt-6.2-astra", "effort": "high"}
    assert build(tmp_path / "c", "--test-writer", "gpt").returncode != 0


def test_a_target_is_needed_to_build() -> None:
    result = run([sys.executable, str(SCRIPTS / "build_instance.py")])
    assert result.returncode != 0
    assert "target" in result.stderr.lower()


def check_shared_folder(sandbox: Sandbox) -> list[str]:
    """Check that the project has the folder `scripts/sherpa` of the skill, and give its files.

    The folder is a copy: each file of the folder of the skill (`*.py` and the file `VERSION`, M25),
    with the same lines, committed, and no other file (EX-001).
    """
    shipped = ASSETS / "scripts" / "sherpa"
    copied = sandbox.folder / "scripts" / "sherpa"
    names = sorted(path.name for path in shipped.iterdir() if path.is_file())
    assert [name for name in SHARED_MODULES if name not in names] == []
    assert copied.is_dir()
    assert sorted(path.name for path in copied.iterdir()) == names
    for name in names:
        expected = (shipped / name).read_text(encoding="utf-8").splitlines()
        assert (copied / name).read_text(encoding="utf-8").splitlines() == expected, name
    tracked = sandbox.git("ls-files", "scripts/sherpa").splitlines()
    assert tracked == [f"scripts/sherpa/{name}" for name in names]
    return names


def test_init_003_new_project_has_the_version_of_sherpa(sandbox: Sandbox) -> None:
    """EX-080: the project holds the version of Sherpa, the file of the skill."""
    shipped = ASSETS / "scripts" / "sherpa" / "VERSION"
    assert shipped.is_file(), f"{shipped} is missing"
    version = shipped.read_text(encoding="utf-8").strip()
    # One line: the date of the last release (`YYYY.MM.DD`), or `unreleased` before the first one.
    assert VERSION_FORM.fullmatch(version), version

    result = sandbox.init()
    assert result.returncode == 0, result.stderr

    copied = sandbox.folder / "scripts" / "sherpa" / "VERSION"
    assert copied.is_file(), "the project has no file scripts/sherpa/VERSION"
    assert copied.read_text(encoding="utf-8").splitlines() == [version]
    assert "scripts/sherpa/VERSION" in sandbox.git("ls-files").splitlines()


def test_init_001_new_project_has_the_shared_modules(sandbox: Sandbox) -> None:
    """EX-001: a new project gets the shared modules, and a script of it can import `sherpa`.

    The old live checks leave the new project (M19 makes new ones). The new runner is a script of
    `S` since M12 (it has the option `--questions`), so a new project gets a copy of it.
    """
    result = sandbox.init()
    assert result.returncode == 0, result.stderr
    check_shared_folder(sandbox)
    scripts = sandbox.folder / "scripts"
    assert [name for name in OLD_SCRIPTS if (scripts / name).exists()] == []
    settings = (sandbox.folder / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert [name for name in OLD_SCRIPTS if Path(name).stem in settings] == []

    (scripts / "probe.py").write_text(PROBE, encoding="utf-8")
    # -E and -s: the folder of the script is the only place where Python can find `sherpa`.
    done = run([sys.executable, "-E", "-s", str(scripts / "probe.py")], sandbox.folder)
    assert done.returncode == 0, done.stderr
    folders = [Path(line).parent for line in done.stdout.splitlines()]
    assert len(folders) == len(SHARED_MODULES)
    assert all(folder.samefile(scripts / "sherpa") for folder in folders)
