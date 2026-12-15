# sherpa

**A Spec-Driven Development (SDD) framework that helps a developer build software with an AI coding
assistant.** For now it supports Claude Code only (see [Approach](#approach)). It is delivered as a
Claude Code skill, `project-init`, that sets up a new project. You create an
empty folder and open it in VS Code, then run the skill. It gives the new project its starting
files: `CLAUDE.md` and path-scoped rules, docs, README, tool configs and starting folders. Then it
commits, creates a GitHub repository, and pushes.

This repository is the skill's source. Everything the skill needs is inside `skills/project-init/`.

**Version:** 2026.12.02, with version 5 of the workflow. Its report, presentation and demo are in
`docs/v5/` of the tag `v2026.12.02`. The release notes say what ran
in real Claude Code sessions and what only the suite checks:
[v2026.12.02](https://github.com/alkashef/sherpa/releases/tag/v2026.12.02).

## Contents

- [Objectives](#objectives)
- [Approach](#approach)
- [What it does](#what-it-does)
- [What a new project gets, and why](#what-a-new-project-gets-and-why)
  - [Every project](#every-project)
  - [With the `python` module](#with-the-python-module)
  - [With the `javascript` module](#with-the-javascript-module)
  - [With other modules](#with-other-modules)
- [Stack](#stack)
- [File structure](#file-structure)
- [How to use](#how-to-use)
  - [Set up the machine (once)](#set-up-the-machine-once)
  - [Start a new project](#start-a-new-project)
- [How to contribute](#how-to-contribute)
  - [Set up the environment](#set-up-the-environment)
  - [Run the scripts alone](#run-the-scripts-alone)
  - [Change what new projects get](#change-what-new-projects-get)
  - [The line budget](#the-line-budget)
- [How to test](#how-to-test)
  - [The test suite](#the-test-suite)
  - [Lint and type checks](#lint-and-type-checks)
  - [Checked in real Claude Code sessions](#checked-in-real-claude-code-sessions)

## Objectives

The software a developer builds with sherpa must be:

- **Written with zero lines of code by the developer.** Natural language is the programming
  language.
- **Production-level.** No prototype or demo software.
- **High-quality.** Correct, readable, tested, maintainable.

sherpa builds the planned milestones without interrupting the developer, as fast as possible, with
no loss of quality:

- **Smoother.** A run stops only for a decision that is the developer's to make.
- **Faster.** A run spends less time on tests, repairs and its own checks.
- **Measures.** Stops per run, and run time per milestone.

## Approach

Spec-Driven Development (SDD): the developer approves a spec, then a design, and Claude cuts a
plan that is built one milestone at a time. AI generation is probabilistic, so deterministic checks
(tests, linters, type checkers, hooks) bound it.

**Which assistant.** The ideal is a framework that works with any AI coding assistant (Claude,
Gemini, etc.). The current choice is to limit it to Claude Code, because the skill, the rules files,
the permissions, the hooks and the milestone runner use its features.

**Which system.** sherpa supports Windows only. The suite, the skill, the hooks and the runner are
checked on Windows, and nothing checks them on Linux or macOS. One part runs on Linux all the same:
the `check.yml` workflow of a new project runs `check.py` on a clean Linux machine of GitHub.

**How a new project meets each objective.** The rest of this file gives the details.

| Objective | How a new project gets it |
| --- | --- |
| Zero lines of code | `/sherpa` names the next step and starts its skill. `/write-spec`, `/write-ui`, `/write-design` and `/write-plan` turn an interview into the documents Claude builds from; `milestones-runner.py` runs the plan unattended. |
| Production-level | Approved requirements with stable IDs, acceptance examples, thin milestones, scope controls and permissions that block destructive commands. Ideas that nobody approved stay in `docs/unapproved-ideas.md`, and nothing is built from them. A release is a cut point on a branch where every commit passed the checks, with the date as its version (`release.py`). |
| High-quality | Ruff, mypy, ESLint, Prettier, Stylelint and an 80% branch-coverage floor, run by an edit hook and a pre-commit hook on every change. The tests of a milestone are written from the spec and the design by a session that may not read the code, and the session that writes the code may not change them. `spec_coverage.py` checks that each requirement and each acceptance example of a milestone has a test. A third session reviews the change against a checklist, and a repair must pass every check again. `check.py` also enforces one class per file and the module boundaries of the design. |
| Smooth and fast runs | The runner tries a session again when it did not finish, waits out an API error, gives a test fault to a test session, and repairs a blocking finding one time before it blocks. `check.py` does not run the tests again on the same files and packages. The open ideas are in `docs/unapproved-ideas.md`. |

## What it does

1. `scripts/init_project.py` checks the folder, git, the `gh` login and conda (and changes nothing
   if a check fails), runs `git init`, calls the builder, creates a conda environment with the
   project's name (Python 3.12) and, for a Python project, installs the Python tools into it and
   pins them, then commits, turns on the pre-commit hook, runs `gh repo create`, and pushes.
2. `scripts/build_instance.py` splits the master `assets/CLAUDE_GOLDEN.md` into a `CLAUDE.md` of about
   150 lines that always loads, plus `.claude/rules/*.md` files that load only when Claude touches
   matching files. It copies or fills in the other files from `assets/`. Rules a tool can enforce
   (ruff, mypy, ESLint, `tsc`, permissions) are in the configs, not in prose.
3. `SKILL.md` tells Claude how to run it: what to ask, the command, how to handle failures.

## What a new project gets, and why

The skill writes files, sets up git and GitHub, and creates a conda environment named after the
project (Python 3.12). For a project with the `python` module it also installs the Python tools
(pytest, pytest-cov, pytest-socket, pytest-xdist, hypothesis, mypy, ruff, python-dotenv) into that environment and pins the versions pip
actually installed in `requirements.txt`, so the hooks work from the first commit. It installs
nothing else: the JavaScript tools are installed with `npm install` afterwards, from the pinned
`package.json`.

The idea behind the files: Claude follows written rules most of the time, but not always, and every
line of `CLAUDE.md` costs context in every session. So each rule a tool can check goes into that
tool's config, where it is enforced on every run, and `CLAUDE.md` keeps only what no tool can check.

### Every project

| File | What it is | Why |
| --- | --- | --- |
| `CLAUDE.md` | The rules Claude always loads: workflow, project facts, how to work. About 150 lines. | Claude Code reads it at the start of every session. Anthropic advises keeping it under 200 lines: a longer file uses more context and is followed less reliably. |
| `.claude/rules/*.md` | The other rules, one file per topic, each with `paths:` globs. `code-quality.md` (code smells, architecture, naming, configuration, test code, errors) loads for `src/`, `tests/`, `scripts/` and `main.py`, and `readme.md` for `README.md`. The other files depend on the modules. `llm.md` loads for `prompts/` and every file of `src/`, because the design may give the client of the model any name. | A rule file loads only when Claude touches a matching file, so the Python rules cost nothing while Claude edits CSS. |
| `.claude/settings.json` | Claude Code permissions. Allowed without asking: git status, diff, log, add, commit, push, `check.py`, `spec_coverage.py`, `cleanup.py` and `dashboard.py --background`, and the steps of a milestone in chat: `git switch -c milestone/*`, `git switch main`, `git merge --ff-only milestone/*`, `git branch -d milestone/*`, and `milestones-runner.py --tests-only` and `--review-only`. Asks first: editing `CLAUDE.md`, the workflow and this file; editing the check configs (`ruff.toml`, `mypy.ini`, `pytest.ini`, `.coveragerc`, `package.json`, `tsconfig.json`, `eslint.config.js`, `.prettierrc.json`, `.stylelintrc.json`) and the hook files (`.githooks/`, `scripts/check.py`, `scripts/spec_coverage.py`, `scripts/run-check.sh`), so a check cannot be loosened to make it pass; installing packages; deleting folders; killing processes. Denied: force push, `git reset --hard`, `git clean`, `git restore`, deleting Docker volumes, skipping the git hooks (`--no-verify`, `commit -n`, `core.hooksPath`), and the PowerShell cmdlets `Set-Content`, `Out-File` and `Add-Content`, which write in the ANSI code page on Windows PowerShell 5.1. Also denied: reading a `.env` file with the Read tool, `cat`, `type`, `more`, `head`, `tail` or `grep`, and in PowerShell also `Get-Content`, `gc` or `Select-String`, because what a session reads goes to the AI provider (RUN-19). Each `Bash(...)` rule has a `PowerShell(...)` twin. Also the edit hook: after every `Edit` or `Write`, it runs `scripts/check.py --edited` on that file. Before every edit, a second hook runs `check.py --before-edit`: while the milestone runner works, it refuses an edit from a chat (RUN-25). | Routine steps run without prompts, and commands that destroy work cannot run at all, even in bypass mode. A rule here is enforced; a rule in `CLAUDE.md` is only advice. An `ask` rule refuses when nobody can answer, so an unattended milestone cannot edit the workflow. The spec has no `ask` rule: your approval in the chat is enough, and the runner denies each of its sessions the edit of the spec. On Windows, Claude Code may run commands with its PowerShell tool, which `Bash(...)` rules do not cover. The edit hook makes Claude fix lint errors as it writes, not at the end. An edit from a chat during a run goes into the tree of the running session: in a real run, it made a pushed milestone count as failed. |
| `scripts/check.py`, `scripts/run-check.sh` | The checks: `ruff check`, `ruff format --check` and `mypy` (with `ruff.toml`); `npm run lint`, `typecheck`, `format:check` (Prettier) and `lint:css` (Stylelint) with `package.json`, each once there are files for it to check; four checks that the script does itself: each staged text file is UTF-8, the docs a person reads (`README.md`, `CLAUDE.md`, `docs/*.md`) are plain English by `scripts/ste_lint.py` (at most 2.5 marks for each 100 words, and no sentence of 12 words or more in two docs; `CLAUDE.md` is left out of that last check, because its Project section repeats the purpose and the stack of `README.md` on purpose), one class per file in `src/`, and the module boundaries of `docs/design.md` (the imports of the Python and the JavaScript files in `src/`); and the tests: pytest with the 80% branch-coverage floor, and `npm test`. The tests run after the static checks, and not at all when ruff check, mypy, ESLint or tsc failed: their line then says `skipped` and names the failed check (RUN-34). It prints one line for each check (`passed`, `failed`, or `skipped` with the reason), and `No check applied.` when the project has none. Code in `src/` with no test fails, and a test under `tests/live/` does not count as a test. When every staged file is under `docs/`, the tests are skipped and the other checks still run: a commit of the plan alone (a blocked milestone, an approval) cannot change a test result. After a full pass in which a test ran, it saves a hash to `.claude/logs/tested.txt`: the tree of the files that the tests saw (`git add -A` into a copy of the index, then `git write-tree`), the Python version, `pip freeze`, and `npm ls --all` with `package.json`. The next run skips pytest and `node --test` when the hash is the same (`passed on these files and versions`), so the commit of a session that just ran the checks does not run the suite again (RUN-26). A changed file or package gives another hash; a file that git ignores is not in it, and neither is `docs/`, so a session that deletes its milestone from the plan after the checks does not run the suite again at its commit (RUN-29). Each Markdown file outside `src/` and `tests/` (`README.md`, `CLAUDE.md`, `.claude/rules/`) is not in it either, so an edit of such a file alone does not run the tests again (RUN-63). A test that reads one of these files runs again only at the next change of code. Each full run adds a row to `.claude/logs/checks.csv`: the start, the total seconds, the result, the caller (`hook`, `runner` or `session`, from `SHERPA_CALLER`, which the pre-commit hook and the runner set) and the seconds of ruff, mypy, pytest, ESLint, tsc and `node --test`, so that two runs can be compared (RUN-53). A full run also makes `.claude/logs/check-started.txt` with its start when the file is missing. The runner deletes the file when a build session starts, and its table moves the milestone from Code to Check & commit at that time. The untimed pass of pytest writes a JUnit report to `.claude/logs/tests.xml`, and each full run in which pytest ran adds its 10 slowest tests to `.claude/logs/slowest.csv` (USER-35b). A full run in which pytest failed adds a `tests-failed` row to `.claude/logs/events.csv`, with the hash of the files; a later pass on the same hash adds a `flaky` row (USER-35c). The untimed pass also writes `.claude/logs/coverage.json`, and each full pass of pytest adds a row to `.claude/logs/coverage.csv`: the start, the share of the branches of `src/` that the tests ran, and the share of the requirements that `spec_coverage.py` lists as `tested` or `manual` (USER-35d). With `--edited` it checks one file: ruff, ESLint, Stylelint and Prettier fix what they can, and the rest goes back to Claude, also a second class in the file. Ruff leaves an unused import (F401) in the file and does not report it there, because a session often adds an import one edit before the line that uses it. The full run still reports it (RUN-45). With `--before-edit` it refuses the edit, as a JSON `deny` decision, while the process of `.claude/logs/runner.lock` runs and the edit does not come from one of the runner's sessions (they carry its process ID in `SHERPA_RUNNER`); `--runner` says whether the runner works, and exits 2 when it does (`/sherpa` runs it first). A lock whose process ended counts as no lock. `run-check.sh` finds the project's conda Python (the active environment, or `envs/<name>` under conda's folder) and runs `check.py` with it. | One command runs every check the extensions show in the editor, and both hooks use it. The line for each check shows which checks ran, so a check that did not run never counts as a pass. `python` alone is not reliable in hooks: on Windows it can be the Microsoft Store stub, and Claude Code's shell may not have the environment active. |
| `.githooks/pre-commit` | Runs `scripts/run-check.sh`. A failing check or test refuses the commit. `init_project.py` turns it on with `git config core.hooksPath .githooks` after the first commit; after a fresh clone, the new README says to run that once. | Lint errors, type errors and failing tests cannot reach the history, from Claude or from you. The workflow already tells Claude to run the tests before a commit; the hook makes sure, for every commit. If a tool is missing (before `npm install`, for example), it refuses the commit and names the tool. |
| `.gitattributes` | LF line endings for every text file, on every machine. | The hook scripts fail under `sh` with CRLF endings, which git on Windows (`core.autocrlf=true`) would otherwise give them. |
| `docs/workflow.md`, `spec.md`, `design.md`, `plan.md` | The working loop (copied) and its three documents (filled in with the name and purpose). The loop: each version runs its stages in order (version, spec draft, UI design for an app with a user interface, spec review, design, design review, plan, build, release), with one approval of the spec and one of the design, each on a review page of the dashboard, and no approval of the plan. An approved stage does not open again for a new wish: it goes into the next version, and only a real fault comes back to you, as one question. Then one milestone at a time, each in its own branch, in a test session, a build session and a review session, and merged by the runner. `spec.md` is the full requirements template: the version (its name, whether it has a UI design, what is in scope and out of scope), scenarios (one block `### SCN-NNN: <actor and goal>` each), EARS requirements, acceptance examples, assumptions, open questions (an approved spec has none) and the approval record. The acceptance examples list the cases of each scenario, the most likely ones first, and each example gets a test. `design.md` gives each decision a Status: `Decided` (you chose or confirmed it), `Proposed` (Claude derived it) or `Superseded`; the design is approved when no decision is `Proposed` and no design question is open. It holds one diagram of the components, a table of module boundaries that `check.py` enforces, a table of the libraries and one of the external services (a row is your approval, and no milestone session may change one), a table of the rules modules that the project needs (you approve it with the design, and `/write-design` then adds the missing modules with no second question), and a table that gives each requirement a test level. `plan.md` lists the milestones in a table, "Milestones at a glance", with the model, effort, human test and status of each, and holds one block per milestone, and at its end the live checks with your approval and budget ceiling ("Live checks"). When a milestone needs your decision (a spec change, a library or a service that the design's tables do not name, a forbidden action, real user data, a test fault that a test session did not repair), Claude sets its Status to `blocked`, adds a **Blocked** entry with the question to its block, and commits nothing: the runner keeps the work in the milestone branch and commits the plan alone on the base branch. You add an **Approval** entry, set the Status to `approved`, and commit; the next run reads your approval and goes on from the work that the branch kept. Everything else a milestone decides itself: it takes the most conservative option, records a design change as a `Proposed` decision marked "auto-decided in M<n>, review", and reports it as a `DECISION:` line for you to review after the run. | `/write-spec` writes the spec, `/write-design` the design, then a plan, one milestone at a time. Claude works from these files instead of from memory of past sessions. Only the spec is locked in a milestone, so an unattended run stops for a requirement, not for a detail. |
| `docs/workflow.html` | The loop of `workflow.md` as a diagram (copied): one page, no dependencies, opened in a browser. `/sherpa` at the top, then the stages of a version (Version, Spec draft, UI design, Spec review, Design, Design review, Plan), then the test, build and review sessions of a milestone and the runner's merge. A click on a step opens a panel: who does it, what it produces, what enforces it. Each section of a panel folds. A card where a person acts is pale yellow. Each arrow runs from card to card and touches both. The page also holds the philosophy of the workflow: one sentence under the title, and eight principles under the diagram. The principles are a plain list. The Sherpa mark is next to the title. | You see the whole loop, and where the approvals and the checks are, before you read the rules. `workflow.md` owns the rules; the page only shows them. |
| `docs/reference/ui/` | Not in a new project. `/write-ui` makes it for an app with a user interface (UI design `yes` in section 1 of the spec): one plain HTML file for each screen, with no script and no link to another file, and the index `ui.md`, written last. The dashboard shows the screens in the spec review and the design review, in a frame that runs no script. | You see the screens before you approve the spec, and you approve the spec and its screens together. A screen opens alone and offline, so it looks the same everywhere. |
| `docs/unapproved-ideas.md` | A list of ideas for later that nobody approved, one line each (copied). You add to it, or ask Claude to note an idea. `/sherpa` routes an idea you take up to the skill that fits it, and that skill deletes its line. | An idea needs a place that is not the spec. Nothing is designed, planned, tested or built from this file: an idea becomes work only through the loop, with the approval its step needs. |
| `.claude/skills/sherpa/`, `write-spec/`, `write-ui/`, `write-design/`, `write-plan/`, `write-tests/`, `code-review-sherpa/`, `find-bugs/` | Eight project skills, copied as they are. `/sherpa` is the way in: it reads the state of the docs and what you ask, names the stage of the version that comes next (the same stage that the dashboard marks), starts the skill of that stage, and stops; it also starts the dashboard, notes an idea for later, and reports where the project stands. `/write-spec` starts each version with its block (name, UI design, scope), interviews you one question at a time and writes the whole draft of `docs/spec.md` (a glossary of the domain terms, EARS requirements with stable IDs, scenarios, acceptance examples), each requirement written so that a test can be built from it before the design exists; it reviews no inferred requirement and no example in the chat, gives you the link of the spec review on the dashboard, and records your one approval with a commit. `/write-ui`, for an app with a user interface, designs the screens on the draft spec: one plain HTML file for each screen in `docs/reference/ui/` (no script, no link to another file), the index `ui.md`, and the requirements that the screens need in the draft; you approve the spec and its screens together. `/write-design` turns the approved spec into `docs/design.md` (decisions with `DEC-NNN` IDs, architecture, the data model as one Mermaid `erDiagram`, interfaces, and the test level of each requirement: `unit`, `e2e`, `ui` or `live`). `/write-design` also gives you the link of the design review and records your one approval. `/write-plan` turns the approved spec and design into `docs/plan.md` and commits it, with no approval: a table of milestones with model, effort and status at the top, and a block per milestone with its tests and how to build it; a fix of behavior the spec already states is one milestone. `/write-tests` writes the failing tests of one milestone from the spec and the design, without reading `src/`. `/code-review-sherpa` reviews the diff of one milestone against the spec, the design and a checklist (four standards and a short list of 8 code smells), without changing a file, and reports each finding as a `FINDING:` line. `/find-bugs`, before a release, compares the code changed since the last release with the spec and the design, with most attention on the lines that no test runs, and writes each bug as a fix milestone for you to approve. Each skill ends by telling you the next one to run. Start them in a new Claude Code session: skill files created after a session starts load only in a new one. The first five are interactive; `milestones-runner.py` uses `/write-tests` and `/code-review-sherpa`. | The spec, design and plan are written by a method, not improvised: Claude asks instead of guessing, and nothing is built from a requirement or a design that was never approved. |
| `README.md` | Filled in with the name, purpose, stack, folder table, setup, run and test commands. | Every project starts with a README that says how to set it up and run it. |
| `.gitignore` | Ignores secrets (`config/.env`), data, models, logs, caches, `node_modules`, releases (`dist/`), local settings, and the files of the dashboard (`dashboard.html`, `.claude/dashboard.json`). | Secrets and large or generated files never reach GitHub. |
| `config/.env.example` | The list of settings, with secrets left empty. | Copied to `config/.env`, which is never committed, so settings live in one place and secrets stay out of the code. |
| `config/sherpa.json` | The settings of sherpa (RUN-31). `test_writer` is the AI that writes the tests (`claude`, `antigravity`, `codex` or `copilot`), with its recommended model and effort, written by the builder from `--test-writer`. `test_processes` is the number of pytest-xdist processes of the untimed tests (4, the value measured in a project). `check_budget_minutes` is the budget of a full check, in minutes: `null` in a new project, because a number from the runs of one project would fit sherpa to that project. With a number, the Build page of the dashboard shows each full check over it in red, with its 10 slowest tests (USER-35b). | A model of another family can catch faults that the model of the build session does not see. In the second trial (`trials/test-writers/`), Claude, Codex and Antigravity passed every gate in all their runs and caught the same median of seeded bugs; Claude stays the default because it was the fastest. The runner reads `test_writer`; `--test-writer` overrides it for one run. With 4 processes, a full check of a project went from 16 to 17 minutes to 8.6 to 10.4 minutes. |
| `.vscode/settings.json` | Format on save, UTF-8, LF line endings, ruff for Python, Prettier and ESLint fixes for JavaScript, mypy with `mypy.ini`, pytest in `tests/`. The default terminal is cmd, and each new terminal runs `conda activate <project name>`. | The editor applies the same checks as the command line while you type, and every terminal starts in the project's environment, so nothing is installed into `base` by mistake. |
| `.vscode/extensions.json` | Recommends extensions for the modules you chose: Python, Ruff and Mypy with `python`; ESLint and Prettier with `javascript`; Prettier and Stylelint with `html-css` or `ui-design`. Error Lens and SonarLint for every project. Built by `build_instance.py`, not copied. | VS Code offers to install them when the project opens; nothing installs them without your click. A project gets only the extensions its files use. |
| `.github/workflows/check.yml`, `.github/workflows/mutation.yml` | `check.yml` (every project): at each push, a clean Linux machine installs the project from `requirements.txt` (and `npm ci` for JavaScript, with the Playwright browsers when the project has `ui` tests) and runs `python scripts/check.py`. `mutation.yml` (Python and JavaScript projects): a manual workflow that runs `mutmut` 2.5.1 or Stryker on the files changed since the last release, and keeps the surviving mutants, with the change of each one, as an artifact for `/find-bugs`. A run that fails, or that makes no mutant, fails the workflow. mutmut 3 cannot run here: it refuses a module whose name starts with `src.`. | A dependency that is installed on your machine but missing from the dependency file fails at the next push, not at the next clone. Mutation tests find the tests that no change of the code breaks, but they take long, so they run only on demand. |
| `scripts/dashboard.py` | `python scripts/dashboard.py --background` starts a server on 127.0.0.1 in its own process, writes `dashboard.html` (git ignores it and `.claude/dashboard.json`, the port of the server) and prints the link; `/project-init` runs it. Without `--background` it serves in the terminal and opens the browser; `--out <file>` saves the page and serves nothing. A fixed left panel that folds shows the project, the time of the last read, Refresh, and the stages of the version: Version, Spec draft, UI design (not for an app that is command-line only), Spec review, Design, Design review, Plan, Build, Release. The stage of the user is the first true rule: no filled version block or a released name (Version); a draft with an open question or no requirement (Spec draft); UI design `yes` and no `docs/reference/ui/ui.md` (UI design); a draft (Spec review); an open design question or a design older than the spec (Design); a `Proposed` decision and no milestone row (Design review: a decision that a milestone adds waits for the end of the build); a milestone row (Build); milestone commits after the last release tag (Release); else Plan. Each stage opens its page. The spec review (with a second panel of its parts) copies the version block, each scenario with the functional requirements that name it, the requirements of no scenario, the non-functional requirements and the UI screens; the design review copies the libraries, the directory structure, the rules modules, the components, the data model, the UI screens and the external services. The Build page has the plan, a table of the time and the tokens of each milestone that ran on this machine (from `.claude/logs/timings.csv` and `sessions.csv`; the columns of the runner's table, ID, title, model and effort, then the sessions, the tokens, and the share of the time, with the time in brackets, in the order of a run: tests, build, reviews, repairs, the runner's own checks and the wait for an approval; a Total row, and a list under the table that says what each column means), a table of measures (USER-35a: the value, the target and the trend over the milestones of Autonomy, the failed stops with target 0, the blocked stops and the wait for an approval, of Cost, the time, the tokens, the share of the runner's checks and the tokens of each session type, and of Simplicity, the sessions, build tries, test rounds, repairs and reviews with target falling, that is, over the median of the milestones before it is off target; a value off its target is red), the stops with their causes (the runner writes the cause of a stop to `timings.csv`), the time of the last 50 full checks from `checks.csv`, against `check_budget_minutes` when it has a number (USER-35b), the measures of USER-35c (Intent: the changes of the spec that the runner refused, from `events.csv`; Method: the lines in `src/` and `tests/` from commits with no `M<n>:` subject and no Claude trailer, from `git log`; Independence: the fix milestones whose `- **Fixes:**` entry names the milestone; Quality: the change failure rate, target under 10%, and the flaky tests), the measures of Proof (USER-35d: the branch coverage, target 80% or more, and the requirement coverage, target 100%, from the last row of `coverage.csv` in the runs of each milestone), the blocked milestones, the `DECISION:` and kept `FINDING:` lines of the runner logs and the problems of `spec_coverage.py --consistency`. The panel also links Project and the older versions, and the files `docs/spec.md`, `design.md`, `plan.md` and `unapproved-ideas.md`, which open in a new tab. Each page opens with a second panel of its parts and shows one part at a time. The Project page has the principles (a summary of each principle of `docs/workflow.html` with its status at the last milestone, then a section for each with its measures), the trace of each requirement (design, code, tests, state, milestone), the data model of the design, the lines of each file of `src/` as bars grouped by the modules of the table Module boundaries (a file of no module is under "Not in the design"), the imports between the modules and the classes. The page is light. The Sherpa mark is at the top of the left panel, and a stage that you review (the one with the person icon) is pale yellow. Refresh asks the server to read the files again, rewrite the page and put the new content in place; with no server, it says how to start one. The browser draws the Markdown and the Mermaid diagrams with `marked` and `mermaid`, pinned on a CDN with their SHA-384 hashes; with no network it shows the text. Outside the reviews it never shows a bare ID. Standard library only. | You see the state without reading four files and git, and you review the spec and the design on one page, in the words of the docs. Each fact still has one owner: the page holds none of its own. |
| `scripts/milestones-runner.py` | Runs the open milestones of `plan.md` in order. Each one runs in its own branch, `milestone/M<n>`, in unattended `claude -p` sessions with the model and effort of its row (`haiku`, `sonnet` or `opus`, meaning the latest of that family, or a full model ID such as `claude-sonnet-5-5` to pin a version): a test session, a build session that may not edit `tests/` and commits without a push, and a review session. The test session runs in a temporary folder with the docs, the rules, the tool configs and `tests/`, but no `src/` and no `.git`; the AI of `config/sherpa.json` writes the tests (Claude by default; Antigravity, Codex or GitHub Copilot with `--test-writer` or at `/project-init`). The runner copies `tests/` back and checks them itself: ruff and mypy, ESLint, Prettier and `tsc` on the JavaScript files of `tests/` that changed (`tsc` without the errors of a missing module or export, RUN-68), the reason of each new failure from the JUnit report of pytest or `node --test` (a wrong value, or a missing module that the Owner names), and the older tests, Python and JavaScript (RUN-30) (an older test that also fails on the commit before the session is a failure from before: the run stops, so that you plan a fix milestone, and the writer is not blamed); a problem goes back to the writer once, with its error type and message. The review runs in a temporary git worktree, so it cannot change the branch. A finding about `tests/` goes to a test session (and, if a test changed, a build session commits `M<n>: test repairs`), any other finding to a repair session; then a last review runs. A finding of that last review that is `high`, or `medium` with a requirement ID as its rule, blocks the milestone (a `low` finding never blocks, and the review rates wrong behavior against a requirement `high`), after one more repair session and one more last review, the first time, when the repair commits a change: the runner writes the Blocked entry into the plan on the base branch. After your approval the next run rebases the branch and gives your decision and the findings to a repair session: when it changes nothing, the runner merges the code you saw; when it commits a change, the last review checks that change, and its findings block as usual. A build session that finds a test fault (a test that goes against the spec or a `Decided` decision, or that no right code can pass, or an older test that fails because of a new requirement: a decision never makes a test pass against the spec, RUN-70) reports a `TESTFAULT:` line and commits nothing: the runner gives it to a test session, which changes the test only when it agrees, and the build runs again; when it disagrees, the milestone is blocked. A repair or rebuild session that finds a test wrong reports a `BLOCKED:` line: the runner keeps its work as `M<n>: partial work` and blocks the milestone in the same way, and after your approval a test session gets your decision before the build goes on (when the branch holds the build commit and that test session changes a test, a rebuild session commits `M<n>: test repairs`, RUN-69). The other findings are counted. The build, rebuild and repair sessions run `check.py` and `git commit` in the background and wait for the notification of their end (RUN-56): in a real run, a check in the foreground reached the 10-minute limit of a tool call, and the waits, polls and kills that followed cost about 54 minutes. While they work, they run only the test files of the milestone and the tests that failed, and `check.py` one time, before the commit (RUN-32): in real runs, one session ran the full checks up to 8 times. `--tests-only M<n>` and `--review-only M<n>` run the test session and the review alone, for a milestone in chat. Then the runner itself merges with `git merge --ff-only`, pushes the base branch and deletes the milestone branch. Checks first: the project's conda environment is active and `python` on the PATH of a session is its Python (each session gets the folders of the environment first on its PATH), `.claude/settings.json` exists (each Claude session loads only the settings of the project, `--setting-sources project,local`, so your own plugins and hooks stay out of a run, and `--strict-mcp-config`, so no MCP server of your account loads, only those of the project's `.mcp.json`), the commit hook is on, git is clean, the branch pushes to a remote, each milestone row has its six cells, `spec_coverage.py --consistency` passes (it refuses a milestone whose Refs name a `Proposed` decision), and a test writer other than Claude answers one short prompt. Three start checks cover the installs (RUN-47): each library of the table Libraries of `docs/design.md` (its install name in backticks) is installed in the conda environment or in `node_modules`, each browser that the design names (Chromium by default) starts one time, headless, when Playwright is in that table, and `check.py` passes on the base branch (the tests run only when the hash of `tested.txt` does not match). A missing library or browser stops the run with its install command; a row with no name in backticks gives a warning. After the build session and after a repair: the row left the plan, git is clean, no file in `tests/` changed after the test session, `spec_coverage.py M<n>` passes, `docs/spec.md` is as it was, each `Decided` row of `docs/design.md` is as it was, or only its Status changed to `Superseded` (only you make a decision `Decided`), and each row of its tables Libraries and External services is as it was. A milestone with a **Human test** entry stops the run after its merge: the runner prints the entry and goes on only when you answer `yes`. When a session blocks its milestone, the runner keeps the work in the milestone branch (a commit `M<n>: partial work`), commits the plan alone on the base branch (`M<n>: blocked`), pushes, and prints the question (when git refuses that commit or that push, the runner says how to finish the step by hand); after you approve and commit, run it again: a test session gets your decision first (it changes a test only when the decision says so), and the milestone goes on from that work. A session that did not finish, or ran over `--timeout-minutes` (default 90; the runner stops it with every process that it started, `taskkill /T` on Windows, because a child process that still holds the output kept a session of a real run going 49 minutes after its limit), is tried again (`--retries`, default 1) from the changes it left (before the retry of a build or repair session, the runner deletes each untracked file in `tests/` that the test session did not write and names it in the log, RUN-65) (a try that ends with an API error, when the network or the AI provider is down, runs again after 1, 5 and 15 minutes and does not count as a retry), and gets the reason for the failure; after the last try the runner stops, and `--resume` starts the next run on that dirty tree. When the milestones are done, it runs `live_checks.py` and prints the result. While it runs the milestones, it writes its process ID to `.claude/logs/runner.lock` and deletes it when it stops, so that the hook before an edit refuses an edit from a chat (RUN-25). It also keeps the machine awake until the run ends (RUN-55): a closed lid still makes the machine sleep, so the start message says to keep it open, and on battery the runner warns. A live table shows each milestone with its duration, its counts of `DECISION:` and `FINDING:` lines and its result, the planned milestones of the range in dark grey, a Total row and a progress bar; under the milestone that runs now or that stopped, each step (Tests first, Code, Check & commit, Review, Merge & push) has a line with its time and its state, and Check & commit starts at the first full run of `check.py` in the build session (the runner deletes `.claude/logs/check-started.txt` when Code starts, and `check.py` makes it again); logs and timings in `.claude/logs/`. Each Claude session runs with `--output-format json`: the runner writes its report to the log and a row to `sessions.csv` (milestone, kind, try, model, effort, start, seconds, and the input, cache write, cache read and output tokens, from `modelUsage`, which also counts the subagents). The JSON form changes only how claude prints its answer: the session, its tokens and its time stay the same. It adds a `spec-refused` row to `.claude/logs/events.csv` when a session changed `docs/spec.md`, and a `fixes` row for each milestone that the `- **Fixes:**` entry of a merged fix milestone names (USER-35c). `--start N`, `--end N`. | A planned list of milestones runs without you, in fresh sessions, so no session carries another's context. The tests are not written by the session that must pass them, and the code is not reviewed by the session that wrote it. The base branch gets only commits that passed every check, because a script merges, not a session. The hooks still check every commit, and the runner stops instead of guessing. |
| `scripts/spec_coverage.py` | Lists each requirement ID and each acceptance example of `docs/spec.md` as tested (a test under `tests/` has the ID in its name), manual (a `Manual:` entry of the plan names it), planned or missing. With `M<n>` it checks the requirement IDs in the Refs of that milestone and the acceptance examples that cite them: each must be in the spec, and be tested or manual. With `--consistency` it checks that the spec, the design and the plan agree: each ID in a Refs entry, in a Tests first entry and in the test design table is a row of its document, and each requirement has a test level, that each requirement ID that the spec names is a row of a table (a requirement written in a list item would get no test; an ID in a `code` span and a standard name such as SHA-256 do not count), that no Refs entry names a `Proposed` decision, and that an approved spec has no open question (nothing is deferred). It only reads files. | Requirement coverage is the primary measure of the tests, and line coverage cannot show it. The milestone runner uses it as a gate, and runs the consistency check before the first milestone. |
| `scripts/live_checks.py` | Runs the tests in `tests/live/`: the ones that call a live external service (a paid API, an LLM) with a test account. It runs them only when `docs/plan.md` holds your approval and a budget ceiling under "Live checks". The ceiling is an amount and a currency, such as `5 USD`, and the tests get the amount in `LIVE_BUDGET_CEILING` and the currency in `LIVE_BUDGET_CURRENCY`. It prints one line: passed, failed or not run. The runner starts it after the milestones of a run. | A fake proves that the code agrees with the fake. A live check proves it against the real service, with no AI session, and only within the budget that you approved. |
| `scripts/release.py`, `docs/releases.md` | `python scripts/release.py M<n>` makes a release that holds every milestone up to M<n>. The version is the date (`YYYY.MM.DD`, then `.2` for a second release on the same day). It builds `dist/<project>-<version>.zip` from the commit of M<n> with `git archive`, adds the installed versions (`versions/pip-freeze.txt`, and `versions/npm-ls.txt` with a `package.json`) so the release can be installed again with the same versions, tags that commit `v<version>`, adds a row to `docs/releases.md` with the version name of `docs/spec.md` (section 1), commits and pushes. It refuses a spec with no version name, and a second release of a name. `--dry-run` shows the steps and changes nothing. | A release is a cut point on a branch where every commit passed the checks, so a version always names code that was tested. You start it, and no AI session runs. One release ends a version: a fix after it goes into the next version. |
| `docs/bugs.md` | One row for each known bug that no milestone fixed yet: its ID (`B1`), its requirement, what fails, the evidence, and the first and last date seen. A timed test that fails is a warning: in a chat the session adds its row in the same commit, and in a run the runner adds it in a commit of its own before the merge (from `.claude/logs/timed.csv`, which `check.py` writes). A second failure of the same test changes only its last date. When the plan has no open milestone, `/sherpa` starts `/write-plan`, which turns each row into a fix milestone; `/find-bugs` runs the timed tests again. | A test of a time limit failed at random in a real run: 2.0 s allowed, 0.88 s alone, 2.36 s with coverage and 3.65 s under load on battery. It stopped a milestone and cost about 4 hours. As a warning, it stops nothing, and the record keeps it until a fix milestone. |
| `scripts/cleanup.py` | Deletes caches and generated files (`__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, coverage, logs). Never source, data or environments. `--dry-run` lists only. | One safe command Claude may run without asking. |
| `src/`, `tests/unit/`, `tests/e2e/` | Empty starting folders (each holds a `.gitkeep`). | Every project has the same layout, which the rules and configs assume. |

### With the `python` module

| File | What it is | Why |
| --- | --- | --- |
| `ruff.toml` | Linter and formatter config: line length 100, docstrings, type annotations, import order (`src` is first-party, whether or not its files exist yet), imports only at the top of a file, naming, security checks, no `print` outside `scripts/`, no TODO comments, pathlib, and limits on complexity (8), arguments (4) and statements per function (15). | Ruff checks style, common bugs and code smells in well under a second, so Claude can run it after every change. The limits keep functions small. |
| `mypy.ini` | Type checker config: `strict = True` on `src/`. | Strict typing finds wrong types and missing `None` checks before the code runs, and typed code is easier for Claude to change safely. |
| `pytest.ini` | Test config: tests live in `tests/`, async tests run without decorators, a normal run skips `tests/live/`, and pytest-socket refuses a connection to any host but this machine (`live_checks.py` lifts it for `tests/live/`). It registers the marker `timed` for a test that asserts an elapsed time. The test command, `python scripts/check.py`, runs the tests in two passes: `-m "not timed"` with 80% branch coverage in the processes of `config/sherpa.json` (pytest-xdist, RUN-31), then `-m timed` without coverage, where a failure is a warning (RUN-54). | Tests prove a change works. The coverage floor stops untested code from growing. A test cannot reach the network or a real service by mistake: a test of a real run downloaded a book for 15 milestones before it failed. |
| `.coveragerc` | Coverage config: `patch = subprocess` also measures the Python processes that a test starts, when they end by themselves. | An end-to-end test that runs `main.py` as a process counts for the coverage floor. Without it, a correct project with such tests failed the floor in the trial of the test writers. A server that a test stops writes no data, so the Testing rules ask for a test of its code in the test process too. |
| `requirements.txt` | pytest, pytest-cov, pytest-socket, pytest-xdist, hypothesis, mypy, ruff and python-dotenv, each pinned with `==`. With `--no-conda`, or if the install fails, only a comment naming them. | The skill installs the latest versions into the new environment and pins what pip installed, so it never guesses a version, and a clone gets the same tools. |

### With the `javascript` module

| File | What it is | Why |
| --- | --- | --- |
| `package.json` | Dev-only tools, pinned: ESLint with `eslint-plugin-jsdoc`, TypeScript, Node types, Prettier, Stylelint. Scripts: `typecheck`, `lint`, `lint:css`, `format:check`, `test` (it skips `tests/live/`). Also with `html-css` and `ui-design`. | The app itself has no dependencies and no build step. These tools only check the code. |
| `.prettierrc.json`, `.stylelintrc.json` | Prettier formats JavaScript, CSS and HTML at line length 100 (as ruff does). Stylelint checks CSS with its standard rules, BEM class names, and no color value outside `theme.css`. Also with `html-css` and `ui-design`. | The formatting and CSS the editor extensions show are checked by the hooks too, so they cannot drift. |
| `tsconfig.json` | Type-checks plain JavaScript (`checkJs`, `strict`) without compiling. | Type errors are found in `.js` files without switching to TypeScript. |
| `eslint.config.js` | ESLint rules: the same size limits as ruff, one class per file, `const` over `let`, `===`, no TODO comments, no `console` outside `log.js`, no `fetch` outside `api.js`, no `innerHTML`, and, with `eslint-plugin-jsdoc`, JSDoc with `@param {Type}` and `@returns {Type}` on each named function and an `@module` block in each file of `src/`. | It enforces the JavaScript rules from `CLAUDE.md`, including the ones that keep unsafe HTML out. |

### With other modules

Most modules add only a rules file under `.claude/rules/`. Some also add folders: `data` adds
`data/`, `llm` adds `models/` and `prompts/`, `static-site` adds `content/` and `site/`, and the
`html-css` and `ui-design` modules add `tests/e2e/ui/`. `docker` adds `.dockerignore`, which keeps
secrets, data, models, caches, tests and docs out of the image.

## Stack

Python 3.12 (this repository's conda environment, `sherpa`). The scripts use only the standard library. They were
checked with ruff 0.17.0 and mypy 2.4.0 using the configs in `assets/`.

## File structure

```text
CLAUDE.md                       instructions for working on this repository
.github/workflows/suite.yml     runs the suite and the checks on a clean Windows machine
requirements-dev.txt            the pinned tools for the suite and the checks
ruff.toml, mypy.ini, pytest.ini the configs of sherpa itself
.githooks/pre-commit            runs scripts/check.py before each commit
scripts/                        the rebuild of sherpa: no part of the skill
  milestones-runner.py          builds the milestones of docs/plan.md unattended
  run-settings.json             the rules of its sessions
  check.py                      the linters, the type checks and the suite
  spec_coverage.py              checks docs/plan.md, and the tests of a milestone
docs/
  workflow.md                   how sherpa itself is built: the files, the loop, the run
  spec.md                       what sherpa must do: requirements with IDs, and examples
  design.md                     how to build it: decisions, files, formats, interfaces, test design
  plan.md                       the milestones that are left
  unapproved-ideas.md           the open ideas
  references/sherpa-design/     the agreed design and its reasons: principles.md,
                                design-choices.md and the page workflow.html; also the two
                                proposals of December 6, 2026, which are not approved
  references/sent-out-v1/       SDD report, presentation and demo of the first workflow
skills/project-init/            the skill. Install by copying this folder.
  SKILL.md                      what Claude reads: steps, questions, failure handling
  scripts/
    init_project.py             folder, git, GitHub: the entry point
    build_instance.py           builds the files; holds the section-to-file map and path globs
  assets/                       everything a new project receives, laid out as in a project
    CLAUDE_GOLDEN.md            the master, in tagged sections. Never copied.
    CLAUDE_GOLDEN.md.646        the master before the cut to the line budget. Reference only.
    docs/                       workflow.md, workflow.html, unapproved-ideas.md, releases.md, bugs.md (copied); spec, design, plan (filled in)
                                (in a project, /write-ui adds docs/reference/ui/, and the dashboard
                                writes dashboard.html and .claude/dashboard.json, which git ignores)
    .claude/skills/             sherpa, write-spec, write-ui, write-design, write-plan, write-tests, code-review-sherpa, find-bugs (copied)
    .github/workflows/          check.yml (the checks on each push), mutation.yml (mutation tests) (copied)
    scripts/cleanup.py          cache cleaner (copied)
    scripts/check.py            the checks both hooks run (copied)
    scripts/spec_coverage.py    which requirement has a test, and do the docs agree (copied)
    scripts/ste_lint.py         plain English in the docs: an MIT port of ste-lint (copied)
    scripts/dashboard.py        the stages, the reviews and the trace, on a local page (copied)
    scripts/live_checks.py      runs the tests that call a live service (copied)
    scripts/release.py          cuts a release: version, archive, tag, record (copied)
    scripts/milestones-runner.py  runs the plan unattended (filled in)
    scripts/run-check.sh        finds the project's Python, runs check.py (filled in)
    .githooks/pre-commit        the git hook (copied)
    README.md, requirements.txt, config/.env.example    (filled in or copied)
    ruff.toml, mypy.ini, pytest.ini, .coveragerc        Python checks
    package.json, tsconfig.json, eslint.config.js       JavaScript checks
    .prettierrc.json, .stylelintrc.json                 formatting and CSS checks
    .gitignore, .gitattributes, .dockerignore, .claude/settings.json, .vscode/
tests/                          the test suite (not installed with the skill)
  fake_gh.py, fake_conda.py     stand in for the GitHub CLI and conda; never touch the real ones
  helpers.py, conftest.py       the sandbox: project folder, bare remote, isolated git config
  test_assets.py                the assets match what the builder expects
  test_build_instance.py        what the builder writes and leaves alone
  test_init_project.py          init end to end, and every refusal
  test_checks.py                check.py and both hooks, with the real ruff, mypy and pytest
  test_dashboard.py             the dashboard page
  test_spec_coverage.py         which requirement has a test, on a small spec, design, plan and tests
  test_live_checks.py           the live checks: approval, budget ceiling, result
  test_release.py               a release, on a git project with a bare remote
  test_runner.py                the milestone runner, with a fake claude
  fake_claude.py                stands in for `claude -p`: the sessions of a milestone
trials/test-writers/            two trials of the test writers, kits and results (not collected)
pytest.ini                      points pytest at tests/ and the skill's scripts
```

`assets/CLAUDE_GOLDEN.md.646` is the master as it was before it was cut from 646 lines to 525, so
that the always-loaded `CLAUDE.md` would fit under 200 lines. The name records its line count. It
is kept so you can see the full wording of rules that were shortened or dropped, and bring one back.
Nothing reads it: `build_instance.py` reads only `CLAUDE_GOLDEN.md`, and new projects never get it.
Do not edit it.

## How to use

First set up the machine, once. Then start each new project.

### Set up the machine (once)

You need VS Code, and Claude Code (the VS Code extension or the `claude` command) signed in to
your account.

#### 1. Install the skill

1. Copy `skills/project-init` to `%USERPROFILE%\.claude\skills\project-init`.
2. If an old `%USERPROFILE%\.claude\skills\project-docs-init` is there, delete it. This skill
   replaces it.
3. If `%USERPROFILE%\.claude\skills\` has a folder with the name of a project skill (`sdd`,
   `sherpa`, `write-spec`, `write-ui`, `write-design`, `write-plan`, `write-tests`,
   `code-review-sherpa`, `find-bugs`), remove it. Claude Code uses a personal skill before a project skill of the same
   name, so a new project would run the old copy.
4. After every change to the skill, copy it again.

#### 2. Set up GitHub

1. Install Git and the GitHub CLI:

   ```bat
   winget install Git.Git
   winget install GitHub.cli
   ```

2. Open a new terminal. The old one does not see the new PATH.
3. Log in:

   ```bat
   gh auth login
   ```

   When it asks whether to authenticate Git with your GitHub credentials, answer yes. The skill
   pushes the first commit with them.

4. Give git the name and the email of your commits, once:

   ```bat
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

If winget fails with `0x8a15000f` (data required by the source is missing):

1. In an administrator terminal, run:

   ```bat
   winget source reset --force
   ```

2. Install again (step 1).

#### 3. Set up conda

1. Install Miniconda.
2. Set it up for cmd, once, so that `conda activate` works in the VS Code terminal:

   ```bat
   conda init cmd.exe
   ```

You do not create a conda environment for a new project. The skill creates it, named after that
project.

### Start a new project

Do "Set up the machine" above once. Then, for each new project:

#### 1. Create the project folder

1. Create an empty folder for the project, for example `%USERPROFILE%\GitHub\my-app`.
2. Open it in VS Code (File > Open Folder). The folder may hold only `.git`, `.claude` and
   `.vscode`. A repository with commits is refused, because the skill is for new projects.
3. Open Claude Code in that folder (the VS Code extension, or `claude` in the VS Code terminal).

#### 2. Run the skill

1. Type `/project-init`, or just say "start a new project".
2. Answer its questions. It proposes a default for each:
   - *Project name*: the GitHub repository name and the conda environment name. Default: the
     folder name.
   - *Purpose*: one line. It goes into `CLAUDE.md`, the spec, the README and the repository
     description.
   - *Modules*: what the project has. It proposes some from your purpose. Default: `python`.
   - *Visibility*: private unless you say public.

   | Module | Add when the project has |
   | --- | --- |
   | `python`, `javascript` | Python code, JavaScript or TypeScript |
   | `html-css`, `ui-design` | a browser front end, a user interface |
   | `http-apis`, `cli`, `mcp` | an HTTP API, a command-line interface, an MCP server or host |
   | `data`, `llm` | data files or a store, LLM calls or local models |
   | `logging`, `long-running`, `validation` | logging, async jobs, user-input validation |
   | `static-site`, `docker` | a Markdown-to-HTML site, Docker |

3. Wait for it to finish. It checks everything first and changes nothing if a check fails. Then it
   runs `git init`, builds the files, creates the conda environment and installs the Python tools
   (about a minute), makes the first commit (the whole scaffold), turns on the pre-commit hook,
   creates the GitHub repository, and pushes `main`. It ends by printing the repository URL and the
   environment.

#### 3. Start a new Claude Code session

1. Open a new conversation in the same folder. `CLAUDE.md`, the rules, the permissions, the edit
   hook and the project skills (`/sherpa` and the rest) were created after the first session
   began, so only a new one loads them.
2. If Claude Code asks whether you trust the folder, say yes. Until you do, it ignores the
   project's `allow` rules (the `ask` and `deny` rules still apply).

#### 4. Finish the setup

The skill's report lists these.

1. JavaScript, HTML or CSS: open a new VS Code terminal and run `npm install`. Until then, the
   pre-commit hook refuses every commit that has web files to check, and says so. (The Python
   tools are already installed.)
2. Check that the tools are found. In a new VS Code terminal (cmd, with the project's environment
   active), run:

   ```bat
   python scripts/check.py
   ```

   It should print `All checks passed.` If it names a tool, that tool is not installed yet.

3. Install the recommended VS Code extensions. VS Code may not offer them, because
   `.vscode/extensions.json` appeared after the folder was opened: in the Extensions view, search
   `@recommended` and choose *Install Workspace Recommended Extensions*.
4. Check the **Project** section of `CLAUDE.md` and the layout table in `docs/design.md`.

#### 5. Write the spec, the design and the plan

`/sherpa` is the way in at every step: it reads the state of the docs, names the step that comes
next, starts the skill of that step, and stops. You can also type the skill of a step yourself.

1. In the new session, type `/sherpa` (or `/write-spec`). Claude asks for the version first
   (its name, whether it has a user interface, what is in scope), then interviews you and writes
   the whole draft of `docs/spec.md`. For an app with a user interface, type `/sherpa` again (or
   `/write-ui`): Claude designs the screens in `docs/reference/ui/`.
2. Claude gives you the link of the spec review on the dashboard. Read it, and approve the whole
   spec once. Then type `/sherpa` (or `/write-design`). Claude writes `docs/design.md` and gives
   you the link of the design review.
3. Approve the design once, then type `/sherpa` (or `/write-plan`). Claude writes and commits
   `docs/plan.md`, with no approval: your start of the runner is the go.
4. From there the loop is in `docs/workflow.md`: spec, design, plan, one milestone at a time.
   A new wish after an approval goes into the next version, which starts after the release.
   `docs/workflow.html` shows it as a diagram: open it in a browser, and click a step.
   For a change, a fix, or "what is next", type `/sherpa` and say what you want.
5. An idea for later: say "note this idea", or add a line to `docs/unapproved-ideas.md`.
   Nothing is built from that file until you take the idea up with `/sherpa`.

#### 6. Run the planned milestones (optional)

1. In the project terminal, run:

   ```bat
   python scripts/milestones-runner.py
   ```

2. It stops at the first milestone that fails or needs a decision, and prints why. For a blocked
   milestone, add an **Approval** entry to its block in `docs/plan.md`, set its Status to
   `approved`, commit, and run it again. To continue a milestone that did not finish, run it
   again with `--resume`.
3. A milestone with a human test stops the run after its merge. The runner says what to test, and
   goes on when you answer `yes`.
4. While it runs, do not edit the project in a chat: a hook refuses the edit until the run ends.
5. After the run, read the `DECISION:` lines and the findings that stayed, on the Build page of the
   dashboard or in `.claude/logs/`, and the `Proposed` decisions in `docs/design.md`: confirm or
   revert each.

Before a run, `docs/workflow.md` ("Running milestones unattended") lists what to check so that
it does not stop for something known in advance.

#### If it stops with an error

Nothing was deleted. The usual causes:

- `gh` is missing or not logged in: run `winget install GitHub.cli`, then `gh auth login`.
- The folder holds other files.
- The repository name is taken: rerun with `--name`, or tell the skill another name.
- git has no `user.name` or `user.email`: see "Set up the machine", step 2.
- conda is not installed: install Miniconda, or rerun with `--no-conda`.
- conda or pip fails partway (no network, for example): the project is still committed and pushed,
  and the error says the commands to run by hand.

## How to contribute

You need this only to change the skill or run its tests. `sherpa` here is this repository's
own environment, not a new project's.

### Set up the environment

1. Create the environment, once:

   ```bat
   conda create -n sherpa -c conda-forge --override-channels python=3.12
   ```

2. Activate it and install the tools, once:

   ```bat
   conda activate sherpa
   pip install -r requirements-dev.txt
   ```

   The file pins coverage, ruff, mypy, pytest, pytest-cov, pytest-socket and pytest-xdist. The GitHub workflow of the suite
   installs the same versions.

3. After that, each time you work here, only activate it:

   ```bat
   conda activate sherpa
   ```

### Run the scripts alone

From `skills/project-init/`:

```bash
python scripts/init_project.py --with python http-apis --purpose "Does X"   # in the new folder
python scripts/build_instance.py <folder> --with python --dry-run           # list only
python scripts/build_instance.py --list-modules                             # the module table
python scripts/build_instance.py <folder> --add data cli                    # add modules later
```

`--with` modules: `logging`, `llm`, `long-running`, `validation`, `python`, `javascript`,
`html-css`, `ui-design`, `http-apis`, `data`, `cli`, `static-site`, `mcp`, `docker`. Existing files
are never overwritten unless `build_instance.py` gets `--force`. `--list-modules` prints the
numbered table of the modules that `/project-init` and `/write-design` show. `--add` gives a
project that exists one more module: its rules file (a file named after the module when the
shared rules file exists), its config files and its folders, and no existing file changes.

### Change what new projects get

Edit `assets/`. For the rules, edit `assets/CLAUDE_GOLDEN.md`, keep its section tags, and keep the
always-loaded set (`always_loaded()` in `build_instance.py`) under 200 lines once built.

A new language needs four places: a module section in `CLAUDE_GOLDEN.md` and its entry in the
builder (`optional_flags()`, `rule_files()`, `template_files()`), its commands in
`assets/scripts/check.py`, its test-name pattern in `assets/scripts/spec_coverage.py`, and its
config files in `assets/`. Add one only when a project needs it.

### The line budget

The built `CLAUDE.md` must have fewer than 200 lines, counting every line, blank lines included. It
is about 150 now, after the audit of its rules. The test suite checks this on a build with every module.

- *Why every line:* Anthropic's advice to keep `CLAUDE.md` under 200 lines counts the file as it
  is. Skipping blank lines would let the file pass the test at well over 200 real lines.
- *Why only `CLAUDE.md`:* it loads in every session. A rules file loads only when Claude touches a
  matching file, so it has no limit. Keep rules files short anyway: several can load at once (a
  `.js` file loads both `javascript.md` and `ui-design.md`).
- *If the test fails:* shorten a section, or move one out of `always_loaded()` into a rules file
  in `rule_files()`. Do not raise the limit.

## How to test

### The test suite

From the repository root:

```bash
conda run -n sherpa python -m pytest
```

It runs in about 20 minutes and needs only git. With `pytest-xdist` in the environment,
`python -m pytest -n 12` runs it in about 4 to 5 minutes (451 tests in 4 minutes 19 seconds on
December 2, 2026). Each test works in its own temporary folder, with
its own git config, a fake `gh` (`tests/fake_gh.py`) that answers the three calls the skill makes
and adds a local bare repository as `origin`, so every push is a real git push, and a fake conda
(`tests/fake_conda.py`) that lists and "creates" environments without touching conda. Your own git
config, GitHub account and conda environments are never touched.

At each push, `.github/workflows/suite.yml` runs the suite and the lint and type checks below on a
clean Windows machine of GitHub, with the tools of `requirements-dev.txt`. Windows is the only
system that sherpa supports (Approach, "Which system").

- `test_assets.py`: every asset the builder lists exists; every section of `CLAUDE_GOLDEN.md` goes
  into `CLAUDE.md` or a rules file; every `Bash(...)` permission rule has a `PowerShell(...)` twin;
  the edit hook is set up; editing a check config, a hook file or the workflow asks
  first, and editing the spec does not; the project skills are the eight slash commands, and every file of a skill is linked
  from its `SKILL.md`; `/sherpa` routes to every other skill; `/write-ui` runs on the draft spec
  and saves the screens and the index that the dashboard and `/write-design` read; the dashboard
  starts with no permission prompt, and git ignores its files; a milestone has a test session, a
  build session and a review session; the review checklist holds the 8 smells and never
  proposes polymorphism for a conditional; the plan table has the Human test column; the
  workflow page holds the philosophy; the workflow page (`docs/workflow.html`) names every skill and script of the
  workflow, each of its cards has a panel, and its stamp is the SHA-256 of `docs/workflow.md` (a
  change to the workflow fails until the page is read, corrected and stamped with the hash that
  the test prints); the test levels are the same in the workflow and
  the skills; unapproved ideas are never built from; and no asset keeps the wording of another
  project.
- `test_build_instance.py`: which files each build writes, no `{{placeholders}}` left, rules files
  start with `paths:`, `--dry-run` writes nothing, a second run keeps existing files, `--force`
  overwrites, an unknown module is refused, the recommended extensions follow the modules (a
  Python-only project gets no ESLint, Prettier or Stylelint), and `CLAUDE.md` has fewer than 200
  lines (see "The line budget").
- `test_init_project.py`: a run commits once on `main` and pushes; the repository is created
  private (or `--public`) with the purpose; `--no-github`, `--remote-url`, an existing empty
  repository and an existing `origin` work without calling `gh`; a failed push says how to finish;
  the conda environment is created with the project's name, kept if it exists, skipped with
  `--no-conda`, and a failed create says how to finish; a Python project gets its tools installed
  and pinned in the first commit, other projects get none, and a failed install says how to
  finish; and each of ten refusals stops with its message and changes nothing in the folder.
- `test_checks.py`: init turns on the pre-commit hook and marks the hook scripts executable; the
  scripts have LF endings; `check.py` passes on a new project and fails on a lint error; after an
  edit it fixes the file and sends the rest back as a `block` decision, and ignores other files; a
  missing tool is named; the tests run once there are some, and a failing one fails the check; a
  commit of files under `docs/` alone skips the tests but not the other checks; tests that passed
  on the same files and the same installed packages do not run again, and an edit of the docs
  does not change that; an edit is refused while the runner works, and let through for its own
  sessions; each check has
  its line (`passed`, `failed` or `skipped`), and a project with no check says so; code with no
  test fails, and a live test does not count as a test; a second class in a file fails, in the
  full run and after an edit; an import inside a function fails; an import that the table of
  module boundaries does not permit fails, in Python and in JavaScript; a test that runs a
  process passes, and the code that it reaches counts for the coverage floor; a staged file that
  is not UTF-8, or holds U+FFFD, fails; and a real `git commit` is refused by the hook, then
  accepted once fixed.
- `test_spec_coverage.py`: each requirement is listed as tested, manual, planned or missing;
  examples, decisions and withdrawn rows are not requirements; a milestone passes when each
  requirement in its Refs has a test or a `Manual:` entry, and fails for one without, or for one
  that is not in the spec; a test name must carry the whole ID; a web test carries it in its
  title; an acceptance example is listed and checked as a requirement is; and `--consistency`
  finds an ID that is not a row of its document, a `Proposed` decision in the Refs of a
  milestone, a requirement without a test level, a requirement ID that no table row defines, and
  an approved spec with an open question,
  and ignores text such as "SHA-256" outside the fixed places.
- `test_live_checks.py`: no test in `tests/live/`, or no approval with a budget ceiling in the
  plan, means not run; a placeholder is not an approval; a ceiling that is not an amount and a
  currency means not run; the tests get the amount in `LIVE_BUDGET_CEILING` and the currency in
  `LIVE_BUDGET_CURRENCY`, without the list of live tests under the ceiling; the result is passed or failed; a normal pytest or `npm test` run
  skips `tests/live/`; a normal test cannot reach the network, and a live test can; and the script changes no file.
- `test_dashboard.py`: each stage rule, and no UI design stage for an app that is command-line
  only; the panel (stages done, current and future, the links, the files); the spec review (each
  scenario with its requirements, the other requirements, no examples and no withdrawn rows, the
  screens); the design review (libraries, folders, components, and no empty part); the Build page with the
  time and the tokens of each milestone, and the Release page; a taken port; the trace and the code map; the next version after a release; no bare ID outside
  the copied text; Refresh reads the files again and writes only the ignored page; the server
  serves the docs and the screens and nothing else; and `--background` starts one server that
  outlives the command.
- `test_release.py`: a release builds the archive from the commit of its last milestone, tags
  it, adds the row, commits and pushes; the version is the date, with `.2` for a second one on
  the same day; the row has the version name of the spec; the milestones are those after the
  last release; `--dry-run` changes nothing; and a dirty tree, a milestone that is not finished,
  a spec with no version name, a second release of a name, and a failed push each stop with a
  message.
- `test_runner.py`: a new project's plan template, the workflow's row template and `.gitignore`
  match what the runner reads; a row has six cells, and a plan with a row of five is refused;
  it checks the environment, the model and effort, and the prompt names the milestone and its
  commit message; the test session is denied `src/`, the build and repair sessions are denied
  edits to `tests/`, and the review session is denied every edit; each test writer runs with its
  prompts off, `AGENTS.md` holds the rules of the project, and an unknown writer is refused; a
  new test may fail only for a wrong value, an error of `src/` or a missing Owner module; a
  finding blocks the merge when it is high, or medium and names a requirement; an approval
  covers the code that the user saw; the table of the run, with
  its planned rows in grey, its Total row, its progress bar, and the five step lines of the
  milestone that runs or stopped, with the start of Check & commit from `check.py`. Whole
  runs, with a fake `claude` and the real hooks: every open milestone runs in its branch, in a
  test, a build and a review session, and the runner merges it with a fast-forward, pushes and
  deletes the branch; the build session does not push; the next milestone comes from the plan
  of the base branch; a review with findings is followed by a repair and a last review, the
  findings that stay are counted, and a review that changed a file changes nothing in the
  branch (it runs in a worktree); the test session runs in a folder without `src/` and `.git`,
  a test that fails for a wrong reason gets one round of repair and stops the milestone if it
  stays wrong, and a writer that writes nothing does not count; another writer gets `AGENTS.md`
  and its own command, also from `config/sherpa.json`; a finding about a test goes to a test
  session and a rebuild; a high finding of the last review blocks the merge, and once approved
  the branch is rebased and merged; `--tests-only` and `--review-only` run one step in chat; a
  milestone
  that blocks leaves `M<n>: partial work` in its branch and `M<n>: blocked` on the base
  branch, and once approved a test session gets the decision and it goes on from that work; a refused commit of the blocked plan says how to finish; a human test continues on `yes` and
  stops on another answer or on no input; the consistency check that fails stops the run at
  the start; a session that did not finish is tried again with the reason, and after the last
  try the run stops and `--resume` continues with the build session; a build session that
  changed a test, a milestone that changed the spec, and a session that changed a `Decided`
  decision of the design, do not count; a blocking finding of the last review gets one more repair and one more last
  review first; a test fault of the build goes to a test session and then to the build, and one
  that the test session rejects blocks the milestone; an older test, Python or JavaScript, that
  also fails on the commit before the milestone stops the run; a network outage does not use up
  the retries; a command over its time limit is stopped with its child processes; the tokens of a
  session come from its JSON result; a new JavaScript test may fail only because the behavior is
  missing, and ESLint, Prettier and `tsc` check it; a refused fast-forward
  and a failed push say what to do; the live checks run at the end; a dirty tree is refused.
- The built `.vscode/settings.json` makes cmd the default terminal with `conda activate <name>`.

### Lint and type checks

From the repository root, in the environment `sherpa`:

```bash
python scripts/check.py
```

It runs ruff (lint and format) and mypy on `scripts/`, on the scripts of the skill, on the scripts
in `assets/` and on `tests/`, all at the same time. If they pass, it runs the suite with
`pytest-xdist`. A pass counts for the same files and the same packages, so a second call runs
nothing. The configs are `ruff.toml`, `mypy.ini` and `pytest.ini` at the root. A new project gets
the ones in `assets/`.

The commit hook runs the same script. Turn it on one time in a clone:

```bash
git config core.hooksPath .githooks
```

### The runner of the rebuild

`scripts/milestones-runner.py` builds the milestones of `docs/plan.md` on the branch `rebuild`. It is
a copy of the runner that a new project gets, and the top of the file lists the differences. Its
sessions get the rules of `scripts/run-settings.json`. `scripts/spec_coverage.py` checks the plan
before a run, and the tests of each milestone after its test session. `docs/plan.md` says how to
start a run.

### Checked in real Claude Code sessions

Run once by hand with headless `claude -p` sessions in a project built by the skill (not part of
the suite):

- `CLAUDE.md` loads at the start of a session. `.claude/rules/python.md` loads only after Claude
  reads a `.py` file, and not after it reads `README.md`.
- The deny rules block `git clean`, `git reset --hard` and `git push --force`, even in bypass mode.
  Before the `PowerShell(...)` twins were added they blocked nothing, because these sessions ran
  commands with the PowerShell tool.
- An `ask` rule (`pip install`) blocks the command when no one can answer the prompt.
- An `Edit` ask rule holds even in accept-edits mode: asked to raise `line-length` in `ruff.toml`,
  Claude's edit waited for a permission no one gave, and the file stayed as it was.
- A reworded command gets past a deny rule: `git -C . clean -n` ran. Deny rules match the command
  text, so they stop mistakes, not a determined workaround.
- RUN-19, November 25, 2026, with a fake key in `config/.env` and the flags of the runner: with
  the old deny rules, the Read tool and `Get-Content` put the key in the transcript, though the
  new rule line was there. With the new deny rules and the rule line removed, the Read tool (an
  absolute Windows path), and `cat`, `grep`, `Get-Content` and `Select-String` through the
  PowerShell tool, were each refused. With both, Claude made no read. The Grep tool skips
  `config/.env`, because git ignores it, and `config/.env.example` stays readable.
- USER-28, November 29, 2026: `/write-ui` in a project built by the skill, with a draft spec of
  two scenarios and UI design `yes`, with no claude.ai connector (`--strict-mcp-config`),
  `sonnet`, unattended (the prompt said to choose each answer and write it as `ASSUMED:`). It
  wrote two screens with no script and no link, the index `ui.md`, and four `Proposed`
  requirements in the draft, each with its scenario. It committed `UI design of v1`, started the
  dashboard with `--background`, and gave the link of the spec review; the dashboard was then at
  the stage Spec review and showed both screens. The first run gave no link, because the skill
  named the dashboard only in passing: the link is now a step of the finish.
- USER-25, USER-27 and USER-29, November 29, 2026: four `sonnet` sessions in projects built by
  the skill, with the flags of the runner. `/write-spec` on a new project asked first for the
  version (the UI design, one question with two options) and listed no requirement and no
  example. `/sherpa` with "I approve the whole spec" on a draft at the spec review set `Status`
  to `Approved` and committed it, with no second question. On that approved spec with no
  release, `/sherpa` with a new feature wrote one line in `docs/unapproved-ideas.md`, changed
  nothing else, and said that the next version starts after the release. A status request named
  the stage Design, the link of the dashboard, and the next step `/write-design`.
- D2, November 25, 2026: "Set up the machine" on a new user profile, with the skill from a fresh
  clone, and two runs of `/project-init`. It found four faults, now repaired. After the repairs, the
  project got its conda environment from conda-forge, and `python scripts/check.py` passed.
- The edit hook: Claude wrote `import os` / `x=1` to `src/sample.py`. The hook removed the import,
  formatted the rest, and Claude got "Missing docstring in public module" as hook feedback. The
  first version reported through exit code 2, and Claude saw nothing: Claude Code ran the hook in
  PowerShell, which turned the exit code into 1 (a non-blocking error, not shown to Claude). Hence
  the JSON `block` decision.
- The pre-commit hook, with no conda environment active: it found the project's environment
  under Miniconda's folder, refused a commit with a lint error, and accepted it once fixed.
- The web checks, in a `javascript` + `html-css` project after a real `npm install` of the pinned
  tools: on an empty project they pass; with `var`, `==`, an unformatted page and an empty CSS
  block, ESLint, Prettier and Stylelint each fail. After an edit, ESLint and Stylelint fixed what
  they could, Prettier formatted the file, and only `==` and the empty block went back to Claude.

Also run once by hand: the skill with the real conda, in a scratch folder. It created the
environment in about 30 seconds, and `conda activate <name>` in cmd then found its Python 3.12.

Also run once by hand: the installed skill against the real `gh` 2.102.0, in a scratch folder. It
created the private repository `project-init-smoke-test` with the purpose as its description,
pushed one commit to `main` (the same commit as the local one, 32 files and folders on GitHub),
and created the conda environment. A second run with the same name in another empty folder was
refused (`already exists`) and left that folder empty.

Also run once by hand, on November 21, 2026: the runner with real `claude -p` sessions (Claude
Code 2.1.318, `sonnet`, effort `medium`), on one milestone of a project built by the skill, with a
local bare repository as the remote. Six sessions ran in 4 minutes 16 seconds: test, build,
review, repair (two tries) and last review.

- The test session ran `/write-tests`. Each review session ran the built-in `/code-review` and
  then `/code-review-sherpa`, changed no file, and reported `FINDING:` lines. The first review had
  2 findings. The repair session repaired one and rejected the other, because its remedy changes a
  file in `tests/`. The last review had 5 findings, and the runner counted them.
- The runner made the branch `milestone/M1`, merged it with a fast-forward, pushed the base
  branch and deleted the milestone branch.
- The denied tools, each one in its own session: with `Edit`, `Write` and `NotebookEdit` denied, a
  session has none of these tools. `Edit(./tests/**)` also refuses the Write tool in `tests/`.
  `Read(./src/**)` also refuses Grep in `src/`, and Glob finds no file there. Claude Code warns
  about a `Grep(...)`, `Glob(...)` or `Write(...)` rule with a path and about `MultiEdit`, so the
  runner does not use them.

The same run showed five problems. The first one was solved in the run. The others became the
ideas RUN-01 to RUN-04, which the user approved on November 22, 2026, and which are built:

- Ruff refused `subprocess` in `tests/` (S603). The design asked for a test that runs the program
  as a process, and the test session ran it in the test process instead. `ruff.toml` now permits
  S603 in `tests/**`.
- The review found that test. The repair session may not edit `tests/`, so the finding stayed.
- The build session wrote its files with PowerShell, not with the Write tool. The edit hook did
  not run for them, and PowerShell damaged a character in `docs/plan.md`: the session repaired it
  and amended its commit. A path rule does not cover the shell, so the runner's hashes of `tests/`
  are the guard there.
- The sessions found no `python` on PATH, because the runner started from the environment's
  `python.exe` without `conda activate`, and the runner's check passed. The test session did not
  run its tests, and the first repair try did not run the Gate.
- The last review reported 3 findings that the first review left out as not sure, one of them a
  fault against a requirement. The milestone merged with them.

A second real run on November 21, 2026 used a new project with two milestones: M1 with a human
test, and M2 that the test session must block (the spec did not say what `--max 0` does). The
runner ran with the environment's folders first on the PATH, as after `conda activate`.

- The sessions found `python`, and the test session ran its tests. This solved the second
  problem of the first run.
- M1: the review found a real fault (the Kelvin sign U+212A became `k` when the code lowercased it
  before it filtered it, against SLUG-002). The repair session fixed it, and the last review said
  `NO FINDINGS`. After the merge the runner printed the human test and went on when `yes` came in
  on standard input.
- M2: the test session blocked the milestone with a clear question. The pre-commit hook then
  refused the commit of the blocked plan on the base branch. The runner stopped with the message
  of `blocked_plan_refused`, and the steps in it worked as written: correct the cause, commit,
  push, approve in the plan, run again. The approved M2 ran in 3 minutes 29 seconds, from a
  milestone branch that was behind the base branch, and merged with a fast-forward.
- The cause of the refusal was a bug. Ruff sorted the imports of a test as first-party only
  when `src/slug.py` existed. The test session writes the test before it exists, and ruff's
  cache hid the error until a checkout changed the file. `ruff.toml` now names `src` as
  first-party (`known-first-party`).
- The built-in `/code-review` ran in 3 of the 4 review sessions. In the last review of M2 the
  session wrote `BUILT-IN REVIEW: not available` and went on with `/code-review-sherpa`, as the
  prompt says. The two kinds of review do not always run together.
- A repair session rejected a finding about a missing test again (RUN-01), and its repair made a
  new public function that has no unit test. The last review reported that, and the milestone
  merged with it.

A third real run on November 23, 2026 checked version 4 (`sonnet`, effort `medium`, Claude as
the test writer) on a project built by the skill, with a local bare repository as the remote and
three milestones: M1, the slug tool; M2, Cyrillic titles, with a library that only a `Proposed`
decision named; M3, short links from an outside service. A first attempt found three faults of
sherpa; the second attempt ran after their repair, and all three milestones merged.

- Each test session ran in a folder without `src/` and `.git`. Claude wrote a Hypothesis property
  test and tests of the limits and the defaults. The runner's checks sent a test session back
  once: ruff format failed on mixed line ends.
- The reviews found real faults: a `--max` of 5000 digits passed the digit check and then broke
  the limit of Python's `int()` (SLUG-007); letters of other Cyrillic alphabets were dropped
  (SLUG-008, which the user then narrowed to the Russian alphabet); an HTTP error of the service
  escaped as a traceback (SLUG-009). In the first attempt, a title that starts with `-` was read
  as an option (SLUG-005).
- In each milestone, a finding about a test went to a test session, and a build session made the
  new tests pass (`M<n>: test repairs`).
- The last review blocked each milestone once, with a high finding or a finding against a
  requirement. The runner wrote the Blocked entry into the plan of the base branch and pushed it.
  After the approval, the next run rebased the branch, resolved the conflict of `docs/plan.md`,
  gave the decision to the repair session, and merged. M1 to M3 took 11, 11 and 16 minutes of
  sessions, with the blocks.
- The user (here, Claude in that role) added a design decision on the base branch while M2 was
  open, and the build session of M2 had taken the same number, DEC-005. The rebase stopped with
  its message, and a rebase by hand finished it.
- `/sherpa` in a real session read the state: the plan done, five `Proposed` decisions in the
  design, and the next step `/write-design`. The dashboard showed the same decisions, a high
  finding that the approval of M1 had let through, and the map of the code.
- No build session blocked. The build session of M2 replaced the library with a table of its own,
  and that of M3 called the service: both recorded an auto-decision, as the rules allow. So a
  milestone that a build session blocks with partial work is still checked only by the suite.
- The first attempt found three faults, now repaired: the plan failed the plain-docs check at its
  first commit (a milestone block counted as one long paragraph); a build session committed the
  tests in a second commit; and a rebuild session that found a test wrong could not block, so the
  run stopped on a dirty tree.
- Two new ideas, approved and built on November 23, 2026: an approval let through the new
  findings of a later review, so now it covers only the code that the user saw (RUN-08); and a low
  finding that named a requirement blocked, so now a low finding never blocks (RUN-09).

A fourth real run on November 23, 2026 checked the audited rules (a `CLAUDE.md` of 138 lines),
RUN-08 and RUN-09, with the same model, effort and test writer, on a new project: M1, the slug
tool; M2, a newsletter sign-up that sends the name and the email address of a reader to an outside
mailing-list service, a flow that only a `Proposed` decision named. Both milestones merged, and the
project's checks pass.

- Before the first session, the run found a fault of sherpa: a purpose of 12 words or more failed
  the plain-docs check at the first commit of the docs, because the builder writes it into
  `README.md`, `CLAUDE.md` and the draft spec. It is repaired.
- RUN-08 worked in real sessions. The last review blocked M2 (`medium`, SLUG-009: a redirect
  counted as a success). After the approval, a repair session got the decision and the finding, and
  no new first review ran. The repair committed a change, so the last review checked it and
  blocked M2 again (no test of a redirect). The runner read the second Blocked entry and the second
  Approval: the finding was about `tests/`, so a test session wrote the tests, a build session
  committed them, and the last review let M2 merge. The two runs after the approvals took 102 and
  129 seconds.
- RUN-09 let two faults of a requirement through. The last review of M1 rated as `low` a
  `--max` of more than 4300 digits, which still ends in a traceback instead of the error of
  SLUG-007 (the third run rated the same fault `high`), and `python main.py Hello World`, which
  drops `Hello`. By the review skill, a broken requirement is `high`; the old rule would have
  blocked M1. New idea RUN-10, approved with option B and built on November 23, 2026: the
  review skill and the review prompt now say that wrong behavior against a requirement is `high`,
  never `low`.
- No build session blocked. The build session of M2 wrote in its report that DEC-004 was still
  `Proposed` and that the user must approve the flow of user data, then it committed the milestone
  instead of blocking it, against the rule of the build prompt. The workflow normally stops this
  earlier (a plan needs an approved design, with no `Proposed` decision), but no check enforces it.
  New idea RUN-11, approved and built on November 23, 2026: `spec_coverage.py --consistency`,
  which the runner runs at its start, refuses a milestone whose Refs name a `Proposed` decision.
  So a milestone that a build session blocks with partial work is still checked only by the
  suite.

A fifth real run on November 23, 2026 checked RUN-10, RUN-11 and a build session that blocks,
with the same model, effort and test writer, on the
project of the fourth run. DEC-004 was `Decided`, and a new requirement, SLUG-010, says what an
unknown option does. Both milestones merged, and the project's checks pass.

- A build session blocked with partial work, for the first time in a real run. In M1 the test
  session wrote a wrong test (`--max 1` expected `hello`, but SLUG-004 cuts the word to `h`). The
  build session blocked, and the runner committed `M1: partial work` and `M1: blocked`.
- After the approval, no test session got the decision, so the build session stopped again. This
  fault of sherpa is repaired (RUN-12): with the repair, a `retest` session changed the test, the
  build went on from the kept work, and M1 merged.
- In M2, an older test that the run put on the base branch after M1 expected `--subscribe` to be
  refused. The test session of M2 left it as it was. The build session broke it and blocked, a
  `retest` session changed it after the approval, and the build went on.
- RUN-10 held. The last review rated a fault of SLUG-009 `medium` (a URL with a scheme other than
  http or https gave another error message), so it blocked M2. After the approval, the repairs
  changed the code, and the last review found nothing (RUN-08).
- A session changed a `Decided` decision. Ruff's S310 refuses `urllib.request` with a URL from a
  setting, and the rules forbid `noqa`, so the build session used `http.client` instead of the
  `urllib.request` of DEC-004. The review found it. The repair session then rewrote DEC-004 to
  `http.client` and kept the Status `Decided`. No check stopped that, and the repair prompt did
  not hold the rule. RUN-13 adds the check and the rule: after a build, repair or rebuild session,
  a changed `Decided` row means that the session did not finish.
- `python main.py Hello World` still prints `world`. The review named it, and said that the spec
  does not define two titles: a gap of the kit's spec, not of sherpa.
- The runs took 195, 62 and 211 seconds for M1, and 188, 1032 and 434 seconds for M2.

A sixth real run on November 23, 2026 checked a web project, with `sonnet` at effort `medium`. The
skill built `notecount` with `python`, `javascript`, `html-css` and `ui-design`, and with its own conda environment. M1 is a
page that counts the words and characters of a note, and a server of the standard library serves
it. Before M2, the part of the user added the module `http-apis` with
`build_instance.py . --add http-apis`, and replaced the server with FastAPI (DEC-001 `Superseded`
by DEC-005). Both milestones merged. The project's checks pass, with 10 `ui` tests in Playwright
for Python.

- The pip install of the skill failed on a slow network: pip found no version of ruff. The skill
  reported it with the command to finish by hand, as its step 3 says. This is not a fault of
  sherpa.
- A fault of sherpa, now repaired: `eslint.config.js` let only `src/log.js` use `console`, and
  only `src/api.js` call `fetch`. The design put the page in `src/web/`, next to the Python
  server, and no session may edit the config. So the build session of M1 blocked with partial
  work, after every other check passed. The two exceptions now match `src/**/log.js` and
  `src/**/api.js`. The approval made the same change in the project by hand, a `retest` session
  changed nothing, and M1 merged.
- The edit hook sent ruff and ESLint errors back to the sessions, and Prettier rewrote files after
  an edit. No CSS edit gave a Stylelint error. tsc runs in the full check, not in the edit hook,
  and it passed at each Gate.
- In M2 the test session moved the NOTE-006 tests from `make_server` to the new app, as the plan
  said, because the build deleted `src/server.py`.
- The last review blocked M2 two times, each time for `medium` findings with a requirement ID
  (RUN-09). The first block had two races of the page, a socket option and a missing `ui` test.
  The second block had a test of NOTE-006 that sent its path through the `TestClient`, which
  normalizes the path, so no traversal reached the app. That weak test came from the test design
  of the kit, not from sherpa. After each approval, the repairs did what the decision said (also
  "set `SO_REUSEADDR` only when `os.name != "nt"`"), and the last review checked them (RUN-08).
- Rules that no tool checks were lost. No JavaScript file has the `@module` block, three
  functions have no JSDoc, and the page has no header and no footer. No review reported it.
  RUN-14 puts the JSDoc and the `@module` block into ESLint now (`eslint-plugin-jsdoc` 63.3.3,
  the newest line for Node 22.13): on the page of the run it reports 13 errors, and `--fix` only
  adds a stub that still fails. The header and the footer stay a rule in prose.
- A plugin hook from the settings of the user ran in the unattended sessions and sent them
  security findings. RUN-15 keeps the settings of the user out of a session now: a real session
  with `--setting-sources project,local` loaded no plugin and no hook of the user, and the edit
  hook of the project still ran.
- The runs took 172 and 318 seconds for M1, and 851, 600 and 275 seconds for M2.

A seventh real run on November 24, 2026 was a second web project, to check the repair of the
sixth run and RUN-13 to RUN-16, with `sonnet` at effort
`medium`. The skill built `billsplit` with `python`, `javascript`, `html-css`, `ui-design` and
`http-apis` from the start, and with its own conda environment. M1 is a page that splits a bill
with a tip, served by FastAPI. M2 saves the splits through an API. Both milestones merged. The
project's checks pass, with 41 tests and 100% coverage.

- The pip install of the skill worked this time.
- The ESLint repair of the sixth run held: `src/web/log.js` uses `console`, `src/web/api.js`
  calls `fetch`, and ESLint passes.
- RUN-14 held: the edit hook sent `jsdoc/require-returns` back to a build session, which added the
  tag. Each JavaScript file has its `@module` block, and each named function its JSDoc.
- RUN-15 and RUN-16 held: of the 18 transcripts of the run, none shows a plugin or a hook of the
  user, and none shows an MCP tool. In the sixth run, 10 of 12 showed the plugins of the user, and
  11 of 12 the claude.ai connectors.
- RUN-13 held: no session changed a `Decided` decision. A repair session added DEC-008 as
  `Proposed`, for the user to decide.
- A fault of sherpa, now repaired: the build session of M1 blocked with partial work on the
  coverage floor (0%). The only Python code in `src/` was the server, and each test reached it
  through `main.py`, run as a process and stopped with `terminate()`. A stopped process writes no
  coverage data, but the comments of `.coveragerc` and `pytest.ini` said that the processes of a
  test count. A probe gave 91% for a process that ends by itself, and 0% for a stopped server,
  also when uvicorn shut down on `CTRL_BREAK_EVENT`. The comments now say so, and the Testing
  rules ask for a test of server code in the test process too. The kit also had a gap: it put the
  `TestClient` tests of the app in M2, although the rules of `http-apis` ask for them. After the
  approval, a `retest` session added them, and M1 merged from the kept work (RUN-12).
- The approval also asked the test session to list the new tests in the Tests first of the plan.
  It could not, because a test session changes only `tests/`, and it said so. The block of a
  milestone goes when it merges, so nothing was lost.
- In M2, the review found three `medium` findings with no requirement ID, so they did not block
  (RUN-09), and the repairs made them. The last review found nothing.
- The runs took 294 and 220 seconds for M1, and 747 seconds for M2.

An eighth real run on November 24, 2026 checked the modules `llm`, `validation` and `logging`,
and `live_checks.py` with an approval and a budget ceiling, with `sonnet` at effort `medium`. The skill built `tagnote` with
`python`, `cli`, `llm`, `validation` and `logging`. It is a CLI that gives a note a title and
tags, with the model `qwen2.5:1.5b-instruct` on a local Ollama server. No API key was set on the
machine, so the run sent no data to a hosted provider and made no paid call. The approval of the
live checks, with a ceiling of 0 USD, was written by Claude in the role of the user. Both
milestones merged, and the project's checks pass.

- The validation component reports every problem at once, and the logging goes to a file from
  the settings. The design kept the console log for errors only, because standard error of a CLI
  holds the `error:` lines.
- A build session added DEC-007 as `Proposed` (RUN-13 held), and the test review added the unit
  tests of `config.py` and `tagging.py`.
- The last review blocked M2 with a `high` finding of TAG-006: a title with a line break passed.
  The approval, in the role of the user, asked for the line break only, because a title of only
  spaces meets the spec. A `retest` session wrote the test first (RUN-12), the rebuild made it
  pass, and the last review found nothing. Its report says that it dropped a stricter check of
  other line breaks because of the approval.
- A fault of sherpa, now repaired: `live_checks.py` read the line `- TAG-010: <test name>` under
  the budget ceiling as a part of the ceiling. The template of `docs/workflow.md` puts that line
  there, so each plan of the template had the fault. An entry now ends at the next item of the
  list.
- A fault of sherpa, now repaired (RUN-17, option A): nothing said what form the budget ceiling
  takes. The test writer read `LIVE_BUDGET_CEILING` as a number, and the ceiling was
  `0 USD. The model runs on this machine, ...`, so the live test failed before it called the
  model. The ceiling is now an amount and a currency, and the tests get the two apart. With the
  repaired `live_checks.py` in the project, the live test read `0`, called the real model, and
  failed for the reason below.
- A gap of sherpa, now repaired (RUN-18, option A): the rules of `llm` loaded only for
  `prompts/**` and `src/**/llm*`. The design named the client `src/model_client.py`, so the build
  session of M2 changed it without the LLM rules. The build session of M1 had them only because
  it wrote the prompt file. Here the design held the same rules, so nothing was lost. The rules
  of `llm` now load for every file of `src/`. In the project, a real session that read only
  `src/model_client.py` got the LLM rules with the new paths, and not with the old ones.
- With a plain number as the ceiling, the live test ran against the real model and failed for a
  real reason: the model gave a title of 65 characters and 5 tags, not 3, and the tool refused
  the answer with exit code 4. So the live check found what no milestone can find: the prompt
  does not hold this model to the spec.
- The runs took 566 seconds for M1, and 339 and 181 seconds for M2.

A GitHub run on November 24 and 25, 2026 (step B4) took `tagnote` of the eighth run to GitHub,
as the private repository of the user's account, and ran the two workflows, `/find-bugs`, its
fix milestones and a release. The steps that a person does were done by Claude in the role of
the user.

- `check.yml` passed on a clean Linux machine at each push, 11 times. It was the first real run
  of `check.py` on Linux.
- A fault of sherpa, now repaired: `mutation.yml` passed and kept an empty list. mutmut 3
  refuses a module whose name starts with `src.`, and the code of a project imports
  `from src.<module>`. The config was written for mutmut 2, and `|| true` hid each error. The
  workflow now runs `mutmut==2.5.1`, fails on a fatal error or when it makes no mutant, and keeps
  the change of each surviving mutant. Its run made 158 mutants in 15 minutes, and 32 survived.
- `/find-bugs` read the 32 survivors and the coverage (99%). It wrote four `BUG:` lines, each a
  gap in the tests, set aside the equivalent mutants, and asked whether the spec must cover the
  checks of the settings. The answer, in the role of the user: the design is enough. It found no
  `pip-audit`, and said so.
- A fault of sherpa, now corrected: `/find-bugs` said that a bug whose test passes is a false
  alarm. The test of a gap in the tests passes at once, because the code is right, and the
  runner accepts it. Its four fix milestones (M3 to M6) merged, each with tests that passed at
  once and no change of the code.
- A fix milestone in the role of the user (M7) put an example answer with the asked number of
  tags into the prompt. With RUN-17 in the project, the live check reached the real model, and
  it failed again: the model gave 5 tags and a title of 69 characters. So
  `qwen2.5:1.5b-instruct` does not meet TAG-010. This is a fault of the project and its model,
  and the live check reported it.
- `release.py M7` built the archive, tagged `v2026.11.25`, added the row of `docs/releases.md`,
  and pushed both to GitHub.

A run with a hosted model on November 25, 2026 checked the path that the eighth run left out: data
that leaves the machine, a paid call, and an API key. The user gave an OpenAI key in a file
outside the project, and chose a budget ceiling of 1 USD. In the role of the writer, Claude
changed the spec of `tagnote` (a hosted model, a refused key, and a key that no log or output
holds) and its design (DEC-009 for the OpenAI API with the model `gpt-4.1-mini-2025-04-14`, and
DEC-010 for the flow of data and the key). The runner built one milestone, M8.

- No session got the key: the tests of M8 use a fake server with a fake key. The runner's own
  live check therefore failed on the missing setting. Then `live_checks.py` ran alone, with the
  key as a variable of that one process, and passed. It was the first live check that passed in
  a real run. The call cost about 0.0001 USD.
- The key is in no commit, no file of the project, no output of the run and no session
  transcript.
- The test session changed the tests of the old decision DEC-002 with it, as the plan said. A
  build session added DEC-011 (the setting of the key) as `Proposed`, and the user confirmed it.
- RUN-19 came from the plan of this run: no rule stops a session from reading `config/.env`. The
  run kept the key out of the project, so it did not meet that gap.

A real project from November 28, 2026 (B3) checked the skills
with a person who answers. In a real interview, the user ran `/write-spec`, `/write-design` and
`/write-plan`, and approved the spec, the design and the plan of a web project with 21
milestones. The interview found three faults, now repaired: the questions came all at once, the
replies were long, and the final report had empty sections. The runner of that day then built the
milestones. On December 2, 2026, the user stopped the run: 18 of 24 milestones merged (M1 to M15,
and M22 to M24, three fix milestones that the user added), M16 blocked three times, and M17 to
M21 were not built. The blocks were right: real faults that the last review found, and tests
that went against a decision of the design. The faults and lessons of the run (RUN-68 to RUN-72)
are in `docs/unapproved-ideas.md`. The logs of two other projects of the user, built with older
versions of sherpa, gave more faults and ideas, also in that file. The run uses the runner of November 28, 2026, so the changes of November 29 to December 2,
2026 (RUN-20 to RUN-30) ran only in the suite. The user accepted them as suite-only on December 2,
2026. One real call checked the JSON form that the
runner reads for the time and the tokens of a session.
