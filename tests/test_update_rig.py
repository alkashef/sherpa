"""The update of the rig: scripts/update_rig.py puts the last release of Sherpa in place of the rig.

No check of the project runs: each test puts a stand-in in place of `run_checks`.
"""

import importlib.util
import re
import shutil
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest
from helpers import ASSETS, REPO, Sandbox

OLD_TAG = "v2026.12.21"
OLD_RIG = {
    "scripts/old_tool.py": "print('old')\n",
    "docs/workflow.md": "The old workflow.\n",
    "docs/spec.md": "The spec.\n",
}


def load_update_rig() -> ModuleType:
    """Load scripts/update_rig.py, which is no module of a package."""
    spec = importlib.util.spec_from_file_location("update_rig", REPO / "scripts" / "update_rig.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


update_rig = load_update_rig()
real_missing_proofs = update_rig.missing_proofs  # the fixture `rig` puts a stand-in in its place


def lines(path: Path) -> list[str]:
    """Return the lines of a text file, with no line ends."""
    return path.read_text(encoding="utf-8").splitlines()


def no_check(folder: Path) -> None:
    """Stand in for the fast checks: they pass."""
    del folder


def failed_check(folder: Path) -> None:
    """Stand in for the fast checks: they fail."""
    raise update_rig.RigError(f"the fast checks failed in {folder}")


def all_proofs(root: Path, target: str, without: Sequence[str]) -> list[str]:
    """Stand in for the proofs of the last run: none is missing."""
    del root, target, without
    return []


MISSING = "full checks: the last run has no proof that they passed on the last files."


def no_proofs(root: Path, target: str, without: Sequence[str]) -> list[str]:
    """Stand in for the proofs of the last run: the full checks have none."""
    del root, target, without
    return [MISSING]


def remote_refs(rig: Sandbox) -> dict[str, str]:
    """Return each ref of the remote with its commit, and with the commit of an annotated tag."""
    refs: dict[str, str] = {}
    for line in rig.git("ls-remote", "origin").splitlines():
        commit, name = line.split("\t")
        refs[name.removesuffix("^{}")] = commit
    return refs


def commit_file(rig: Sandbox, name: str, message: str) -> None:
    """Write a file and commit it."""
    (rig.folder / name).write_text(f"{message}\n", encoding="utf-8")
    rig.git("add", name)
    rig.git("commit", "--quiet", "--message", message)


def write_files(root: Path) -> None:
    """Write the skill with no release in its VERSION, the old rig, and update_rig.py."""
    skill = root / "skills" / "project-init"
    shutil.copytree(ASSETS.parent, skill, ignore=shutil.ignore_patterns("__pycache__"))
    (root / update_rig.VERSION_FILE).write_text("unreleased\n", encoding="utf-8")
    for name, text in OLD_RIG.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    shutil.copyfile(REPO / "scripts" / "update_rig.py", root / "scripts" / "update_rig.py")


@pytest.fixture
def rig(sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch) -> Sandbox:
    """A repository with the skill, an old rig, the tag OLD_TAG, and a remote with both."""
    for key, value in sandbox.env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(update_rig, "run_checks", no_check)
    monkeypatch.setattr(update_rig, "missing_proofs", all_proofs)
    write_files(sandbox.folder)
    sandbox.git("init", "--quiet", "-b", "main")
    sandbox.git("add", "--all")
    sandbox.git("commit", "--quiet", "--message", "Start")
    sandbox.git("tag", "--annotate", OLD_TAG, "--message", "Sherpa 2026.12.21")
    sandbox.git("remote", "add", "origin", str(sandbox.remote))
    sandbox.git("push", "--quiet", "origin", "main", OLD_TAG)
    return sandbox


def test_update_puts_the_release_in_place_of_the_rig(rig: Sandbox) -> None:
    root = rig.folder

    assert update_rig.update(root) == 0

    assert not (root / "scripts" / "old_tool.py").exists()
    assert (root / "scripts" / "update_rig.py").is_file()
    for name in ("scripts/check.py", "scripts/sherpa/guard.py", ".githooks/pre-commit"):
        assert lines(root / name) == lines(ASSETS / name)
    assert lines(root / "docs" / "workflow.md") == lines(ASSETS / "docs" / "workflow.md")
    skills = {path.name for path in (root / ".claude" / "skills").iterdir()}
    assert skills == {path.name for path in (ASSETS / ".claude" / "skills").iterdir()}
    assert (root / ".claude" / "settings.json").is_file()
    assert (root / ".claude" / "plugins" / "build").is_dir()
    assert lines(root / "docs" / "spec.md") == ["The spec."]
    assert rig.git("log", "-1", "--format=%s") == f"Rig: Sherpa {OLD_TAG}"
    assert rig.git("status", "--porcelain") == ""
    assert rig.remote_head() == rig.git("rev-parse", "HEAD")


def test_update_with_a_failed_check_leaves_the_branch_as_it_was(
    rig: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_rig, "run_checks", failed_check)
    head = rig.git("rev-parse", "HEAD")

    with pytest.raises(update_rig.RigError, match="fast checks failed"):
        update_rig.update(rig.folder)

    assert rig.git("rev-parse", "HEAD") == head
    assert rig.git("status", "--porcelain") == ""
    assert (rig.folder / "scripts" / "old_tool.py").is_file()
    assert len(rig.git("worktree", "list").splitlines()) == 1


def test_update_when_the_rig_is_the_release_changes_nothing(
    rig: Sandbox, capsys: pytest.CaptureFixture[str]
) -> None:
    update_rig.update(rig.folder)
    head = rig.git("rev-parse", "HEAD")

    assert update_rig.update(rig.folder) == 0

    assert rig.git("rev-parse", "HEAD") == head
    assert "already" in capsys.readouterr().out


def test_update_refuses_uncommitted_files(rig: Sandbox) -> None:
    (rig.folder / "notes.txt").write_text("A note.\n", encoding="utf-8")

    with pytest.raises(update_rig.RigError, match="uncommitted"):
        update_rig.update(rig.folder)


def test_release_tags_the_date_moves_main_and_updates_the_rig(rig: Sandbox) -> None:
    rig.git("switch", "--quiet", "-c", "rebuild")
    commit_file(rig, "work.txt", "Work")

    assert update_rig.release(rig.folder, date(2026, 12, 22)) == 0

    released = rig.git("rev-parse", "v2026.12.22^{commit}")
    assert rig.git("log", "-1", "--format=%s", released) == "Release Sherpa 2026.12.22"
    assert rig.git("show", f"{released}:{update_rig.VERSION_FILE}") == "2026.12.22"
    assert rig.git("rev-parse", "main") == released
    assert lines(rig.folder / "scripts" / "sherpa" / "VERSION") == ["2026.12.22"]
    assert rig.git("log", "-1", "--format=%s") == "Rig: Sherpa v2026.12.22"
    refs = remote_refs(rig)
    assert refs["refs/heads/main"] == released
    assert refs["refs/tags/v2026.12.22"] == released
    assert refs["refs/heads/rebuild"] == rig.git("rev-parse", "HEAD")


def released_version(rig: Sandbox, tag: bool) -> str:
    """Commit the version 2026.12.22 on the branch rebuild, as a release that stopped before its
    push does, with its tag or with none. Return the commit."""
    rig.git("switch", "--quiet", "-c", "rebuild")
    (rig.folder / update_rig.VERSION_FILE).write_text("2026.12.22\n", encoding="utf-8")
    rig.git("commit", "--quiet", "--all", "--message", "Release Sherpa 2026.12.22")
    if tag:
        rig.git("tag", "--annotate", "v2026.12.22", "--message", "Sherpa 2026.12.22")
    return rig.git("rev-parse", "HEAD")


@pytest.mark.parametrize("tag", [True, False], ids=["stopped-at-the-push", "stopped-at-the-tag"])
def test_release_that_stopped_goes_on_with_its_version(
    rig: Sandbox, tag: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    released = released_version(rig, tag)
    targets: list[str] = []

    def proofs(root: Path, target: str, without: Sequence[str]) -> list[str]:
        del root, without
        targets.append(target)
        return []

    monkeypatch.setattr(update_rig, "missing_proofs", proofs)

    assert update_rig.release(rig.folder, date(2026, 12, 22)) == 0

    assert rig.git("rev-parse", "v2026.12.22^{commit}") == released
    assert rig.git("tag", "--list", "v2026.12.22.*") == ""
    assert rig.git("log", "--format=%s", "--grep", "Release Sherpa").splitlines() == [
        "Release Sherpa 2026.12.22"
    ]
    assert remote_refs(rig)["refs/tags/v2026.12.22"] == released
    assert targets == ["HEAD^"]  # the proofs are for the commit below the version


def test_release_refuses_a_version_that_another_commit_holds(rig: Sandbox) -> None:
    rig.git("switch", "--quiet", "-c", "rebuild")
    (rig.folder / update_rig.VERSION_FILE).write_text("2026.12.22\n", encoding="utf-8")
    rig.git("add", update_rig.VERSION_FILE)
    commit_file(rig, "work.txt", "Work and the version")
    head = rig.git("rev-parse", "HEAD")

    with pytest.raises(
        update_rig.RigError, match=re.escape("is not the commit `Release Sherpa 2026.12.22`")
    ):
        update_rig.release(rig.folder, date(2026, 12, 22))

    assert rig.git("rev-parse", "HEAD") == head
    assert rig.git("tag", "--list", "v2026.12.22") == ""


def test_second_release_of_a_day_gets_a_number(rig: Sandbox) -> None:
    rig.git("tag", "--annotate", "v2026.12.22", "--message", "Sherpa 2026.12.22")

    assert update_rig.next_version(rig.folder, date(2026, 12, 22)) == "2026.12.22.2"
    assert update_rig.next_version(rig.folder, date(2026, 12, 23)) == "2026.12.23"


def test_release_refuses_a_main_with_commits_that_the_branch_does_not_have(rig: Sandbox) -> None:
    rig.git("switch", "--quiet", "-c", "rebuild")
    rig.git("switch", "--quiet", "main")
    commit_file(rig, "hotfix.txt", "Hotfix")
    rig.git("switch", "--quiet", "rebuild")

    with pytest.raises(update_rig.RigError, match="Merge them first"):
        update_rig.release(rig.folder, date(2026, 12, 22))

    assert rig.git("tag", "--list", "v2026.12.22") == ""


def test_release_with_a_failed_check_gives_the_version_file_its_text_back(
    rig: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_rig, "run_checks", failed_check)
    commit_file(rig, "work.txt", "Work")
    before = lines(rig.folder / update_rig.VERSION_FILE)

    with pytest.raises(update_rig.RigError, match="fast checks failed"):
        update_rig.release(rig.folder, date(2026, 12, 22))

    assert lines(rig.folder / update_rig.VERSION_FILE) == before
    assert rig.git("status", "--porcelain") == ""
    assert rig.git("tag", "--list", "v2026.12.22") == ""


def test_release_with_a_missing_proof_is_refused_and_changes_nothing(
    rig: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(update_rig, "missing_proofs", no_proofs)
    commit_file(rig, "work.txt", "Work")
    head = rig.git("rev-parse", "HEAD")
    before = lines(rig.folder / update_rig.VERSION_FILE)

    with pytest.raises(update_rig.RigError, match="full checks: the last run has no proof"):
        update_rig.release(rig.folder, date(2026, 12, 22))

    assert rig.git("rev-parse", "HEAD") == head
    assert lines(rig.folder / update_rig.VERSION_FILE) == before
    assert rig.git("tag", "--list", "v2026.12.22") == ""
    assert "refs/tags/v2026.12.22" not in remote_refs(rig)


def test_release_gives_the_ids_of_without_to_the_proofs(
    rig: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[list[str]] = []

    def proofs(root: Path, target: str, without: Sequence[str]) -> list[str]:
        del root, target
        asked.append(list(without))
        return []

    monkeypatch.setattr(update_rig, "missing_proofs", proofs)
    monkeypatch.setattr(update_rig, "ROOT", rig.folder)
    monkeypatch.setattr(update_rig, "update", lambda root: 0)
    commit_file(rig, "work.txt", "Work")

    assert update_rig.main(["--release", "--without", "PAY-002", "PAY-001", "PAY-002"]) == 0

    assert asked == [["PAY-001", "PAY-002"]]


def test_without_with_no_release_is_a_bad_argument() -> None:
    with pytest.raises(SystemExit) as stopped:
        update_rig.main(["--without", "PAY-001"])

    assert stopped.value.code == 2


def rig_with_scripts(rig: Sandbox) -> Path:
    """Give the sandbox the scripts of this rig and a spec of the version v9, and commit them on
    the branch version/v9. Return the root."""
    root = rig.folder
    shutil.copytree(
        REPO / "scripts",
        root / "scripts",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (root / "docs" / "spec.md").write_text(
        "# Spec\n\n## 1. Version\n\n- **Name:** v9\n", encoding="utf-8"
    )
    rig.git("switch", "--quiet", "-c", "version/v9")
    rig.git("add", "--all")
    rig.git("commit", "--quiet", "--message", "The scripts of the rig")
    return root


def test_missing_proofs_of_the_rig_name_each_group_with_no_run(rig: Sandbox) -> None:
    root = rig_with_scripts(rig)

    missing = real_missing_proofs(root, "HEAD", [])

    assert missing
    assert any("full checks" in line or "cannot read the proofs" in line for line in missing)


def test_missing_proofs_refuse_a_head_that_is_not_the_version(rig: Sandbox) -> None:
    root = rig_with_scripts(rig)
    rig.git("switch", "--quiet", "-c", "other")
    commit_file(rig, "work.txt", "Work")

    missing = real_missing_proofs(root, "HEAD", [])

    assert any("HEAD is not the last commit of version/v9" in line for line in missing)
