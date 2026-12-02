---
name: project-init
description: Set up the current folder as a new project from the golden templates and push it to GitHub. Run it in a new, empty project folder that is open in VS Code. Builds CLAUDE.md, the path-scoped rules, docs/ (workflow, spec, design, plan, unapproved ideas), the /sherpa, /write-spec, /write-ui, /write-design, /write-plan, /write-tests, /code-review-sherpa and /find-bugs skills, README, tool configs and starting folders, then commits, creates the GitHub repository, pushes, and creates a conda environment with the project's name. Use whenever the user wants to start, init, bootstrap or scaffold a new project or repo, or says "new project", even if they do not mention GitHub or the docs. Not for adding files to an existing project.
---

# Project init

The user creates the project folder and opens it in VS Code first. This skill sets up that folder
(the current working directory). It is self-contained:

- `scripts/init_project.py` runs the steps below. `scripts/build_instance.py` builds the files.
- `assets/` holds everything a new project receives, laid out as it is in a project, plus the
  master `CLAUDE_GOLDEN.md` that the builder splits into `CLAUDE.md` and `.claude/rules/`.

To change what new projects get, edit `assets/`, not this file.

## Steps

Each step runs `python`. Plain `python` on Windows can be the Microsoft Store stub (it prints
"Python was not found", exit code 9009). Before step 1, find a Python that works: `python`, else
the Python of Miniconda, `$env:LOCALAPPDATA\miniconda3\python.exe` or
`$env:USERPROFILE\miniconda3\python.exe`, whichever exists. Use it for each `python` below.

1. **Ask**, in one message, and propose a default for each. Start by showing the folder you will
   set up (the current working directory). If it is not the project folder, stop and tell the user
   to open the right one.
   - **Project name.** It becomes the GitHub repository name, the conda environment name, and the
     README title. Default: the folder name. Letters, digits, `.`, `_`, `-`.
   - **Purpose.** One line. It fills CLAUDE.md, the spec, the README, and the repository description.
   - **Modules.** Show the table that `python "<this skill's folder>\scripts\build_instance.py" --list-modules`
     prints, as it is: `No. | Module | Section | Details`. Propose the numbers that the purpose
     implies, and let the user choose by number. Default: `python`.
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
   python "<this skill's folder>\scripts\init_project.py" --name <name> --with <module> <module> --purpose "<purpose>" --test-writer <writer>
   ```

   The modules go after `--with`, separated by spaces, not by commas.

   Options: `--public`, `--no-github`
   (local repository only), `--remote-url <url>` (push to a repository that already exists),
   `--no-conda` (no conda environment), `--test-writer` (default `claude`).

   The script: (1) checks the name, that the folder is empty (apart from `.git`, `.claude`,
   `.vscode`), git and its identity, the `gh` login, that no GitHub repository has that name, and
   that conda is installed; (2) runs `git init -b main` unless the folder is already a repository
   with no commits; (3) runs `build_instance.py`, which keeps any file that already exists;
   (4) runs `conda create -n <name> -c conda-forge --override-channels python=3.12` (conda-forge
   needs no acceptance of terms) unless that environment already exists and, with
   the `python` module, installs pytest, pytest-cov, pytest-socket, pytest-xdist, hypothesis, mypy, ruff and python-dotenv into it and pins
   them in `requirements.txt`; (5) commits, then turns on the pre-commit hook
   (`git config core.hooksPath .githooks`); (6) runs `gh repo create` unless `origin` already
   exists, then pushes `main`. The first commit holds the whole scaffold, so the push is never
   empty. `.vscode/settings.json` makes cmd
   the default VS Code terminal, and each new terminal runs `conda activate <name>`.

3. **If it fails**, show the error as printed and give the fix. Do not delete anything.
   - `gh` is missing or not logged in: ask the user to run `winget install GitHub.cli` and then
     `gh auth login`. Do not install it yourself.
   - The folder holds other files, or the repository already has commits: this skill is for a
     new project. Ask the user to use an empty folder.
   - The push failed after the repository was created: the project is committed locally. Fix the
     cause, then run `git push -u origin main` in the project folder.
   - conda is missing: ask the user to install Miniconda, or rerun with `--no-conda`.
   - `conda create` or the pip install failed: the project is still committed and pushed (with
     `requirements.txt` unpinned). Give the user the commands the error prints.
   - Anything else: the script says what to change. Rerun with the corrected input.

4. **Start the dashboard** from the project folder with the PowerShell tool:

   ```powershell
   python scripts/dashboard.py --background
   ```

   It writes `dashboard.html` (git ignores it), serves it on 127.0.0.1 in its own process, and
   prints the link. It needs only the standard library, so any Python runs it. If it fails, report
   the error and go on: the project is set up.

5. **Report**: the repository URL, the link of the dashboard, and the next steps:
   - **Start a new Claude Code session in this folder.** `CLAUDE.md`, the rules, and
     `.claude/settings.json` (permissions and the edit hook) were created after this session
     started, so they load only in a new one. If Claude Code asks whether to trust the folder,
     say yes: until then it ignores the `allow` rules.
   - Open a new VS Code terminal: it is cmd, with the project's conda environment active. If it
     says `conda` is not recognized, run `conda init cmd.exe` once and open a new terminal.
   - JavaScript, HTML or CSS: in that terminal, run `npm install`. The Python tools are already
     installed and pinned. Then run `python scripts/check.py` in that terminal: it prints
     `All checks passed.` once the tools are found.
   - Install the recommended VS Code extensions: VS Code may not offer them, because the file
     appeared after the folder was opened. Extensions view, search `@recommended`.
   - The checks are enforced: after each edit, a Claude Code hook runs ruff (or ESLint,
     Stylelint and Prettier) on the file and sends what is left back to Claude, and the git
     pre-commit hook refuses a commit unless every check and test passes. Until `npm install` has run, it
     refuses commits that have web files to check, and says so.
   - In the new session, type `/sherpa`. It reads the state of the docs, names the next step of
     `docs/workflow.md`, and starts that step's skill: first `/write-spec`, which interviews the
     user about the project, starting from the purpose given here, and writes `docs/spec.md`.
     For an app with a user interface, `/write-ui` then designs its screens in
     `docs/reference/ui/`, and the user approves the spec with them.
     When the user approves the spec, `/write-design` writes `docs/design.md`, and when the user
     approves the design, `/write-plan` writes the milestones in `docs/plan.md`. `/sherpa` runs one
     step, then stops: run it again for the next one.
     `python scripts/milestones-runner.py` runs the planned milestones unattended. Each milestone
     runs in its own branch, in fresh `claude -p` sessions: one writes its tests with
     `/write-tests`, without reading the code, one builds the code, without changing the tests,
     and one reviews the change with `/code-review-sherpa`, without changing a file. The runner
     merges the branch and pushes. It stops at the first milestone that fails, needs a decision,
     or has a human test.
   - Open the link of the dashboard: it shows the stages of the version and marks the user's
     stage. The reviews of the spec and the design are pages of it, and Refresh reads the files
     again. After a restart of the machine, `python scripts/dashboard.py --background` starts it
     again (`/sherpa` does it too).
   - `python scripts/release.py M<n>` makes the one release of the version, with every milestone
     up to M<n>. Its version is the date, and `docs/releases.md` records it with the version name.
   - Open `docs/workflow.html` in a browser: it shows this loop as a diagram. Click a step to see
     who does it, what it produces, and what enforces it. The rules themselves are in
     `docs/workflow.md`.
   - An idea for later goes into `docs/unapproved-ideas.md`. Nothing is built from that file: an
     idea becomes work only through `/sherpa`, with the user's approval.
   - Review the **Project** section of the new `CLAUDE.md` and the layout table in `docs/design.md`.

Do not edit the generated files or make more commits in this skill. Setting up the project is done
when the script succeeds.
