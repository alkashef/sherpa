# Unapproved ideas

This file has two parts.

- **Part 1** holds what is left of the changes that the user approved. An item of Part 1 is work:
  build it without a new approval, and delete it in the commit that finishes it.
- **Part 2** holds ideas for sherpa's workflow that nobody approved. An idea is not a
  requirement: never design, plan, test or build from Part 2. An idea becomes work only when the
  user approves it.

Dates of this file:

- Approved for recording: October 17, 2026
- Consolidated: October 17, 2026
- Renamed from `todo.md`: November 19, 2026
- Reviewed with the user, one idea at a time: November 20, 2026
- Combined with `implementation-order.md`, which is deleted: November 21, 2026
- Added the user's list (USER-12 to USER-24, section G of Part 2): November 21, 2026
- Walked through section G with the user, and decided each item: November 21, 2026
- Added the user's notes of B3 (USER-25 to USER-29, section H of Part 2): November 28, 2026

All paths are below `skills/project-init/` unless they start with `tests/` or `docs/`.

## Part 1: approved changes

On November 20, 2026 the user decided ranks 1 to 12 of the first list of ideas and added two
ideas (USER-10: date-based versions and light releases; USER-11: a branch for each milestone).
The approved changes are built. Their first text is in the git history of this file.

### Built

| Stage | What | Ideas |
| --- | --- | --- |
| 1 | Tool rules in `assets/scripts/check.py`, `ruff.toml` and `eslint.config.js`: one line for each check, code with no test fails, one class per file, imports at the top, module boundaries | Ranks 5, 7, 9 |
| 2 | `assets/scripts/spec_coverage.py`: the mode `--consistency`, and acceptance examples in the list and in the milestone check | Ranks 8, 1 |
| 3 | `assets/scripts/release.py` and `assets/docs/releases.md` | USER-10 |
| 4 | `assets/scripts/live_checks.py`, and normal test runs that skip `tests/live/` | Rank 2 |
| 5 | The rules master, the skills and the templates of the spec, the design and the plan | Ranks 1, 2, 6, 7, 9, 11, 12 |
| 6 | The skill `/code-review-sherpa` with its checklist | Rank 3 |
| 7 | `assets/scripts/milestones-runner.py`: a branch for each milestone, the review and repair sessions, the merge, the human test, the live stage, the start checks, the reason for a retry | USER-11, ranks 3, 6, 10, 2, 8 |
| 8 | `assets/docs/workflow.md`, the page with the philosophy, the README, the builder, the tests | All |
| 9 | `assets/scripts/check.py`: the module boundaries of JavaScript files. `assets/scripts/milestones-runner.py`: a refused `M<n>: blocked` commit or push says how to finish the step | Open work of the first build |
| 10 | `assets/ruff.toml`: `known-first-party = ["src"]`, so that the order of the imports of a test does not depend on whether the code file exists. A bug that the second real run found | RUN-05, approved on November 21, 2026 |
| 11 | The project skill `/sdd` is now `/sherpa`: its folder, its name, and each reference in the skills, the docs, the page, the runner, the builder and the tests. `docs/v1/` to `docs/v3/` keep `/sdd` | Asked by the user on November 22, 2026 |
| 12 | `assets/.coveragerc` with `patch = subprocess`, copied into each Python project: the coverage floor counts the processes that a test starts | RUN-06, approved on November 21, 2026 |
| 13 | `/write-tests`, step 3: the limits (the limit and one value on each side), the defaults and one invalid value of each kind | RUN-07, approved on November 21, 2026 |
| 14 | The glossary table in `assets/docs/spec.md`, the `erDiagram` of the data model in `assets/docs/design.md`, the rules of `/write-spec`, `/write-design` and Naming. The templates of the two skills are copies of the two docs, and a test keeps them equal | USER-13 and USER-14, approved on November 21, 2026 |
| 15 | The test session runs in a temporary folder with no `src/` and no `.git`. `config/test-writer.json` (from `/project-init`, `--test-writer`) names the writer: Claude, Antigravity, Codex or Copilot, with `AGENTS.md` for the last three. A start check of the writer; the runner copies `tests/` back, runs ruff, mypy and the tests itself, never trusts the exit code, and gives one round of repair. The build steps of the trial | USER-17, approved on November 21, 2026 |
| 16 | The runner runs the new tests with `--junitxml` and accepts only a wrong value, an error of `src/`, or a missing module that the Owner names | Rank 15 (REPORT-05), approved in part on November 22, 2026 |
| 17 | A review finding names the file of its fix. A finding about `tests/` goes to a test session in the folder of the writer, then a rebuild (`M<n>: test repairs`). A public function that a repair adds goes into Interfaces | RUN-01, approved on November 22, 2026 |
| 18 | A finding of the last review that is `high`, or whose rule is a requirement ID, blocks the milestone. The runner writes the Blocked entry on the base branch, and after the approval rebases the branch and merges | RUN-02, approved on November 22, 2026 |
| 19 | Each session gets the folders of the conda environment first on its PATH, and a start check refuses a `python` from another environment | RUN-03, approved on November 22, 2026 |
| 20 | `check.py` refuses a staged text file that is not UTF-8 or holds U+FFFD. `settings.json` denies `Set-Content`, `Out-File` and `Add-Content`. The prompts say to write files with Edit and Write | RUN-04, approved on November 22, 2026 |
| 21 | Each review runs in a temporary git worktree that the runner deletes; a change there only adds a warning to the log | IMPL-01, approved on November 22, 2026 |
| 22 | `settings.json` allows `git switch -c milestone/*`, `git switch main`, `git merge --ff-only milestone/*` and `git branch -d milestone/*`; the workflow and `/sherpa` name them | IMPL-02, approved on November 22, 2026 |
| 23 | `milestones-runner.py --tests-only M<n>` (with `--review-findings`) and `--review-only M<n>` are the test session and the review of a milestone in chat; `/sherpa` uses them | C2, approved on November 22, 2026 |
| 24 | The project skill `/find-bugs`: the scope since the last release tag, the lines that no test runs, `pip-audit` and `npm audit`, the surviving mutants, one `BUG:` line for each fault, and a fix milestone for each bug by the rules of `/write-plan`. `/sherpa`, the workflow, the page and the README name it | USER-18, approved on November 21, 2026 |
| 25 | `/write-tests` writes a property test (Hypothesis, `max_examples=50`) for a rule over all inputs; `hypothesis` joins the `python` module. `assets/.github/workflows/mutation.yml`: a manual Linux workflow that runs `mutmut` or Stryker on the files changed since the last release, and keeps the surviving mutants for `/find-bugs` | C3, approved on November 22, 2026 |
| 26 | A line "Tests prove" in the sections `cli`, `data`, `http-apis`, `html-css`, `ui-design`, `long-running` and `llm` of `CLAUDE_GOLDEN.md`; `/write-design` covers it in the test design, and `AGENTS.md` carries every rules file | Rank 16 (REPORT-15), approved on November 22, 2026 |
| 27 | The design guide takes the folder layout from the framework, gives a frontend and a backend their own folders, and groups files by feature | Rank 18 (USER-05), approved on November 22, 2026 |
| 28 | The README, "Change what new projects get", names the four places that a new language needs | Rank 19 (USER-07), November 22, 2026 |
| 29 | `build_instance.py --list-modules` prints the numbered module table (No., Module, Section, Details) that `/project-init` and `/write-design` show; `--add` adds a module to a project that exists and keeps every file. `/write-design` matches the modules and their globs to the approved design | USER-19, approved on November 21, 2026 |
| 30 | Living docs: the docs that a person reads use STE, flavored mode. `assets/scripts/ste_lint.py`, a typed port of the MIT `ste-lint.py` with its license notice: `check.py` fails a doc of 100 words or more over 2.5 marks for each 100 words, and a sentence of 12 words or more in two docs. The suite lints the docs of a full build; `workflow.md` lost its semicolons (2.60 to 2.06) | USER-20, approved on November 21, 2026 |
| 31 | Communication and reporting: the first time that a reply names an ID, it names its kind and its file. The runner names "milestone M<n> in docs/plan.md" in its messages, and "requirement X in docs/spec.md" in the question of a review block | D1, approved on November 22, 2026 |
| 32 | The table of the runner: planned rows in very dark grey (256-color 238) with `-` and `planned`, a Total row under Duration, and a last row with a progress bar, the percent and `n/m` | USER-21, approved on November 21, 2026 |
| 33 | `assets/scripts/dashboard.py`, standard library only: one HTML page on 127.0.0.1 (or `--out`) with Needs you, Plan and releases, Trace (also to a milestone that a commit finished) and Code map (file boxes by lines, imports against the module boundaries, the class list). The Refresh button reads the files again, it writes nothing, and it never shows a bare ID | USER-22, USER-23 and USER-24, approved on November 21, 2026 |
| 34 | `assets/.github/workflows/check.yml` in each project: at each push a clean Linux machine installs from `requirements.txt` (and `npm ci`, with the Playwright browsers for `ui` tests) and runs `python scripts/check.py`. `release.py` adds `versions/pip-freeze.txt` (and `versions/npm-ls.txt`) to the release archive | Rank 14 (REPORT-10), approved in part on November 22, 2026 |
| 35 | Fixes that the second trial and the third real run found on November 23, 2026: a list item is its own paragraph in `ste_lint.py`, and the plan template drops a semicolon; the runner makes its folders with the usual permissions (`tempfile.mkdtemp` shut out the Codex sandbox); the build prompt asks for one commit; the check and test tools of a project are approved dependencies; a repair or rebuild session that finds a test wrong reports a `BLOCKED:` line, the runner keeps its work and blocks, and after the approval a test session gets the decision | Found while running the second trial and the third real run (open work) |
| 36 | The third real run, November 23, 2026 (README, "Checked in real Claude Code sessions"): three milestones with real sessions, the test folder, findings about tests sent to test sessions, a block by the last review in each milestone, the approvals and the merges, `/sherpa` and the dashboard. No build session blocked, so that path is still checked by the suite only | Item of the open work, approved on November 22, 2026 |
| 37 | `docs/v4/`: the report, the presentation and the demo of version 4. `docs/v3/` stays as the record of version 3, and sherpa's `CLAUDE.md` names `v4/` as current | Approved by the user on November 22, 2026 |
| 38 | The second trial of the test writers (`trials/test-writers/`, results in `results-2/`): Claude, Codex and Antigravity, 3 runs on each of 2 kits through the runner. All three qualify, the medians of seeded bugs caught tie at 17.5, and Claude is the fastest (217 s), so by the rule Claude stays the default writer | USER-17, rule of the second trial approved on November 22, 2026 |
| 39 | The audit of `CLAUDE_GOLDEN.md` (`docs/audit-claude-golden.md`): the built `CLAUDE.md` drops from 199 to 138 lines. Architecture, Configuration and the test-code rules move to `code-quality`, the dependency list to the language files, the README rule to a new `readme` rules file; 15 rules go; ruff `FIX`, ESLint `no-warning-comments`, and Stylelint (no color outside `theme.css`, BEM class names) take over four rules. Five rows marked Tool keep their prose, because no tool checks them yet | Rank 17 (USER-06), table approved on November 23, 2026 |
| 40 | After the user approves a block by the last review, the decision and the findings of the block go to the repairs, and no new review runs: when the repairs change nothing the runner merges, and when they commit a change the last review checks it and can block again. The runner reads the last Blocked and Approval entries of a milestone. The approval of a test that looks wrong no longer turns off the blocks of the review | RUN-08 (option C), approved on November 23, 2026 |
| 41 | A finding of the last review blocks when it is `high`, or `medium` with a requirement ID as its rule. A `low` finding never blocks | RUN-09 (option B), approved on November 23, 2026 |
| 42 | The fourth real run, November 23, 2026 (README, "Checked in real Claude Code sessions"): two milestones merged with the audited rules; RUN-08 worked in real sessions, with a second block and a test repair after the approvals. It found a fault, now repaired: a purpose of 12 words or more failed the plain-docs check at the first commit of the docs. No build session blocked, and RUN-09 let two faults of a requirement through: new ideas RUN-10 and RUN-11 | Item of the open work, approved on November 23, 2026 |
| 43 | `/code-review-sherpa` and the review prompt of the runner: wrong behavior against a requirement is `high`, also as a missing test and for a rare input, and wrong behavior is never `low`. `workflow.md` and the page say it | RUN-10 (option B), approved on November 23, 2026 |
| 44 | `spec_coverage.py --consistency` refuses a `Proposed` decision in the Refs of a milestone, so the runner does not start, and the message says that the user must confirm it with `/write-design`. `/write-plan` never changes a Status to pass the check. `workflow.md`, the page and the README say it | RUN-11, approved on November 23, 2026 |
| 45 | After the approval of a block that a session made (not the last review), a test session (`retest`) gets the decision before the build goes on, and changes a test only when the decision says so. Before, only a `BLOCKED:` line of a repair or rebuild session led there, so a build session that found a wrong test blocked again after the approval. `workflow.md`, the page and the README say it | RUN-12 (option B), approved on November 23, 2026 |
| 46 | After a build, repair or rebuild session, the runner compares the `Decided` rows of `docs/design.md` with the base branch. A row may change only its Status, and only to `Superseded`, and no session makes a row `Decided`. Any other change means that the session did not finish, and its retry gets the reason. The repair and rebuild prompts now hold the rule too. `workflow.md`, the page and the README say it | RUN-13 (option A), approved on November 23, 2026 |
| 47 | The runner starts each Claude session with `--setting-sources project,local`, so the plugins and the hooks of the user's own settings stay out of a run, and the settings, hooks and permissions of the project apply. A real session showed it: no plugin and no hook of the user loaded, and the edit hook of the project still ran. `workflow.md`, the page and the README say it | RUN-15 (option A), approved on November 23, 2026 |
| 48 | `eslint-plugin-jsdoc` 63.3.3 in `package.json` and `eslint.config.js`: each named function in `src/` has JSDoc with `@param {Type}` and `@returns {Type}` (also `void`), and each file starts with an `@module` block. An inline callback needs none. 63.3.3 is the newest version for Node 22.13; later versions need Node 22.22.2. On the page of the sixth run, ESLint reports 13 errors, and `--fix` adds only a stub that still fails. The rule of the header and the footer stays prose | RUN-14 (option A), approved on November 23, 2026 |
| 49 | The runner starts each Claude session with `--strict-mcp-config`, so no MCP server of the user's account loads (the claude.ai connectors, such as Gmail and Slack). When the folder of the session holds the project's `.mcp.json`, `--mcp-config` loads its servers; the folder of a test session has none. A real session showed it: 15 connectors without the flag, none with it, and only the project's server with `--mcp-config`. `workflow.md`, the page and the README say it | RUN-16 (option A), approved on November 23, 2026 |
| 50 | The budget ceiling of the live checks is an amount and a currency, such as `5 USD`. `live_checks.py` runs the tests only when the entry starts with one (text after it is a note for people), and else prints "not run" with the reason. The tests get the amount in `LIVE_BUDGET_CEILING` and the currency in `LIVE_BUDGET_CURRENCY`. The template of `workflow.md`, `/write-plan`, `/write-tests`, the page and the README say it | RUN-17 (option A), approved on November 24, 2026 |
| 51 | The rules of `llm` load for `prompts/**` and every file of `src/`, not only for `src/**/llm*`, because the design may give the client of the model any name. A real session showed it: one that read only `src/model_client.py` got the LLM rules with the new paths, and not with the old ones | RUN-18 (option A), approved on November 24, 2026 |
| 52 | No session reads `config/.env`. Deny rules refuse the Read tool for any `.env` file, and `cat`, `type`, `more`, `head`, `tail` and `grep` (also `Get-Content`, `gc` and `Select-String` in PowerShell) on a path that ends in `.env`. `config/.env.example` stays readable. Security and privacy says it, and the rule to add a setting tells the user to add the key to `config/.env`. Real sessions with a fake key showed it: with the old deny rules the Read tool and `Get-Content` put the key in the transcript, and with the new ones each of 5 reads was refused, also with the rule line removed. `workflow.md`, the page and the README say it | RUN-19 (option A), approved on November 25, 2026 |
| 53 | `settings.json` no longer asks before an edit of `docs/spec.md`: an approval in the chat is enough, and the AI makes the edit with no second question (`/write-spec`, `workflow.md`). The runner denies `Edit(./docs/spec.md)` to its test and build sessions (the review sessions deny every edit), and keeps its check that compares the spec with the base branch. A real session with the flags of a build session was refused the edit, and the same session without that deny made it. The page and the README say it | USER-26 (option A), approved on November 28, 2026 |
| 54 | The project skill `/write-ui`: on a draft spec with no open question and UI design `yes`, it writes one plain HTML file for each screen in `docs/reference/ui/` (no script, no link to another file), the requirements that the screens need into the draft as `Proposed`, and the index `ui.md` last; it commits, starts the dashboard and gives the link of the spec review. `/sherpa` routes to it, `/write-spec` hands off to it, and `/write-design` reads the screens. A real session checked it, without claude.ai. `workflow.md`, the page and the README say it | USER-28 (option A), approved on November 28, 2026 |
| 55 | The version first (USER-29): `/write-spec` starts with section 1 of the spec (Name, UI design, In scope, Out of scope), writes the next version after a release and sets `Draft`. No going back: while the spec is `Approved` and its version has no release, a new wish goes to `docs/unapproved-ideas.md`, for the next version; only a real fault comes back, as one question. `/sherpa` names the stages in the order of the dashboard (Version, Spec draft, UI design, Spec review, Design, Design review, Plan, Build, Release), starts the dashboard and gives its link. `workflow.md`, the page (new cards Version, UI design, Spec review and Design review) and the README say it | USER-29 (option A), approved on November 28, 2026 |
| 56 | One approval of the spec (USER-27): `/write-spec` writes the whole draft, with no review of an inferred requirement or an example in the chat, hands an app with a user interface to `/write-ui`, commits the draft, gives the link of the spec review and asks one question. On the approval it sets `Approved` and commits, with no second question. `/write-design` does the same with the design review. `CLAUDE_GOLDEN.md` lists in a question only a requirement that it changes | USER-27, approved on November 28, 2026 |
| 57 | No approval of the plan (USER-25): `/write-plan` writes and commits the plan and gives the link of the plan on the dashboard; the start of the runner is the go. Real sessions checked the flow (README) | USER-25, approved on November 28, 2026 |
| 58 | The rules modules in the one approval of the design: `/write-design` writes the table "Rules modules" of `design.md` (module, rules file, paths) before the design review, the review shows it, and after the approval `/write-design` adds the missing modules with `--add` and sets the globs, with no second question | The user's answer on November 29, 2026 |

One real run followed on November 21, 2026 (README, "Checked in real Claude Code sessions"). It
proved the condition of the user's decision on rank 3: a `claude -p` session runs the built-in
`/code-review` and `/code-review-sherpa`. After that run the user approved one more change:
`assets/ruff.toml` permits `subprocess` (S603) in `tests/**`. `docs/v3/` shows the workflow with
these changes.

### Open work

The user approved the build plan of USER-25 to USER-29 on November 28, 2026, and decided its
open points the same day, one at a time. Their text and decisions are in the git history of this
file (the items USER-25, USER-27 and USER-29, deleted on November 29, 2026). A mockup of the
dashboard is on a design canvas of the user's claude.ai account ("sherpa dashboard").

Step 6, the last step of that build, ended on November 29, 2026.

1. **RUN-20: one more repair before the last review blocks.** Approved by the user on November
   29, 2026, as proposed in Part 2, section E. When each finding of the last review names a
   repair that changes no requirement, no `Decided` decision and no row of the tables Libraries
   and External services, the runner runs one more repair session and one more last review, and
   blocks only for a finding that is left. It changes the runner, `docs/workflow.md`, its page
   and the README, with tests. Built after the unison run (B3), before E1 (row 11 of
   `docs/status.md`).
2. **RUN-21: a test fault goes to a test session, not to the user.** Approved by the user on
   November 29, 2026, as proposed in Part 2, section E. A build session that finds a test that
   goes against the spec or a `Decided` decision writes a `TESTFAULT:` line (the test, the rule
   that it breaks). The runner gives it to a test session, which does not see the code and may
   change only that test; then the build goes on. The runner blocks only when the test session
   does not agree. Widened by the user on November 29, 2026, after the meas3 run (Part 2,
   section E): a `TESTFAULT:` line also covers a test that no right code can pass, with the error
   type and message as the evidence, and the build session undoes each change that it made only
   to fit that test. It changes the runner, the build prompt, `docs/workflow.md`, its page and the
   README, with tests. Built with RUN-20 (row 12 of `docs/status.md`).
3. **RUN-22: the plan names the older tests that a changed requirement replaces.** Approved by
   the user on November 29, 2026, as proposed in Part 2, section E. `/write-plan` adds to the
   Tests first entry of a milestone a line for each older test whose requirement or decision the
   milestone changes ("Changed because its requirement changed (<ID>, <date>): `<test>` is
   replaced by the test above"), and the test session changes those tests. It changes
   `/write-plan`, `/write-tests`, `docs/workflow.md` and its page if they name the entry, with
   tests. Built with RUN-20 and RUN-21 (row 13 of `docs/status.md`).
4. **RUN-23: an older test that failed before the milestone is not the milestone's fault.**
   Approved by the user on November 29, 2026, as proposed in Part 2, section E. When an older
   test fails, the runner runs it again on the base commit. If it fails there too, the runner
   stops with "a failure from before: plan a fix milestone", and blames neither the test writer
   nor the build session. It changes the runner, `docs/workflow.md`, its page and the README,
   with tests. Built with RUN-20 to RUN-22 (row 14 of `docs/status.md`).
5. **RUN-24: rules of Playwright in `/write-tests`.** Approved by the user on November 29, 2026,
   as proposed in Part 2, section E. About five lines in `/write-tests`: use
   `expect(locator).to_have_...`, which waits; scope a locator to a region; one new browser
   context for each profile; never `networkidle` or `wait_for_timeout`; only the argument types
   of the Playwright docs. Built with RUN-20 to RUN-23 (row 15 of `docs/status.md`).
6. **RUN-25: no edit of the project while the runner works.** Approved by the user on November
   29, 2026, as proposed in Part 2, section E. The runner writes `.claude/logs/runner.lock` with
   its process ID, and `/sherpa` and the skills refuse to edit while that process lives. It
   changes the runner, the project skills, `docs/workflow.md`, its page and the README, with
   tests. Built with RUN-20 to RUN-24 (row 16 of `docs/status.md`).
7. **RUN-26: the hook does not run the whole suite again on the same files.** Approved by the
   user on November 29, 2026, with the recommended guard. After a full pass, `check.py` saves one
   hash of the tree that it tested (`git write-tree`) and of the installed versions (`pip
   freeze`, and `npm ls --all` when the project has `package.json`). The hook skips pytest only
   when the staged tree and the installed versions give the same hash. It changes `check.py`,
   the hook, `docs/workflow.md`, its page and the README, with tests. Built with RUN-20 to
   RUN-25 (row 17 of `docs/status.md`).
8. **RUN-27: a network outage does not use up the retry.** Approved by the user on November 29,
   2026, with the recommended limit. When the last line of a session's output starts with `API
   Error:`, the runner waits and runs the try again without counting it: at most 3 times, after
   1, 5 and 15 minutes. A longer outage still stops the run. It changes the runner,
   `docs/workflow.md`, its page and the README, with tests. Built with RUN-20 to RUN-26 (row 18
   of `docs/status.md`).

### Decided with no work

The user also decided these points on November 20, 2026. They need no change.

- Rank 1: property and mutation checks are deferred, because they add much run time. Replaced
  on November 22, 2026 by C3 (open work).
- Rank 3: the review does not use the Anthropic `code-review` plugin (it needs a pull request)
  or CodeRabbit (it sends the code to an external service).
- Rank 4 (evidence before completion): closed as delivered. A pushed commit is the evidence,
  because the pre-commit hook refuses a commit that fails a check. The separate evidence record
  is rejected. "Accepted for release" is the human's decision (stage 3).
- Rank 5: the record of commands, environment and fixtures is rejected.
- Rank 7: the list of quality criteria is closed. The review checklist owns them (stage 6).
- Rank 8: the evidence record after a milestone is rejected. Git history and
  `docs/releases.md` hold it.
- Rank 9: no new skill for the system overview. `/write-design` owns it.
- Rank 10: the separate defect procedure is rejected. The failing test of a fix milestone is
  the diagnosis.
- Rank 12: closed as delivered, with the transition rule of stage 5.
- USER-10: the release record is not in the plan table, because that table holds only
  unfinished milestones and each session reads it.

The user decided these points of section G on November 21, 2026. They need no change.

- USER-12 (modules and an architectural view): closed as delivered. The design has the
  component diagram, the directory structure and the module boundaries, and `check.py` enforces
  the boundaries.
- USER-15 (a list of the classes): a list kept by hand in the design is rejected. It must name
  classes before the code exists, it copies the docstrings and goes stale, and no tool can check
  it. A list generated from the docstrings is part of the dashboard (USER-22 to USER-24, open work).
- USER-16 (Attribute-Driven Design 3.0): closed as answered. `/write-design` runs a short form
  of the ADD 3.0 cycle. The drivers are the measurable rows of the spec, and each DEC row names
  its driver and the alternative it rejected. The separate table of quality scenarios, the design
  backlog and a record of each round are left out, because they add little to a small project.
- USER-17: the second GitHub repository (`<REPO-NAME>_TEST`) is rejected. A temporary folder
  isolates the test writer equally well, with no second remote, history or sync.
- Rank 13 (REPORT-01, a baseline record before changes), November 22, 2026: rejected. sherpa
  starts only in an empty folder, and the commit hook keeps the base branch free of known
  failures. The first commit, the milestone commits and the release tags are the baseline. The
  idea must come back if sherpa adopts an existing project.
- Rank 14 (REPORT-10), November 22, 2026: the handover document (operation, ownership,
  recovery) is rejected. The README already has setup, run and test, and for one developer a
  handover document is work that nobody reads.
- Rank 15 (REPORT-05), November 22, 2026: a separate record of why each test fails is rejected,
  because the runner log keeps the reasons. Evidence for setup and refactoring work is closed as
  delivered: the milestone guide refuses setup work that no test can show, and a refactor keeps
  all tests passing.
- Rank 19 (USER-07), November 22, 2026: closed as delivered for the method. The workflow, the
  docs, the runner and the skills name no language. A third language comes only when a project
  needs one (the README names its cost, open work).
- Rank 20 (USER-04), November 22, 2026: rejected. A config folder breaks the tools and the VS
  Code extensions, which look for their config at the root. Merging the configs into
  `pyproject.toml` and `package.json` is also rejected: it does not improve the code, and it
  changes the builder, `check.py`, the permission rules and their tests.
- Rank 21 (USER-01), November 22, 2026: closed. The framework has its own name, sherpa, and the
  skill keeps `project-init`, because the name says what it does.

---

The user decided this point of the meas3 run on November 29, 2026. It needs no change.

- RUN-28 (a hook against shell writes): rejected. In the unison run, 91 sessions of the runner
  wrote 525 times with the Edit and Write tools and at most 14 times through the shell, most of
  them in their own scratch folder; rule (k) of the runner and the UTF-8 check of `check.py`
  hold. A hook could refuse a right command and stop a run.

## Part 2: ideas that nobody approved

On November 22, 2026 the user decided each idea of Part 2, and Part 1 holds the result. The
sections below keep the context of the ideas. A new idea goes here, with its own entry. The user
decided RUN-08 to RUN-16 on November 23, 2026, RUN-17 and RUN-18 on November 24, 2026, and
RUN-19 on November 25, 2026 (Part 1).

### A. Open decisions of the approved changes

These points came up while Claude built the approved changes. An idea here has the ID IMPL-NN
and no rank. IMPL-01 and IMPL-02 are decided (Part 1).

### B. Source and review context of the first list

Source: Fully_AI_Assisted_SDD_October_2026.html, dated October 16, 2026. Each Report reference
below gives the section number, the title and the HTML anchor. The proposals come from the report
and from a comparison with the repository. They are not implemented changes.

Repository reviewed: alkashef/project-init (now sherpa), at the baseline commit
373622e557e2597e0551d9a400dbb1ff6b5cf493. Method: document and source inspection. No application
checks or tests were run. Path-specific findings describe that baseline, not the present files.

Repository path key:

- W: `skills/project-init/assets/docs/workflow.md`
- G: `skills/project-init/assets/CLAUDE_GOLDEN.md`
- P: `skills/project-init/assets/.claude/skills/write-plan/SKILL.md`
- M: `skills/project-init/assets/.claude/skills/write-plan/references/milestone-guide.md`
- C: `skills/project-init/assets/scripts/check.py`
- R: `skills/project-init/assets/scripts/milestones-runner.py`
- S: `skills/project-init/assets/.claude/skills/write-spec/`
- D: `skills/project-init/assets/.claude/skills/write-design/`

### C. The ranking of the first list

The rank numbers come from the first list of 21 proposals, ordered by their expected effect on
the quality of the programs that the workflow produces. The order is engineering judgment, not a
measured effect. Ranks 1 to 12 left the file, so the list starts at rank 13. A rank shows
priority only. The stable IDs (USER-NN and REPORT-NN) identify an idea.

---

### D. The proposals of the first list, ranks 13 to 21

The user decided ranks 13 to 21 on November 22, 2026 (Part 1).

Source labels distinguish the user's proposals from report-derived extensions.
Report-derived proposals adapt the report to the reviewed repository.
They do not imply that the report mandates a particular skill or file layout.

### E. From the real runs and the trial of November 21, 2026

The runs are in the README, "Checked in real Claude Code sessions". An idea from them has the ID
RUN-NN and no rank. RUN-06 and RUN-07 came from the trial of three test writers. RUN-01 to RUN-07
are decided and built.

Ideas from the third real run and the second trial (November 23, 2026). On the same day the user
approved RUN-08 with option C (an approval covers the code that the user saw), not its proposal
below, and RUN-09 with its proposal: Part 1.

- **RUN-08: an approval covers only the findings that it answers.** After the user approves a
  milestone that the last review blocked, no finding of a later review blocks it again. In the
  third real run, the next review of M1 found two new medium faults against SLUG-005 and SLUG-007,
  and the milestone merged with them. Proposal: a finding blocks again unless its file and rule
  match a finding of the approved Blocked entry.
- **RUN-09: a low finding that names a requirement need not block.** In the third real run, a
  low "missing test" finding with SLUG-005 in its rule blocked M1. Proposal: block for a high
  finding, or for a medium or high one that names a requirement.


New ideas from the fourth real run (November 23, 2026). On the same day the user approved
RUN-10 with option B and RUN-11 with its proposal (Part 1).

- **RUN-10: the review rates a fault of a requirement too low, and RUN-09 lets it through.** The
  last review of M1 rated two faults of requirements as `low`: a `--max` of more than 4300 digits
  ends in a traceback instead of the error of SLUG-007, and `python main.py Hello World` drops
  `Hello` (SLUG-005). The review skill defines `high` as wrong behavior or a broken requirement.
  Options: (A) go back to the old rule for a finding whose rule is a requirement ID: any severity
  blocks; (B) keep RUN-09, and have the review skill say that a finding of wrong behavior against a
  requirement is never `low`; (C) keep RUN-09 as it is, and accept these misses. Recommendation:
  B first, and A if the next run misses a fault again.
- **RUN-11: a build session did not block for a flow of user data that only a `Proposed` decision
  names.** The build session of M2 wrote that the user must approve the flow (DEC-004), then
  committed the milestone. Proposal: a start check of the runner refuses a milestone whose Refs
  name a `Proposed` decision: the design is not approved, and the workflow needs an approved design
  before the plan. An auto-decision of an earlier milestone is `Proposed` too, so the check names
  the decision and says how to approve it.

New idea from the fifth real run (November 23, 2026). On the same day the user approved it with
option B (Part 1).

- **RUN-12: after the approval of a wrong test that a build session found, no test session runs,
  so the milestone cannot go on.** In M1 the test session wrote a wrong test (`--max 1` expects
  `hello`, but SLUG-004 cuts it to `h`), and the build session blocked with partial work, as it
  must. After the approval, the runner put the work back and started a build session, with no test
  session: the build session may not change a test, so it stopped again, and M1 cannot finish. The
  runner gives a decision to a test session only after a `BLOCKED:` line of a repair or rebuild
  session. Options: (A) the build prompt reports a wrong test with a `BLOCKED:` line, as the repair
  and rebuild prompts do, and the runner writes the Blocked entry; (B) after the approval of any
  block that a session made (not the last review), the runner gives the decision to a test session
  before the build goes on, and the test session changes a test only when the decision says so;
  (C) no change: the user corrects the test by hand. Recommendation: B. The runner decides, not a
  session that can pick the wrong way to block, and the paused M1 of the fifth run can go on with
  it.
- **RUN-13: a session rewrote a `Decided` decision and kept it `Decided`.** On November 23,
  2026 the user approved it with option A (Part 1).
  In M2, ruff's S310 refused `urllib.request` with a URL from a setting, and the rules forbid
  `noqa`, so the build session used `http.client` instead of the `urllib.request` of DEC-004. The
  review found the difference. The repair session then rewrote DEC-004 to `http.client` and kept
  its Status `Decided`, against the rule to set it to `Superseded` and add a `Proposed` decision.
  So the design says that the user decided something that the user never saw. Options: (A) after
  each build, repair and rebuild session, the runner compares the `Decided` rows of
  `docs/design.md` with the base branch: a row may only change its Status to `Superseded`, and any
  other change means that the session did not count, and it is tried again with the reason; (B) a
  stronger rule in the prompts only; (C) no change, and the user reads the design after each run.
  Recommendation: A. The prompts already hold the rule, and the session broke it. (Correction:
  the build and test prompts held the rule; the repair and rebuild prompts did not.)

New ideas from the sixth real run (November 23, 2026). Nobody approved them.

- **RUN-14: rules of the page that no tool checks are lost.** On November 23, 2026 the user
  approved it with option A (Part 1). In the sixth real run, no
  JavaScript file had the `@module` block of the JavaScript rules, three functions had no JSDoc,
  and the page had no header and no footer (the UI design rules). The edit hook and `check.py` do
  not check these rules, and no review reported them. The approach of sherpa says that a rule
  that a tool can enforce goes into the config of that tool. Options: (A) add
  `eslint-plugin-jsdoc` to `package.json` and `eslint.config.js`: JSDoc on every function, a type
  for each parameter and for the return, and a file overview (`@module`) in each file; the rule
  of the header and the footer stays prose; (B) add the rules to the checklist of
  `/code-review-sherpa`, so that the review reports a gap; (C) no change. Recommendation: A. A
  tool check holds in every session, and the review keeps its attention for what no tool can
  check.
- **RUN-15: the unattended sessions load the settings of the user.** On November 23, 2026 the
  user approved it with option A (Part 1). In the sixth real run, a
  plugin hook from the settings of the user (a security review) sent findings to the build
  session of M2. So a run depends on the machine of the user, and a hook outside the project can
  push a session against the design. Options: (A) the runner starts each session with
  `--setting-sources project,local`, so that only the settings, hooks and permissions of the
  project apply; (B) the runner warns at its start when the settings of the user turn on a hook
  or a plugin; (C) no change. Recommendation: A, after a real session shows that the plugin hook
  no longer runs. The project's settings carry the hooks and the permissions of the workflow, so
  a session loses nothing that the project needs.
- **RUN-16: the unattended sessions load the MCP servers of the user's account.** Found while
  RUN-15 was checked in a real session, on November 23, 2026, and approved by the user on the same
  day with option A (Part 1). With RUN-15, a session still loaded the claude.ai connectors of the
  account (Gmail, Slack, Google Drive, Calendar and others), because they come from the account,
  not from a settings file. The sessions run with permission prompts off, so a session could send
  a mail or a message. Options: (A) the runner adds `--strict-mcp-config` to each session, and
  `--mcp-config .mcp.json` when the folder of the session holds the project's file; (B) deny rules
  for MCP tools in the project's `settings.json`, which a new connector can miss; (C) no change.
  Recommendation: A.

New ideas from the eighth real run (November 24, 2026). Nobody approved them.

- **RUN-17: the budget ceiling of the live checks has no form.** On November 24, 2026 the user
  approved it with option A (Part 1). The template of
  `docs/workflow.md` asks for "the most that one run of the live checks may cost", and
  `live_checks.py` gives the text to the tests in `LIVE_BUDGET_CEILING`. `/write-tests` says that
  a live test reads the ceiling and stops before it passes it, but not in what form. In the run,
  the test writer read it as a number (`float(...)`), and the ceiling was
  `0 USD. The model runs on this machine, so a run costs no money.`, so the live test failed
  before it called the model. Options: (A) the template asks for an amount and its currency, for
  example `5 USD`, and `live_checks.py` runs the tests only when the entry starts with one (else
  "not run", with the reason). The tests get the amount alone in `LIVE_BUDGET_CEILING` and the
  currency in `LIVE_BUDGET_CURRENCY`, and `/write-tests` says so. (B) The text stays free, and
  `/write-tests` says that a test reads the first number of `LIVE_BUDGET_CEILING`. (C) No change.
  Recommendation: A. The script checks the form once for every project, and a test writer cannot
  misread a plain number.
- **RUN-18: the rules of `llm` can miss the client of the model.** On November 24, 2026 the user
  approved it with option A (Part 1). `.claude/rules/llm.md` loads
  only for `prompts/**` and `src/**/llm*`. The design of the run named the client
  `src/model_client.py`, so the build session of M2 changed it, and the check of the answer,
  without the LLM rules. The build session of M1 had them only because it wrote the prompt file.
  The design held the same rules, so nothing was lost this time. Options: (A) the rules of `llm`
  load for `src/**` too, as the rules of code quality do: about 20 more lines in each session
  that touches `src/`, and only in a project with `llm`; (B) the rules of `llm` say that the one
  module that talks to the model is `src/llm_client.py`, and `/write-design` names it so; (C) no
  change: the design carries the LLM decisions. Recommendation: A. It needs no name that a design
  can miss, and its cost is small.

New idea from the plan of a run with a hosted model (November 25, 2026). Nobody approved it.

- **RUN-19: an unattended session can read `config/.env`.** On November 25, 2026 the user
  approved it with option A (Part 1). The rules keep secrets in
  `config/.env` and out of code, logs and reports, but no rule and no deny rule of
  `settings.json` stops a session from reading the file. The sessions of a run work with the
  permission prompts off, so a session that checks the settings can show a real key in its
  transcript. Options: (A) deny rules for reading `config/.env` and `.env` (the `Read` tool, and
  `cat`, `type` and `Get-Content` as `Bash(...)` and `PowerShell(...)` twins), and a rule in
  Security and privacy: read `config/.env.example` for the keys, never `config/.env`; deny rules
  match the text of a command, so they stop a mistake, not a determined workaround; (B) the
  runner moves `config/.env` out of the project folder while the sessions run, and puts it back
  after; (C) no change: the user keeps real keys out of the project during a run. Recommendation:
  A. It costs little, and it holds also in a session in chat.

New ideas from the unison run (B3) and the meas3 run (November 29, 2026). The user's objective:
fewer stops of a run, so that the user is not asked when the answer is clear. Rows RUN-20 and
RUN-21 of `docs/status.md`.

- **RUN-20: the last review blocks for a finding whose repair is clear.** Approved on November
  29, 2026, as proposed (Part 1). In unison, 5 of the 6
  blocks came from the last review (M1 two times, M5, M6 two times), and each one waited for the
  user, up to 3 hours. In M5 and the second block of M6, the user approved the repair that the
  finding named. Proposal: when each finding of the last review names a repair that changes no
  requirement, no `Decided` decision and no row of the tables Libraries and External services,
  the runner runs one more repair session and one more last review, and blocks only for a finding
  that is left. The first block of M6 changed the words of DEC-053, so it still blocks. Cost: up to
  two sessions more for such a milestone, against hours of waiting. Risk: a repair that the user
  would not have chosen; the git history and the review record it.
- **RUN-21: a test that goes against the spec or a decision stops the run.** Approved on
  November 29, 2026, as proposed (Part 1). In unison M8, the
  build session found a test whose expected order went against DEC-055 and blocked, as it must; the
  run waited 9 hours, and the user approved the change of the test. RUN-12 runs a test session only
  after the approval. Proposal: the build session writes a `TESTFAULT:` line (the test, the rule
  that it breaks); the runner gives it to a test session, which does not see the code and may
  change only that test; then the build goes on. The runner blocks only when the test session does
  not agree. Risk: a build session can call a right test wrong to make its code pass; the test
  session, which does not see the code, decides.

Ideas from the finished meas3 run (November 29, 2026): a project of the user with the skills of
November 14, 2026, 37 milestones, 5 blocks (each a fault of a test), 10 runs marked failed (4 of
them false: the work was pushed). Each waits for the user's approval. The faults that the same
review found are repairs of C1 (`docs/status.md`).

- **RUN-21, wider: a test that no right code can pass.** Approved on November 29, 2026 (Part 1).
  Only 1 of the 5 blocks of meas3 (M27: an
  older test of a requirement that changed) fits RUN-21 as approved. The other 4 were broken tests:
  a fixture names data that does not exist (M10), a file read before it exists (M10), a Playwright
  `TypeError` (M28), a strict-mode error (M34). The user chose the session's own repair in 4 of 5.
  The check of a valid failure did not catch M28 and M34: they failed first on a right assertion,
  and the broken line ran only after the build. Proposal: a `TESTFAULT:` line also covers a test
  that no right code can pass, with the error type and message as the evidence; the build session
  undoes each change that it made only to fit that test.
- **RUN-22: the plan names the older tests that a changed requirement replaces.** Approved on
  November 29, 2026, as proposed (Part 1). M27 blocked
  because no line told its test session to change the older test of FRM-020. meas3 then added a
  line "Changed because its requirement changed (...): `test_...` is replaced by the test above"
  to M34 to M37, and those ran with no block. Proposal: `/write-plan` adds such a line for each
  older test whose requirement or decision the milestone changes.
- **RUN-23: an older test that failed before the milestone is not the milestone's fault.**
  Approved on November 29, 2026, as proposed (Part 1). In M30
  an older browser test failed 3 of 3 times on the commit of M29; in M27 one passed alone and
  failed under the load of the whole suite. Proposal: when an older test fails, the runner runs it
  again on the base commit; if it fails there too, the runner stops with "a failure from before:
  plan a fix milestone", and blames neither the writer nor the build.
- **RUN-24: rules of Playwright in `/write-tests`.** Approved on November 29, 2026, as proposed
  (Part 1). 3 of the 6 stops were Playwright mistakes: a
  regex passed to `label=` (M28), a locator that found two elements (M34), `networkidle` with a
  5 second wait under load (M30). Proposal: about five lines: use `expect(locator).to_have_...`,
  which waits; scope a locator to a region; one new browser context for each profile; never
  `networkidle` or `wait_for_timeout`; only the argument types of the Playwright docs.
- **RUN-25: no edit of the project while the runner works.** Approved on November 29, 2026, as
  proposed (Part 1). In M4 the user's chat edits appeared
  in the session's tree; M4 counted as failed although it was pushed, and its retry was lost.
  Proposal: the runner writes `.claude/logs/runner.lock` with its process ID, and `/sherpa` and
  the skills refuse to edit while that process lives.
- **RUN-26: the whole suite runs about four times for each commit.** Approved on November 29,
  2026, with a guard (Part 1): the hash also covers the installed versions. In M27 the writer, the
  runner, the build session (`check.py`) and the hook each ran all 193 tests (one run: 482 s).
  Proposal: `check.py` saves the hash of the tree (`git write-tree`) after a full pass, and the
  hook skips pytest when the staged tree has that hash.
- **RUN-27: a network outage uses up the retry.** Approved on November 29, 2026, with a limit
  (Part 1): 3 tries, after 1, 5 and 15 minutes. In M30 the first build session got "Connection
  error" for 50 minutes and ended with `API Error: Connection refused`, which counted as a failed
  try. Proposal: when the last line of the output starts with `API Error:`, the runner waits and
  tries again without counting the try, up to a limit.
- **RUN-28: sessions write files through the shell.** Rejected on November 29, 2026 (Part 1,
  "Decided with no work"): the unison run shows few shell writes. The build sessions of meas3 wrote files with
  `cat >`, `sed -i` and `python - <<EOF` (M17: 30 shell writes, no Edit or Write), so the edit
  hook never ran. sherpa has rule (k) and the UTF-8 check of `check.py`. Proposal: first count the
  shell writes in the unison logs; if they are still there, a PreToolUse hook refuses a shell
  redirect into `src/`, `tests/` and `docs/` in a session of the runner.

### G. The user's list of November 21, 2026

The user gave this list on November 21, 2026, and asked for a walk-through, one item at a time.
The walk-through ended the same day: each item is decided, and Part 1 holds the work.
The IDs follow the order of the walk-through: first what is implemented, then the expected effect
on the quality of the code. A walk-through item can hold more than one idea.

| Item | What | Ideas | State |
| --- | --- | --- | --- |
| 1 | The views of the spec and the design | USER-12 to USER-15 | Decided (Part 1) |
| 2 | Attribute-Driven Design 3.0 | USER-16 | Decided (Part 1) |
| 3 | Tests that a different AI writes, in a separate repository | USER-17 | Decided (Part 1) |
| 4 | A run that finds and repairs bugs | USER-18 | Decided (Part 1) |
| 5 | The modules of `CLAUDE.md` | USER-19 | Decided (Part 1) |
| 6 | The style of the documents | USER-20 | Decided (Part 1) |
| 7 | The table of the milestone runner | USER-21 | Decided (Part 1) |
| 8 | A dashboard for the developer | USER-22 to USER-24 | Decided (Part 1) |

### H. The user's notes of B3, November 28, 2026

The user gave these notes on November 28, 2026, after the B3 interview (spec, design and plan of
the unison project), while its milestones ran. Their goal: the user interacts less with the AI,
with fewer iterations in the chat. The user decided them that day (Part 1). The three faults of
the same day are not here: they are rows of C1 in `completion-plan.md`.

- **USER-25: one review of the accumulated inputs, in a document for the human.** Approved on
  November 28, 2026, with changes (Part 1).
- **USER-26: approvals in the chat are enough.** Approved on November 28, 2026 (Part 1).
- **USER-27: the spec in two passes.** Approved on November 28, 2026, then replaced the same day by one approval of the spec (Part 1).
- **USER-28: a UI design step.** Approved on November 28, 2026 (Part 1).
- **USER-29: the flow starts from the next version, and the dashboard shows where the user is.**
  Approved on November 28, 2026 (Part 1).

---

### F. Source map

- Original user idea 1 -> USER-01, rank 21.
- Original user idea 4 -> USER-04, rank 20.
- Original user idea 5 -> USER-05, rank 18.
- Original user idea 6 -> USER-06, rank 17.
- Original user idea 7 -> USER-07, rank 19.
- REPORT-01 -> rank 13. REPORT-10 -> rank 14. REPORT-05 -> rank 15. REPORT-15 -> rank 16.
- The real runs of November 21, 2026 -> RUN-01 to RUN-04, no rank, approved on November 22,
  2026 (Part 1). RUN-05 is built (stage 10).
- The trial of three test writers, November 21, 2026 -> RUN-06 and RUN-07, no rank. Both are
  approved (Part 1).
- The build of the approved changes -> IMPL-01 and IMPL-02, no rank, approved on November 22,
  2026 (Part 1).
- The user's list of November 21, 2026 -> USER-12 to USER-24, no rank (section G). All of them
  are decided (Part 1).
- The user's notes of B3, November 28, 2026 -> USER-25 to USER-29, no rank (section H).
  All five are approved (Part 1).

The user decided ranks 1 to 12 on November 20, 2026, and ranks 13 to 21 on November 22, 2026
(Part 1). The user decided USER-25 to USER-29 on November 28, 2026. Part 2 holds no open idea.
