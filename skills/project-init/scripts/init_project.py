"""Set up the current folder as a new project: its files, git and GitHub, and no environment.

Run it from a new, empty project folder (the folder open in VS Code). Nothing is changed until
every check passes. Then, in order: `git init` (unless the folder is already a repository with no
commits), build the files with build_instance.py (CLAUDE.md, docs, skills, settings, scripts),
commit, turn on the pre-commit hook (`core.hooksPath`), create the GitHub repository (unless
`origin` already exists), and push. It makes no environment and installs nothing (INIT-002): the
scripts of Sherpa use the Python on the PATH (DEC-001), and the plan of the project sets up the
tools of its language. The files come from the skill's `assets/` folder (next to this `scripts/`
folder).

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
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Plan:
    """What the checks found: the tools to use and the state of the folder."""

    git: str
    gh: str | None
    has_repo: bool
    has_origin: bool


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run a command and capture its output. The caller checks the return code."""
    # S603 is ignored here on purpose: this script exists to run git and gh. Every argument is a
    # separate list item (the name is checked by check_name), and no command goes through a shell.
    return subprocess.run(  # noqa: S603
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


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


def check_folder(folder: Path) -> None:
    """Exit unless the folder exists and is empty, apart from .git, .claude, and .vscode."""
    if not folder.is_dir():
        raise SystemExit(f"error: {folder} is not a folder.")
    extra = sorted(p.name for p in folder.iterdir() if p.name not in {".git", ".claude", ".vscode"})
    if extra:
        raise SystemExit(
            f"error: {folder} already holds {', '.join(extra[:5])}. "
            "This skill is for a new, empty project folder."
        )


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
        raise SystemExit(f"error: {folder} already has commits. This skill is for a new project.")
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


def preflight(args: argparse.Namespace, folder: Path) -> Plan:
    """Check everything before changing anything. Return what was found."""
    check_name(args.name)
    check_folder(folder)
    git = find_tool("git", "Install Git for Windows.")
    check_git_identity(git)
    has_repo = check_repo(git, folder)
    has_origin = has_repo and run([git, "remote", "get-url", "origin"], folder).returncode == 0
    if has_origin and args.remote_url:
        raise SystemExit("error: this repository already has an `origin`. Drop --remote-url.")
    run_ok([*build_command(folder, args), "--dry-run"])
    needs_gh = not (args.no_github or args.remote_url or has_origin)
    gh = github_tool(args.name) if needs_gh else None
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


def commit_project(git: str, folder: Path) -> None:
    """Commit all the files, then turn on the pre-commit hook."""
    run_ok([git, "add", "-A"], folder)
    # Executable in git, so the scripts run as hooks after a clone on Linux or macOS too.
    run_ok([git, "update-index", "--chmod=+x", *executable_scripts()], folder)
    run_ok([git, "commit", "-m", "Initial scaffold from project-init"], folder)
    # Turned on after the first commit, which is the skill's own and needs no checking.
    run_ok([git, "config", "core.hooksPath", ".githooks"], folder)


def push(git: str, folder: Path) -> None:
    """Push main to origin. On failure, say how to finish by hand."""
    result = run([git, "push", "-u", "origin", "main"], folder)
    if result.returncode != 0:
        raise SystemExit(
            f"error: the push failed:\n{result.stderr.strip()}\n"
            "The project is committed locally. Fix the cause, then run "
            f"`git push -u origin main` in {folder}."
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
    push(plan.git, folder)
    return run_ok([plan.git, "remote", "get-url", "origin"], folder)


def add_remote_options(parser: argparse.ArgumentParser) -> None:
    """Add the options that say where the project is pushed."""
    parser.add_argument("--public", action="store_true", help="make the repository public")
    remote = parser.add_mutually_exclusive_group()
    remote.add_argument("--no-github", action="store_true", help="keep the project local")
    remote.add_argument("--remote-url", default="", help="push to this existing repository")


def parse_args() -> argparse.Namespace:
    """Read the command-line options. The name defaults to the folder name."""
    parser = argparse.ArgumentParser(
        description="Set up this folder as a new project.", allow_abbrev=False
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
    args = parser.parse_args()
    args.folder = args.folder.resolve()
    args.name = args.name or args.folder.name
    return args


def main() -> int:
    """Set up the project and print what was done."""
    args = parse_args()
    plan = preflight(args, args.folder)
    report = create_project(args, args.folder, plan)
    commit_project(plan.git, args.folder)
    url = publish(args, args.folder, plan)
    skipped = [line for line in report if line.startswith("skipped")]
    print(f"Set up {args.folder}: {len(report) - len(skipped)} files, committed.")
    if skipped:
        print(f"{len(skipped)} already existed and were kept as they were.")
    print(f"Remote: {url or 'none (local git only)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
