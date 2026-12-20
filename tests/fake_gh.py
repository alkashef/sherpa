"""A stand-in for the GitHub CLI, used by the tests of init_project.py and of the runner. It never
contacts GitHub.

`gh.cmd` (written by the tests) runs this file. It answers these calls:

    gh api user --jq .login      prints "tester", or fails when FAKE_GH_STATE is "logged-out"
    gh auth status               ends with 0, or with 1 when FAKE_GH_STATE is "logged-out" (M13)
    gh repo view OWNER/NAME      fails ("not found"), or succeeds when FAKE_GH_STATE is "taken"
    gh repo create NAME ...      adds `origin` pointing at FAKE_GH_REMOTE (a local bare repository)

The clean machine (M19, DEC-111): GitHub runs the workflow `clean.yml` for each push. The fake has
one run of that workflow for the head of each branch of FAKE_GH_REMOTE, and the run is complete.
Its artifact `clean-reports` holds the file `random.xml`: the JUnit XML report that the file
FAKE_GH_JUNIT holds at the time of the call. The run failed when that file is missing, or has no
test, a failure or an error.

    gh run list --json FIELDS [--workflow W] [--branch B] [--commit SHA] [--limit N] ...
                                 the runs, as `gh` gives them; with no --json, one line for each
    gh run view ID [--json FIELDS | --log-failed]
                                 one run; with --log-failed, the names of the tests that failed
    gh run watch ID [--exit-status]
                                 ends at once; with --exit-status, with 1 for a failed run
    gh run download ID [--dir DIR] [--name NAME ...]
                                 writes `random.xml` into DIR/clean-reports, or into DIR when one
                                 --name is given, as `gh` does

The fake does not know --jq and --template. Every call is appended to FAKE_GH_LOG, one JSON list of
arguments per line.

M20 adds two optional settings, so that a test can see that the release checks work at the same
time as the reviews (the plan of M20). With FAKE_GH_MARK (a file), each call of `gh run` writes this
empty file. With FAKE_GH_AWAIT (a file), `gh run watch` first waits for this file, at most
FAKE_GH_AWAIT_WITHIN seconds (default AWAIT_WITHIN); when it does not come, the call ends with the
exit code 2 and changes nothing, and `gh run download` finds no artifact while the file is missing.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

WORKFLOW = "clean.yml"  # the file of the workflow of the clean machine (DEC-111)
WORKFLOW_NAME = "clean"  # the name of that workflow
ARTIFACT = "clean-reports"  # the artifact of a run of the clean machine
REPORT = "random.xml"  # the JUnit XML report in the artifact
AWAIT_WITHIN = 300.0  # seconds: the longest wait of `gh run watch` for the file FAKE_GH_AWAIT (M20)
# The options of `gh run` that take a value, by each of their names.
VALUED = {
    "-b": "branch",
    "--branch": "branch",
    "-w": "workflow",
    "--workflow": "workflow",
    "-c": "commit",
    "--commit": "commit",
    "-L": "limit",
    "--limit": "limit",
    "-e": "event",
    "--event": "event",
    "-s": "status",
    "--status": "status",
    "-u": "user",
    "--user": "user",
    "-R": "repo",
    "--repo": "repo",
    "-i": "interval",
    "--interval": "interval",
    "--created": "created",
    "--json": "json",
    "-q": "jq",
    "--jq": "jq",
    "-t": "template",
    "--template": "template",
    "-D": "dir",
    "--dir": "dir",
    "-n": "name",
    "--name": "name",
    "-p": "pattern",
    "--pattern": "pattern",
}
CASE = re.compile(r"<testcase\b[^>]*?\bname=\"([^\"]*)\"[^>]*?(/>|>(.*?)</testcase>)", re.DOTALL)
BAD = re.compile(r"<(failure|error)\b")


def log_call(args: list[str]) -> None:
    """Append the arguments of this call to the log file."""
    with Path(os.environ["FAKE_GH_LOG"]).open("a", encoding="utf-8") as log:
        log.write(json.dumps(args) + "\n")


def api_user(state: str) -> int:
    """Answer `gh api user`: the login name, unless logged out."""
    if state == "logged-out":
        sys.stderr.write("To get started with GitHub CLI, please run:  gh auth login\n")
        return 4
    sys.stdout.write("tester\n")
    return 0


def repo_view(state: str) -> int:
    """Answer `gh repo view`: found only when the name is taken."""
    if state == "taken":
        sys.stdout.write("name:\ttester/taken\n")
        return 0
    sys.stderr.write("GraphQL: Could not resolve to a Repository with the name.\n")
    return 1


def repo_create() -> int:
    """Answer `gh repo create --source . --remote origin`: add the remote, as gh does."""
    git = shutil.which("git")
    if git is None:
        sys.stderr.write("fake gh: git not found\n")
        return 1
    remote = os.environ["FAKE_GH_REMOTE"]
    result = subprocess.run([git, "remote", "add", "origin", remote], check=False)
    sys.stdout.write(f"https://github.com/tester/{Path.cwd().name}\n")
    return result.returncode


# --- The runs of the clean machine (M19) ----------------------------------------------------------


def parse(args: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    """Split the arguments into the positional ones and the values of each option.

    An option with no value, such as `--exit-status`, gets the value "".
    """
    positional: list[str] = []
    values: dict[str, list[str]] = {}
    rest = list(args)
    while rest:
        name, equals, given = rest.pop(0).partition("=")
        if name in VALUED:
            given = given if equals or not rest else rest.pop(0)
            values.setdefault(VALUED[name], []).append(given)
        elif name.startswith("-"):
            values.setdefault(name.lstrip("-"), []).append("")
        else:
            positional.append(name + equals + given)
    return positional, values


def run_id(branch: str, commit: str) -> int:
    """Return the ID of the run of the workflow for this head of a branch."""
    return int(hashlib.sha256(f"{branch} {commit}".encode()).hexdigest()[:8], 16)


def branch_heads() -> dict[str, str]:
    """Return each branch of FAKE_GH_REMOTE with its commit, or {} with no remote."""
    remote = os.environ.get("FAKE_GH_REMOTE", "")
    git = shutil.which("git")
    if not remote or not Path(remote).is_dir() or git is None:
        return {}
    form = "--format=%(refname:short) %(objectname)"
    command = [git, "--git-dir", remote, "for-each-ref", form, "refs/heads"]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    pairs = [line.split() for line in done.stdout.splitlines() if line.strip()]
    return {name: commit for name, commit in pairs}


def report_text() -> str | None:
    """Return the text of the report that the clean machine gives, or None with no report."""
    path = Path(os.environ.get("FAKE_GH_JUNIT", "") or "missing-report.xml")
    return path.read_text(encoding="utf-8") if path.is_file() else None


def failed_tests(text: str) -> list[str]:
    """Return the name of each test of the report with a failure or an error."""
    return [match.group(1) for match in CASE.finditer(text) if BAD.search(match.group(3) or "")]


def conclusion() -> str:
    """Return `success` for a report with a test and no failure, else `failure`."""
    text = report_text()
    if text is None or not CASE.search(text) or failed_tests(text):
        return "failure"
    return "success"


def runs() -> list[dict[str, Any]]:
    """Return the run of the workflow for the head of each branch of the remote, newest first."""
    result = conclusion()
    found = []
    for branch, commit in sorted(branch_heads().items()):
        number = run_id(branch, commit)
        found.append(
            {
                "databaseId": number,
                "number": number % 1000,
                "attempt": 1,
                "headBranch": branch,
                "headSha": commit,
                "status": "completed",
                "conclusion": result,
                "workflowName": WORKFLOW_NAME,
                "name": WORKFLOW_NAME,
                "displayTitle": f"Push of {branch}",
                "event": "push",
                "url": f"https://github.com/tester/demo/actions/runs/{number}",
                "createdAt": "2026-12-20T10:00:00Z",
                "startedAt": "2026-12-20T10:00:00Z",
                "updatedAt": "2026-12-20T10:05:00Z",
            }
        )
    return found


def selected(run: dict[str, Any], values: dict[str, list[str]]) -> bool:
    """Tell if the run passes the filters of `gh run list`."""
    filters = {"branch": "headBranch", "commit": "headSha", "event": "event"}
    for option, field in filters.items():
        if option in values and values[option][-1] != run[field]:
            return False
    status = values.get("status", [run["status"]])[-1]
    return status in (run["status"], run["conclusion"])


def known_workflow(values: dict[str, list[str]]) -> bool:
    """Tell if the option --workflow, when given, names the workflow of the clean machine."""
    name = values.get("workflow", [WORKFLOW])[-1]
    return Path(name).name.lower() == WORKFLOW or name.lower() == WORKFLOW_NAME


def fields_of(run: dict[str, Any], values: dict[str, list[str]]) -> dict[str, Any] | None:
    """Return the fields of the run that --json names, or None for an unknown field."""
    names = [name.strip() for name in values["json"][-1].split(",") if name.strip()]
    if any(name not in run for name in names):
        return None
    return {name: run[name] for name in names}


def show_runs(found: list[dict[str, Any]], values: dict[str, list[str]]) -> int:
    """Print the runs as JSON with --json, or as one line for each run."""
    if "json" not in values:
        for run in found:
            cells = [run["status"], run["conclusion"], run["displayTitle"], WORKFLOW_NAME]
            cells += [run["headBranch"], run["event"], str(run["databaseId"]), "5m0s"]
            sys.stdout.write("\t".join([*cells, run["createdAt"]]) + "\n")
        return 0
    shown = [fields_of(run, values) for run in found]
    if any(fields is None for fields in shown):
        sys.stderr.write(f"Unknown JSON field: {values['json'][-1]}\n")
        return 1
    sys.stdout.write(json.dumps(shown) + "\n")
    return 0


def run_list(values: dict[str, list[str]]) -> int:
    """Answer `gh run list`."""
    if not known_workflow(values):
        sys.stderr.write(f"could not find any workflows named {values['workflow'][-1]}\n")
        return 1
    found = [run for run in runs() if selected(run, values)]
    limit = int(values.get("limit", ["20"])[-1])
    return show_runs(found[:limit], values)


def find_run(positional: list[str]) -> dict[str, Any] | None:
    """Return the run whose ID is the first positional argument, or None."""
    wanted = positional[0] if positional else ""
    for run in runs():
        if str(run["databaseId"]) == wanted:
            return run
    sys.stderr.write(f"could not find any workflow run with ID {wanted}\n")
    return None


def run_view(run: dict[str, Any], values: dict[str, list[str]]) -> int:
    """Answer `gh run view ID`."""
    if "log-failed" in values:
        for name in failed_tests(report_text() or ""):
            sys.stdout.write(f"clean\tRun the checks\tFAILED {name}\n")
        return 0
    if "json" in values:
        fields = fields_of(run, values)
        if fields is None:
            sys.stderr.write(f"Unknown JSON field: {values['json'][-1]}\n")
            return 1
        sys.stdout.write(json.dumps(fields) + "\n")
        return 0
    sys.stdout.write(f"{run['conclusion']} {run['headBranch']} {WORKFLOW_NAME}\n")
    return 0


def mark_call() -> None:
    """Write the empty file FAKE_GH_MARK, when it is set."""
    mark = os.environ.get("FAKE_GH_MARK", "")
    if mark:
        Path(mark).write_text("", encoding="utf-8")


def awaited(seconds: float) -> bool:
    """Tell if the file FAKE_GH_AWAIT is there, or comes within the seconds. True when not set."""
    name = os.environ.get("FAKE_GH_AWAIT", "")
    if not name:
        return True
    end = time.monotonic() + seconds
    while not Path(name).is_file():
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)
    return True


def run_watch(run: dict[str, Any], values: dict[str, list[str]]) -> int:
    """Answer `gh run watch ID`: the run is complete, so it ends when FAKE_GH_AWAIT is there."""
    within = float(os.environ.get("FAKE_GH_AWAIT_WITHIN", "") or AWAIT_WITHIN)
    if not awaited(within):
        sys.stderr.write(f"fake gh: the file {os.environ['FAKE_GH_AWAIT']} did not come\n")
        return 2
    sys.stdout.write(f"Run {WORKFLOW_NAME} ({run['databaseId']}) completed: {run['conclusion']}\n")
    failed = run["conclusion"] != "success"
    return 1 if failed and "exit-status" in values else 0


def run_download(values: dict[str, list[str]]) -> int:
    """Answer `gh run download ID`: write the report of the artifact, as gh does."""
    text = report_text()
    names = values.get("name", [])
    if text is None or (names and ARTIFACT not in names) or not awaited(0):
        sys.stderr.write("no valid artifacts found to download\n")
        return 1
    folder = Path(values.get("dir", ["."])[-1])
    target = folder if len(names) == 1 else folder / ARTIFACT
    target.mkdir(parents=True, exist_ok=True)
    (target / REPORT).write_text(text, encoding="utf-8")
    return 0


def gh_run(args: list[str]) -> int:
    """Answer a call of `gh run`."""
    positional, values = parse(args[1:])
    if "jq" in values or "template" in values:
        sys.stderr.write("fake gh: --jq and --template are not supported\n")
        return 1
    mark_call()
    if args[0] == "list":
        return run_list(values)
    run = find_run(positional)
    if run is None:
        return 1
    if args[0] == "view":
        return run_view(run, values)
    if args[0] == "watch":
        return run_watch(run, values)
    return run_download(values)


def main() -> int:
    """Log the call, then answer it like gh would."""
    args = sys.argv[1:]
    log_call(args)
    state = os.environ.get("FAKE_GH_STATE", "ok")
    if args[:2] == ["api", "user"]:
        return api_user(state)
    if args[:2] == ["auth", "status"]:  # the sign-in check of the start checks (DEC-072)
        return 1 if state == "logged-out" else 0
    if args[:2] == ["repo", "view"]:
        return repo_view(state)
    if args[:2] == ["repo", "create"]:
        return repo_create()
    if args[:1] == ["run"] and args[1:2] and args[1] in ("list", "view", "watch", "download"):
        return gh_run(args[1:])
    sys.stderr.write(f"fake gh: unexpected call: {args}\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
