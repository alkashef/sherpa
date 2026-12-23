"""Set up the current folder as a project: its files, git and GitHub, and no environment.

Run it from the project folder (the folder open in VS Code). Nothing is changed until every check
passes. `project_files.project_state` gives the case of the folder (DEC-170).

In a new, empty folder, in order: `git init` (unless the folder is already a repository with no
commits), build the files with build_instance.py (CLAUDE.md, docs, skills, settings, scripts),
commit, turn on the pre-commit hook (`core.hooksPath`), create the GitHub repository (unless
`origin` already exists), and push. It makes no environment and installs nothing (INIT-002): the
scripts of Sherpa use the Python on the PATH (DEC-001), and the plan of the project sets up the
tools of its language. The files come from the skill's `assets/` folder (next to this `scripts/`
folder).

In an existing repository with no Sherpa (ADOPT-002, ADOPT-003): merge the files of Sherpa with
those of the repository, commit them on the current branch, turn on the hook and push (DEC-173).
When a line of the repository disagrees with a rule of Sherpa, it changes nothing, prints one line
`CONFLICT: <path> | <line> | <rule>` for each one, and ends with exit code 3. Run it again with an
answer for each one: --keep "PATH|LINE" (the repository wins) or --take "PATH|LINE" (Sherpa wins).

In a project that has Sherpa, it changes nothing, names the command of the update, and ends with
exit code 2.

Usage:
    python init_project.py --purpose "Does X"
    python init_project.py --no-github            # local repository only
    python init_project.py --remote-url URL       # push to a repository that exists
Options: --name (default: the folder name), --folder (default: the current folder), --public (the
default is private), --test-writer (the AI that writes the tests: claude, antigravity, codex or
copilot; the default is claude).
"""

import argparse
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from project_files import Merge, apply_merge, merge_files, project_state, run

START_MESSAGE = "Start Sherpa"  # the commit in an existing repository
HAS_SHERPA = 2  # the exit codes of the cases that change nothing
OPEN_CONFLICTS = 3


@dataclass(frozen=True)
class Plan:
    """What the checks found: the tools to use and the state of the folder."""

    git: str
    gh: str | None
    has_repo: bool
    has_origin: bool
    branch: str = "main"


def run_ok(command: list[str], cwd: Path | None = None) -> str:
    """Run a command and return its stdout. Exit with the command's own error text on failure."""
    result = run(command, cwd)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise SystemExit(f"error: `{' '.join(command)}` failed:\n{detail}")
    return result.stdout.strip()


def find_tool(name: str, hint: str) -> str:
    """Return the full path of a tool on PATH, or exit with how to install it."""
    path = shutil.which(name)
    if path is None:
        raise SystemExit(f"error: `{name}` is not installed. {hint}")
    return path


def check_name(name: str) -> None:
    """Exit unless the name is safe as a repository name and a title."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", name):
        raise SystemExit(
            f"error: the project name '{name}' may hold only letters, digits, '.', '_' and '-', "
            "and must start with a letter or a digit. Pass a valid one with --name."
        )


def folder_state(folder: Path) -> str:
    """Return the case of the folder (DEC-170), or exit with the cause and its repair."""
    if not folder.is_dir():
        raise SystemExit(f"error: {folder} is not a folder.")
    try:
        return project_state(folder)
    except ValueError as error:
        raise SystemExit(f"error: {error}") from error


def check_git_identity(git: str) -> None:
    """Exit unless git knows who is committing."""
    for key in ("user.name", "user.email"):
        if not run([git, "config", key]).stdout.strip():
            raise SystemExit(f'error: git has no {key}. Run: git config --global {key} "<value>"')


def check_repo(git: str, folder: Path) -> bool:
    """Return True if the folder is already a repository. Exit if that repository has commits."""
    if not (folder / ".git").exists():
        return False
    if run([git, "rev-parse", "--verify", "HEAD"], folder).returncode == 0:
        raise SystemExit(f"error: {folder} already has commits, but it holds no file of a project.")
    return True


def check_github(gh: str, name: str) -> None:
    """Exit unless gh is logged in and the account has no repository with this name."""
    who = run([gh, "api", "user", "--jq", ".login"])
    if who.returncode != 0:
        raise SystemExit(
            f"error: gh cannot read the account: {who.stderr.strip()}\nRun: gh auth login"
        )
    owner = who.stdout.strip()
    if run([gh, "repo", "view", f"{owner}/{name}"]).returncode == 0:
        raise SystemExit(f"error: github.com/{owner}/{name} already exists. Pick another name.")


def github_tool(name: str) -> str:
    """Return the gh path after checking the login and that the repository name is free."""
    hint = "Install it with `winget install GitHub.cli`, then run `gh auth login`."
    gh = find_tool("gh", hint)
    check_github(gh, name)
    return gh


def remote_tools(args: argparse.Namespace, git: str, has_repo: bool) -> tuple[bool, str | None]:
    """Return True if the folder has an `origin`, and the gh path if GitHub needs a repository."""
    origin = [git, "remote", "get-url", "origin"]
    has_origin = has_repo and run(origin, args.folder).returncode == 0
    if has_origin and args.remote_url:
        raise SystemExit("error: this repository already has an `origin`. Drop --remote-url.")
    needs_gh = not (args.no_github or args.remote_url or has_origin)
    return has_origin, github_tool(args.name) if needs_gh else None


def build_command(folder: Path, args: argparse.Namespace) -> list[str]:
    """Return the command that builds the files of the project."""
    builder = Path(__file__).resolve().with_name("build_instance.py")
    command = [sys.executable, str(builder), str(folder)]
    options = {
        "--name": args.name,
        "--purpose": args.purpose,
        "--stack": args.stack,
        "--test-command": args.test_command,
        "--run-command": args.run_command,
        "--test-writer": args.test_writer,
    }
    for option, value in options.items():
        if value:
            command += [option, value]
    return command


# A new project, in an empty folder.


def preflight(args: argparse.Namespace, git: str) -> Plan:
    """Check everything for a new project before changing anything. Return what was found."""
    has_repo = check_repo(git, args.folder)
    run_ok([*build_command(args.folder, args), "--dry-run"])
    has_origin, gh = remote_tools(args, git, has_repo)
    return Plan(git, gh, has_repo, has_origin)


def executable_scripts() -> list[str]:
    """Return the project files that git must mark executable: the hook and its launcher."""
    return [".githooks/pre-commit", "scripts/run-check.sh"]


def create_project(args: argparse.Namespace, folder: Path, plan: Plan) -> list[str]:
    """Start the repository and build the files. Return the builder's report."""
    if plan.has_repo:
        run_ok([plan.git, "symbolic-ref", "HEAD", "refs/heads/main"], folder)
    else:
        run_ok([plan.git, "init", "-b", "main"], folder)
    return run_ok(build_command(folder, args)).splitlines()


def turn_on_hook(git: str, folder: Path) -> None:
    """Turn on the pre-commit hook of Sherpa."""
    run_ok([git, "config", "core.hooksPath", ".githooks"], folder)


def commit_project(git: str, folder: Path) -> None:
    """Commit all the files, then turn on the pre-commit hook."""
    run_ok([git, "add", "-A"], folder)
    # Executable in git, so the scripts run as hooks after a clone on Linux or macOS too.
    run_ok([git, "update-index", "--chmod=+x", *executable_scripts()], folder)
    run_ok([git, "commit", "-m", "Initial scaffold from project-init"], folder)
    # Turned on after the first commit, which is the skill's own and needs no checking.
    turn_on_hook(git, folder)


def push(git: str, folder: Path, branch: str) -> None:
    """Push the branch to origin. On failure, say how to finish by hand."""
    result = run([git, "push", "-u", "origin", branch], folder)
    if result.returncode != 0:
        raise SystemExit(
            f"error: the push failed:\n{result.stderr.strip()}\n"
            "The project is committed locally. Fix the cause, then run "
            f"`git push -u origin {branch}` in {folder}."
        )


def publish(args: argparse.Namespace, folder: Path, plan: Plan) -> str:
    """Add the remote (creating the GitHub repository unless one exists) and push.

    Returns:
        The remote URL, or an empty string when the project stays local.
    """
    if args.no_github:
        return ""
    if plan.gh:
        command = [plan.gh, "repo", "create", args.name, "--source", ".", "--remote", "origin"]
        command.append("--public" if args.public else "--private")
        if args.purpose:
            command += ["--description", args.purpose]
        run_ok(command, folder)
    elif args.remote_url:
        run_ok([plan.git, "remote", "add", "origin", args.remote_url], folder)
    push(plan.git, folder, plan.branch)
    return run_ok([plan.git, "remote", "get-url", "origin"], folder)


def start_new(args: argparse.Namespace, git: str) -> int:
    """Set up a new project in an empty folder, and print what was done."""
    plan = preflight(args, git)
    report = create_project(args, args.folder, plan)
    commit_project(plan.git, args.folder)
    url = publish(args, args.folder, plan)
    skipped = [line for line in report if line.startswith("skipped")]
    print(f"Set up {args.folder}: {len(report) - len(skipped)} files, committed.")
    if skipped:
        print(f"{len(skipped)} already existed and were kept as they were.")
    print(f"Remote: {url or 'none (local git only)'}")
    return 0


# The start in an existing repository.


def start_plan(args: argparse.Namespace, git: str) -> Plan:
    """Check an existing repository before changing anything. Return what was found."""
    branch = run_ok([git, "branch", "--show-current"], args.folder)
    if not branch:
        raise SystemExit("error: git is on no branch. Run `git switch <branch>` first.")
    has_origin, gh = remote_tools(args, git, has_repo=True)
    return Plan(git, gh, has_repo=True, has_origin=has_origin, branch=branch)


def sherpa_files(args: argparse.Namespace) -> dict[str, bytes]:
    """Return the path and the content of each file that a new project gets with these options."""
    with tempfile.TemporaryDirectory(prefix="sherpa-start-") as name:
        folder = Path(name)
        run_ok(build_command(folder, args))
        files = sorted(path for path in folder.rglob("*") if path.is_file())
        return {path.relative_to(folder).as_posix(): path.read_bytes() for path in files}


def merged_start(args: argparse.Namespace) -> Merge:
    """Merge the files of Sherpa with those of the repository, and change nothing.

    Exit when a file cannot be merged, or when the repository keeps a file that Sherpa needs.
    """
    try:
        merge = merge_files(args.folder, sherpa_files(args), args.keep, args.take)
    except ValueError as error:
        raise SystemExit(f"error: {error}") from error
    if merge.stop:
        raise SystemExit(
            f"error: Sherpa needs its own file at {merge.stop}, and --keep keeps your file there. "
            "Nothing has changed. Rename your file and commit it, or answer with --take."
        )
    return merge


def other_hooks(git: str, folder: Path) -> str:
    """Return the folder of the git hooks that the hook of Sherpa turns off, or an empty text."""
    path = run_ok([git, "rev-parse", "--git-path", "hooks"], folder)
    hooks = folder / path
    if not hooks.is_dir() or hooks.resolve() == (folder / ".githooks").resolve():
        return ""
    return path if any(p.is_file() and p.suffix != ".sample" for p in hooks.iterdir()) else ""


def names_on_disk(folder: Path, paths: list[str]) -> list[str]:
    """Return the paths with their case on the disk: Windows keeps an existing `readme.md`."""
    return [(folder / path).resolve().relative_to(folder).as_posix() for path in paths]


def commit_start(git: str, folder: Path, merge: Merge) -> None:
    """Commit the files of the merge on the current branch, then turn on the pre-commit hook."""
    written = names_on_disk(folder, [*merge.files, *merge.moved.values()])
    run_ok([git, "add", "-A"], folder)
    # With -f, because the .gitignore of the repository can ignore a file of Sherpa.
    run_ok([git, "add", "-f", "--", *written], folder)
    scripts = names_on_disk(folder, executable_scripts())
    run_ok([git, "update-index", "--chmod=+x", *scripts], folder)
    result = run([git, "commit", "-m", START_MESSAGE], folder)
    if result.returncode != 0:
        raise SystemExit(
            f"error: the commit failed:\n{(result.stderr or result.stdout).strip()}\n"
            "The files of Sherpa are staged. Fix the cause, then run "
            f'`git commit -m "{START_MESSAGE}"` and `git config core.hooksPath .githooks`.'
        )
    turn_on_hook(git, folder)


def start_existing(args: argparse.Namespace, git: str) -> int:
    """Start Sherpa in an existing repository, or print each open conflict and change nothing."""
    plan = start_plan(args, git)
    merge = merged_start(args)
    for conflict in merge.conflicts:
        print(f"CONFLICT: {conflict.path} | {conflict.line} | {conflict.rule}")
    if merge.conflicts:
        return OPEN_CONFLICTS
    hooks = other_hooks(git, args.folder)
    apply_merge(args.folder, merge)
    commit_start(git, args.folder, merge)
    print(f"Started Sherpa in {args.folder}: {len(merge.files)} files, committed on {plan.branch}.")
    for path, new in merge.moved.items():
        print(f"Moved {path} to {new}")
    if hooks:
        print(f"The git hooks in {hooks} do not run now: git uses .githooks.")
    print(f"Remote: {publish(args, args.folder, plan) or 'none (local git only)'}")
    return 0


# The command line.


def add_remote_options(parser: argparse.ArgumentParser) -> None:
    """Add the options that say where the project is pushed."""
    parser.add_argument("--public", action="store_true", help="make the repository public")
    remote = parser.add_mutually_exclusive_group()
    remote.add_argument("--no-github", action="store_true", help="keep the project local")
    remote.add_argument("--remote-url", default="", help="push to this existing repository")


def add_answer_options(parser: argparse.ArgumentParser) -> None:
    """Add the options that answer the conflicts of an existing repository."""
    for option, winner in (("--keep", "the repository"), ("--take", "Sherpa")):
        text = f"{winner} wins this conflict (more than one is possible)"
        parser.add_argument(option, action="append", default=[], metavar="PATH|LINE", help=text)


def parse_args() -> argparse.Namespace:
    """Read the command-line options. The name defaults to the folder name."""
    parser = argparse.ArgumentParser(
        description="Set up this folder as a project with Sherpa.", allow_abbrev=False
    )
    parser.add_argument("--name", default="", help="project and repository name (default: folder)")
    parser.add_argument("--folder", type=Path, default=Path.cwd(), help="default: current folder")
    parser.add_argument("--purpose", default="", help="one line: what the project does")
    parser.add_argument("--stack", default="", help="overrides the stack line")
    parser.add_argument("--test-command", default="", help="overrides the test command")
    parser.add_argument("--run-command", default="", help="overrides the run command")
    parser.add_argument(
        "--test-writer", default="", help="the AI that writes the tests (default: claude)"
    )
    add_remote_options(parser)
    add_answer_options(parser)
    args = parser.parse_args()
    args.folder = args.folder.resolve()
    args.name = args.name or args.folder.name
    return args


def main() -> int:
    """Find the case of the folder, and do its steps."""
    args = parse_args()
    check_name(args.name)
    git = find_tool("git", "Install Git for Windows.")
    state = folder_state(args.folder)
    if state == "sherpa":
        update = Path(__file__).resolve().with_name("update_project.py")
        print(f"error: {args.folder} already has Sherpa. Update it with:", file=sys.stderr)
        print(f'python "{update}" "{args.folder}"', file=sys.stderr)
        return HAS_SHERPA
    check_git_identity(git)
    return start_existing(args, git) if state == "existing" else start_new(args, git)


if __name__ == "__main__":
    raise SystemExit(main())
