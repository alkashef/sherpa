---
name: project-init
description: Set up the current folder as a project with Sherpa and push it to GitHub. Run it in a new, empty folder, or in an existing git repository that has code and no Sherpa. Writes CLAUDE.md, docs/ (workflow, spec, design, plan, unapproved ideas, releases), the /sherpa, /write-spec, /write-ui, /write-design, /write-plan, /write-tests and /code-review-sherpa skills, the settings, the git hook, the scripts and the dashboard, the same in every project, then commits, creates the GitHub repository and pushes. In an existing repository it keeps the files and asks about each line that disagrees with Sherpa. It writes no file for a language and makes no environment. Use whenever the user wants to start, init, bootstrap or scaffold a new project or repo, or says "new project", or to add Sherpa to an existing project, even if they do not mention GitHub or the docs. Use it also in a project that has an older Sherpa, to update it to this release, when the user says "update Sherpa" or "upgrade Sherpa".
---

# Project init

The user opens the project folder in VS Code first. This skill sets up that folder (the current
working directory). It is self-contained:

- `scripts/init_project.py` runs the steps below. `scripts/build_instance.py` writes the files.
- `scripts/update_project.py` updates a project that has an older Sherpa (Update, below).
- `assets/` holds everything a new project receives, laid out as it is in a project, plus the
  master `CLAUDE_GOLDEN.md` that the builder turns into `CLAUDE.md`.

To change what new projects get, edit `assets/`, not this file.

A new project gets the same files in every language. It gets no file for a language: no rules
file, no tool config, no folder for the code or the tests, and no environment. The design of the
project selects the language and its tools, and the plan writes their files.

Look at the folder first. It is one of three cases:

- **Empty** (no file but `.git`, `.claude` and `.vscode`): a new project. Do the Steps.
- **An existing repository** (a git repository with one commit or more, and no Sherpa): do the
  Steps, and in step 2 do the part "In an existing repository" before you run the script.
- **A project that has Sherpa** (`docs/workflow.md` or `scripts/milestones-runner.py` exists): do
  not ask the questions of step 1. Do the steps of Update, below.

## Steps

Each step runs `python`. Plain `python` on Windows can be the Microsoft Store stub (it prints
"Python was not found", exit code 9009). Before step 1, find a Python 3.12 or later that works:
`python`, else `py -3`, else the Python of Miniconda, `$env:LOCALAPPDATA\miniconda3\python.exe` or
`$env:USERPROFILE\miniconda3\python.exe`, whichever exists. Use it for each `python` below. The
scripts of the project use the Python on the PATH, so if `python` itself does not work, tell the
user to put a Python 3.12 or later on the PATH.

1. **Ask**, in one message, and propose a default for each. Start by showing the folder you will
   set up (the current working directory). If it is not the project folder, stop and tell the user
   to open the right one.
   - **Project name.** It becomes the GitHub repository name and the README title. Default: the
     folder name. Letters, digits, `.`, `_`, `-`.
   - **Purpose.** One line. It fills CLAUDE.md, the spec, the README, and the repository description.
   - **Visibility.** Private by default. Use `--public` only if the user says so.
   - **Test writer.** The AI that writes the tests of each milestone, in a folder without the
     code. Default: Claude. Each other writer needs one sign-in to its command line; after that
     the runner needs nobody. The builder writes the recommended model and effort to
     `config/sherpa.json`.

     | Writer | Option | One-time sign-in |
     | --- | --- | --- |
     | Claude (default) | `--test-writer claude` | None: the sign-in of Claude Code |
     | Antigravity | `--test-writer antigravity` | One interactive `agy` session, or `GEMINI_API_KEY` |
     | Codex | `--test-writer codex` | `codex login`, or `CODEX_API_KEY` |
     | GitHub Copilot | `--test-writer copilot` | `COPILOT_GITHUB_TOKEN`, a fine-grained token |

2. **Run the script** from the project folder with the PowerShell tool. It checks everything first
   and changes nothing if a check fails:

   ```powershell
   python "<this skill's folder>\scripts\init_project.py" --name <name> --purpose "<purpose>" --test-writer <writer>
   ```

   Options: `--public`, `--no-github` (local repository only), `--remote-url <url>` (push to a
   repository that already exists), `--test-writer` (default `claude`).

   In an empty folder (apart from `.git`, `.claude`, `.vscode`), the script: (1) checks the name,
   git and its identity, the `gh` login, and that no GitHub repository has that name;
   (2) runs `git init -b main` unless the folder is already a repository with no commits;
   (3) runs `build_instance.py`, which keeps any file that already exists; (4) commits, then turns
   on the pre-commit hook (`git config core.hooksPath .githooks`); (5) runs `gh repo create`
   unless `origin` already exists, then pushes `main`. The first commit holds all the files, so
   the push is never empty. The script makes no environment and installs nothing.

   **In an existing repository** (it has commits and no Sherpa), the same script adds the files of
   Sherpa and keeps each line of the repository. It needs a tree with no change. It makes one
   commit, `Start Sherpa`, on the current branch, and pushes that branch.

   - **Before the first run**, read the `CLAUDE.md` and the `README.md` of the repository against
     the rules of `assets/CLAUDE_GOLDEN.md`. Ask the user about each line that disagrees with a
     rule, one line in each message: which one stays? Give each of these answers on the first run,
     as `--take '<path>|<line>'` (the line goes away) or `--keep '<path>|<line>'` (the line stays,
     and a line of `CLAUDE.md` also goes into the section Project).
   - **Exit code 3** means that nothing has changed and that the script has questions. Each line
     `CONFLICT: <path> | <line of the repository> | <rule of Sherpa>` is one question. Ask the
     user about one line in each message. The line `*` is the whole file: if Sherpa wins, the file
     of the user moves to `docs/reference/before-sherpa/`; if the user keeps it, Sherpa cannot
     start.
   - **Then run the script again** with the same options and all the answers, one option for each:
     `--keep '<path>|<line>'` (the repository wins) or `--take '<path>|<line>'` (Sherpa wins).
     Copy the line as it is. In PowerShell, write `'` as `''` and `"` as `\"` in it. Never answer
     for the user.

3. **If it fails**, show the error as printed and give the fix. Do not delete anything.
   - `gh` is missing or not logged in: ask the user to run `winget install GitHub.cli` and then
     `gh auth login`. Do not install it yourself.
   - The folder holds files that are not in a commit: the message names the git command that
     repairs it. Ask the user to run it, and do not commit the files of the user yourself.
   - Exit code 2 with "already has Sherpa": the message gives the command of the update. Do the
     steps of Update, below.
   - The push failed: the project is committed locally. Fix the cause, then run the `git push`
     command that the message gives in the project folder.
   - Anything else: the script says what to change. Rerun
     `python "<this skill's folder>\scripts\init_project.py"` with the corrected input.

4. **Start the dashboard** from the project folder with the PowerShell tool:

   ```powershell
   python scripts/dashboard.py --background
   ```

   It writes `dashboard.html` (git ignores it), serves it on 127.0.0.1 in its own process, and
   prints the link. It needs only the standard library, so any Python runs it. If it fails, report
   the error and go on: the project is set up.

5. **Report**: the repository URL, the link of the dashboard, and the next steps:
   - **Start a new Claude Code session in this folder.** `CLAUDE.md` and `.claude/settings.json`
     (permissions and the edit hooks) were created after this session started, so they load only
     in a new one. If Claude Code asks whether to trust the folder, say yes: until then it ignores
     the `allow` rules.
   - The checks are enforced: after each edit, a Claude Code hook runs `scripts/check.py` on the
     file and sends what is left back to Claude, and the git pre-commit hook refuses a commit
     unless the checks passed. `scripts/check.py` reads its commands from the table Tools of
     `docs/design.md`, which the design step writes for the language of the project.
   - In the new session, type `/sherpa`. It reads the state of the docs, names the next step of
     `docs/workflow.md`, and starts that step's skill: first `/write-spec`, which interviews the
     user about the project, starting from the purpose given here, and writes `docs/spec.md`.
     In an existing repository, it first drafts the requirements from the code, and `/write-design`
     then describes the code that exists.
     For an app with a user interface, `/write-ui` then designs its screens in
     `docs/reference/ui/`, and the user approves the spec with them.
     When the user approves the spec, `/write-design` writes `docs/design.md`, with the language,
     the folders and the tools, and when the user approves the design, `/write-plan` writes the
     milestones in `docs/plan.md`. `/sherpa` runs one step, then stops: run it again for the next
     one.
   - Open the link of the dashboard: it shows the stages of the version and marks the user's
     stage. The reviews of the spec and the design are pages of it, and Refresh reads the files
     again. After a restart of the machine, `python scripts/dashboard.py --background` starts it
     again (`/sherpa` does it too).
   - `python scripts/release.py [--without ID ...]` makes the one release of the version, when
     the last run proved the last files. Its version is the date, and `docs/releases.md` records
     it with the version name and the IDs of `--without`.
   - Open `docs/workflow.html` in a browser: it shows this loop as a diagram. Click a step to see
     who does it, what it produces, and what enforces it. The rules themselves are in
     `docs/workflow.md`.
   - An idea for later goes into `docs/unapproved-ideas.md`. Nothing is built from that file: an
     idea becomes work only through `/sherpa`, with the user's approval.
   - Review the **Project** section of the new `CLAUDE.md`.

## Update

A project that has an older Sherpa gets the release of this skill. Use the Python of Steps.

1. **Run the script** from the project folder with the PowerShell tool:

   ```powershell
   python "<this skill's folder>\scripts\update_project.py" "<the project folder>"
   ```

2. **Exit code 3** means that nothing has changed and that the script has questions. Each line
   `ASK: <path> | <release of the project>` is a part of Sherpa that the project changed. The path
   `CLAUDE.md#<heading>` is one section of `CLAUDE.md`. Ask the user about one line in each message:
   keep the change of the project, or take the part of the new release? Show what the project has
   there, if the user wants to see it. Never answer for the user.
3. **Run the script again** with all the answers, one option for each: `--keep '<path>'` (the
   project wins) or `--take '<path>'` (the new release wins). Copy the path as it is.
4. **Exit code 1** means that a step stopped the update and that no file has changed. The line
   `Stopped: <step>: <cause>` names what to repair, such as an open milestone, a change with no
   commit, a failed check, or a requirement that the new spec would lose. Tell the user, and do not
   repair or commit the files of the user yourself. Then run the script again.
5. **Exit code 0**: report the line `Updated Sherpa from <old> to <new>`. Tell the user to start a
   new Claude Code session in the folder, because the rules, the settings and the skills changed.
   - From `2026.12.02` or `2026.12.03` (the old workflow), the script also converted `docs/spec.md`,
     `docs/design.md` and `docs/plan.md`. Each requirement has the same ID and the same text. The new
     spec and design have no approval, and the launch checklist and the table Tools are empty. Tell
     the user to run `/sherpa` in the new session. It starts `/write-spec` and then `/write-design`,
     which complete the two documents, and the user approves each one with the button `Approve`.
   - From a later release, the documents and their approvals stay as they were.

Do not edit the generated files or make more commits in this skill. Setting up the project is done
when the script succeeds. An update is done when its script ends with exit code 0.
