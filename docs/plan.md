# Plan

The work on sherpa that the user approved, and its status. The ideas that wait for the user are
in `unapproved-ideas.md`. What is finished leaves this file; the git history keeps it, up to the
tag `v2026.12.02` (the completion plan, the status table and the audit).

Claude updates a status when it changes: `-` to do, `doing` and `done`.
Work is done when it is built, committed and pushed, nothing still runs, and no issue is open.
Delete a row, and its task, in the commit that finishes it.
In the Work column, the first sentence of a row is in bold, and a list holds the details.

**The rebuild waits for the approval of the user.** Nobody starts a row before that.

## Rows

| # | Work | Status | Done when |
| --- | --- | --- | --- |
| 1 | **Decisions and shared modules.** Points 2, 4, 41 | - | One parser reads the documents, and one file holds the records |
| 2 | **Checks from the Tools table.** Points 10, 25, 27, 28 | - | `check.py` names no language |
| 3 | **Installer and rules with no language.** Points 1, 2 | - | A new project has no file for a language |
| 4 | **Spec step.** Points 4, 6, 7, 13 | - | A script refuses a spec with a gap |
| 5 | **Design, plan and question gate.** Points 3, 10, 14, 15, 16 | - | The order of the steps is that of the design |
| 6 | **Approvals on the dashboard.** Points 11, 13 | - | A changed document loses its approval |
| 7 | **Start checks.** Point 17 | - | One list shows all the problems |
| 8 | **Sessions with roles.** Points 18, 21, 24, 26, 34 | - | A session cannot keep a change outside its role |
| 9 | **Tests before the code.** Points 22, 23 | - | No test counts without a valid failure |
| 10 | **Two lanes and one more try.** Points 18, 20, 25, 35 | - | A real run of two milestones ends with no stop |
| 11 | **Package, clean machines and live checks.** Points 30, 47 | - | The tests run on the installed package |
| 12 | **Mutation tests, reviews and use.** Points 31, 32, 45 | - | Each milestone gets one review, after the last milestone |
| 13 | **Hidden scenarios.** Point 37 | - | No build session can read a scenario |
| 14 | **One round of fixes.** Points 15, 33 | - | Each fault becomes a fix milestone, one time |
| 15 | **Run report and release.** Points 39, 43 | - | The release refuses a package with no proof |
| 16 | **Measures and causes.** Points 40, 41 | - | Each measure of point 41 has a value |
| 17 | **Documents, and the last old parts.** All points | - | The shipped docs show the target workflow |
| 18 | **Trial projects.** Point 48 | - | Two projects of different types give the baseline |

---

# Rebuild of Sherpa: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. The rows above
> track the progress.

**Goal:** the skill, the runner and the shipped files do the workflow of `design-choices.md`.

**Architecture:** the parts change in place, one task at a time, and the suite passes after each
task. Each script that sherpa ships stays a Python script with no library. It learns the language
of a project only from the Tools table of `docs/design.md`. The code that more than one script
needs goes into one package, `scripts/sherpa/`.

**Tech stack:** Python 3.12 (standard library only), git, `gh`, Claude Code. The suite uses pytest,
ruff and mypy.

**Spec:** [principles.md](principles.md), then [design-choices.md](design-choices.md). The executor
reads the points that a task names before the task.

## Global constraints

- `principles.md` does not change. If a task disagrees with a point, the point is right.
- The work is on the branch `rebuild`. `main` gets it after task 18. The installed skill is a copy,
  so the user keeps the old version until then.
- A shipped script names no language and no library, and it imports only the standard library.
- Windows is the only target, but `check.py` and the modules that it imports also run on Linux.
- Each script and each function obeys the limits of point 27, and it has type hints and a
  documentation comment.
- The built `CLAUDE.md` of a new project stays under 200 lines.
- Nobody edits `assets/CLAUDE_GOLDEN.md.646`.
- All prose is in ASD-STE100, under 2.5 marks for each 100 words.
- **One exception to `CLAUDE.md`:** tasks 2 to 16 do not update `assets/docs/workflow.md` and its
  page. Task 17 writes the two one time. Their test stays green, because the files do not change.

Each task has the same steps:

1. Write the tests of the task. Run them, and see each one fail because the new behavior is missing.
2. Write the code. Delete the parts and the old tests that the task names.
3. Run the suite and the checks: `python -m pytest`, then the ruff and mypy commands of README,
   "How to test". All of them pass.
4. Set the status, commit, pull with rebase and push.

Paths: `A` is `skills/project-init/assets`, `S` is `A/scripts`, and `K` is `A/.claude/skills`.

## Facts from a probe

These facts come from five headless sessions on December 15, 2026, with Claude Code 2.1.318, in the
mode `bypassPermissions` on Windows:

- A `deny` rule holds. An `ask` rule also refuses, and the session continues.
- The shell tool was PowerShell, so a rule for `Bash(...)` alone did nothing. Each rule needs the
  two names.
- A hook before a tool can refuse a read, a shell command and a skill. It sees the environment
  variables that the runner sets.
- `--plugin-dir` loads a copy of a plugin, with only the skills in that folder.
- Three sessions at the same time work.
- The usage limit of the account ends a session with exit code 1 and
  `"api_error": "usage_limit_reached"`. Today, the runner counts that as a failed session.

## Decisions that the design leaves open

The approval of this plan approves these answers. Task 1 writes them into `design-choices.md`.

- **A. Python for sherpa.** The scripts of sherpa use the Python 3.12 or later on the PATH, also in
  a project with no Python. The start checks look for it. No conda environment is necessary.
- **B. One source for the commands.** The Tools table of the design holds the commands, and the
  scripts read them there. No second file repeats them.
- **C. Report formats.** Each test command writes a JUnit XML report, and the `unit` command also
  writes an LCOV report. Tools of many languages write these two.
- **D. ID in a test.** The name of a test holds the ID, as `SYNC-001` or `sync_001`. Before the
  build, the script looks for the ID in the text of the test files. At the gate, the ID must be in
  the name of a test that passed, in the JUnit report.
- **E. Mutants.** One script of sherpa makes the mutants, with changes of text on one line, such as
  `==` to `!=`. Points 23, 31 and 33 must run one mutant again later, in each language. A mutant
  that does not compile does not count. Thus the Tools table has no row for point 31.
- **F. Approval.** An approval is a row in `docs/approvals.json` with the SHA-256 of the document.
  A different hash is a change with no approval. Only the dashboard writes this file.
- **G. Records.** Each run adds JSON lines to `.claude/logs/run.jsonl`. This one file feeds the
  live table, the run report, the measures and the decision record.
- **H. Usage limit and outage.** The runner waits and starts the same session again. The wait is
  not a try of point 35, and its record has the cause and the time. After six hours, the run ends as
  a stop: the milestones that are left stay in the plan, and the run report gives the reason.
- **I. Crash or Ctrl+C.** The next start continues from the branch of the version. A milestone that
  did not pass its gate starts again from its tests.
- **J. Question gate.** It runs for each version that has a new requirement. A version with only
  fix milestones does not need it.
- **K. Roles.** The design names the files of the tests and the locked files. All other files of the
  project, with no docs and no sherpa files, belong to the build session.
- **L. Clean machine.** If the spec names no type, the machine is `ubuntu-latest` on GitHub. A spec
  for software on the machine of a user names the type (point 6).
- **M. Word.** In point 39, "one script with the human tests" becomes "one list", because a script
  is a file of commands (`principles.md`, Definitions).

## Parts that leave sherpa

No point asks for these parts. The approval of this plan also approves their removal:

- The 14 project modules, their rules files, the 12 tool configs and the conda environment. The plan
  step writes the configs that a project needs (point 10).
- `ste_lint.py`, `cleanup.py`, `docs/bugs.md`, the skill `/find-bugs`, `mutation.yml` and `check.yml`.
- In the runner: the stops for an approval, the review before each merge, the pause for a human
  test, the chat steps `--tests-only` and `--review-only`, the table in the terminal and the timed
  tests.
- In the dashboard: the code map, the trace, the check budget and the part with the principles.
- The IDs `SCN-NNN` in the spec.

## Files

| File in `S` | Its one task |
| --- | --- |
| `milestones-runner.py` | The command line, and the order of the run: start checks, lanes, version checks, round, report |
| `sherpa/documents.py` | Read and change the spec, the design, the plan and the approvals |
| `sherpa/records.py` | Add and read the lines of `run.jsonl` |
| `sherpa/commands.py` | Run one command with a time limit, and stop its process tree |
| `sherpa/reports.py` | Read JUnit XML and LCOV |
| `sherpa/start_checks.py` | The start checks (point 17) |
| `sherpa/sessions.py` | Start one session with its role, its prompt and its skills |
| `sherpa/guard.py` | The hook that refuses a tool call outside the role |
| `sherpa/repository.py` | Git: branches, commits, merges, worktrees |
| `sherpa/new_tests.py` | The folder of a test session, and the check of its tests |
| `sherpa/mutants.py` | Make a mutant, run it, and say if a test kills it |
| `sherpa/package.py` | Build, install, start and update the package, and the clean machines |
| `sherpa/version_checks.py` | The checks and the reviews after the last milestone |
| `sherpa/scenarios.py` | The hidden scenarios: their folder, their run and their faults |
| `sherpa/fixes.py` | Faults, fix milestones and the one round |
| `sherpa/run_report.py` | The content of the run report |
| `sherpa/measures.py` | The measures of point 41 and the cause list |
| `check.py`, `spec_coverage.py`, `live_checks.py`, `release.py`, `dashboard.py` | As today, but each one uses the package |

## Review focus

The design implies these cases, and they are the most probable ones to hurt a user. Each one has a
test in the task that owns it.

1. The usage limit or an outage in the middle of a run: the run waits and continues (task 8).
2. A tool that ends with exit code 0 but ran no test or wrote no report: a failure, not a pass
   (task 2).
3. A crash or Ctrl+C: the next start loses nothing that passed (task 10).
4. Two milestones that change the same test file: no test disappears (task 9).
5. A path with a space or an accent, and a `|` in a cell of a table (tasks 1 and 2).

---

## Stage 1: the base

### Task 1: decisions and shared modules

**Files:** change `docs/design-choices.md` (decisions A to M), and `docs/workflow.html` where it repeats
a changed point. This is a separate commit with `[skip ci]`.
Create `S/sherpa/__init__.py`, `documents.py`, `records.py`, `commands.py`, `tests/test_documents.py`
and `tests/test_records.py`. Change the six scripts that parse a table themselves.

**Interfaces:**

```python
# documents.py
def table(root: Path, document: str, title: str) -> list[dict[str, str]]
    # the rows below the heading `title` of docs/<document>.md, by column name; `\|` is a `|`
def set_cell(root: Path, document: str, title: str, key: str, column: str, value: str) -> None
# records.py
def add(root: Path, kind: str, **fields: str | int | float) -> None
    # one line: at, run, kind and the fields; safe for two threads
def read(root: Path, kind: str = "", run: str = "") -> list[dict[str, Any]]
# commands.py
@dataclass(frozen=True)
class Done: code: int; output: str; seconds: float; timed_out: bool
def run(command: str, folder: Path, seconds: float, extra: Mapping[str, str] | None = None) -> Done
```

**Tests:**

- `test_table_reads_rows_by_column`: a cell `a \| b` gives `a | b`.
- `test_table_of_a_missing_heading_is_empty`.
- `test_records_from_two_threads_keep_each_line`: 2 threads with 200 lines each give 400 JSON lines.
- `test_broken_last_line_is_skipped`: a crash in the middle of a write does not break `read`.
- `test_run_stops_the_tree_at_the_time_limit`: the child process does not exist after it.
- `test_run_in_a_folder_with_a_space_and_an_accent`.

**Delete:** the table parsers of the six scripts, and the CSV files `timings`, `sessions`, `events`,
`checks`, `coverage` and `slowest` (the readers and the writers use `records.py`).

### Task 2: checks from the Tools table

**Files:** rewrite `S/check.py`. Create `S/sherpa/reports.py` and `tests/test_reports.py`. Change
`S/sherpa/documents.py`, `A/.githooks/pre-commit`, `S/run-check.sh`, the calls of `check.py` in
`S/milestones-runner.py`, `tests/helpers.py` (a project with a Tools table for Python) and
`tests/test_checks.py`.

**The Tools table:** `| Check | Command | Files | Report |`. Two checks with one command share a row
(`lint, complexity`). A check with no tool has `not applicable: <reason>` as its command. These are
all the names:

| Group | Names |
| --- | --- |
| Project | `install`, `versions`, `test-files`, `locked-files`, `missing-part`, `real-services` |
| Static | `fix`, `lint`, `complexity`, `format`, `types`, `boundaries`, `duplicates` |
| Tests | `unit`, `e2e`, `ui`, `live`, `random`, `coverage` |
| Security | `dependencies`, `secrets`, `security` |
| Package | `build`, `install-package`, `start`, `update`, `publish` |

- `{files}` in a command gets the selected files, and `{folder}` gets the folder of the package.
- `missing-part` holds a pattern in place of a command. It finds the messages that say "this part
  does not exist yet", such as `ModuleNotFoundError|Cannot find module`.
- `real-services` holds `NAME=value`, the setting that selects the real services.

**Interfaces:**

```python
# documents.py
@dataclass(frozen=True)
class Tool: check: str; command: str; files: tuple[str, ...]; report: str; reason: str
def tools(root: Path) -> dict[str, Tool]
# reports.py
@dataclass(frozen=True)
class TestResult: name: str; state: str; message: str   # passed, failed, error or skipped
def test_results(report: Path) -> list[TestResult]
def covered_lines(report: Path) -> dict[str, dict[int, int]]
def branch_share(report: Path) -> float | None
# check.py: --fast [--changed COMMIT] | --full | --edited | --commit | --clean
@dataclass(frozen=True)
class CheckResult: name: str; state: str; detail: str; seconds: float; cached: bool
def run_checks(root: Path, names: Sequence[str], files: Sequence[str] = ()) -> list[CheckResult]
def input_hash(root: Path, tool: Tool, staged: bool = False) -> str
```

- The static checks run at the same time. The tests start only if all of them pass.
- `input_hash` covers the files of the row, the command and the output of `versions`. A pass goes
  into `.claude/logs/passed.json` with this hash, and a check with the same hash does not run again.
- `--commit` runs nothing. It compares the hash of the staged files with the last pass.
- If the Tools table has no row, all modes pass. Such a project has no code yet.

**Tests:**

- `test_check_with_the_same_hash_runs_one_time`: the second call has `cached=True`.
- `test_new_version_of_a_package_ends_the_pass`.
- `test_commit_hook_refuses_a_staged_file_with_no_pass`: the test also changes the file after
  `git add`, and the hook uses the staged text.
- `test_exit_code_0_with_no_report_is_a_failure`, and the same for a report with no test.
- `test_failed_static_check_stops_the_tests`.
- `test_fast_runs_unit_and_only_changed_e2e_and_ui`.
- `test_full_adds_all_tests_and_the_three_security_checks`.
- `test_edited_repairs_one_file_and_prints_the_rest`.
- `test_file_name_with_a_space_reaches_the_tool`.
- `test_shipped_scripts_name_no_language`: no file in `S` has a word of this list: `pytest`, `ruff`,
  `mypy`, `npm`, `eslint`, `tsc`, `playwright`, `conda`.

**Delete:** the Python and JavaScript stacks, the parsers of imports, the timed tests, the lint of
the prose, `S/ste_lint.py` and `S/cleanup.py`. `test_shipped_scripts_name_no_language` skips
`milestones-runner.py` and `dashboard.py` until tasks 10 and 16.

### Task 3: installer and rules with no language

**Files:** change `skills/project-init/SKILL.md`, `scripts/build_instance.py`,
`scripts/init_project.py`, `A/CLAUDE_GOLDEN.md`, `A/.claude/settings.json`, `A/.gitignore`,
`S/run-check.sh` and `.github/workflows/suite.yml`. Move `A/ruff.toml` and `A/mypy.ini` to the root
of this repository, because the suite uses them for the scripts of sherpa.

- `build_instance.py` keeps `<folder>`, `--dry-run` and the data of the project. The options
  `--with`, `--add` and `--list-modules` leave it.
- `init_project.py` makes the folder, the git repository and the GitHub repository, and no
  environment.
- `CLAUDE_GOLDEN.md` keeps only the sections that are correct for each language. It names no tool.
- `settings.json` has each rule for `Bash` and for `PowerShell`. It asks for no file of a language.
- `run-check.sh` takes the first of `python3`, `python` and `py -3` that is 3.12 or later.

**Tests:**

- `test_new_project_has_no_file_for_a_language`: the list of all files is equal to a fixed list.
- `test_new_project_names_no_language`: the same words as in task 2, in all its files.
- `test_each_shell_rule_is_there_for_the_two_shells`.
- `test_built_claude_md_has_fewer_than_200_lines`: the test of today stays.

**Delete:** the modules, the rules files, the optional sections of `CLAUDE_GOLDEN.md`, the tool
configs, `A/.vscode/`, `A/.github/workflows/`, and the conda parts with `tests/fake_conda.py`.

---

## Stage 2: before the run

### Task 4: spec step

**Files:** change `K/write-spec/`, `K/write-ui/SKILL.md`, `A/docs/spec.md`, `S/spec_coverage.py`,
`tests/test_spec_coverage.py` and `tests/test_assets.py`.

- `/write-spec` first asks who depends on the software, what the pressure is, and what a failure
  costs. Then it asks one question at a time for the launch checklist.
- The spec gets the table "Launch checklist": `| Part | Requirements | Reason |`. The Requirements
  cell has IDs, or `not applicable`, and then the reason is necessary. The ten parts are: Capacity and
  performance, Reliability and failover, Monitoring, Security, External dependencies, Release and
  rollback, Messages and failures, Input and machine of the user, Operation for years, Data after a
  crash and an update.
- `spec_coverage.py --spec` prints each problem, and its exit code is 1 if there is one.

**Interfaces:** `def spec_problems(root: Path) -> list[str]`.

**Tests:** `--spec` refuses each of these, and the line names the ID or the part:

- `test_functional_requirement_with_no_example`. An `NFR` needs none.
- `test_launch_part_with_no_row`, and `test_not_applicable_with_no_reason`.
- `test_id_that_is_there_two_times`.
- `test_open_question`.

### Task 5: design, plan and question gate

**Files:** change `K/write-design/`, `K/write-plan/`, `K/sherpa/SKILL.md`, `A/docs/design.md`,
`A/docs/plan.md`, `S/sherpa/documents.py`, `S/spec_coverage.py` and `S/milestones-runner.py`.

- **Design:** the template gets three tables. Approved parts is
  `| Part | Kind | Why | Ceiling | Check |`, where the kind is `library`, `service`, `permission` or
  `device`, and Check is a command that ends with 0 if the part is available. Test levels is
  `| Requirement | Level | Real part or fake |`. The third one is the Tools table of task 2.
- **Plan:** `/write-plan` runs on a design with no approval. It writes the config of each tool, the
  dependency files and the workflow of the clean machine. The block of a milestone is:

  ```markdown
  ### M<n> — <title>

  - **Refs:** <requirement IDs, EX-NNN and DEC-NNN>
  - **Module:** <the module that owns the change>
  - **Depends on:** <requirement IDs, or none>
  - **Build:** <the steps>
  - **Human test:** <the steps and the expected result; only if no tool can prove it>
  - **Fixes:** <M-numbers; only in a fix milestone>
  - **Stays:** <the reason; only the runner writes it>
  ```

- **Old data:** after the first release, `/write-design` asks for a `DEC-NNN` with the transition when a
  change breaks the data or an interface of a released version (point 43).
- **Question gate:** `milestones-runner.py --questions` starts one fresh session. It prints one line
  for each question: `QUESTION: <question> | <document and ID> | <what can stop> | <best answer>`.
  `/write-plan` shows all of them to the human at one time, and writes the answers.
- **Order in `/sherpa`:** spec, screens, spec approval, design, plan, question gate, design approval,
  run, run report, release.
- **Wishes in `/sherpa`:** after an approval, a new wish becomes one line of
  `docs/unapproved-ideas.md`. Only a fix of a behavior that the spec states goes to the plan.

**Interfaces:**

```python
@dataclass(frozen=True)
class Milestone:
    id: int; title: str; model: str; effort: str
    requirements: tuple[str, ...]; examples: tuple[str, ...]; module: str
    depends_on: tuple[str, ...]; build: tuple[str, ...]; human_test: tuple[str, ...]
    fixes: tuple[int, ...]; stays: str
def milestones(root: Path) -> list[Milestone]
def add_milestone(root: Path, milestone: Milestone) -> int      # gives the number
def remove_milestone(root: Path, number: int) -> None
def keep_milestone(root: Path, number: int, reason: str) -> None
def waits_for(milestone: Milestone, staying: Sequence[Milestone]) -> str   # a requirement, or ""
```

**Tests:**

- `test_milestone_round_trip`: `add_milestone`, then `milestones`, gives an equal object.
- `test_waits_for_names_the_requirement`.
- `test_consistency_refuses_an_unknown_dependency` and
  `test_consistency_refuses_a_tools_table_with_a_missing_check`.
- `test_questions_prints_only_question_lines`: the fake session also writes other text.
- `test_order_of_the_steps`: the stages of `/sherpa` are equal to the list above.
- `test_transition_rule_is_in_write_design`.

**Delete:** the entries `Tests first`, `Gate`, `Blocked` and `Approval`, the table "Rules modules",
the build in a chat, `K/find-bugs`, `A/docs/bugs.md`, and the two templates that repeat `A/docs`.

### Task 6: approvals on the dashboard

**Files:** change `S/dashboard.py`, `S/sherpa/documents.py`, `K/write-spec/SKILL.md` and
`K/write-design/SKILL.md`. Create `tests/test_approvals.py`.

- The page of the spec and the page of the design each have one button, Approve. The button is
  there only if the document has no problem (`spec_problems`, consistency).
- The page of the design also shows the difference of the spec since its approval. The approval of
  the design approves that difference too.
- An approval writes `docs/approvals.json` and commits it with the document.
- The server takes a POST only with the random token of its page, so a different site cannot send one.

**Interfaces:**

```python
def approve(root: Path, document: str) -> None
def is_approved(root: Path, document: str) -> bool        # the hash of today is the approved hash
def change_since_approval(root: Path, document: str) -> str       # a diff, or ""
```

**Tests:** `test_one_changed_character_ends_the_approval`,
`test_line_ends_do_not_change_the_hash` (CRLF and LF),
`test_design_approval_also_approves_the_spec_change`,
`test_post_with_no_token_gets_403`, `test_document_with_a_problem_has_no_button`.

### Task 7: start checks

**Files:** create `S/sherpa/start_checks.py` and `tests/test_start_checks.py`. Change
`S/milestones-runner.py`.

The runner runs `install`, then each check of point 17, and it shows all problems in one list. The
problems are: no approval, an open question, documents that disagree, an approved part whose Check
fails, a tool that does not start, a device or a browser that does not start, no Python 3.12, no
sign-in of `claude` or `gh`, and files with no commit. Then it runs the fast checks. A failure there
becomes the first fix milestone, with `add_milestone`.

**Interfaces:** `def start_problems(root: Path) -> list[str]`,
`def first_fix(root: Path) -> Milestone | None`.

**Tests:** `test_three_problems_show_in_one_list`, `test_spec_with_no_approval_stops_the_start`,
`test_install_runs_before_the_checks`, `test_failed_fast_check_becomes_the_first_milestone`,
`test_passed_fast_checks_do_not_run_again`.

**Delete:** `preflight` and its functions that name a language or conda.

---

## Stage 3: the milestones

### Task 8: sessions with roles

**Files:** create `S/sherpa/sessions.py`, `S/sherpa/guard.py`, `A/.claude/plugins/build/` (the
skills `systematic-debugging` and `verification-before-completion` of superpowers 7.0.2, with no
change, its license and `plugin.json`), `tests/test_sessions.py` and `tests/test_guard.py`. Change
`A/.claude/settings.json`, `S/milestones-runner.py` and `tests/fake_claude.py`. The test of the words
in task 3 skips `A/.claude/plugins/`, because the copy has no change.

| Role | Files that it can change | Skills |
| --- | --- | --- |
| `test` | The files of `test-files` | `/write-tests` |
| `build` | All files, but no test file, no locked file, no `docs/` except `docs/user/`, no `.claude/`, `.githooks/`, `.github/` or `scripts/`, and no `CLAUDE.md` | The two of the plugin |
| `review`, `use`, `questions` | None | `/code-review-sherpa` for `review` |

- The runner gives the role in `SHERPA_ROLE`. The hook `guard.py` refuses, for a role: a change
  outside its files, a path outside the project and the temporary folder, a git command that changes
  something, and an install with the program of the `install` row. With no role, it refuses an edit
  during a run.
- A test writer that is not Claude has no hook. The folder of task 9 and the comparison of the hashes
  protect the project from it.
- A shell command can go around the hook. So the runner compares the hashes after each session, puts
  each locked file back, removes each file outside the role, and records each one as `refused`.
- The runner reads these lines from a report. All other text is not data.

  ```text
  DECISION: <decision> | <reason> | <cost if it is wrong>
  TESTFAULT: <test> | <requirement ID> | <reason from the spec>
  CANNOT: <requirement ID> | <reason>
  FINDING: <what it breaks> | <file:line> | <fault> | <simplest repair>
  QUESTION: <question> | <document and ID> | <what can stop> | <best answer>
  ```

- The prompt says that a rule of the prompt is stronger than a rule of a skill: the session does not
  ask, does not use a skill that it does not have, and records a decision.
- A session loads only the settings and the MCP servers of the project, as today.
- Waits for the usage limit or an outage: 1, 5 and 15 minutes, then each 15 minutes, up to 6 hours.

**Interfaces:**

```python
@dataclass(frozen=True)
class SessionReport:
    state: str            # finished, failed or timed out
    lines: dict[str, list[tuple[str, ...]]]      # by the word before the colon
    tokens: int; model: str; seconds: float; refused: tuple[str, ...]
def run_session(root: Path, role: str, prompt: str, milestone: Milestone | None,
                folder: Path | None = None) -> SessionReport
def role_files(root: Path, role: str, path: str) -> bool
```

**Tests:**

- `test_usage_limit_waits_and_is_not_a_try`: the fake gives the real JSON of the probe one time.
- `test_changed_locked_file_is_restored_and_recorded`, for a changed, a deleted and a new file.
- `test_guard_refuses` with one case for each rule above, and the two shell names.
- `test_guard_permits_a_read_in_the_project`.
- `test_session_gets_only_the_skills_of_its_role`: the command has `--plugin-dir` only for `build`.
- `test_decision_line_becomes_a_record`.
- `test_line_with_too_few_parts_is_recorded_as_broken`, and the run continues.

### Task 9: tests before the code

**Files:** create `S/sherpa/new_tests.py`, `S/sherpa/mutants.py`, `tests/test_new_tests.py` and
`tests/test_mutants.py`. Change `K/write-tests/SKILL.md` and `S/milestones-runner.py`.

- The folder of a test session comes from a commit. It has the spec, the design, the test files, the
  locked files and the files of sherpa that the session needs. It has no code, no plan, no git
  history and no link to the project. The prompt gives the IDs and the examples.
- The result is a set of changed files, and it stays outside the project until the build. If a test
  file changed after the folder was made, `git merge-file` joins the two. If they do not join, the
  tests go back to the test session.
- A test file counts if each ID and each example of the milestone is in its text, or in a human test.
- A new or changed test counts if it fails with a wrong result, or with a message that
  `missing-part` finds. If it passes, it must fail on one or more mutants of the lines that it runs.
- A mutant changes one line: `==`/`!=`, `<`/`>=`, `>`/`<=`, `&&`/`||`, `and`/`or`, `+`/`-`,
  `true`/`false`, or a whole number plus one. Each line gets one mutant or none. A line that starts
  with `#`, `//`, `*` or `--` gets none.
- A mutant is always in a worktree, never in the project. Thus no other check sees it.

**Interfaces:**

```python
@dataclass(frozen=True)
class TestChange: milestone: int; base: str; files: dict[str, bytes | None]   # None: deleted
def make_folder(root: Path, commit: str, earlier: Sequence[TestChange]) -> Path
def read_change(folder: Path, milestone: int, commit: str) -> TestChange
def apply_change(root: Path, change: TestChange) -> list[str]        # the files that do not join
def test_problems(root: Path, milestone: Milestone, change: TestChange) -> list[str]
@dataclass(frozen=True)
class Mutant: file: str; line: int; old: str; new: str
def make_mutants(root: Path, lines: Mapping[str, Sequence[int]]) -> list[Mutant]
def is_killed(worktree: Path, mutant: Mutant, tests: Sequence[str]) -> bool | None
    # None: the mutant does not compile, so the report has no test
```

**Tests:**

- `test_folder_has_no_code_and_no_plan`.
- `test_two_milestones_change_one_test_file`: the two new tests are in the file after it.
- `test_passing_test_with_no_killed_mutant_is_a_problem`.
- `test_error_in_the_test_itself_is_a_problem`: a syntax error does not agree with `missing-part`.
- `test_missing_example_is_a_problem`, and `test_human_test_covers_its_id`.
- `test_file_is_the_same_after_a_mutant`, also if the test command stops at its time limit.
- `test_mutant_that_does_not_compile_does_not_count`.

### Task 10: two lanes and one more try

**Files:** change `S/milestones-runner.py` to the driver. Create `S/sherpa/repository.py` and
`tests/test_repository.py`. Rewrite `tests/test_runner.py` and the states of `tests/fake_claude.py`.

- **Test lane:** one thread. It runs the test sessions in the order of the plan and gives each
  `TestChange` to the build lane. It does not touch the project.
- **Build lane:** for each milestone with tests, it makes the branch `milestone/M<n>` from
  `version/<name>`, applies the tests, checks them, runs the build session and runs its
  gate. The gate is `check.py --fast`, and each ID of the milestone is in the name of a test that
  passed (decision D). If the gate passes, the runner removes the milestone from the plan, commits
  with the trailer `Sherpa-Run: <run>`, and merges into the branch of the version.
- **Test fault:** the build lane runs the test session that decides. The first one in a milestone is
  not a try.
- **One more try:** the second try is a fresh session on a clean branch. If it fails,
  `keep_milestone` writes the reason, and each milestone with `waits_for` waits too. The tests of the
  milestone stay for the next run in `.claude/pending-tests/`. A changed test file with no test in the
  JUnit report is a helper or a fake, and it goes into the version.
- **`CANNOT`:** the requirement and its tests move to a new milestone, and the others continue.
- No step raises an exception for the fault of one milestone. Each step gives
  `Outcome(state, reason)`, and an exception that nobody expects is a `stop` record for its milestone
  only.
- The terminal prints one line for each step. The dashboard shows the live table from `run.jsonl`.
- The branch `main` does not change, and the runner does not push.

**Interfaces:**

```python
@dataclass(frozen=True)
class Outcome: state: str; reason: str       # passed, failed or waits
def run_version(root: Path) -> int           # the exit code
def build_milestone(root: Path, milestone: Milestone, change: TestChange) -> Outcome
def gate(root: Path, milestone: Milestone) -> Outcome
```

**Tests**, each one with the fake `claude`:

- `test_second_test_session_starts_before_the_first_build_ends`.
- `test_failed_milestone_stays_and_the_others_continue`.
- `test_dependent_milestone_waits_with_its_reason`.
- `test_run_after_a_kill_keeps_the_merged_milestones`: the test kills the runner in a build session.
- `test_second_try_starts_from_a_clean_branch`.
- `test_requirement_that_cannot_be_built_moves_alone`.
- `test_session_commit_does_not_reach_the_version`.
- `test_main_does_not_change`, and `test_run_does_not_push`.
- `test_tests_that_do_not_join_go_back_one_time`.
- `test_gate_refuses_an_id_with_no_passed_test`.
- `test_fake_of_a_failed_milestone_stays_in_the_version`.

**Real run:** Claude prepares a small project with two milestones that do not depend on each other,
and runs it with real sessions. The task is done if the run ends with 0 stops.

**Delete:** all of the runner in "Parts that leave sherpa", the resume of partial work, and the tests
of these parts.

---

## Stage 4: after the last milestone

### Task 11: package, clean machines and live checks

**Files:** create `S/sherpa/package.py` and `tests/test_package.py`. Change `S/live_checks.py`,
`tests/test_live_checks.py`, `K/write-plan/SKILL.md` and `tests/fake_gh.py`.

- The runner builds the package one time and installs it in a new temporary folder (`{folder}`). It
  starts it, and the `e2e` and `ui` tests run with `SHERPA_PACKAGE` set to that folder.
- If the package does not build, install or start, one fix milestone comes first. It is not a part
  of the round.
- The clean machine is the GitHub workflow `clean.yml` of the plan step. It runs
  `check.py --clean`: `install`, then `random`. The runner pushes only the branch of the version,
  waits with `gh run watch`, and reads the JUnit report of the run.
- For the update, `update` installs the package of the last release, writes data, and installs the
  new one. The test that reads the data is an `e2e` test.
- Each `live` test runs two times: with the fake, and with the real service under the ceiling. A
  test with two different results is a fault of the fake.

**Interfaces:**

```python
@dataclass(frozen=True)
class Package: path: Path; sha256: str; commit: str
def build_package(root: Path) -> Package | Fault
def installed(root: Path, package: Package) -> AbstractContextManager[Path]
def clean_machine_faults(root: Path) -> list[Fault]
def update_faults(root: Path, package: Package) -> list[Fault]
def live_faults(root: Path) -> list[Fault]
# fixes.py; task 14 adds the rest of this module
@dataclass(frozen=True)
class Fault:
    kind: str; text: str; source: str; requirement: str = ""; module: str = ""
    mutant: Mutant | None = None       # only for a missing test (task 12)
```

**Tests:** `test_tests_run_against_the_installed_package`,
`test_package_that_does_not_start_comes_first`,
`test_new_commit_ends_the_proof_of_the_package`, `test_only_the_version_branch_is_pushed`,
`test_different_result_of_fake_and_service_is_a_fake_fault`,
`test_live_checks_do_not_run_with_no_ceiling`, `test_first_release_has_no_update_check`,
`test_processes_of_the_package_stop_after_the_tests`.

### Task 12: mutation tests, reviews and use

**Files:** create `S/sherpa/version_checks.py` and `tests/test_version_checks.py`. Change
`K/code-review-sherpa/` (with the reviewer prompt of superpowers) and `S/milestones-runner.py`.
Create `K/use-software/SKILL.md`.

- All version checks and release checks start at the same time, in threads. Three sessions at most
  run at one time. The reviews wait for the mutation tests.
- The mutation tests use `make_mutants` on the changed lines of the version that a test runs. The
  time limit is 30 minutes. A mutant that nobody ran in that time is recorded as `not run`.
- Each milestone gets one review of its commit, in a worktree. One more review reads the diff of the
  version. The prompt gives the lines with no test and the surviving mutants of that diff.
- The session `use` gets the folder of the installed package, the examples and the settings with the
  fakes. It uses the servers of `.mcp.json` for the screens.
- A finding counts only if its first part is a requirement ID, a `DEC-NNN`, `production-level`,
  `correct`, `readable`, `tested`, `maintainable` or `spec gap`.

**Interfaces:** `def version_faults(root: Path, package: Package) -> list[Fault]`,
`def is_valid_finding(root: Path, parts: Sequence[str]) -> bool`.

**Tests:** `test_each_milestone_gets_one_review`, `test_three_sessions_at_most_at_one_time`,
`test_review_gets_the_surviving_mutants_of_its_lines`, `test_finding_with_no_name_is_refused`,
`test_finding_with_an_unknown_id_is_refused`, `test_failed_review_session_gets_one_more_try`,
`test_time_limit_of_the_mutants_is_recorded`.

### Task 13: hidden scenarios

**Files:** create `S/sherpa/scenarios.py`, `K/write-scenarios/SKILL.md` and
`tests/test_scenarios.py`. Change `S/sherpa/guard.py` and `S/sherpa/version_checks.py`.

- At the start of a run, one test session writes the scenarios for the requirements of the version.
  They go to `~/.sherpa/<project>-<8 characters of the hash of its path>/scenarios/`.
- `guard.py` refuses each tool call that names that folder, for the role `build`.
- After the last milestone, the runner copies them into a temporary worktree and runs them with the
  `e2e` or the `ui` command. The worktree then goes away.
- A failure goes to one test session that compares it with the spec. The fault has the ID and the
  symptom, and never the text of the scenario.

**Interfaces:** `def write_scenarios(root: Path, milestones: Sequence[Milestone]) -> None`,
`def scenario_faults(root: Path, package: Package) -> list[Fault]`.

**Tests:** `test_build_session_cannot_read_a_scenario`, `test_fault_does_not_hold_the_scenario`,
`test_wrong_scenario_is_corrected_and_runs_again`,
`test_scenario_of_a_staying_requirement_does_not_run`,
`test_second_scenario_is_written_for_a_real_fault`, `test_scenario_is_not_in_a_commit`.

### Task 14: one round of fixes

**Files:** finish `S/sherpa/fixes.py`. Create `tests/test_fixes.py`. Change `S/milestones-runner.py`.

The kinds of a fault are those of point 33: `behavior`, `missing test`, `wrong test`, `wrong fake`,
`tool`, `quality` and `spec gap`.

- `fix_milestones` makes one milestone for each module. If a fault names only a requirement, its
  module is that of the milestone that built the requirement, from the commits of the version.
- The round uses `build_milestone` of task 10. The test session gets the behavior, not the code. A
  milestone with only `tool` and `quality` faults has no test session.
- A `missing test` fault holds its mutant. The new test counts only if `is_killed` says yes.
- After the round, a check runs again only if its `input_hash` changed. The mutation tests run on the
  lines of the round, and one review reads its diff.
- A fault that is left becomes a milestone of the next run and a question. A `spec gap` is only a
  question. A finding that stays gets a decision record.

**Interfaces:** `def fix_milestones(root: Path, faults: Sequence[Fault]) -> list[Milestone]`,
`def run_round(root: Path, faults: Sequence[Fault]) -> list[Fault]` (the faults that are left).

**Tests:** `test_three_faults_of_one_module_make_one_milestone`,
`test_module_comes_from_the_milestone_of_the_requirement`, `test_spec_gap_makes_no_milestone`,
`test_run_has_one_round`: a fault after the round starts no second one,
`test_check_with_no_changed_file_does_not_run_again`, `test_fixes_entry_names_the_milestone`,
`test_new_test_must_kill_the_mutant_of_its_fault`.

---

## Stage 5: after the run

### Task 15: run report and release

**Files:** create `S/sherpa/run_report.py` and `tests/test_run_report.py`. Change `S/dashboard.py`,
`S/release.py`, `tests/test_release.py`, `K/sherpa/SKILL.md` and `A/docs/releases.md`.

- The page of the report has the three counts, the decisions, the findings that stay, the questions,
  the list of human tests and the results of the checks. It uses only `run.jsonl` and the plan.
- Each human test has two buttons, Pass and Fail. The answer is a record with the SHA-256 of the
  package. Fail adds a fix milestone.
- `/sherpa` reads the questions, writes each answer into the spec or the design, and sends the human
  to the approval.
- `release.py [--without <ID> ...]` refuses, with a list, if a proof is not there for the last
  files: the full checks, the hidden scenarios, the release checks, the checksum, and a test or a
  human test that passed for each requirement. Then it publishes, merges into `main`, tags, pushes
  and adds the row. Each step first looks if it is already done, so a second call continues after a
  failure.

**Interfaces:**

```python
@dataclass(frozen=True)
class Report:
    stops: tuple[str, ...]; staying: tuple[Milestone, ...]; questions: tuple[str, ...]
    decisions: tuple[str, ...]; findings: tuple[Fault, ...]; human_tests: tuple[str, ...]
    checks: tuple[CheckResult, ...]
def run_report(root: Path, run: str) -> Report
def release_problems(root: Path, without: Sequence[str]) -> list[str]
```

**Tests:** `test_report_has_the_three_counts`, `test_failed_human_test_becomes_a_fix_milestone`,
`test_old_human_test_does_not_prove_a_new_package`, `test_release_refuses_each_missing_proof` (one
case for each), `test_review_findings_do_not_refuse_a_release`,
`test_without_records_the_id_in_the_row`,
`test_second_call_after_a_failed_push_does_not_publish_again`.

### Task 16: measures and causes

**Files:** create `S/sherpa/measures.py` and `tests/test_measures.py`. Change `S/dashboard.py` and
`tests/test_dashboard.py`.

- `MEASURES` has one entry for each row of the table of point 41: group, name, target and the
  function that gives the value from the records.
- Each run records the versions of sherpa, of the plugin and of the models.
- A stop has a cause key, such as `usage-limit` or `session-failed`. The dashboard counts each key
  over all runs, and a key with a count of two or more is marked as a change to sherpa.

**Interfaces:** `def values(root: Path) -> dict[str, list[float | None]]`, one value for each run.

**Tests:** `test_table_of_the_design_and_measures_are_equal`: the names and the targets of point 41,
`test_each_measure_has_a_value_after_a_fake_run`, `test_measure_with_no_data_shows_no_value`: not 0,
`test_cause_that_occurs_two_times_is_marked`, `test_dashboard_names_no_language`.

**Delete:** the parts of the dashboard in "Parts that leave sherpa".

### Task 17: documents, and the last old parts

**Files:** rewrite `A/docs/workflow.md`, `A/docs/workflow.html` (from `docs/workflow.html`, with no
history of sherpa), `README.md`, `A/README.md` and `CLAUDE.md`. Change `tests/test_assets.py`.

- `assets/docs/workflow.md` owns the rules of the new workflow. The page gets its new hash last.
- `CLAUDE.md` loses the paragraph "Redesign", because the target and the code agree.
- A search for each name in "Parts that leave sherpa" finds nothing in `skills/`, `tests/` and
  `README.md`.

**Tests:** `test_workflow_names_each_step_of_the_design`, `test_removed_parts_are_not_named`, and the
test of the hash of today.

### Task 18: trial projects

**Needs the human:** the answers of two short interviews, and two approvals for each project.

1. Install the skill from the branch `rebuild` in a second profile of Claude Code
   (`CLAUDE_CONFIG_DIR`). The human signs in there one time.
2. Build two small projects of different types, for example a command-line tool in Python and a
   browser game in TypeScript. Each one has three to five milestones.
3. Run the two projects. Record the table of measures of each one as the baseline.
4. In a copy of each project, put one fault of each kind of points 27 and 28 into the code, one at a
   time. See that the check refuses each one. This shows that the plan step wrote working configs.
5. Repair each case that stops a run. Make a general rule only for a cause that occurs two times.
6. Merge `rebuild` into `main`, tag it with the date, and copy the skill to the folder of the user.

**Done when:** each run ends with 0 stops, or each stop has a repair and a second run with 0 stops.
