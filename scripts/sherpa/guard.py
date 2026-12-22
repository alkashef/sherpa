"""The guard of a session: the hook before each tool, and the repair after a session.

GUARD-002 to GUARD-004, by DEC-011 and DEC-055. Claude Code starts this script before each tool,
with the JSON of the tool call on stdin (`.claude/settings.json`). In a session of a run, the
variable SHERPA_ROLE gives the role (section 3.6 of the design). For a role, the hook refuses:

- a change of a file outside the files of the role;
- a path outside the project and the temporary folder, also for a read, but not a read of the
  tool outputs that Claude Code saves (DEC-058);
- a git command that changes something;
- an install with the program of the `install` row of the Tools table;
- for the role `build`, each call that names the folder of the hidden scenarios (SCEN-001,
  DEC-128).

With no role, a person works, and the hook refuses only an edit while a run works. A run is the
file `.claude/logs/runner.lock` with the process ID of a runner that is alive and that started
before the lock was written (DEC-104).

A refusal is a JSON `deny` decision with exit code 0, and a permit prints nothing. For a role, a
fault of the guard refuses the call (DEC-059). A shell command can go around the hook, so
`run_session` calls `snapshot` before a session and `restore` after it.
"""

import ctypes
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

# A hook starts this file as a script: the package `sherpa` and `check.py` are in the folder above.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import check

    from sherpa import documents
except Exception as fault:
    # A session can break check.py through the shell. The guard must then refuse, not permit.
    if __name__ != "__main__" or not os.environ.get("SHERPA_ROLE"):
        raise
    answer = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"The guard cannot start: {fault!r}",
    }
    print(json.dumps({"hookSpecificOutput": answer}))
    raise SystemExit(0) from fault

ROOT: Final = Path(__file__).resolve().parents[2]  # the project of the hook
ROLE_VARIABLE: Final = "SHERPA_ROLE"
LOGS: Final = ".claude/logs/"  # the log of the run: the runner writes it during a session
RUNNER_LOCK: Final = Path(".claude") / "logs" / "runner.lock"  # the runner's process ID
PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000
STILL_ACTIVE: Final = 259  # the exit code of a Windows process that still runs
FILETIME_AT_EPOCH: Final = 116_444_736_000_000_000  # a Windows FILETIME at 1970-01-01 UTC
FILETIME_STEPS: Final = 10_000_000  # the steps of 100 nanoseconds in one second
# The seconds that a file time can be early: a FAT file system keeps it in steps of 2 seconds.
LOCK_TIME_MARGIN: Final = 2.0
CASELESS: Final = sys.platform == "win32"  # Windows does not compare the case of a file name
CHANGE_TOOLS: Final = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
SHELL_TOOLS: Final = frozenset({"Bash", "PowerShell"})
PATH_KEYS: Final = ("file_path", "notebook_path", "path")
CONFIG_VARIABLE: Final = "CLAUDE_CONFIG_DIR"  # the config folder of Claude Code, else ~/.claude
SAVED_OUTPUTS: Final = "projects"  # Claude Code saves a long tool output below it, to be read
TEST_FILES: Final = "test-files"
LOCKED_FILES: Final = "locked-files"
# The files that the role build may not change, after the test files and the locked files.
BUILD_CLOSED: Final = ("docs/", ".claude/", ".githooks/", ".github/", "scripts/")
BUILD_OPEN: Final = "docs/user/"
BUILD_CLOSED_FILES: Final = ("CLAUDE.md",)
GIT_FOLDER: Final = ".git"
# The words of a shell command: a separator is a word of these signs only.
SEPARATORS: Final = "();<>|&{}\n"
NESTING: Final = 2  # a word with a space, such as the text of `-c`, is read as a command too
PROGRAM_ENDS: Final = (".exe", ".cmd", ".bat", ".com", ".ps1")
SHELL_PROGRAMS: Final = frozenset({"cmd", "sh", "bash", "powershell", "pwsh"})
# A program that only changes the folder: a set-up step of the `install` row, not its program.
FOLDER_PROGRAMS: Final = frozenset(
    {"cd", "chdir", "pushd", "popd", "set-location", "sl", "push-location", "pop-location"}
)
# A command substitution runs its text as a command, also in quotes: `$(...)` and backticks.
SUBSTITUTION_START: Final = re.compile(r"\$\(")
BACKTICKS: Final = re.compile(r"`([^`]+)`")
TEXT_RUNNERS: Final = frozenset({"iex", "invoke-expression"})  # they run their text as a command
# A word before the program of a simple command that starts the next word, or a keyword.
PREFIXES: Final = frozenset(
    {"call", "start", "start-process", "saps", "exec", "env", "command", "builtin", "nohup",
     "time", "xargs", "if", "then", "else", "elif", "do", "while", "until", "!", ".",
     *TEXT_RUNNERS}
)  # fmt: skip
ASSIGNMENT: Final = re.compile(r"^[A-Za-z_]\w*=")  # `NAME=value` before a program of sh
OPTION: Final = re.compile(r"^(?:-|/[A-Za-z?]{1,2}$)")
INSTALL: Final = "install"
INSTALL_VERBS: Final = frozenset({INSTALL, "i", "add"})  # the first argument of an install
# The options of git before its command that take a value as the next word.
GIT_VALUE_OPTIONS: Final = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
)
GIT_READS: Final = frozenset(
    {
        "status", "diff", "log", "show", "blame", "annotate", "grep", "ls-files", "ls-tree",
        "ls-remote", "rev-parse", "rev-list", "cat-file", "describe", "shortlog", "show-ref",
        "for-each-ref", "merge-base", "name-rev", "whatchanged", "version", "help", "cherry",
        "count-objects", "check-ignore", "check-attr", "diff-tree", "diff-files", "diff-index",
        "range-diff", "show-branch", "var", "verify-commit", "verify-tag",
    }
)  # fmt: skip
# A git command that only reads when each of its arguments is one of these.
GIT_LISTS: Final = {
    "branch": frozenset(
        {"-a", "-r", "-v", "-vv", "-l", "--list", "--all", "--remotes", "--verbose",
         "--show-current"}
    ),
    "tag": frozenset({"-l", "--list"}),
}  # fmt: skip
# A git command that only reads when its first argument is one of these ("": no argument).
GIT_FIRST_READS: Final = {
    "stash": frozenset({"list", "show"}),
    "remote": frozenset({"", "show", "get-url"}),
    "config": frozenset({"--get", "--get-all", "--get-regexp", "--list", "-l", "get", "list"}),
    "worktree": frozenset({"list"}),
    "reflog": frozenset({"", "show"}),
    "notes": frozenset({"list", "show"}),
    "submodule": frozenset({"status"}),
}
GIT_VERBOSE: Final = frozenset({"-v", "--verbose"})  # before a subcommand: `git remote -v add`
GIT_WRITES_A_FILE: Final = "--output"  # such as `git diff --output=FILE`
# The files that git ignores and that a later session loads: the repair reads them too.
SESSION_SETTINGS: Final = (".claude/settings.local.json",)
# The files of git that a session can change to turn off a check or to hide a file: the repair
# reads them too. Git and the runner change the other files of `.git/` (DEC-062).
GIT_FILES: Final = (".git/config", ".git/info/exclude")
GIT_EXCLUDE: Final = ".git/info/exclude"
# The files of ignore rules in the folders of a project, also those that git ignores (DEC-063).
# On Windows, git reads `.GITIGNORE` as `.gitignore`, so the pattern does not compare the case.
IGNORE_FILES: Final = f":(glob{',icase' if CASELESS else ''})**/.gitignore"
# The hidden scenarios (SCEN-001, DEC-128): `<home>/.sherpa/<project>-<hash>/scenarios/`.
HIDDEN_BASE: Final = ".sherpa"
SCENARIOS: Final = "scenarios"
HASH_DIGITS: Final = 8
# The name of the folder of the hidden scenarios in a text, in any form of a path (DEC-128).
HIDDEN_NAME: Final = re.compile(r"\.sherpa(?![\w.-])", re.IGNORECASE)
# The fields of a tool input that can name a folder to read: a command and a search (DEC-133).
HIDDEN_KEYS: Final = ("command", "pattern", "glob")
HIDDEN_ROLE: Final = "build"  # the role that may not read a hidden scenario


def fold(text: str) -> str:
    """Return the text as the file system compares it: with no case on Windows."""
    return text.casefold() if CASELESS else text


@dataclass(frozen=True)
class Rules:
    """The files that one role may change, from the Tools table of the project (DEC-011)."""

    role: str
    tests: re.Pattern[str] | None
    locked: re.Pattern[str] | None

    def allows(self, name: str) -> bool:
        """Tell if the role may change the file, as a path below the root with `/`."""
        if not name or fold(name.split("/")[0]) == fold(GIT_FOLDER):
            return False
        if self.role == "test":
            return found_in(self.tests, name)
        if self.role == "build":
            protected = found_in(self.tests, name) or found_in(self.locked, name)
            return not (protected or closed_to_build(name))
        return False


def found_in(pattern: re.Pattern[str] | None, name: str) -> bool:
    """Tell if the patterns of a Files cell select the file."""
    return pattern is not None and pattern.fullmatch(name) is not None


def closed_to_build(name: str) -> bool:
    """Tell if section 3.6 closes the file to the role build: docs, settings, hooks and scripts."""
    key = fold(name)
    if key.startswith(fold(BUILD_OPEN)):
        return False
    closed = tuple(fold(folder) for folder in BUILD_CLOSED)
    return key.startswith(closed) or key in {fold(file) for file in BUILD_CLOSED_FILES}


def files_pattern(tool: documents.Tool | None) -> re.Pattern[str] | None:
    """Return one regular expression for the Files cell of a row, or None for no file."""
    if tool is None or not tool.files:
        return None
    flags = re.IGNORECASE if CASELESS else 0
    return re.compile("|".join(f"(?:{check.pattern_regex(p)})" for p in tool.files), flags)


def rules_of(root: Path, role: str) -> Rules:
    """Return the rules of the role from the rows `test-files` and `locked-files`.

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    table = documents.tools(root)
    return Rules(role, files_pattern(table.get(TEST_FILES)), files_pattern(table.get(LOCKED_FILES)))


def below(base: Path, path: Path) -> str | None:
    """Return the full path as a path below the base with `/`, or None if it is not below it."""
    try:
        return path.relative_to(base).as_posix()
    except ValueError:  # the path is not below the base
        return None


def full_path(root: Path, path: str) -> Path:
    """Return the full path of a path of a tool: a relative path is below the root."""
    given = Path(path)
    return (given if given.is_absolute() else root / given).resolve()


def may_change(root: Path, role: str, path: str) -> bool:
    """Tell if the role may change the file: a path below the root, or a full path (DEC-011).

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    name = below(root.resolve(), full_path(root.resolve(), path))
    return name is not None and rules_of(root, role).allows(name)


# The words of a shell command.


def words_of(command: str) -> list[str]:
    """Return the words of a shell command, and its separators as words of their own.

    No sign escapes another, so a Windows path keeps its backslashes. A quote with no end splits
    the command at its spaces.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.escape = ""
    try:
        return list(lexer)
    except ValueError:  # a quote with no end
        return re.findall(r"[^\s();<>|&{}\"']+|[();<>|&{}\n]+", command)


def commands_of(command: str, depth: int = 0) -> list[list[str]]:
    """Return the simple commands of a shell command, each one as its words.

    In a command that starts a shell or runs its text (`cmd /c`, `sh -c`, `iex`), a word with a
    space is also read as a command, so that `cmd /c "git push"` is a git command and
    `rg "git push" src` is not. The text of each command substitution is a command too.
    """
    outer: list[list[str]] = [[]]
    for word in words_of(command):
        if word and not word.strip(SEPARATORS):
            outer.append([])
        else:
            outer[-1].append(word)
    simple = [words for words in outer if words]
    inner = [
        nested
        for words in simple
        if depth < NESTING and _runs_text(words)
        for word in words
        if any(sign.isspace() for sign in word)
        for nested in commands_of(word, depth + 1)
    ]
    # The text of a substitution is shorter than the command, so this ends with no depth limit.
    substituted = [
        nested for text in _substitutions(command) for nested in commands_of(text, depth)
    ]
    return simple + inner + substituted


def _substitutions(command: str) -> list[str]:
    """Return the text of each command substitution: `$(...)` and `...` in backticks.

    A substitution runs also in double quotes, so the quotes do not hide it. A `$(` with no end
    takes the rest of the command.
    """
    found = BACKTICKS.findall(command)
    for match in SUBSTITUTION_START.finditer(command):
        depth, end = 0, len(command)
        for index in range(match.end() - 1, len(command)):
            depth += {"(": 1, ")": -1}.get(command[index], 0)
            if depth == 0:
                end = index
                break
        found.append(command[match.end() : end])
    return found


def program_name(word: str) -> str:
    """Return the name of the program of a word: no folder, no case and no end such as `.exe`."""
    name = re.split(r"[\\/]", word)[-1].casefold()
    stem, dot, end = name.rpartition(".")
    return stem if dot and f".{end}" in PROGRAM_ENDS else name


def _program_at(words: Sequence[str]) -> int:
    """Return the index of the program of a simple command, or the number of its words for none.

    The program is the first word after the prefixes (`call`, `Start-Process`, `then`), the
    variables of sh (`NAME=value`), and a shell with its options (`cmd /c`, `powershell -Command`).
    """
    starter = False
    for index, word in enumerate(words):
        name = program_name(word)
        starts = name in PREFIXES or name in SHELL_PROGRAMS
        skipped = not word or ASSIGNMENT.match(word) or (starter and OPTION.match(word))
        if not (starts or skipped):
            return index
        starter = starter or starts
    return len(words)


def _runs_text(words: Sequence[str]) -> bool:
    """Tell if a simple command starts a shell or runs its text, before or as its program."""
    first = words[: _program_at(words) + 1]
    return any(program_name(word) in SHELL_PROGRAMS | TEXT_RUNNERS for word in first)


def git_command(words: Sequence[str]) -> tuple[str, list[str]]:
    """Return the command of git and its arguments, from the words after `git`.

    The options before the command, such as `-C <folder>`, are not the command. A git with no
    command, such as `git --version`, gives "".
    """
    index = 0
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in GIT_VALUE_OPTIONS else 1
    if index >= len(words):
        return "", []
    return words[index], list(words[index + 1 :])


def git_changes(words: Sequence[str]) -> bool:
    """Tell if the words after `git` are a git command that can change something.

    Only a known reading command reads. Each other command, also an alias, changes.
    """
    name, arguments = git_command(words)
    if not name:
        return False
    if any(word.startswith(GIT_WRITES_A_FILE) for word in arguments):
        return True
    if name in GIT_READS:
        return False
    if name in GIT_LISTS:
        return not set(arguments) <= GIT_LISTS[name]
    if name in GIT_FIRST_READS:
        rest = list(arguments)
        while rest and rest[0] in GIT_VERBOSE:  # `git remote -v add`: the subcommand is `add`
            rest.pop(0)
        return (rest[0] if rest else "") not in GIT_FIRST_READS[name]
    return True


def _program_words(words: Sequence[str]) -> list[str]:
    """Return the words of a command that can be its program: no option and no shell."""
    return [
        word
        for word in words
        if not OPTION.match(word) and program_name(word) not in SHELL_PROGRAMS
    ]


def _row_programs(words: Sequence[str]) -> set[str]:
    """Return the programs that one simple command of the `install` row gives (DEC-061).

    They are its first program that is not a shell, and the word before `install`. A command that
    only changes the folder (`cd web`) gives none, and so does a shell with quoted text: the text
    is a simple command of its own.
    """
    programs = _program_words(words)
    if (
        not programs
        or any(sign.isspace() for sign in programs[0])
        or program_name(programs[0]) in FOLDER_PROGRAMS
    ):
        return set()
    names = {program_name(programs[0])}
    found = [index for index, word in enumerate(words) if word.casefold() == INSTALL]
    if found and found[0] > 0 and not OPTION.match(words[found[0] - 1]):
        names.add(program_name(words[found[0] - 1]))
    return names


def install_programs(root: Path) -> frozenset[str]:
    """Return the programs of the `install` row: the programs of each of its simple commands.

    A shell that starts the program, such as `cmd /c` or `sh -c`, is not the program (DEC-015):
    when the row gives its command as quoted text to a shell, the program is the one of that text.
    A set-up step that changes the folder (`cd web &&`, `Set-Location web;`) gives no program.
    So `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` gives `python` and
    `pip` (DEC-061).

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    tool = documents.tools(root).get(INSTALL)
    if tool is None or not tool.command:
        return frozenset()
    return frozenset(name for words in commands_of(tool.command) for name in _row_programs(words))


def _installs(arguments: Sequence[str]) -> bool:
    """Tell if the arguments after a program of the `install` row ask for an install.

    They do with the word `install`, or with an install verb (`i`, `add`) as their first word that
    is not an option.
    """
    folded = [word.casefold() for word in arguments]
    first = next((word for word in folded if not OPTION.match(word)), "")
    return INSTALL in folded or first in INSTALL_VERBS


def shell_refusal(root: Path, command: str) -> str:
    """Return the reason to refuse a shell command, or "".

    The command is refused when it holds a git command that changes something, or an install:
    a program of the `install` row that asks for an install (`_installs`, DEC-057). Only the
    program of a simple command (`_program_at`) is git, so `grep -rn git docs/` is no git command.
    Each word can be the program of an install, as in `python -m pip install` (DEC-059).
    """
    programs = install_programs(root)
    for words in commands_of(command):
        at = _program_at(words)
        if at < len(words) and program_name(words[at]) == "git" and git_changes(words[at + 1 :]):
            return f"A session does not run a git command that changes something: {command}"
        for index, word in enumerate(words):
            if program_name(word) in programs and _installs(words[index + 1 :]):
                return f"A session does not install a part. The design names each part: {command}"
    return ""


# The runner's lock.


def process_lives(pid: int) -> bool:
    """Tell whether a process with this ID runs. Signal 0 would stop it on Windows."""
    if sys.platform != "win32":
        return posix_process_lives(pid)
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        found = bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code)))
        return found and code.value == STILL_ACTIVE
    finally:
        kernel.CloseHandle(handle)


def posix_process_lives(pid: int) -> bool:
    """Tell whether a process with this ID runs, by signal 0, outside Windows."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _process_started(pid: int) -> float | None:
    """Return the time when the process with this ID started, as `time.time()` gives it.

    Only Windows gives it here. Outside Windows, or when the process cannot be read, it is None.
    """
    if sys.platform != "win32":
        return None
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        times = [ctypes.c_ulonglong() for _ in range(4)]  # start, end, kernel and user time
        if not kernel.GetProcessTimes(handle, *(ctypes.byref(part) for part in times)):
            return None
        return (times[0].value - FILETIME_AT_EPOCH) / FILETIME_STEPS
    finally:
        kernel.CloseHandle(handle)


def _started_after(pid: int, written: float) -> bool:
    """Tell if the process started after the lock was written, so it is not the runner of the lock.

    The runner starts before it writes its lock. A later process got the ID again from Windows,
    such as after a restart (DEC-104). With no start time, the process can be the runner.
    """
    started = _process_started(pid)
    return started is not None and started > written + LOCK_TIME_MARGIN


def working_runner(root: Path) -> int | None:
    """Return the process ID of the runner that works in the project, or None.

    A lock that is missing, whose process ended, or whose process started after the lock was
    written (DEC-104) is no run.
    """
    path = root / RUNNER_LOCK
    try:
        text = path.read_text(encoding="utf-8").strip()
        written = path.stat().st_mtime
    except OSError:
        return None
    if not text.isdigit() or not process_lives(int(text)):
        return None
    return None if _started_after(int(text), written) else int(text)


def run_refusal(root: Path) -> str:
    """Return the reason to refuse an edit in a chat while a run works (GUARD-004), or ""."""
    pid = working_runner(root)
    if pid is None:
        return ""
    return (
        f"The milestone runner works in this project (process {pid}). Do not edit a file of the "
        "project until the run ends: an edit now goes into the tree of its session. Wait for the "
        "run to end, or stop it with Ctrl+C in its terminal. If no run works, delete "
        f"{RUNNER_LOCK.as_posix()}."
    )


# The hook.


def tool_path(data: Mapping[str, Any]) -> str:
    """Return the path of a tool call: its `file_path`, `notebook_path` or `path`, or ""."""
    return next((str(data[key]) for key in PATH_KEYS if data.get(key)), "")


def _open_folders(tool: str) -> list[Path]:
    """Return the folders outside the project that the tool may use (DEC-058).

    Each tool may use the temporary folder. A read may also use the folder `projects` of the
    config folder of Claude Code, where Claude Code saves a long tool output for the model to read.
    """
    folders = [Path(tempfile.gettempdir())]
    if tool not in CHANGE_TOOLS:
        config = os.environ.get(CONFIG_VARIABLE) or Path.home() / ".claude"
        folders.append(Path(config) / SAVED_OUTPUTS)
    return [folder.resolve() for folder in folders]


def path_refusal(root: Path, role: str, tool: str, path: str) -> str:
    """Return the reason to refuse the path of a tool call for the role, or ""."""
    root = root.resolve()
    full = full_path(root, path)
    name = below(root, full)
    if name is None and all(below(folder, full) is None for folder in _open_folders(tool)):
        return f"The path {path} is outside the project and the temporary folder."
    if tool in CHANGE_TOOLS and name is not None and not rules_of(root, role).allows(name):
        return f"The role {role} may not change {name} (section 3.6 of the design)."
    return ""


def hidden_base() -> Path:
    """Return the folder that holds the hidden scenarios of each project: `<home>/.sherpa`.

    The home folder is read at each call, so a test can set it.
    """
    return Path.home() / HIDDEN_BASE


def scenarios_folder(root: Path) -> Path:
    """Return the folder of the hidden scenarios of the project (SCEN-001, DEC-128).

    It is `<home>/.sherpa/<name of the root>-<hash>/scenarios`. The hash is the first 8 hexadecimal
    digits of the SHA-256 of the full path of the root, as UTF-8.
    """
    top = Path(root).resolve()
    digest = hashlib.sha256(str(top).encode("utf-8", errors="surrogateescape")).hexdigest()
    return hidden_base() / f"{top.name}-{digest[:HASH_DIGITS]}" / SCENARIOS


def hidden_refusal(root: Path, role: str, data: Mapping[str, Any]) -> str:
    """Return the reason to refuse a call of the role `build` that names a hidden scenario, or "".

    The call is refused when its path is in the folder `<home>/.sherpa`, or when its command or
    the pattern of its search names `.sherpa` as a folder, such as the full path in a shell
    command (DEC-133). The content of a Write or an Edit is not read.
    """
    if role != HIDDEN_ROLE:
        return ""
    path = tool_path(data)
    base = hidden_base().resolve()
    inside = bool(path) and below(base, full_path(root.resolve(), path)) is not None
    texts = [data.get(key) for key in HIDDEN_KEYS]
    named = any(isinstance(text, str) and HIDDEN_NAME.search(text) for text in texts)
    if inside or named:
        return "A build session does not read the hidden scenarios (SCEN-001)."
    return ""


def refusal(root: Path, role: str, tool: str, data: Mapping[str, Any]) -> str:
    """Return the reason to refuse one tool call, or "" to permit it (GUARD-002, GUARD-004).

    With no role, a person works: only an edit while a run works is refused.

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    if not role:
        return run_refusal(root) if tool in CHANGE_TOOLS else ""
    hidden = hidden_refusal(root, role, data)
    if hidden:
        return hidden
    path = tool_path(data)
    reason = path_refusal(root, role, tool, path) if path else ""
    if not reason and tool in SHELL_TOOLS:
        reason = shell_refusal(root, str(data.get("command") or ""))
    return reason


def hook_reason(root: Path, role: str, hook_input: str) -> str:
    """Return the reason to refuse the tool call of the JSON of Claude Code, or "".

    For a role, each fault refuses the call: the guard cannot check it (DEC-059). With no role, a
    fault of the JSON or of the Tools table refuses nothing, and another fault ends the hook.
    """
    try:
        tool, data = tool_call(hook_input)
        return refusal(root, role, tool, data)
    except (ValueError, TypeError, OSError) as error:
        return f"The guard cannot check this tool call: {error}" if role else ""
    except Exception as error:
        if not role:
            raise
        return f"The guard cannot check this tool call: {error!r}"


def tool_call(hook_input: str) -> tuple[str, dict[str, Any]]:
    """Return the name and the input of the tool from the JSON of Claude Code.

    Raises:
        ValueError: If the text is not JSON.
        TypeError: If the JSON is not an object.
    """
    call = json.loads(hook_input or "{}")
    if not isinstance(call, dict):
        raise TypeError("The input of the hook is not a JSON object.")
    data = call.get("tool_input")
    return str(call.get("tool_name") or ""), data if isinstance(data, dict) else {}


def main() -> int:
    """Read the tool call on stdin, and print a `deny` decision when it is refused. Exit 0.

    PowerShell turns each failing exit code into 1, so only the JSON reaches Claude (DEC-055).
    """
    role = os.environ.get(ROLE_VARIABLE, "")
    reason = hook_reason(ROOT, role, sys.stdin.buffer.read().decode("utf-8", "replace"))
    if reason:
        decision = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        print(json.dumps({"hookSpecificOutput": decision}))
    return 0


# The repair after a session.


def walked_files(root: Path) -> Iterator[str]:
    """Give each file below the root, with `/`, and none of the folder `.git`."""
    for folder, folders, files in os.walk(root):
        folders[:] = [name for name in folders if name != GIT_FOLDER]
        base = Path(folder).relative_to(root)
        yield from ((base / name).as_posix() for name in files)


def git_listing(root: Path) -> list[str] | None:
    """Return the files that git tracks and the other files that git does not ignore, with `/`.

    Git lists the files of the root only when `git rev-parse --show-toplevel` is the root. Else
    git uses another repository, for example one that holds the root, or none (DEC-066).

    Returns:
        The paths below the root, or None when git cannot list the files.
    """
    top = documents.git_run(root, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not _same_folder(Path(top.stdout.strip()), root):
        return None
    done = documents.git_run(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    return done.stdout.split("\0") if done.returncode == 0 else None


def _same_folder(path: Path, root: Path) -> bool:
    """Return True when the path is the folder of the root."""
    try:
        return path.samefile(root)
    except OSError:
        return False


def project_files(root: Path) -> list[str]:
    """Return the files of the project, with `/`, and none of the log of the run.

    They are the files that git tracks, the other files that git does not ignore, and the files of
    `SESSION_SETTINGS`, which git ignores but a later session loads. In a folder with no git, they
    are all the files. They also include `GIT_FILES` (DEC-062). When `.git` is a file (a git
    worktree), the git folder can be in use by another session, so no file of git is read: the
    paths of `GIT_FILES` are then not files.
    """
    listed = git_listing(root)
    names = list(walked_files(root)) if listed is None else listed
    names += [*SESSION_SETTINGS, *GIT_FILES]
    kept = dict.fromkeys(name for name in names if name and not name.startswith(LOGS))
    return [name for name in kept if (root / name).is_file()]


def _ignore_files(root: Path) -> list[str]:
    """Return each file of ignore rules below the root, with `/`, also one that git ignores.

    They are each `.gitignore` and the `.git/info/exclude` of a git folder (DEC-063). In a folder
    with no git, there are none.
    """
    done = documents.git_run(root, "ls-files", "-z", "--cached", "--others", "--", IGNORE_FILES)
    if done.returncode != 0:
        return []
    names = [name for name in done.stdout.split("\0") if name and not name.startswith(LOGS)]
    if (root / GIT_FOLDER).is_dir():
        names.append(GIT_EXCLUDE)
    return [name for name in dict.fromkeys(names) if (root / name).is_file()]


class Snapshot(dict[str, bytes]):
    """The bytes of the files of a snapshot, by their paths (DEC-066).

    `listed` is True when git listed the files of the folder when the snapshot was taken, so the
    snapshot holds no file that git ignores.
    """

    listed: bool = False


def snapshot(root: Path, role: str) -> Snapshot:
    """Return the bytes of each file of the project that the role may not change (GUARD-003).

    It also holds each file of ignore rules, in the role or not, so that `restore` lists the new
    files with the ignore rules as they were (DEC-063). It records whether git listed the files
    (DEC-066).

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    rules = rules_of(root, role)
    listed = git_listing(root) is not None
    outside = [name for name in project_files(root) if not rules.allows(name)]
    names = [*outside, *_ignore_files(root)]
    taken = Snapshot((name, (root / name).read_bytes()) for name in names)
    taken.listed = listed
    return taken


def put_back(root: Path, before: Mapping[str, bytes]) -> list[str]:
    """Write back each file of the snapshot that is different or missing; give their paths."""
    changed: list[str] = []
    for name, data in before.items():
        path = root / name
        if path.is_file() and path.read_bytes() == data:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        changed.append(name)
    return changed


def restore(root: Path, role: str, before: Snapshot) -> list[str]:
    """Put back each file outside the role that is different, and delete each new one (GUARD-003).

    The files of the snapshot come back first, so the rules come from the design as it was, and
    git lists the files with the ignore rules as they were: each file of ignore rules has its
    bytes of the snapshot, and a new one is empty. So a new file that a changed `.gitignore` or
    exclude hides is deleted too (DEC-063). The new files of ignore rules are found only after
    the files of the snapshot come back, so a `.git/config` that git cannot read hides none of
    them (DEC-064). After the list, each file of ignore rules in the role gets the bytes of the
    session again, and so does a new one that the old rules hide.

    When git listed the files for the snapshot and cannot list them after the files of the
    snapshot come back, a new file and a file that git ignores look the same. The repair then
    deletes no file and makes no file of ignore rules empty, and the path `.git` is in the result
    (DEC-065, DEC-066). This is so also when `.git` is no longer there.

    Returns:
        The paths below the root, with `/`, in their order.

    Raises:
        ValueError: If the Tools table has a fault (DEC-019).
    """
    session = _session_ignores(root, before)
    changed = put_back(root, before)
    rules = rules_of(root, role)
    changed = [name for name in changed if not rules.allows(name)]
    if before.listed and git_listing(root) is None:  # DEC-066: delete no file
        _give_back(root, rules, session, before)
        return sorted([*changed, GIT_FOLDER])
    for name in _ignore_files(root):  # a new one: `put_back` did not change its bytes
        session.setdefault(name, _bytes_or_none(root / name))
    for name in session:
        if name not in before:
            (root / name).write_bytes(b"")
    for name in project_files(root):
        if name not in before and not rules.allows(name):
            (root / name).unlink(missing_ok=True)
            changed.append(name)
            session.pop(name, None)
    _give_back(root, rules, session, before)
    return sorted(changed)


def _session_ignores(root: Path, before: Mapping[str, bytes]) -> dict[str, bytes | None]:
    """Return the bytes after the session of each file of ignore rules of the snapshot."""
    ignores = [
        name
        for name in before
        if fold(name) == fold(GIT_EXCLUDE) or fold(Path(name).name) == ".gitignore"
    ]
    return {name: _bytes_or_none(root / name) for name in ignores}


def _give_back(
    root: Path, rules: Rules, session: Mapping[str, bytes | None], before: Mapping[str, bytes]
) -> None:
    """Give the bytes of the session back to each file of ignore rules that the role may change.

    A new file of ignore rules that is still there, and so is not outside the role or is hidden
    by the old rules, gets its bytes back too.
    """
    for name, data in session.items():
        if rules.allows(name) or name not in before:
            _write_or_delete(root / name, data)


def _bytes_or_none(path: Path) -> bytes | None:
    """Return the bytes of the file, or None when it is not there."""
    return path.read_bytes() if path.is_file() else None


def _write_or_delete(path: Path, data: bytes | None) -> None:
    """Write the bytes into the file, or delete it when the bytes are None."""
    if data is None:
        path.unlink(missing_ok=True)
    else:
        path.write_bytes(data)


if __name__ == "__main__":
    raise SystemExit(main())
