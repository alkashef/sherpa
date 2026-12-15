"""build_instance.py: what it writes, what it leaves alone, and the CLAUDE.md line budget."""

import json
import sys
from pathlib import Path

import build_instance as bi
import pytest
from helpers import SCRIPTS, Sandbox, build, run, text_files

ALL_MODULES = sorted(bi.optional_flags())
SHARED_MODULES = ("commands.py", "documents.py", "records.py")
OLD_SCRIPTS = ("milestones-runner.py", "live_checks.py")  # M17 and M19 make new ones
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
PYTHON_FILES = [
    "CLAUDE.md",
    ".claude/rules/code-quality.md",
    ".claude/rules/python.md",
    ".claude/settings.json",
    "README.md",
    "docs/bugs.md",
    "docs/spec.md",
    "docs/unapproved-ideas.md",
    "docs/workflow.html",
    "docs/workflow.md",
    "ruff.toml",
    "mypy.ini",
    "pytest.ini",
    ".coveragerc",
    "requirements.txt",
    "scripts/cleanup.py",
    "scripts/spec_coverage.py",
    "src/.gitkeep",
    "tests/unit/.gitkeep",
]


def test_python_build_writes_the_python_files(tmp_path: Path) -> None:
    assert build(tmp_path, "--with", "python").returncode == 0
    assert [f for f in PYTHON_FILES if not (tmp_path / f).is_file()] == []


def test_python_build_leaves_out_other_modules(tmp_path: Path) -> None:
    build(tmp_path, "--with", "python")
    others = ["package.json", ".dockerignore", ".claude/rules/javascript.md", "data", "models"]
    assert [f for f in others if (tmp_path / f).exists()] == []


def test_full_build_writes_every_rules_file(full_build: Path) -> None:
    rules = {p.stem for p in (full_build / ".claude" / "rules").glob("*.md")}
    assert rules == set(bi.rule_files())


def test_rules_files_start_with_their_paths(full_build: Path) -> None:
    for path in (full_build / ".claude" / "rules").glob("*.md"):
        assert path.read_text(encoding="utf-8").startswith('---\npaths:\n  - "'), path.name


def test_the_llm_rules_load_for_every_file_of_src(tmp_path: Path) -> None:
    # RUN-18: in the eighth real run, the design named the client of the model
    # src/model_client.py, and the rules of llm loaded only for prompts/** and src/**/llm*.
    build(tmp_path, "--with", "python", "llm")
    rules = (tmp_path / ".claude" / "rules" / "llm.md").read_text(encoding="utf-8")
    assert rules.startswith('---\npaths:\n  - "prompts/**"\n  - "src/**"\n---\n')


@pytest.mark.parametrize("modules", [[], ["python"], ALL_MODULES], ids=["none", "python", "all"])
def test_no_placeholder_is_left(tmp_path: Path, modules: list[str]) -> None:
    build(tmp_path, "--with", *modules)
    assert [name for name, text in text_files(tmp_path).items() if "{{" in text] == []


def test_name_and_purpose_reach_the_readme(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--with", "python", "--purpose", "Counts sheep")
    readme = (tmp_path / "my-app" / "README.md").read_text(encoding="utf-8")
    assert "my-app" in readme
    assert "Counts sheep" in readme
    assert "conda create -n my-app -c conda-forge --override-channels python=3.12" in readme


def test_vscode_terminal_is_cmd_with_the_conda_environment(tmp_path: Path) -> None:
    build(tmp_path / "my-app")
    settings = json.loads((tmp_path / "my-app" / ".vscode" / "settings.json").read_text("utf-8"))
    default = settings["terminal.integrated.defaultProfile.windows"]
    profile = settings["terminal.integrated.profiles.windows"][default]
    assert profile["path"].endswith("cmd.exe")
    assert profile["args"] == ["/K", "conda activate my-app"]


def recommended(folder: Path) -> list[str]:
    """Return the extension IDs a built project's `.vscode/extensions.json` recommends."""
    text = (folder / ".vscode" / "extensions.json").read_text(encoding="utf-8")
    return list(json.loads(text)["recommendations"])


def test_python_build_recommends_only_python_extensions(tmp_path: Path) -> None:
    build(tmp_path, "--with", "python")
    extensions = recommended(tmp_path)
    assert "charliermarsh.ruff" in extensions
    assert "usernamehw.errorlens" in extensions
    web = ["dbaeumer.vscode-eslint", "esbenp.prettier-vscode", "stylelint.vscode-stylelint"]
    assert [e for e in web if e in extensions] == []


def test_web_build_recommends_web_extensions_once(tmp_path: Path) -> None:
    build(tmp_path, "--with", "javascript", "html-css", "ui-design")
    extensions = recommended(tmp_path)
    assert "dbaeumer.vscode-eslint" in extensions
    assert "stylelint.vscode-stylelint" in extensions
    assert "charliermarsh.ruff" not in extensions
    assert len(extensions) == len(set(extensions))


def test_every_extension_key_is_a_module() -> None:
    assert set(bi.extension_ids()) - {"always", *bi.optional_flags()} == set()


def test_claude_md_fits_the_line_budget(full_build: Path) -> None:
    # CLAUDE.md loads in every session, and Anthropic advises keeping it under 200 lines. Every
    # line counts, blank ones too, because that is what the advice measures. Only CLAUDE.md is
    # capped: the rules files load only when Claude touches a matching file.
    lines = len((full_build / "CLAUDE.md").read_text(encoding="utf-8").splitlines())
    assert lines < 200, f"CLAUDE.md has {lines} lines; the budget is under 200"


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    result = build(tmp_path, "--with", *ALL_MODULES, "--dry-run")
    assert "would write" in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_second_run_keeps_existing_files(tmp_path: Path) -> None:
    build(tmp_path, "--with", "python")
    (tmp_path / "README.md").write_text("mine", encoding="utf-8")
    result = build(tmp_path, "--with", "python")
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "mine"
    assert all(line.startswith("skipped") for line in result.stdout.splitlines())


def test_force_overwrites_existing_files(tmp_path: Path) -> None:
    build(tmp_path, "--with", "python")
    (tmp_path / "README.md").write_text("mine", encoding="utf-8")
    build(tmp_path, "--with", "python", "--force")
    assert (tmp_path / "README.md").read_text(encoding="utf-8") != "mine"


def test_unknown_module_is_refused(tmp_path: Path) -> None:
    result = build(tmp_path, "--with", "cobol")
    assert result.returncode == 2
    assert "invalid choice: 'cobol'" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_to_section_takes_the_id_from_the_comment() -> None:
    section = bi.to_section("Python", ["<!-- B1. Applies when: Python. -->", "", "Use ruff.", ""])
    assert section == bi.Section("B1", "Python", ["Use ruff."])


def test_select_sections_drops_optional_sections_not_chosen() -> None:
    sections = [bi.Section(i, i, []) for i in ["A1", "B1", "B2"]]
    assert [s.section_id for s in bi.select_sections(sections, ["python"])] == ["A1", "B1"]


def test_build_writes_the_project_skills(tmp_path: Path) -> None:
    build(tmp_path)
    skills = (
        "sherpa",
        "write-spec",
        "write-ui",
        "write-design",
        "write-plan",
        "write-tests",
        "code-review-sherpa",
    )
    for skill in skills:
        assert (tmp_path / ".claude" / "skills" / skill / "SKILL.md").is_file()
    assert not (tmp_path / ".claude" / "skills" / "write-spec" / "assets" / "icon.svg").exists()


def test_build_writes_a_draft_spec_and_no_inbox(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    docs = tmp_path / "my-app" / "docs"
    spec = (docs / "spec.md").read_text(encoding="utf-8")
    assert "# Spec — my-app\n\nStatus: Draft" in spec
    assert "Counts sheep" in spec
    assert not (docs / "inbox.md").exists()


def test_build_writes_an_empty_list_of_unapproved_ideas(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--purpose", "Counts sheep")
    ideas = (tmp_path / "my-app" / "docs" / "unapproved-ideas.md").read_text(encoding="utf-8")
    assert ideas.startswith("# Unapproved ideas\n")
    assert ideas.rstrip().endswith("None yet.")
    # The purpose is a fact of the project, not an idea: nothing is filled in here.
    assert "Counts sheep" not in ideas


def test_a_new_design_starts_with_a_proposed_stack_decision(tmp_path: Path) -> None:
    build(tmp_path / "my-app", "--with", "python")
    design = (tmp_path / "my-app" / "docs" / "design.md").read_text(encoding="utf-8")
    assert "| DEC-001 | Proposed | Python 3.12, conda environment `my-app`" in design


def test_the_test_writer_is_recorded_with_its_model(tmp_path: Path) -> None:
    build(tmp_path / "a", "--with", "python")
    # RUN-31: config/sherpa.json holds each setting of sherpa.
    default = json.loads((tmp_path / "a" / "config" / "sherpa.json").read_text("utf-8"))
    assert default == {
        "test_writer": {"writer": "claude", "model": "", "effort": ""},
        "test_processes": 4,
        "check_budget_minutes": None,  # USER-35b: no number until the trial runs give one
    }
    assert not (tmp_path / "a" / "config" / "test-writer.json").exists()
    build(tmp_path / "b", "--with", "python", "--test-writer", "codex")
    codex = json.loads((tmp_path / "b" / "config" / "sherpa.json").read_text("utf-8"))
    assert codex["test_writer"] == {"writer": "codex", "model": "gpt-6.2-astra", "effort": "high"}
    assert build(tmp_path / "c", "--test-writer", "gpt").returncode != 0


def test_the_modules_are_listed_as_a_numbered_table(tmp_path: Path) -> None:
    result = build(tmp_path, "--list-modules")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == "| No. | Module | Section | Details |"
    rows = [line.split(" | ") for line in lines[2:]]
    assert [row[1].strip("`") for row in rows] == list(bi.module_details())
    assert [row[0].lstrip("| ") for row in rows] == [str(n) for n in range(1, len(rows) + 1)]
    assert sorted(bi.module_details()) == sorted(bi.optional_flags())
    assert "| 1 | `python` | Python |" in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_a_module_is_added_to_a_project_and_keeps_every_file(tmp_path: Path) -> None:
    project = tmp_path / "app"
    build(project, "--with", "python")
    before = text_files(project)
    result = build(project, "--add", "data", "logging")
    assert result.returncode == 0, result.stderr
    after = text_files(project)
    assert {name: after[name] for name in before} == before
    assert after[".claude/rules/data.md"].startswith('---\npaths:\n  - "data/**"')
    assert "## Data and storage" in after[".claude/rules/data.md"]
    # code-quality.md exists, so Logging gets a rules file of its own with the same globs.
    assert after[".claude/rules/logging.md"].startswith('---\npaths:\n  - "src/**"')
    assert "## Logging" in after[".claude/rules/logging.md"]
    assert (project / "data" / ".gitkeep").is_file()
    again = build(project, "--add", "data")
    assert "skipped (exists)" in again.stdout


def test_a_target_is_needed_to_build() -> None:
    result = run([sys.executable, str(SCRIPTS / "build_instance.py"), "--with", "python"])
    assert result.returncode != 0
    assert "give the project folder (TARGET), or --list-modules" in result.stderr


def check_shared_folder(sandbox: Sandbox) -> list[str]:
    """Check that the project has the folder `scripts/sherpa` of the skill, and give its files.

    The folder is a copy: the same Python files, committed, and no other file (EX-001).
    """
    shipped = bi.assets_dir() / "scripts" / "sherpa"
    copied = sandbox.folder / "scripts" / "sherpa"
    names = sorted(path.name for path in shipped.glob("*.py"))
    assert [name for name in SHARED_MODULES if name not in names] == []
    assert copied.is_dir()
    assert sorted(path.name for path in copied.iterdir()) == names
    for name in names:
        expected = (shipped / name).read_text(encoding="utf-8").splitlines()
        assert (copied / name).read_text(encoding="utf-8").splitlines() == expected, name
    tracked = sandbox.git("ls-files", "scripts/sherpa").splitlines()
    assert tracked == [f"scripts/sherpa/{name}" for name in names]
    return names


def test_init_001_new_project_has_the_shared_modules(sandbox: Sandbox) -> None:
    """EX-001: a new project gets the shared modules, and a script of it can import `sherpa`.

    The old runner and the old live checks leave the new project (M17 and M19 make new ones).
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
