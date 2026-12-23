"""The skill's assets: the settings, the rules, the project skills and the workflow page.

GUARD-001 (M6): each shell rule of a project is there for Bash and for PowerShell.
"""

import fnmatch
import hashlib
import json
import re
import runpy
import sys
from pathlib import Path
from typing import Any

import helpers
import project_files
import pytest
from helpers import ASSETS, REPO, SCRIPTS, Sandbox, git_path, is_plugin, run, without_error

SHELLS = ("Bash", "PowerShell")


def written_by_sherpa(path: Path) -> bool:
    """Return False for a file of the plugin of the role build: the tests of the words skip it."""
    return not (path.is_relative_to(ASSETS) and is_plugin(path.relative_to(ASSETS).as_posix()))


def project_settings() -> dict[str, Any]:
    """Return the `.claude/settings.json` that a new project gets."""
    path = ASSETS / ".claude" / "settings.json"
    assert path.is_file(), path
    settings: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return settings


def test_guard_001_each_shell_rule_is_there_for_the_two_shells() -> None:
    # Point 26 and section 2.7 of the design: on Windows, Claude Code may run a command with its
    # PowerShell tool, and a rule for `Bash(...)` alone did nothing. A headless session ran
    # `git reset --hard` until each rule got a twin.
    permissions = project_settings()["permissions"]
    lists = {kind: rules for kind, rules in permissions.items() if isinstance(rules, list)}
    assert lists
    for kind, rules in lists.items():
        bash = {r[len("Bash(") :] for r in rules if r.startswith("Bash(")}
        powershell = {r[len("PowerShell(") :] for r in rules if r.startswith("PowerShell(")}
        assert sorted(bash - powershell) == [], kind
    # EX-032: `git push --force` is refused in each shell.
    for command in ("git push --force", "git push --force origin main"):
        for shell in SHELLS:
            assert denied(shell, command), (shell, command)


def test_every_edit_is_checked_by_a_hook() -> None:
    settings = project_settings()
    [entry] = settings["hooks"]["PostToolUse"]
    assert set(entry["matcher"].split("|")) >= {"Edit", "Write"}
    assert entry["hooks"][0]["command"].endswith('/scripts/run-check.sh" --edited')


def test_check_configs_and_hooks_ask_before_an_edit() -> None:
    # The hooks enforce these files; loosening one is the easy way to make a check pass. The
    # configs of the tools of a language left with the modules (M6): the plan of a project names
    # them as locked files.
    settings = project_settings()
    protected = [
        ".githooks/**",
        "scripts/check.py",
        "scripts/spec_coverage.py",
        "scripts/run-check.sh",
    ]
    ask = settings["permissions"]["ask"]
    assert [f for f in protected if f"Edit(/{f})" not in ask] == []


def test_a_milestone_in_chat_needs_no_permission_prompt() -> None:
    # IMPL-02: the git steps of a milestone branch. The two chat steps of the old runner left
    # with it (M2). `git switch`, not `git checkout`: `git checkout <file>` discards changes.
    settings = project_settings()
    allow = settings["permissions"]["allow"]
    for command in (
        "git switch -c milestone/*",
        "git switch main",
        "git merge --ff-only milestone/*",
        "git branch -d milestone/*",
    ):
        assert f"Bash({command})" in allow, command
    assert [rule for rule in allow if "checkout" in rule] == []


def test_the_dashboard_starts_with_no_permission_prompt() -> None:
    # USER-25: /project-init and /sherpa start the dashboard in its own process.
    settings = project_settings()
    allow = settings["permissions"]["allow"]
    for tool in ("Bash", "PowerShell"):
        assert f"{tool}(python scripts/dashboard.py --background)" in allow
    ignored = (ASSETS / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {"dashboard.html", ".claude/dashboard.json"} <= set(ignored)


def test_the_question_gate_starts_with_no_permission_prompt() -> None:
    # DEC-069: a person starts `--questions` from /write-plan, and a rule of `allow` in each shell
    # avoids a prompt for each run, which is a stop.
    allow = project_settings()["permissions"]["allow"]
    for tool in SHELLS:
        assert f"{tool}(python scripts/milestones-runner.py --questions)" in allow, tool


def test_a_shell_may_not_write_a_file_in_another_encoding() -> None:
    # RUN-04: Windows PowerShell 5.1 writes these in the ANSI code page, not in UTF-8.
    settings = project_settings()
    deny = settings["permissions"]["deny"]
    for cmdlet in ("Set-Content", "Out-File", "Add-Content"):
        assert f"PowerShell({cmdlet} *)" in deny, cmdlet


def denied(tool: str, command: str) -> bool:
    """Return True when a deny rule of the settings asset for `tool` matches `command`."""
    settings = project_settings()
    rules = [r for r in settings["permissions"]["deny"] if r.startswith(f"{tool}(")]
    return any(fnmatch.fnmatchcase(command, r[len(tool) + 1 : -1]) for r in rules)


def test_a_session_may_not_read_the_secrets() -> None:
    # RUN-19: sessions run with the permission prompts off, and what a session reads goes to the
    # AI provider. The keys stay readable in config/.env.example.
    settings = project_settings()
    assert "Read(**/.env)" in settings["permissions"]["deny"]
    both = ["cat", "type", "more", "head", "tail", "grep"]
    readers = {"Bash": both, "PowerShell": [*both, "Get-Content", "gc", "Select-String"]}
    for tool, commands in readers.items():
        for command in commands:
            for path in ("config/.env", "config\\.env", ".env"):
                assert denied(tool, f"{command} {path}"), (tool, command, path)
                assert denied(tool, f"{command} {path} -n"), (tool, command, path)
            assert not denied(tool, f"{command} config/.env.example"), (tool, command)
    assert denied("PowerShell", "Select-String -Path config/.env -Pattern KEY")
    assert denied("Bash", "grep MODEL config/.env")


def test_the_golden_rules_say_where_the_keys_are() -> None:
    # RUN-19: the deny rules stop a mistake, not a workaround, so the rules say it too.
    golden = ASSETS.joinpath("CLAUDE_GOLDEN.md").read_text("utf-8")
    security = golden.split("## Security")[1].split("\n## ")[0]
    assert "Never read `config/.env`" in security
    assert "`config/.env.example`" in security


def test_no_file_of_the_skill_names_a_users_folder() -> None:
    # D2: SKILL.md named the Miniconda path of the machine where the skill was written, and that
    # path does not exist for another user. %USERPROFILE% and $env:LOCALAPPDATA are allowed.
    user_folder = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?![%$<{])\w", re.IGNORECASE)
    skill = ASSETS.parent
    found = [
        str(path.relative_to(skill))
        for path in skill.rglob("*")
        if path.is_file()
        and path.suffix in {".md", ".py", ".json", ".sh", ".html", ".yml", ".toml", ".ini"}
        and "cache" not in str(path)
        and written_by_sherpa(path)
        and user_folder.search(path.read_text("utf-8", errors="replace"))
    ]
    assert found == []


def test_the_skill_finds_a_working_python_before_its_first_python_command() -> None:
    # B3: step 1 ran plain `python`, the Microsoft Store stub, and the fallback to the Python of
    # Miniconda came only in step 2.
    text = (ASSETS.parent / "SKILL.md").read_text(encoding="utf-8")
    first_command = text.index('`python "')
    assert text.index("Microsoft Store stub") < first_command
    assert text.index(r"miniconda3\python.exe") < first_command


def test_the_workflow_asks_before_an_edit_and_the_spec_does_not() -> None:
    # An ask rule refuses when nobody can answer, so an unattended milestone cannot change the
    # rules it works under. The spec has no ask rule: an approval in the chat is enough
    # (USER-26), and the runner denies the edit of the spec to its sessions.
    settings = project_settings()
    ask = settings["permissions"]["ask"]
    assert "Edit(/docs/workflow.md)" in ask
    assert "Edit(/docs/spec.md)" not in ask


def project_skills() -> list[Path]:
    """Return the folder of each skill that new projects receive."""
    return sorted(p for p in (ASSETS / ".claude" / "skills").iterdir() if p.is_dir())


def test_project_skills_are_the_seven_slash_commands() -> None:
    # `/find-bugs` left Sherpa (design, section 2.8). M21 adds `/write-scenarios` (the role `test`)
    # and `/use-software` (the role `use`), docs/design.md, section 3.6: nine skills.
    names = [p.name for p in project_skills()]
    assert names == [
        "code-review-sherpa",
        "sherpa",
        "use-software",
        "write-design",
        "write-plan",
        "write-scenarios",
        "write-spec",
        "write-tests",
        "write-ui",
    ]


def test_every_project_skill_names_itself_after_its_folder() -> None:
    for folder in project_skills():
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        assert text.startswith(f"---\nname: {folder.name}\ndescription:"), folder.name


def test_every_project_skill_link_resolves() -> None:
    for folder in project_skills():
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)#:]+)\)", text)
        assert [link for link in links if not (folder / link).is_file()] == [], folder.name


def test_every_project_skill_file_is_linked_from_its_skill() -> None:
    # A guide or template that SKILL.md does not link is never read.
    for folder in project_skills():
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        files = [p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()]
        assert [f for f in files if f != "SKILL.md" and f"]({f})" not in text] == [], folder.name


def test_the_workflow_and_the_skills_hand_off_to_each_other() -> None:
    skills = ASSETS / ".claude" / "skills"
    assert "/write-design" in (skills / "write-spec" / "SKILL.md").read_text(encoding="utf-8")
    assert "/write-spec" in (skills / "write-design" / "SKILL.md").read_text(encoding="utf-8")


def test_the_ui_design_step_sits_between_the_draft_and_the_approval() -> None:
    # USER-28: /write-ui runs on the draft spec of an app with a user interface, saves plain HTML
    # screens and the index that the dashboard reads, and the design reads them.
    ui = skill_text("write-ui")
    # M9: the spec has no `Status` line; its approval is the button and the hash (APPR-001).
    for text in (
        "UI design `yes`",
        "docs/reference/ui/ui.md",
        "no script",
        "python scripts/dashboard.py --background",
    ):
        assert text in ui, text
    assert "/write-ui" in skill_text("write-spec")
    assert "docs/reference/ui/ui.md" in skill_text("write-design")
    dashboard = (ASSETS / "scripts" / "dashboard.py").read_text(encoding="utf-8")
    assert 'UI_INDEX = f"{UI_DIR}/ui.md"' in dashboard
    assert 'UI_DIR = "docs/reference/ui"' in dashboard


def flat(text: str) -> str:
    """Return the text with each run of white space as one space."""
    return " ".join(text.split())


def test_a_version_runs_its_stages_in_order_with_one_approval_of_each_review() -> None:
    # USER-25, USER-27, USER-29: the version first, the whole draft, one review on the dashboard
    # and one approval; no approval of the plan; no going back for a new wish.
    spec = flat(skill_text("write-spec"))
    for text in (
        "## Start from the version",
        "there is no going back",
        "Put it to the user as one question",
        "Do not list them in the chat for review.",
        "`#spec-review`",
        "python scripts/dashboard.py --background",
        "with no second question",
    ):
        assert text in spec, text
    # M9 (APPR-001, DEC-037): the human presses Approve on the page, and no skill sets a status.
    assert "set `Status` to `Approved`" not in spec
    assert "Approve" in spec
    assert "Approve" in flat(skill_text("write-design"))
    assert "inferred requirements or examples of one topic" not in spec
    assert "review the expected results" not in spec
    plan = flat(skill_text("write-plan"))
    assert "Do not ask the user to approve the table." in plan
    assert "Ask for the user's approval" not in plan
    assert "`#plan`" in plan
    assert "`#design-review`" in flat(skill_text("write-design"))
    assert "start `/write-spec`: it records the approval" in flat(skill_text("write-ui"))


SPEC_STATUS = re.compile(
    r"\bStatus\b\W{0,4}(?:\w+\W+){0,3}?(?:Draft|Approved)\b"
    r"|\b(?:Draft|Approved)\b\W{0,4}(?:\w+\W+){0,3}?\bStatus\b"
    r"|\bStatus\b\W{0,3}line\b"
    r"|\bspec\W{1,3}Status\b"
)


def test_appr_001_no_asset_says_that_the_ai_sets_a_status_of_the_spec() -> None:
    # APPR-001, DEC-037: the human presses Approve and the hash is the approval. No template, rule,
    # skill or page of a new project keeps a `Status` line of the spec, tells the AI to set it to
    # `Approved`, or reads it. (A decision keeps its `Status`: `Decided`, `Proposed`.)
    sources = [
        path
        for path in ASSETS.rglob("*")
        if path.is_file()
        and path.suffix in {".md", ".html"}
        and "cache" not in str(path)
        and written_by_sherpa(path)
    ]
    assert ASSETS / "docs" / "spec.md" in sources
    found = [
        f"{path.relative_to(ASSETS).as_posix()}:{number}: {line.strip()[:100]}"
        for path in sources
        for number, line in enumerate(path.read_text("utf-8").splitlines(), 1)
        if SPEC_STATUS.search(line)
    ]
    assert found == []


def sentences(text: str) -> list[str]:
    """Split a text into its lines and sentences, each on one line."""
    return [" ".join(part.split()) for part in re.split(r"\n|(?<=[.!?])\s+", text) if part.strip()]


def status_approvals(text: str) -> list[str]:
    """Return the sentences that say a status approves a document (APPR-001, M27)."""
    found = []
    for sentence in sentences(text):
        spec_status = re.search(r"\bspec\b", sentence) and re.search(
            r"\b(?:Draft|Approved)\b", sentence
        )
        marked = re.search(r"`(?:Draft|Approved)`", sentence)
        design_status = (
            re.search(r"\bdesign\b", sentence, re.IGNORECASE)
            and re.search(r"\bapproved\b", sentence, re.IGNORECASE)
            and re.search(r"\b(?:no|none|without)\b[^.]{0,40}Proposed", sentence)
        )
        if spec_status or marked or design_status:
            found.append(sentence[:120])
    return found


def test_appr_001_no_asset_says_that_a_status_approves_a_document() -> None:
    # APPR-001, M27: the hash approves a document, and only the button of the dashboard records it.
    # /sherpa reads `is_approved`, and the design is not approved when no decision is `Proposed`.
    skill = skill_text("sherpa")
    design = (ASSETS / "docs" / "design.md").read_text(encoding="utf-8")
    assert status_approvals(skill) == []
    assert status_approvals(design) == []
    # The routing rows read the hash, and the human presses Approve.
    flat_skill = flat(skill)
    assert 'is_approved(root, "spec")' in flat_skill
    assert 'is_approved(root, "design")' in flat_skill
    assert "Approve" in flat_skill


def routing_rows() -> dict[int, str]:
    """Return the numbered routing rows of /sherpa, by number."""
    flat_skill = flat(skill_text("sherpa"))
    rows = re.findall(r"(?:^|\s)([1-9]\d?)\. (.*?)(?=\s[1-9]\d?\. \*\*|$)", flat_skill)
    return {int(number): body for number, body in rows if body.startswith("**")}


def test_appr_001_routing_rows_4_and_7_read_the_hash_and_do_not_overlap() -> None:
    # The rows of the routing are the ten steps of WAY-001, from 1 to 10 (DEC-068). Row 4 (design)
    # and row 7 (design approval) themselves read the hash of the design, and no row routes on a
    # `Proposed` status alone.
    by_number = routing_rows()
    for number in (4, 7):
        assert number in by_number, f"routing row {number} not found"
        assert 'is_approved(root, "design")' in by_number[number], f"row {number}"
    assert [row_label(by_number.get(number, "")) for number in range(1, 11)] == list(STEPS)
    proposed = [n for n, body in by_number.items() if "Proposed" in body]
    assert [n for n in proposed if "is_approved(" not in by_number[n]] == [], "routes on Proposed"
    # The conditions of rows 4 and 7 do not overlap: a design that is complete and not approved
    # goes to row 7, and only an open question or a stale design goes to row 4. Row 4 names the
    # open question and the stale text as its own conditions, and row 7 does not take them.
    row4, row7 = by_number[4].lower(), by_number[7].lower()
    assert "open question" in row4 or "proposed" in row4, "row 4 names no open question"
    assert "stale" in row4 or "changed" in row4 or "change" in row4, "row 4 names no stale design"
    assert 'is_approved(root, "design")' in row7
    assert "complete" in row7 or "no open question" in row7 or "no `proposed`" in row7, (
        "row 7 does not say that the design is complete"
    )
    assert "approve" in row7, "row 7 does not send the human to Approve"
    # Row 7 must not take the conditions of row 4, or the two rows would overlap.
    assert "stale" not in row7.split("approve")[0] or "not stale" in row7 or "no stale" in row7


STEPS = (  # WAY-001: the steps of a version, in order; each is the bold label of a list item
    "spec",
    "screens",
    "spec approval",
    "design",
    "plan",
    "question gate",
    "design approval",
    "run",
    "run report",
    "release",
)
ITEM = re.compile(r"(?m)^[ \t]*(?:\d+\.|[-*])[ \t]+\*\*([^*\n]+?)\*\*")  # a list item with a label
SKILL_OF_STEP = {  # what the skill of /sherpa names for a step, so that it starts that step
    "spec": ("/write-spec",),
    "screens": ("/write-ui",),
    "spec approval": ("Approve",),
    "design": ("/write-design",),
    "plan": ("/write-plan",),
    "question gate": ("/write-plan", "--questions"),
    "design approval": ("Approve",),
    "run": ("scripts/milestones-runner.py",),
    "release": ("scripts/release.py",),
}


def step_name(label: str) -> str:
    """Return the name of a step from the bold label of a list item, in lower case, with no note."""
    name = label.strip().rstrip(":").strip().lower()
    return re.sub(r"\s*\(.*\)$", "", name)


def row_label(row: str) -> str:
    """Return the name of the step that a routing row starts with, or '' when it has none."""
    found = re.match(r"\*\*([^*]+?)\*\*", row.strip())
    return step_name(found[1]) if found else ""


def step_texts(text: str) -> dict[str, str]:
    """Return the text of each step in a skill, by name, in the order of its first item.

    A step is a list item whose bold label is the name of a step. A step with two items (a routing
    row and a stage) gets the text of both.
    """
    marks = list(ITEM.finditer(text))
    texts: dict[str, str] = {}
    for mark, following in zip(marks, [*marks[1:], None], strict=True):
        name = step_name(mark[1])
        if name in STEPS:
            end = following.start() if following else len(text)
            texts[name] = texts.get(name, "") + text[mark.start() : end]
    return texts


def test_way_001_order_of_the_steps() -> None:
    # EX-037: /sherpa knows the order and names the skill of each step. The steps are spec, screens,
    # spec approval, design, plan, question gate, design approval, run, run report and release.
    # From M23, the skill may say that the dashboard marks the same stage (DEC-068, DEC-149).
    skill = skill_text("sherpa")
    steps = step_texts(skill)
    assert list(steps) == list(STEPS)
    for name, words in SKILL_OF_STEP.items():
        assert any(word in steps[name] for word in words), f"the step {name} names {words}"
    assert 'is_approved(root, "spec")' in flat(steps["design"]), "no spec check in design"
    section = re.search(r"(?ms)^## 4\..*?(?=^## |\Z)", skill)
    assert section is not None, "the skill has no section 4"
    assert "--start" not in section[0]
    assert "--end" not in section[0]


def test_way_001_rows_keep_an_earlier_approval_of_the_spec() -> None:
    # EX-037, DEC-042, DEC-069: an answer of the question gate changes the spec, and its earlier
    # approval stays as a row of docs/approvals.json. The routing reads that row, not only
    # `is_approved(root, "spec")`: with only the hash, a spec that the gate changed would send the
    # human back to the spec approval or the design, and one press of Approve on the design page
    # approves the two documents. Row 3 (spec approval) also needs that no earlier row exists.
    by_number = routing_rows()
    for number in (3, 4, 7):
        assert number in by_number, f"routing row {number} not found"
        row = by_number[number]
        assert "approvals.json" in row, f"row {number} does not read docs/approvals.json"
        assert re.search(r"\bearlier\b", row, re.IGNORECASE), f"row {number} names no earlier row"
    assert 'is_approved(root, "spec")' in by_number[4], "row 4 does not read the hash of the spec"


def says(found: list[str], *patterns: str) -> bool:
    """Return True when one of the sentences matches each pattern, with no case."""
    return any(all(re.search(pattern, s, re.IGNORECASE) for pattern in patterns) for s in found)


def test_way_002_new_wish_after_an_approval_goes_to_the_ideas() -> None:
    # EX-038: a wish for an export during the design is one new line of the unapproved ideas, and
    # the spec does not change. Only a fix of a behavior that the spec states goes to the plan.
    found = sentences(skill_text("sherpa"))
    wish = r"\b(?:wish|idea)\b"
    negation = r"\b(?:not|never|no)\b[^.]*\b(?:chang\w*|open\w*|edit\w*)\b"
    one_line = (wish, r"\bafter\b[^.]*\bapprov", r"\bone line\b", r"unapproved-ideas\.md")
    assert says(found, *one_line), "no sentence puts a wish after an approval in one line"
    assert says(found, wish, r"\bspec\b", negation), "no sentence says that a wish keeps the spec"
    assert says(found, r"\bfix\b", r"\bplan\b", r"\bspec\b"), "no sentence sends a fix to the plan"


def test_no_asset_mentions_the_inbox() -> None:
    # The inbox was replaced by /write-spec.
    sources = [ASSETS / "CLAUDE_GOLDEN.md", *(ASSETS / "docs").glob("*.md")]
    assert [p.name for p in sources if "inbox" in p.read_text(encoding="utf-8")] == []


def test_the_plan_skill_follows_the_design_skill() -> None:
    skills = ASSETS / ".claude" / "skills"
    assert "/write-plan" in (skills / "write-design" / "SKILL.md").read_text(encoding="utf-8")
    plan_skill = (skills / "write-plan" / "SKILL.md").read_text(encoding="utf-8")
    assert "/write-spec" in plan_skill
    assert "/write-design" in plan_skill


def skill_text(name: str) -> str:
    """Return the SKILL.md of one project skill."""
    path = ASSETS / ".claude" / "skills" / name / "SKILL.md"
    return path.read_text(encoding="utf-8")


def workflow_text() -> str:
    """Return the workflow that new projects get."""
    return (ASSETS / "docs" / "workflow.md").read_text(encoding="utf-8")


def test_sherpa_is_the_way_in_and_routes_to_every_other_skill() -> None:
    skills = (
        "/write-spec",
        "/write-ui",
        "/write-design",
        "/write-plan",
        "/write-tests",
        "/code-review-sherpa",
    )
    for skill in skills:
        assert skill in skill_text("sherpa"), skill
    assert "scripts/milestones-runner.py" in skill_text("sherpa")
    assert "scripts/release.py" in skill_text("sherpa")


def workflow_page() -> str:
    """Return the page that shows the workflow as a diagram (docs/workflow.html)."""
    return (ASSETS / "docs" / "workflow.html").read_text(encoding="utf-8")


def test_the_workflow_page_carries_the_hash_of_the_workflow() -> None:
    # The stamp is the SHA-256 of docs/workflow.md when the page was last made to agree with it.
    # A change to the workflow fails here until someone reads the page, corrects it, and writes
    # the new hash. The text is hashed with LF line endings, so the hash is the same on Windows.
    current = hashlib.sha256(workflow_text().encode("utf-8")).hexdigest()
    stamp = re.search(r'<meta name="workflow-md-sha256" content="([0-9a-f]{64})">', workflow_page())
    assert stamp is not None, "assets/docs/workflow.html has no workflow-md-sha256 stamp."
    assert stamp.group(1) == current, (
        "assets/docs/workflow.md changed. Read assets/docs/workflow.html, correct what the change "
        f"made wrong, then set its workflow-md-sha256 stamp to {current}"
    )


def test_the_review_rates_wrong_behavior_against_a_requirement_high() -> None:
    # M20: a finding has no severity (plan of M20), so only the sentence on a `Proposed` decision
    # stays. RUN-70: in unison M16 the first review dropped a fault because a Proposed decision of
    # the milestone recorded it.
    review = skill_text("code-review-sherpa")
    one_line = " ".join(review.split())
    assert (
        "A `Proposed` decision of this milestone against a requirement is a finding, not a "
        "reason to drop one." in one_line
    )


def test_the_plan_skill_never_changes_the_status_of_a_decision() -> None:
    # RUN-11: --consistency refuses a Proposed decision in Refs, and only the user confirms one.
    finish = " ".join(skill_text("write-plan").split())
    assert "never change a Status. Tell the user to confirm it with `/write-design`." in finish


def test_a_milestone_has_a_test_a_build_and_a_review_session() -> None:
    assert "/write-tests" in skill_text("write-plan")
    assert "/write-tests" in skill_text("write-spec")
    assert "/write-tests" in skill_text("write-design")


def header_below(text: str, name: str) -> list[str]:
    """Return the cells of the first table row below the one heading `name`, or [] if none.

    The heading can have a number, as `### 2.5 Tools`. The next heading ends the search.
    """
    heading = re.compile(rf"^#+\s+(?:\d+(?:\.\d+)*\.?\s+)?{re.escape(name)}\s*$")
    lines = text.splitlines()
    starts = [index for index, line in enumerate(lines) if heading.match(line)]
    assert len(starts) == 1, f"docs/design.md has {len(starts)} headings {name!r}."
    for line in lines[starts[0] + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            return [cell.strip() for cell in line.strip().strip("|").split("|")]
    return []


def test_des_001_new_design_template_has_the_three_tables() -> None:
    # EX-020: the design of a new project has the three tables, with their columns (docs/design.md
    # of Sherpa, sections 3.1 and 3.2). Each table is below a heading with its name.
    design = (ASSETS / "docs" / "design.md").read_text(encoding="utf-8")
    tables = {
        "Approved parts": ["Part", "Kind", "Why", "Ceiling", "Check"],
        "Test levels": ["Requirement", "Level", "Real part or fake"],
        "Tools": ["Check", "Command", "Files", "Report"],
    }
    found = {name: header_below(design, name) for name in tables}
    assert found == tables


def test_des_002_transition_rule_is_in_write_design() -> None:
    # EX-021: after the first release, a change that breaks the data or an interface of a released
    # version needs a design decision that records the transition (point 43). `/write-design`
    # asks for it in one rule: a paragraph or an item of a list.
    text = skill_text("write-design")
    parts = re.split(r"\n\s*\n|\n(?=\s*(?:[-*]|\d+\.)\s)", text)
    words = ("DEC-", "transition", "releas", "break", "data", "interface")
    rules = [
        part
        for part in (" ".join(piece.split()) for piece in parts)
        if all(word.lower() in part.lower() for word in words)
    ]
    assert rules != [], "write-design/SKILL.md has no rule for the transition after a release."


def test_the_spec_has_a_glossary_and_the_design_a_data_model() -> None:
    spec = (ASSETS / "docs" / "spec.md").read_text(encoding="utf-8")
    design = (ASSETS / "docs" / "design.md").read_text(encoding="utf-8")
    assert "| Term | Meaning | Avoid |" in spec
    assert "erDiagram" in design
    assert "glossary" in skill_text("write-spec")
    assert "erDiagram" in skill_text("write-design")


def test_the_test_session_tests_the_limits_and_the_defaults() -> None:
    # In the trial of three test writers, two of them wrote only the planned examples (RUN-07).
    text = skill_text("write-tests")
    for case in ("each limit", "one value on each side", "each default", "each invalid input"):
        assert case in text, case


def test_a_ui_test_waits_for_the_state_that_each_action_needs() -> None:
    # RUN-71 and RUN-62: in unison M16 a test opened another employee before the Save ended,
    # and in M14 10 tests clicked a control that did not exist yet and waited 30 s each. M15: the
    # rule stays, with no name of a tool (NFR-001).
    text = " ".join(skill_text("write-tests").split())
    assert (
        "Before each action, wait for the state that the action needs: the control is visible, "
        "and the answer to an earlier request arrived." in text
    )


def test_a_rule_for_all_inputs_gets_a_property_test() -> None:
    # The workflow of the mutants left with the two workflows (M6). M15 makes the mutants. The rule
    # stays, with no name of a tool (NFR-001): a property test with 50 examples or more.
    text = " ".join(skill_text("write-tests").split())
    assert "property test" in text
    # A minimum: "at most 50 examples" or "50 examples" alone does not pass.
    minimum = ("50 examples or more", "at least 50 examples")
    assert [form for form in minimum if form in text] != [], text


# The words of NFR-001: the tools of a language, which no file of a new project names.
LANGUAGE_WORDS = ("pytest", "ruff", "mypy", "npm", "eslint", "tsc", "playwright", "conda")


def test_nfr_001_test_skill_names_no_tool_of_a_language() -> None:
    # M15: each file of the skill `write-tests` names no tool of a language. A path counts too.
    folder = ASSETS / ".claude" / "skills" / "write-tests"
    files = [path for path in folder.rglob("*") if path.is_file()]
    assert folder / "SKILL.md" in files
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    found: dict[str, list[str]] = {}
    for path in files:
        name = path.relative_to(ASSETS).as_posix()
        text = name + "\n" + path.read_bytes().decode("utf-8", errors="replace")
        named = sorted({match.group(1).lower() for match in pattern.finditer(text)})
        if named:
            found[name] = named
    assert found == {}
    # DEC-004: the skill tells how to write each ID in the name of a test, as `sync_001`.
    assert re.search(r"[a-z]+_\d{3}(?!\d)", skill_text("write-tests")), "no ID form"


def test_nfr_001_release_script_names_no_tool_of_a_language() -> None:
    # M24: the release script names no tool of a language. The archive of the old release held
    # the installed versions of the packages, with the name of their tool.
    path = ASSETS / "scripts" / "release.py"
    assert path.is_file()
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    text = path.read_bytes().decode("utf-8", errors="replace")
    assert sorted({match.group(1).lower() for match in pattern.finditer(text)}) == []


def test_the_test_levels_are_the_same_everywhere() -> None:
    # The design gives each requirement a level, and the test session writes each test in that
    # level's folder. The plan names no test since M8 (point 14), so it groups no test name.
    levels = ("unit:", "e2e:", "ui:", "live:")
    write_tests = skill_text("write-tests")
    assert [lv for lv in levels if lv not in write_tests] == []
    for level in ("`unit`", "`e2e`", "`ui`", "`live`"):
        assert level in skill_text("write-design"), level


# M20: a file name of a language, such as `x.py`, `*.ts` or `package.json` (plan of M20: the skill
# of the review names no tool and no file name of a language).
LANGUAGE_FILES = re.compile(
    r"(?<=[\w*])\.(py|pyi|ipynb|ts|tsx|js|jsx|mjs|java|kt|go|rs|rb|php|cs|swift)(?![\w-])"
    r"|\b(package\.json|package-lock\.json|tsconfig\.json|pyproject\.toml|requirements\.txt"
    r"|setup\.cfg|conftest|Cargo\.toml|go\.mod|pom\.xml)\b",
    re.IGNORECASE,
)


def test_nfr_001_review_skill_names_no_tool_of_a_language() -> None:
    # M20: each file of the skill `code-review-sherpa` names no tool of a language (NFR-001) and no
    # file name of a language. A path counts too. The checklist of the old review leaves the skill.
    folder = ASSETS / ".claude" / "skills" / "code-review-sherpa"
    files = [path for path in folder.rglob("*") if path.is_file()]
    assert folder / "SKILL.md" in files
    assert not (folder / "references" / "checklist.md").exists(), "the checklist is still there"
    words = "|".join(LANGUAGE_WORDS)
    pattern = re.compile(rf"(?<![a-z0-9])({words})(?![a-z0-9])", re.IGNORECASE)
    found: dict[str, list[str]] = {}
    for path in files:
        name = path.relative_to(ASSETS).as_posix()
        text = name + "\n" + path.read_bytes().decode("utf-8", errors="replace")
        named = {match.group(1).lower() for match in pattern.finditer(text)}
        named |= {match.group(0).lower() for match in LANGUAGE_FILES.finditer(text)}
        if named:
            found[name] = sorted(named)
    assert found == {}


def test_the_plan_table_has_the_human_test_column() -> None:
    # The runner reads six cells of a row, and the user sees the stops in the table before the run.
    header = "| Milestone | Description | Model | Effort | Human test | Status |"
    assert header in (ASSETS / "docs" / "plan.md").read_text(encoding="utf-8")
    assert "**Human test**" in skill_text("write-plan")


def test_a_decision_of_a_milestone_waits_for_the_end_of_the_build() -> None:
    # zuno_02: after M4, four Proposed decisions of the milestone reviews sent the dashboard and
    # /sherpa back to Design review, with 13 milestones still open.
    rule = "7. **Design approval:** a `Proposed` decision, and no milestone row"
    assert rule in skill_text("sherpa")


def test_the_design_records_who_decided() -> None:
    # /sherpa and /write-plan read the design as approved when no decision is Proposed.
    design = (ASSETS / "docs" / "design.md").read_text(encoding="utf-8")
    assert "| ID | Status | Decision | Why |" in design
    assert "## 6. Open design questions" in design
    for text in (skill_text("sherpa"), skill_text("write-plan")):
        assert "`Proposed`" in text
    for status in ("`Decided`", "`Proposed`", "`Superseded`"):
        assert status in skill_text("write-design"), status


def test_test_003_design_template_says_when_the_row_wrong_result_is_necessary() -> None:
    # Review of M15: a test tool that gives each exception of a test as a failed test needs the row
    # `wrong-result`, or an error of the test itself is a valid failure. The template says when.
    design = (ASSETS / "docs" / "design.md").read_text(encoding="utf-8")
    sentence = "Write this row when the test tool gives each exception of a test as a failed test."
    assert sentence in " ".join(design.split())


def test_test_003_design_template_says_what_the_pattern_of_wrong_result_finds() -> None:
    # M31: the pattern of the row `wrong-result` finds each message of a wrong result. Review of
    # M31: the template does not have to say that a passing test counts only by a mutant that fails
    # it with such a message. TEST-003 refuses a test only when it passes on each mutant, so a
    # compiling mutant that makes the code raise kills it
    # (test_new_tests.py::test_test_003_mutant_that_makes_the_code_raise_kills_the_test).
    path = ASSETS / "docs" / "design.md"
    assert path.is_file(), path
    sentence = (
        "The pattern finds each message of the test tool for a wrong result: a failed assertion, "
        "and an expected error that did not occur."
    )
    assert sentence in " ".join(path.read_text(encoding="utf-8").split())


def test_unapproved_ideas_are_never_built_from() -> None:
    ideas = (ASSETS / "docs" / "unapproved-ideas.md").read_text(encoding="utf-8")
    assert "never\ndesign, plan, test or build from this file" in ideas
    for skill in ("sherpa", "write-spec", "write-design", "write-plan"):
        assert "docs/unapproved-ideas.md" in skill_text(skill), skill
    # The file is for the user and for /sherpa; the sessions of a milestone never read it.
    assert "unapproved-ideas" not in skill_text("write-tests")


CAUSE_LIST = re.compile(r"(?m)^(#+)[ \t]+Causes from the runs[ \t]*$")


def test_learn_001_ideas_file_has_the_cause_list() -> None:
    # M37, DEC-125: the ideas file of a new project has the section "Causes from the runs", where
    # the run review writes one line for each key. The section is empty, and it shows the form of
    # a line.
    path = ASSETS / "docs" / "unapproved-ideas.md"
    assert path.is_file(), path
    text = path.read_text(encoding="utf-8")
    heading = CAUSE_LIST.search(text)
    assert heading is not None, "the ideas file has no section 'Causes from the runs'"
    following = re.compile(rf"(?m)^#{{1,{len(heading[1])}}}[ \t]").search(text, heading.end())
    section = text[heading.end() : following.start() if following else len(text)]
    assert re.search(r"(?m)^- [\w-]+ \(count \d+\)", section) is None, section
    assert "<key> (count <n>)" in section, section
    assert "Change:" in section, section


def test_no_asset_keeps_the_wording_of_another_project() -> None:
    # The workflow, the skills and the scripts are the same in every project. These words came
    # from one project that used them, and must not come back with a later merge.
    # Its two-digit IDs (FR-NN, AC-NN, D-NN) are not part of NFR-NNN or DEC-NNN.
    words = re.compile(
        r"specs\.md|docs/ui|Ollama|embedding|design-kb|(?<![A-Z])(?:FR|AC|D)-NN(?!N)"
    )
    assets = ASSETS
    sources = [*(assets / "docs").glob("*.md"), *(assets / ".claude" / "skills").rglob("*.md")]
    sources += [*(assets / "scripts").glob("*.py"), assets / "CLAUDE_GOLDEN.md"]
    found = {p.name: words.findall(p.read_text(encoding="utf-8")) for p in sources}
    assert {name: hits for name, hits in found.items() if hits} == {}


def test_the_skill_names_no_module() -> None:
    # M6: the modules, their options and the conda environment left the installer.
    project_init = (ASSETS.parent / "SKILL.md").read_text(encoding="utf-8")
    options = re.findall(r"--(?:list-modules|with|add|no-conda)(?![\w-])", project_init)
    assert options == []
    assert "| `python` |" not in project_init


# M26: the steps of a version that `A/docs/workflow.md` names, in order (WAY-001, DEC-162). Each one
# is the bold label of a list item, as in the skill of /sherpa. M37 adds the step run review between
# the run report and the release (point 51, DEC-126).
WORKFLOW_STEPS = (
    "spec",
    "screens",
    "spec approval",
    "design",
    "plan",
    "question gate",
    "design approval",
    "run",
    "run report",
    "run review",
    "release",
)


def test_way_001_workflow_names_each_step_of_the_design(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # EX-037: the workflow of the skill, and the one that a new project gets from it, name the
    # steps in the order of the design.
    for root in (ASSETS, new_project(tmp_path, monkeypatch)):
        path = root / "docs" / "workflow.md"
        assert path.is_file(), path
        labels = [step_name(found[1]) for found in ITEM.finditer(path.read_text(encoding="utf-8"))]
        named = list(dict.fromkeys(label for label in labels if label in WORKFLOW_STEPS))
        assert named == list(WORKFLOW_STEPS), path


def new_project(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make the files of a new project with the command line of build_instance.py.

    The script runs in the process of the test, so the coverage has its lines and TEST-003 can
    change them. A script that a test starts gives the coverage no line.
    """
    script = SCRIPTS / "build_instance.py"
    assert script.is_file(), script
    project = folder / "my-app"
    monkeypatch.setattr(sys, "argv", [str(script), str(project), "--purpose", "Counts sheep"])
    code: str | int | None = 0
    try:
        without_error(lambda: runpy.run_path(str(script), run_name="__main__"), script.name)
    except SystemExit as end:
        code = end.code
    assert code in {0, None}, code
    return project


# M26: the parts that left Sherpa (docs/design.md, section 2.8). The test holds its own copy of the
# names, because no test reads the folder docs/.
REMOVED_PARTS = (
    "ste_lint.py",
    "cleanup.py",
    "bugs.md",
    "find-bugs",
    "mutation.yml",
    "check.yml",
    "--tests-only",
    "--review-only",
    "SCN-",
)
REFERENCE_COPY = "CLAUDE_GOLDEN.md.646"  # nothing reads it, and nobody edits it
# The paths of the files of each old release (DEC-175): data that the update compares (SUPD-002).
RELEASE_HASHES = "skills/project-init/scripts/releases.json"


def tracked_files(folder: str) -> list[Path]:
    """Return the files of a folder of the repository that git tracks."""
    done = run([git_path(), "ls-files", "-z", "--", folder], REPO)
    assert done.returncode == 0, done.stderr
    return [REPO / name for name in done.stdout.split("\0") if name]


def removed_parts_in(path: Path, root: Path) -> list[str]:
    """Return the removed parts that the path of a file below root, or its text, names."""
    name = path.relative_to(root).as_posix()
    text = name + "\n" + path.read_bytes().decode("utf-8", errors="replace")
    return [part for part in REMOVED_PARTS if part in text]


# Files of a new project that the search must read: one of each place that the skill fills.
SEARCHED_FILES = {
    ".claude/settings.json",
    ".claude/skills/sherpa/SKILL.md",
    "CLAUDE.md",
    "README.md",
    "docs/workflow.md",
    "scripts/check.py",
    "scripts/sherpa/documents.py",
}


def test_nfr_003_removed_parts_are_not_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # NFR-003: no file of the skill that git tracks, and not its README, names a part that left.
    # The plugin of the role build is not written by Sherpa (as for the tests of the words). The
    # hashes of the old releases have the paths of their files, so that one path is skipped too.
    readme = REPO / "README.md"
    assert readme.is_file(), readme
    files = tracked_files("skills")
    assert files, "git tracks no file in skills/"
    found = {
        path.relative_to(REPO).as_posix(): removed_parts_in(path, REPO)
        for path in [*files, readme]
        if path.is_file()
        and path.name != REFERENCE_COPY
        and path != REPO / RELEASE_HASHES
        and written_by_sherpa(path)
    }
    assert {name: parts for name, parts in found.items() if parts} == {}
    # The files that the skill makes for a new project do not name a removed part either.
    project = new_project(tmp_path, monkeypatch)
    made = {
        path.relative_to(project).as_posix(): removed_parts_in(path, project)
        for path in project.rglob("*")
        if path.is_file() and not is_plugin(path.relative_to(project).as_posix())
    }
    assert sorted(SEARCHED_FILES - set(made)) == []
    assert {name: parts for name, parts in made.items() if parts} == {}


def test_adopt_001_write_spec_drafts_from_the_existing_code() -> None:
    # DEC-174: the skill reads the code, its tests and its documents. Each behavior is a requirement
    # that waits for the human, with its source and an example. Then the human fills the gaps.
    part = existing_part("write-spec")
    reads = (r"\bcode\b", r"\btests?\b", r"\bdocuments?\b", r"docs/reference/before-sherpa/")
    writes = (r"\brequirement", r"\bProposed\b", r"\bexisting code: ", r"\bexample")
    asks = (r"\bask", r"\bgaps?\b")
    assert missing_from(part, *reads, *writes, *asks) == []


# M51: the start in a repository that has code and no Sherpa. The proof of ADOPT-001 is in the
# shipped skills (DEC-183), because only an AI makes the draft.
EXISTING_PART = "Start from the existing code"  # DEC-174
EXISTING_BEHAVIOR = (
    r"\bexisting behavior|\bbehavior that (?:already )?exists|\bbehavior of the existing code"
)
DISAGREES = r"\b(?:disagree|contradict)"


def sections_below(text: str) -> dict[str, str]:
    """Return the text of each heading, on one line, up to the next heading of its level."""
    found = {}
    for match in re.finditer(r"(?m)^(#{2,6})[ \t]+(.+?)[ \t]*$", text):
        rest = text[match.end() :]
        end = re.search(rf"(?m)^#{{1,{len(match.group(1))}}}[ \t]", rest)
        found[match.group(2)] = flat(rest[: end.start()] if end else rest)
    return found


def existing_part(name: str) -> str:
    """Return the part of a shipped skill that drafts from the existing code (DEC-174)."""
    path = ASSETS / ".claude" / "skills" / name / "SKILL.md"
    assert path.is_file(), path
    parts = sections_below(path.read_text(encoding="utf-8"))
    found = [text for heading, text in parts.items() if EXISTING_PART.lower() in heading.lower()]
    assert found != [], f"{name}/SKILL.md has no part '{EXISTING_PART}'"
    return found[0]


def missing_from(text: str, *patterns: str) -> list[str]:
    """Return the patterns that the text does not match, with no case."""
    return [pattern for pattern in patterns if not re.search(pattern, text, re.IGNORECASE)]


def flat_sentences(text: str) -> list[str]:
    """Split a text into its sentences, also when a sentence goes over two or more lines."""
    return re.split(r"(?<=[.!?])\s+", flat(text))


def project_init_text() -> str:
    """Return the SKILL.md of /project-init."""
    path = ASSETS.parent / "SKILL.md"
    assert path.is_file(), path
    return path.read_text(encoding="utf-8")


def test_adopt_001_write_design_drafts_from_the_existing_code() -> None:
    # DEC-174: the design names the files and the modules that exist, and the rows of the table
    # Tools come from the tools that the repository already uses.
    part = existing_part("write-design")
    assert missing_from(part, r"\bfiles?\b", r"\bmodules?\b", r"\bexist") == []
    assert says(flat_sentences(part), r"\bTools\b", r"\b(?:already|exist)"), "no rule for Tools"


def test_adopt_001_write_plan_tests_the_existing_behavior() -> None:
    # DEC-174: each milestone of an adopted project gets the tests of the behavior that exists, and
    # a build only where a test fails. The two rules are in one part of the skill.
    path = ASSETS / ".claude" / "skills" / "write-plan" / "SKILL.md"
    assert path.is_file(), path
    parts = sections_below(path.read_text(encoding="utf-8"))
    found = [
        heading
        for heading, text in parts.items()
        if says(flat_sentences(text), EXISTING_BEHAVIOR, r"\btests?\b")
        and says(flat_sentences(text), r"\bbuild", r"\bonly\b", r"\bfail")
    ]
    assert found != [], "write-plan/SKILL.md has no rule for the tests of the existing behavior"


def test_adopt_001_description_of_the_skill_covers_an_existing_repository() -> None:
    # DEC-170, DEC-182: one skill serves the cases, and Claude selects a skill by its description.
    match = re.search(r"(?ms)^description:(.*?)^(?:[\w-]+:|---)", project_init_text())
    assert match is not None, "SKILL.md has no description"
    found = flat_sentences(match.group(1))
    assert not says(found, r"\bnot for adding files to an existing project\b")
    refusal = re.compile(r"\b(?:not|never)\b", re.IGNORECASE)
    covers = [sentence for sentence in found if not refusal.search(sentence)]
    assert says(covers, r"\bexisting\b[^.]*\b(?:repository|project|code)\b"), found


# DEC-171, DEC-172: a repository that allows two commands that Sherpa refuses, in sorted order.
SETTINGS = ".claude/settings.json"
REFUSED = ("Bash(git push --force *)", "Bash(git reset --hard *)")


def commit_disagreements(sandbox: Sandbox) -> None:
    """Make a repository whose settings and CLAUDE.md disagree with the files of Sherpa."""
    allowed = {"permissions": {"allow": ["Bash(git status)", *REFUSED]}}
    files = {
        "CLAUDE.md": "# Rules\n\nPush with force when the branch is yours.\n",
        "README.md": "# Sheep\n\nCounts sheep.\n",
        SETTINGS: json.dumps(allowed),
    }
    sandbox.git("init", "-b", "main")
    for name, text in files.items():
        path = sandbox.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    sandbox.git("add", "-A")
    sandbox.git("commit", "-m", "The code")


def settings_conflicts(folder: Path, *answers: str) -> list[str]:
    """Merge three small files of Sherpa into the repository, and return the open questions.

    The merge runs in the process of the test, so the coverage has its lines (TEST-003).
    """
    rules = json.dumps({"permissions": {"allow": [], "deny": list(REFUSED)}})
    parts = {
        "CLAUDE.md": b"# demo\n\n## Git\n\nNever push with force.\n",
        "README.md": b"# demo\n\n## Start\n\nRun the script.\n",
        SETTINGS: rules.encode("utf-8"),
    }
    merge = without_error(
        lambda: project_files.merge_files(folder, parts, (), answers), "merge_files"
    )
    return sorted(conflict.key() for conflict in merge.conflicts)


def test_adopt_001_skill_asks_about_each_disagreement_before_a_change(
    sandbox: Sandbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    # DEC-172: a script cannot compare the meaning of two rules. So before its first run the skill
    # reads CLAUDE.md and README.md of the repository and asks about each line that disagrees, and
    # then about each CONFLICT line of the script: one line in each message.
    # The script gives one question for each rule that Sherpa refuses, and none for the line of
    # CLAUDE.md, so only the skill can ask about that line. An answer closes its question alone.
    for name in ("PATH", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
        monkeypatch.setenv(name, sandbox.env[name])
    commit_disagreements(sandbox)
    questions = [f"{SETTINGS}|{rule}" for rule in REFUSED]
    assert settings_conflicts(sandbox.folder) == questions
    assert settings_conflicts(sandbox.folder, questions[0]) == questions[1:]
    assert settings_conflicts(sandbox.folder, *questions) == []
    blocks = [
        flat(block) for block in re.split(r"\n\s*\n|\n(?=\s*(?:[-*]|\d+\.)\s)", project_init_text())
    ]
    before_the_run = (r"CLAUDE\.md", r"README\.md", DISAGREES, r"\bbefore\b", r"\b(?:script|run)")
    assert says(blocks, *before_the_run), "no step compares the two files before the script runs"
    assert says(blocks, r"\bask", r"\b(?:each|every)\b", r"\bline", DISAGREES)
    assert says(blocks, r"\bask", r"\b(?:each|every)\b", r"\bCONFLICT\b")
    assert says(blocks, r"\bone (?:line|question)\b[^.]*\b(?:each|per|a|one) (?:message|time)\b")


def test_nfr_001_not_yet_is_empty() -> None:
    # M26 removes the set of the shipped files that still named a tool of a language, and its
    # function. No test file calls them or names them.
    assert not hasattr(helpers, "NOT_YET")
    assert not hasattr(helpers, "is_not_yet")
    this = Path(__file__).resolve()
    names = re.compile(r"\b(?:NOT_YET|is_not_yet)\b")
    users = [
        path.name
        for path in sorted(this.parent.glob("*.py"))
        if path.resolve() != this and names.search(path.read_text(encoding="utf-8"))
    ]
    assert users == []
