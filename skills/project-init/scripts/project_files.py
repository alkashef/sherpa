"""The case of a folder, the merge of files into a repository, and the hashes of a release.

`project_state` says which case a folder is: `empty`, `existing` or `sherpa` (DEC-170).
`merge_files` finds each conflict and makes the new content of each file, and changes nothing
(ADOPT-002, ADOPT-003, DEC-171, DEC-172). `apply_merge` writes a merge that has no open conflict.
`release_hashes` gives the hashes of the files of a release, which the update of a project compares
with its files (SUPD-001, DEC-175).

It asks the human nothing and makes no commit: the callers do that. It only reads git.
"""

import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

STATES: tuple[str, ...] = ("empty", "existing", "sherpa")
# The start of the path of each file that Sherpa owns in a project (DEC-178).
OWNED_PARTS: tuple[str, ...] = (
    "scripts/",
    ".githooks/",
    ".claude/settings.json",
    ".claude/skills/",
    ".claude/plugins/",
    ".github/workflows/",
    "docs/workflow.",
)
BEFORE_SHERPA: str = "docs/reference/before-sherpa"
# The files that git must mark executable: the hook and its launcher.
EXECUTABLES: tuple[str, ...] = (".githooks/pre-commit", "scripts/run-check.sh")

SHERPA_MARKS = ("docs/workflow.md", "scripts/milestones-runner.py")
NO_PROJECT_FILES = {".git", ".claude", ".vscode"}  # an empty folder can have these
WHOLE_FILE = "*"  # the line of a conflict of a whole file
IGNORE = ".gitignore"
ATTRIBUTES = ".gitattributes"
RULES = "CLAUDE.md"
MARKDOWN = (RULES, "README.md")
SETTINGS = ".claude/settings.json"
GOLDEN = "CLAUDE_GOLDEN.md"  # the master of CLAUDE.md in the assets of a release
SECTION_KEY = f"{RULES}#"  # the start of the key of the hash of a section of CLAUDE.md
PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}")  # the builder fills it
CACHES = {"__pycache__", ".ruff_cache"}
LOGS = (".claude", "logs")  # a run writes it, and no release has it
# The files that keep each line of the repository. Sherpa needs each other file whole.
MERGED = (IGNORE, ATTRIBUTES, *MARKDOWN, SETTINGS, "config/sherpa.json")
BINARY = "binary"  # the attribute of git for a file that is no text: it holds `-text`
MACRO = "[attr]"  # the start of a line that gives a name to attributes, and names no path
AGAIN = "# In git the last line wins, so these lines of the repository come again after Sherpa."
WHOLE_BLOCK = re.compile(r"^\s*(?:```|~~~|\|)", re.MULTILINE)  # a block of code or a table
FIRST_WORDS = "This rule of the project comes before the rule of Sherpa"


@dataclass(frozen=True)
class Conflict:
    """A line of the repository that disagrees with a rule of Sherpa."""

    path: str
    line: str  # "*": the whole file
    rule: str

    def key(self) -> str:
        """Return the form of an answer: `<path>|<line>`."""
        return f"{self.path}|{self.line}"


@dataclass(frozen=True)
class Merge:
    """What the start changes: the files to write and to move, and what stops it."""

    files: dict[str, bytes]  # the path and the new content of each file to write
    moved: dict[str, str]  # the path of a file, and its new path below BEFORE_SHERPA
    conflicts: tuple[Conflict, ...]  # those with no answer
    stop: str = ""  # the path of a whole file that the repository keeps


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run a command and capture its output. The caller checks the return code."""
    # S603 is ignored here on purpose: the installer exists to run git and gh. Every argument is a
    # separate list item, and no command goes through a shell.
    return subprocess.run(  # noqa: S603
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _run_git(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a git command that only reads."""
    # With no optional lock, `git status` does not write the index: a refusal changes nothing.
    return run([shutil.which("git") or "git", "--no-optional-locks", *args], folder)


def read_git(folder: Path, *args: str) -> str:
    """Return the output of a git command that only reads. Raise ValueError when git fails."""
    result = _run_git(folder, *args)
    if result.returncode != 0:
        raise ValueError(f"`git {args[0]}` failed in {folder}: {result.stderr.strip()}")
    return result.stdout


# The case of a folder.


def project_state(folder: Path) -> str:
    """Return the case of a folder: one of STATES (DEC-170).

    Raises:
        ValueError: The folder is no case. The message names the cause and the command that
            repairs it.
    """
    if any((folder / mark).is_file() for mark in SHERPA_MARKS):
        return "sherpa"
    extra = sorted(p.name for p in folder.iterdir() if p.name not in NO_PROJECT_FILES)
    if not extra:
        return "empty"
    _check_repository(folder, f"{folder} already holds {', '.join(extra[:5])}")
    return "existing"


def _check_repository(folder: Path, holds: str) -> None:
    """Raise ValueError unless the folder is a repository with a commit and no change."""
    if not (folder / ".git").exists():
        raise ValueError(
            f"{holds}, and it is not the root of a git repository. Open the root folder, or run "
            "`git init` and commit the files. Then start again."
        )
    changes = read_git(folder, "status", "--porcelain", "--untracked-files=normal").splitlines()
    if _run_git(folder, "rev-parse", "--verify", "HEAD").returncode != 0:
        raise ValueError(
            f"{holds}, and git has no commit. Run `git add` and `git commit` for the files. "
            "Then start again."
        )
    if changes:
        names = ", ".join(line[3:] for line in changes[:5])
        raise ValueError(
            f"{folder} has changes that are not in a commit: {names}. Run `git commit` or "
            "`git stash --include-untracked`. Then start again."
        )


# The answers of the human.


class _Answers:
    """The answers of the human for one repository, and the conflicts that have none yet."""

    def __init__(self, folder: Path, keep: Collection[str], take: Collection[str]) -> None:
        self.folder = folder
        self.keep = set(keep)
        self.take = set(take)
        self.known: set[str] = set()  # the keys that name a conflict or a line
        self.open: list[Conflict] = []

    def ask(self, conflict: Conflict) -> str:
        """Return `keep` or `take`. With no answer, record the conflict and return an empty text."""
        key = conflict.key()
        self.known.add(key)
        if key in self.keep:
            return "keep"
        if key in self.take:
            return "take"
        if conflict not in self.open:
            self.open.append(conflict)
        return ""

    def check(self) -> None:
        """Raise ValueError for a line with two answers, and for an answer that names no line."""
        if both := sorted(self.keep & self.take):
            raise ValueError(f"these lines have the answers --keep and --take: {', '.join(both)}")
        if unknown := sorted((self.keep | self.take) - self.known):
            raise ValueError(f"these answers name no conflict and no line: {', '.join(unknown)}")


# The files of lines: .gitignore and .gitattributes.


def _is_rule(line: str) -> bool:
    """Return True for a line that is not blank and not a comment."""
    return bool(line.strip()) and not line.startswith("#")


def _with_lines(text: str, sherpa: str, dropped: Collection[str]) -> str:
    """Add each line of Sherpa that the text does not have at its end, but no dropped line."""
    have = {line.rstrip() for line in text.splitlines()} | set(dropped)
    new = [line for line in sherpa.splitlines() if not line.strip() or line not in have]
    block = re.sub(r"\n{3,}", "\n\n", "\n".join(new)).strip("\n")
    parts = [part for part in (text.rstrip("\n"), block) if part]
    return "\n\n".join(parts) + "\n" if block else text


def _hidden(folder: Path, lines: Iterable[str]) -> dict[str, list[str]]:
    """Return a tracked file for each ignore line that hides one, with the lines that hide it."""
    rules = [line for line in lines if _is_rule(line)]
    again = [f"--exclude={line}" for line in rules if line.startswith("!")]
    found: dict[str, list[str]] = {}
    for line in rules:
        if line.startswith("!"):
            continue
        options = ["--cached", "--ignored", "-z", f"--exclude={line}", *again]
        tracked = read_git(folder, "ls-files", *options)
        if tracked:
            found.setdefault(tracked.split("\0")[0], []).append(line)
    return found


def _merge_ignore(answers: _Answers, text: str, sherpa: str) -> str:
    """Merge .gitignore. A line of Sherpa that ignores a tracked file is a conflict."""
    have = {line.rstrip() for line in text.splitlines()}
    new = [line for line in sherpa.splitlines() if line not in have]
    dropped: list[str] = []
    for name, lines in _hidden(answers.folder, new).items():
        rule = f"{', '.join(lines)} (it ignores this file, which git tracks)"
        if answers.ask(Conflict(IGNORE, name, rule)) == "keep":
            dropped += lines
    return _with_lines(text, sherpa, dropped)


def _attributes(line: str) -> dict[str, str]:
    """Return each attribute that a line of .gitattributes sets, with its value."""
    words = line.split()[1:]
    if BINARY in words:
        words = ["-text", *words]
    return {
        word.lstrip("-!").partition("=")[0]: word[0] if word[0] in "-!" else word.partition("=")[2]
        for word in words
    }


def _overriding(line: str, later: Iterable[str]) -> str:
    """Return the later rule that gives an attribute of the line another value, or an empty text.

    A later rule counts when its pattern matches each path of the line. When more than one sets the
    attribute, the last one counts, as in git.
    """
    path = line.split()[0]
    last: dict[str, str] = {}
    for rule in later:
        pattern = rule.split()[0]
        # A pattern with no `/` matches the name of a file in each folder.
        if fnmatchcase(path if "/" in pattern else path.rpartition("/")[2], pattern):
            last |= dict.fromkeys(_attributes(rule), rule)
    own = _attributes(line).items()
    hits = [last[key] for key, value in own if key in last and _attributes(last[key])[key] != value]
    return hits[0] if hits else ""


def _same_rule(line: str, rule: str) -> bool:
    """Return True when two lines of .gitattributes have the same words in any order."""
    return set(line.split()) == set(rule.split())


def _settle_attributes(
    answers: _Answers, lines: list[str], rules: list[str]
) -> tuple[set[str], set[str]]:
    """Ask about each line that disagrees. Return the lines and the rules of Sherpa that lose."""
    have = {rule for rule in rules if any(_same_rule(line, rule) for line in lines)}
    later = [rule for rule in rules if rule not in have]
    taken: set[str] = set()
    dropped = set(have)
    for line in lines:
        same = [rule for rule in rules if rule.split()[0] == line.split()[0]]
        # The rules of Sherpa are for text files, so a line with `binary` is no question.
        rule = same[0] if same else "" if BINARY in line.split() else _overriding(line, later)
        if not rule or _same_rule(line, rule):
            continue
        answer = answers.ask(Conflict(ATTRIBUTES, line.strip(), rule))
        if answer == "take":
            taken.add(line)
        if answer == "keep" and same:
            dropped.add(rule)
    return taken, dropped


def _merge_attributes(answers: _Answers, text: str, sherpa: str) -> str:
    """Merge .gitattributes. A line that a rule of Sherpa changes is a conflict.

    In git, the last line that sets an attribute of a path wins, and the rules of Sherpa go at the
    end. Thus the lines that stay and that a rule overrides come again after the rules, with each
    line below them, in their order.
    """
    lines = [x for x in text.splitlines() if _is_rule(x) and not x.startswith(MACRO)]
    rules = [line for line in sherpa.splitlines() if _is_rule(line)]
    taken, dropped = _settle_attributes(answers, lines, rules)
    left = "".join(x for x in text.splitlines(keepends=True) if x.rstrip("\n") not in taken)
    merged = _with_lines(left, sherpa, dropped)
    stay = [line for line in lines if line not in taken]
    later = [rule for rule in rules if rule not in dropped]
    lost = [number for number, line in enumerate(stay) if _overriding(line, later)]
    return "\n".join([merged, AGAIN, *stay[lost[0] :]]) + "\n" if lost else merged


# The Markdown files: CLAUDE.md and README.md.


def _section_lines(text: str) -> list[tuple[str, list[str]]]:
    """Return the heading and the lines of each `## ` section, with no change of a line.

    The first item has no heading: it holds the lines before the first section.
    """
    lines: list[str] = []
    found = [("", lines)]
    fence = ""
    for line in text.split("\n"):
        mark = line.lstrip()[:3]
        if mark in {"```", "~~~"} and fence in {"", mark}:
            fence = "" if fence else mark
        if line.startswith("## ") and not fence:
            lines = []
            found.append((line[3:].strip(), lines))
        lines.append(line)
    return found


def split_sections(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Return the text before the first `## ` section, and the heading and the text of each one.

    A heading has no marks. The text of a section starts with the line of its heading, and no text
    has a blank line at its ends. A `## ` line in a block of code is no heading.
    """
    first, *found = [(name, "\n".join(lines).strip()) for name, lines in _section_lines(text)]
    return first[1], found


def sections(text: str) -> dict[str, str]:
    """Return the heading of each `## ` section, without its marks, and the text of the section."""
    return dict(split_sections(text)[1])


def _settled_lines(answers: _Answers, path: str, text: str) -> tuple[str, list[str]]:
    """Remove each line with the answer `take`. Return the text and the lines to keep."""
    keys = [f"{path}|{line.strip()}" for line in text.split("\n")]
    answers.known.update(keys)
    left = [x for key, x in zip(keys, text.split("\n"), strict=True) if key not in answers.take]
    kept = [key.removeprefix(f"{path}|") for key in dict.fromkeys(keys) if key in answers.keep]
    return "\n".join(left), kept


def _missing_text(own: str, sherpa: str) -> str:
    """Return the lines of a section of Sherpa that a section does not have, with no heading.

    A block of code or a table that lacks a line comes whole, because a part of it has no meaning.
    """
    have = {line.rstrip() for line in own.splitlines()}
    blocks: list[str] = []
    for block in re.split(r"\n{2,}", sherpa.partition("\n")[2].strip("\n")):
        new = [line for line in block.split("\n") if line.rstrip() not in have]
        blocks.append(block if new and WHOLE_BLOCK.search(block) else "\n".join(new))
    return "\n\n".join(block for block in blocks if block)


def _with_section(own: str, sherpa: str) -> str:
    """Add the lines of a section of Sherpa that a section does not have at its end."""
    new = _missing_text(own, sherpa)
    text = own.rstrip("\n")
    return f"{text}\n\n{new}{own[len(text) :]}" if new else own


def _merge_markdown(answers: _Answers, path: str, text: str, sherpa: str) -> str:
    """Add the lines of Sherpa to each section that both have, and each other section at the end."""
    text, kept = _settled_lines(answers, path, text)
    left = {heading.casefold(): body for heading, body in sections(sherpa).items()}
    own = [(heading, "\n".join(lines)) for heading, lines in _section_lines(text)]
    text = "\n".join(_with_section(body, left.pop(name.casefold(), "")) for name, body in own)
    if left:
        text = "\n\n".join(part for part in (text.rstrip("\n"), *left.values()) if part) + "\n"
    return _first_in_project(text, kept) if path == RULES and kept else text


def _first_in_project(text: str, lines: Iterable[str]) -> str:
    """Add the lines that the human keeps to the section Project of CLAUDE.md (DEC-172)."""
    bodies = [body for heading, body in sections(text).items() if heading.casefold() == "project"]
    if not bodies:
        raise ValueError(f"{RULES} has a block of code with no end. Repair and commit it.")
    rules = [f"- {FIRST_WORDS}: {line.removeprefix('- ')}" for line in lines]
    return text.replace(bodies[0], "\n".join([bodies[0], *rules]), 1)


# The JSON files: the settings of Claude Code and config/sherpa.json.


def _json_object(path: str, text: str) -> dict[str, Any]:
    """Return the object of a JSON text. Raise ValueError with the path when it has none."""
    text = text.removeprefix("\ufeff").strip()
    if not text.startswith("{"):
        raise ValueError(f"{path} holds no JSON object. Repair and commit it.")
    try:
        value: dict[str, Any] = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON ({error}). Repair and commit it.") from error
    return value


def _tool_and_calls(rule: str) -> tuple[str, str]:
    """Split a permission rule into its tool and the pattern of its calls (`*`: each call)."""
    tool, _, calls = rule.partition("(")
    calls = calls.removesuffix(")")
    if calls.endswith(":*"):  # the older form of ` *`
        calls = calls.removesuffix(":*") + " *"
    return tool, calls or "*"


def _covers(wide: str, rule: str) -> bool:
    """Return True when a permission rule matches each call that the other rule matches.

    `Bash(git push *--force*)` covers `Bash(git push --force *)`. A `*` of the other rule stands
    for any text, so only a `*` of the wide rule can match it.
    """
    tool, pattern = _tool_and_calls(wide)
    other, calls = _tool_and_calls(rule)
    parts = (re.escape(part) for part in pattern.split("*"))
    return tool == other and re.fullmatch(".*".join(parts), calls, re.DOTALL) is not None


def _rules(settings: dict[str, Any], kind: str) -> list[str]:
    """Return the rules of the list `allow`, `ask` or `deny` of the settings."""
    permissions = settings.get("permissions")
    rules = permissions.get(kind) if isinstance(permissions, dict) else None
    return [r for r in rules if isinstance(r, str)] if isinstance(rules, list) else []


def _drop(settings: dict[str, Any], kind: str, rule: str) -> None:
    """Remove a rule from a list of the settings."""
    rules = settings["permissions"][kind]
    rules[:] = [item for item in rules if item != rule]


def _disagreements(
    own: dict[str, Any], sherpa: dict[str, Any]
) -> dict[str, list[tuple[str, str, str]]]:
    """Return each rule of the repository that Sherpa has in an opposite list.

    Each value has the list of the repository, the list of Sherpa and the rule of Sherpa. A rule of
    Sherpa that the repository has in the same list is no disagreement.
    """
    found: dict[str, list[tuple[str, str, str]]] = {}
    for kind, other in (("allow", "deny"), ("allow", "ask"), ("deny", "allow"), ("ask", "allow")):
        new = [rule for rule in _rules(sherpa, other) if rule not in _rules(own, other)]
        for rule in _rules(own, kind):
            # The rule that refuses or asks must cover the rule that allows.
            hits = [r for r in new if (_covers(r, rule) if kind == "allow" else _covers(rule, r))]
            if hits:
                found.setdefault(rule, []).extend((kind, other, hit) for hit in hits)
    return found


def _settle_rules(answers: _Answers, own: dict[str, Any], sherpa: dict[str, Any]) -> None:
    """Ask about each permission rule that disagrees, and remove the rule that loses."""
    for line, hits in _disagreements(own, sherpa).items():
        rule = ", ".join(f"{other} {hit}" for _, other, hit in hits)
        answer = answers.ask(Conflict(SETTINGS, line, rule))
        for kind, other, hit in hits:
            if answer == "keep":
                _drop(sherpa, other, hit)
            if answer == "take":
                _drop(own, kind, line)


def _shown(name: str, value: object) -> str:
    """Return a key and its value on one line, with no quotes around a text."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return " ".join(f"{name}: {text}".split())


def _joined(
    takes: Callable[[str, str], bool], own: dict[str, Any], sherpa: dict[str, Any], above: str = ""
) -> dict[str, Any]:
    """Join two JSON objects. `takes` says if the value of Sherpa wins over another value."""
    merged = dict(own)
    for key, value in sherpa.items():
        mine = own.get(key, value)
        name = f"{above}{key}"
        if isinstance(mine, dict) and isinstance(value, dict):
            merged[key] = _joined(takes, mine, value, f"{name}.")
        elif isinstance(mine, list) and isinstance(value, list):
            merged[key] = [*mine, *(item for item in value if item not in mine)]
        elif json.dumps(mine) == json.dumps(value):
            merged[key] = mine
        else:
            merged[key] = value if takes(_shown(name, mine), _shown(name, value)) else mine
    return merged


def _merge_json(answers: _Answers, path: str, text: str, sherpa: str) -> str:
    """Add the items and the keys of Sherpa that a JSON file does not have."""
    own, new = _json_object(path, text), _json_object(path, sherpa)
    before = json.dumps(own)
    if path == SETTINGS:
        _settle_rules(answers, own, new)

    def takes(line: str, rule: str) -> bool:
        return answers.ask(Conflict(path, line, rule)) == "take"

    merged = _joined(takes, own, new)
    if json.dumps(merged) == before:
        return text
    indent = re.search(r"^([ \t]+)\S", text, re.MULTILINE)
    return json.dumps(merged, indent=indent[1] if indent else 2, ensure_ascii=False) + "\n"


# The hashes of a release.


def text_hash(data: bytes) -> str:
    """Return the SHA-256 of a text with LF line ends (DEC-175)."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def golden_text(golden: str) -> str:
    """Return the sections of the golden master as CLAUDE.md holds them: with no comment."""
    text = re.sub(r"<!--.*?-->[ \t]*\n?", "", golden, flags=re.DOTALL)
    body = text[text.index("\n## ") + 1 :]
    return re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"


def _section_hashes(golden: Path) -> dict[str, str]:
    """Return the hash of each section of the golden master that has no placeholder."""
    text = golden_text(golden.read_text(encoding="utf-8"))
    return {
        f"{SECTION_KEY}{heading}": text_hash(body.encode("utf-8"))
        for heading, body in sections(text).items()
        if not PLACEHOLDER.search(body)
    }


def _copied_hashes(assets: Path) -> dict[str, str]:
    """Return the hash of each file of the assets that a project gets as it is.

    The builder of a release fills each file with a placeholder, and it makes CLAUDE.md from the
    golden master and its copies. It copies each other file, at the same path.
    """
    found: dict[str, str] = {}
    for path in sorted(assets.rglob("*")):
        name = path.relative_to(assets)
        skipped = CACHES & set(name.parts) or name.parts[:2] == LOGS or name.name.startswith(GOLDEN)
        if skipped or not path.is_file():
            continue
        data = path.read_bytes()
        if not PLACEHOLDER.search(data.decode("utf-8", errors="replace")):
            found[name.as_posix()] = text_hash(data)
    return found


def release_hashes(assets: Path) -> dict[str, str]:
    """Return the hashes of a release from its `assets/` folder (DEC-175).

    Each key is the path of a file in a project, or `CLAUDE.md#<heading>` for a section.
    """
    return {**_copied_hashes(assets), **_section_hashes(assets / GOLDEN)}


# The merge of all the files.


def text_of(path: str, data: bytes) -> str:
    """Return the text of a file with LF line ends. Raise ValueError when it is not UTF-8."""
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path} is not UTF-8 text. Save it as UTF-8 and commit it.") from error


def _merge_text(answers: _Answers, path: str, own: bytes, sherpa: bytes) -> bytes:
    """Merge a file that keeps each line of the repository, with its form of a line end."""
    text, new = text_of(path, own), text_of(path, sherpa)
    if path == IGNORE:
        merged = _merge_ignore(answers, text, new)
    elif path == ATTRIBUTES:
        merged = _merge_attributes(answers, text, new)
    elif path in MARKDOWN:
        merged = _merge_markdown(answers, path, text, new)
    else:
        merged = _merge_json(answers, path, text, new)
    if merged == text:
        return own
    return (merged.replace("\n", "\r\n") if b"\r\n" in own else merged).encode("utf-8")


def _ask_whole_file(answers: _Answers, path: str, own: bytes, sherpa: bytes) -> None:
    """Ask about a file that Sherpa needs whole. The same text is no question."""
    if not own.strip() or own.replace(b"\r\n", b"\n") == sherpa.replace(b"\r\n", b"\n"):
        return
    moved = f"{BEFORE_SHERPA}/{path}"
    rule = f"Sherpa needs its own file here (--take moves your file to {moved})"
    answer = answers.ask(Conflict(path, WHOLE_FILE, rule))
    if answer == "take" and (answers.folder / moved).exists():
        raise ValueError(f"{moved} already exists. Rename it and commit the change.")


def check_place(folder: Path, path: str) -> None:
    """Raise ValueError when Sherpa cannot write its file at this path of the repository."""
    place = folder / path
    parents = [folder / parent for parent in Path(path).parents]
    blocked = [p for p in parents if p.exists() and not p.is_dir()]
    if place.is_dir():
        blocked.append(place)
    if blocked:
        name = blocked[0].relative_to(folder).as_posix()
        raise ValueError(f"Sherpa needs the file {path}, but {name} is in its place. Rename it.")
    if not place.resolve().is_relative_to(folder.resolve()):
        raise ValueError(f"{path} is a link that leads out of the repository. Remove the link.")


def _merge_file(answers: _Answers, path: str, sherpa: bytes) -> bytes | None:
    """Return the new content of one file, or None when the file does not change."""
    check_place(answers.folder, path)
    place = answers.folder / path
    there = place.is_file()
    own = place.read_bytes() if there else b""
    # A new .gitignore can hide a tracked file too.
    if path == IGNORE or (there and path in MERGED):
        new = _merge_text(answers, path, own, sherpa)
    else:
        _ask_whole_file(answers, path, own, sherpa)
        new = sherpa
    return None if there and new == own else new


def merge_files(
    folder: Path, sherpa: Mapping[str, bytes], keep: Collection[str], take: Collection[str]
) -> Merge:
    """Merge the files of Sherpa with those of an existing repository. It changes no file.

    Args:
        folder: The root of the repository.
        sherpa: The path and the content of each file of Sherpa.
        keep: The conflicts that the repository wins, as `<path>|<line>`.
        take: The conflicts that Sherpa wins, in the same form.

    Raises:
        ValueError: A file cannot be merged, or an answer names no line.
    """
    answers = _Answers(folder, keep, take)
    merged = {path: _merge_file(answers, path, data) for path, data in sherpa.items()}
    files = {path: data for path, data in merged.items() if data is not None}
    answers.check()
    whole = {f"{path}|{WHOLE_FILE}": path for path in sherpa if path not in MERGED}
    stops = [path for key, path in whole.items() if key in answers.keep]
    moved = {p: f"{BEFORE_SHERPA}/{p}" for key, p in whole.items() if key in answers.take}
    return Merge(files, moved, tuple(answers.open), stops[0] if stops else "")


def apply_merge(folder: Path, merge: Merge) -> None:
    """Move and write the files of a merge. Refuse a merge with an open conflict or a stop."""
    if merge.conflicts or merge.stop:
        raise ValueError("a merge with an open conflict changes no file")
    for path, new in merge.moved.items():
        (folder / new).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).rename(folder / new)
    for path, data in merge.files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(data)
