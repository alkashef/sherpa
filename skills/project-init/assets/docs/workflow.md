# Workflow

The same in every project. Project-specific rules are in `CLAUDE.md`. The page `docs/workflow.html`
shows this workflow as a diagram.

## The files

| File | What it holds | Who edits |
| --- | --- | --- |
| `docs/spec.md` | What to build: requirements with IDs, and their acceptance examples | The AI, with `/write-spec`. The human approves it |
| `docs/reference/ui/` | The screens of software with a user interface: one plain HTML file for each screen, and the index `ui.md` | The AI, with `/write-ui` |
| `docs/design.md` | How to build it: the components, the data, the interfaces, the decisions, and the tables Approved parts, Test levels and Tools | The AI, with `/write-design`. The human approves it |
| `docs/plan.md` | What is left: the milestones of the version, and no finished milestone | The AI, with `/write-plan`. The runner removes a milestone that passed |
| `docs/approvals.json` | The hash of each approved document | The dashboard, when the human presses `Approve` |
| `docs/unapproved-ideas.md` | What may come later: ideas that nobody approved, and the cause list of the runs | The human. The AI adds one line when the human asks it. The run review writes the cause list |
| `docs/releases.md` | What was released: one row for each release | `scripts/release.py` |
| `.claude/logs/run.jsonl` | What each run did: its sessions, checks, decisions, stops and faults | The runner |

Each fact is in one file. Git keeps the finished work, not the docs.

A requirement has an ID (`AREA-NNN`, or `NFR-NNN` for a non-functional one). An acceptance example
has an `EX-NNN`, and a design decision has a `DEC-NNN`. Nobody renumbers or reuses an ID.

`python scripts/dashboard.py --background` shows these facts on a local page in the browser: the
spec review, the design review, the plan, the live table of a run, the run report, the measures and
the release. The two review pages have the button `Approve`. The dashboard reads the files and git,
and writes only `dashboard.html`, which git ignores.

## The steps

`/sherpa` is the way in. It reads the state of the files and what the human asks, names the step
below that comes next, and starts the skill of that step. It runs one step, then stops. A version
goes through its steps in this order, and each step gets all its input from the human before the
next step starts.

1. **Spec:** The human runs `/write-spec`. The AI writes the version in section 1 of `docs/spec.md`:
   its name, UI design (`yes` or `no`), what is in scope and what is out of scope. Then it
   interviews the human, one question at a time, and writes the whole spec as a draft. Each
   requirement is one EARS statement that a test can check without the design. Each functional
   requirement has an acceptance example, with the most likely case first. A glossary gives each
   term one name. The AI also asks the ten parts of the launch checklist, from capacity and
   performance to the data after a crash and an update. Each answer becomes a requirement, or
   `not applicable` with a reason. `python scripts/spec_coverage.py --spec` refuses a spec with a
   problem, such as a functional requirement with no example.
2. **Screens:** For software with a user interface (UI design `yes`), `/write-ui` designs the
   screens on the draft: one plain HTML file for each screen in `docs/reference/ui/`, and the index
   `ui.md`. The requirements that a screen needs go into the draft.
3. **Spec approval:** `/write-spec` commits the draft and gives the link of the spec review on the
   dashboard. The human approves the whole spec one time, with the button `Approve`. The button
   writes the hash of the text into `docs/approvals.json` and commits it. A change to the text after
   that ends the approval.
4. **Design:** After the approval, the human runs `/write-design`. The AI asks only what it cannot
   decide. The design shows the components and their interfaces, the data model and the module
   boundaries. The table Approved parts holds each library, service, permission and device that a
   run needs, with a ceiling for each service that costs money. The table Test levels gives each
   requirement a level: `unit`, `e2e`, `ui` or `live`. The table Tools holds the command of each
   check in the language of the project, or `not applicable: <reason>` where no tool exists. The
   human confirms each `Proposed` decision as `Decided`.
   `python scripts/spec_coverage.py --consistency` refuses a design that disagrees with the spec.
5. **Plan:** `/write-plan` turns the spec and the design into milestones in `docs/plan.md` (the
   templates are below). It also writes the config of each tool of the design, the dependency files
   and the workflow of the clean machine. A milestone has a human test only when no tool can prove
   its result. The plan has no approval: the start of the run is the go. Before the run, the human
   can change a model, an effort or a milestone.
6. **Question gate:** Before the approval of the design, `/write-plan` runs
   `python scripts/milestones-runner.py --questions`. A fresh session, which wrote none of the three
   documents, lists each probable cause of a stop: an unclear requirement, a missing dependency, or
   a decision that a session must take alone. The human answers the list one time. The AI writes
   each answer into the spec or the design. A version with only fix milestones needs no gate.
7. **Design approval:** The human approves the whole design one time, with the button `Approve` on
   the design review. The page also shows each change that an answer of the gate made in the spec,
   so one approval covers the design and the answers.
8. **Run:** The human starts the run: `python scripts/milestones-runner.py`. After the start, no
   step waits for the human.
   - **Start checks:** The runner shows all the problems at one time, and the run does not start
     while one remains: an open question, a document with no approval, an ID that the documents
     disagree on, a part of the design that is not available, a change that is not committed, no
     sign-in, or no Python 3.12 or later. It also runs the fast checks on the branch of the version. A
     failure there becomes the first fix milestone of the run.
   - **Milestone:** Each milestone has its own branch, `milestone/M<n>`. Two lanes work at the same
     time. The test lane writes the tests of the milestones in the order of the plan. The build lane
     takes each milestone that has tests.
   - **Test session:** A session with the skill `/write-tests` writes the tests from the spec and
     the design, in a temporary folder that has no code. The runner gives it the requirement IDs and
     the acceptance examples, and never the build steps. The name of a test holds its ID.
   - **Test check:** The runner checks the tests before the build. Each requirement and each
     example has a test, or a human test. Each new test fails for a valid reason. A test that
     passes at once counts only when it fails on a mutant. A problem goes back to the test session
     one time. Then the runner locks the test files.
   - **Build session:** A second session writes the smallest change that passes the tests. It
     cannot change a test, a locked file or a document. A test that goes against the spec is a
     test fault: the session reports it with a `TESTFAULT` line and a test session decides one time.
   - **Gate:** The runner runs the fast checks: the static checks, all `unit` tests, and the `e2e`
     and `ui` tests that the milestone adds or changes. When they pass, the runner commits and
     merges the milestone into the branch `version/<name>`. A milestone that fails gets one more
     try in a fresh session. Then it stays in the plan with its reason.
   - **After the last milestone:** The runner builds the package and installs it in a fresh
     folder. At the same time, it runs the version checks (all tests on the package, the hidden
     scenarios, the mutation tests and the scans), the reviews (one for each milestone, one for the
     version, and one session that uses the software), and the release checks (the clean machine,
     the update and the live tests). All the faults go into one round of fixes, which uses the
     milestone loop. The round runs the checks and one review again.
9. **Run report:** The dashboard shows the report of the last run on one page: the stops, the
   milestones that stay with their reasons, the questions, the decisions, the findings that stay,
   the human tests and the results of the checks. The human answers each question, and the AI
   writes the answer into the spec or the design. The human approves that change, and the next run
   builds it. The human does each human test and presses Pass or Fail: a human test that fails
   becomes a fix milestone. The human does not repair a file by hand.
10. **Run review:** At the end of each run, after the run report, the runner starts one fresh
    session of the role `run-review`. The session gets the records of the run, each with its line
    number in `.claude/logs/run.jsonl`, and the list of cause keys. It finds each cause of a stop
    and of a block by the last review, and it writes one `CAUSE` line for each cause. It changes no
    file. A script counts the causes in the section "Causes from the runs" of
    `docs/unapproved-ideas.md`, with one line for each key, and the runner commits that file alone.
    A key that is not in the list counts as
    `other`. A line with the count 1 proposes no change. From the count 2, the line proposes one
    change: a requirement for the spec, or a check for a tool. A fault in the code is not a cause:
    a fix milestone repairs it. The run review changes no spec, no design and no plan. A review that
    fails is a record `fault` in the log, not a stop. `python scripts/milestones-runner.py
    --review-run RUN` reviews the run `RUN` only.
11. **Release:** Before the release, the human approves or rejects each change that the cause list
    proposes. The next version builds an approved change, through `/write-spec` or
    `/write-design`, and after the release that has it, the human deletes its line from the cause
    list. Then the human runs `python scripts/release.py [--without ID ...]`. The script
    refuses the release, with a list, when a proof of the last run is missing. Else it publishes
    the package that passed, merges the version into `main`, adds a row to `docs/releases.md`, tags
    the release with its date and pushes. `--without ID` releases with no proof of that
    requirement, and the row records the ID. One release ends a version.

## The start in an existing repository

The human can also start Sherpa in a git repository that has code and no Sherpa. The human starts
`/project-init` in the repository, and the steps of the first version are then the same as in a new
project, with these differences:

1. `/project-init` needs a repository with no change that is not committed. It keeps each line of
   the files of the repository and adds the parts of Sherpa. When a line disagrees with a rule of
   Sherpa, the human decides which one stays. Nothing changes before the last answer. A file that
   Sherpa must replace moves to `docs/reference/before-sherpa/`. The result is one commit,
   `Start Sherpa`.
2. `/write-spec` reads the code, its tests and its documents. It drafts each behavior that it sees as
   a requirement with the Status `Proposed`, the Source `existing code: <file>` and an example. Then
   it asks the human about the gaps.
3. `/write-design` names the files and the modules that exist. It writes the table Tools from the
   tools that the repository already uses.
4. The human approves the spec and the design, as in a new project.
5. `/write-plan` gives each milestone the tests of the existing behavior, and a build only where a
   test fails. So the first run proves what the code does now.

## The update of Sherpa

Between two versions, the human can put the last release of Sherpa into the project. The human
starts `/project-init` in the project, and the skill runs its script `update_project.py`.

1. The script refuses while the plan has a milestone, while a run works, or while a change is not
   committed.
2. It compares each file of Sherpa, and each section of `CLAUDE.md`, with the release that the
   project has. For each one that the project changed, the human decides: keep the change of the
   project, or take the part of the new release. Nothing changes before the last answer.
3. It makes the update in a separate worktree, runs the fast checks there, commits
   `Update Sherpa to <version>` and pushes. Only then the branch of the project moves to that
   commit. A step that fails stops the update, and each file stays as it was.
4. For a project of the old workflow (the releases `2026.12.02` and `2026.12.03`), it also converts
   the spec, the design and the plan into the formats of the new release. A check compares the ID
   and the text of each requirement and of each example, and a lost one stops the update. The new
   spec and design have no approval, and their launch checklist and table Tools are empty. The
   human runs `/sherpa`, which completes the two documents, and approves each one on the dashboard.

## Sessions

A session has a role, and the runner gives the role to the hook that guards its tools.

| Role | Files that it can change | Skills |
| --- | --- | --- |
| `test` | The test files | `/write-tests`, or `/write-scenarios` |
| `build` | The code, and `docs/user/`. No test file, no locked file, no other document, and no file of the rules or of Sherpa | The two skills of the plugin of the role |
| `review` | None | `/code-review-sherpa` |
| `use` | None | `/use-software` |
| `questions` | None | None |
| `run-review` | None | None |

A session does not ask a question. It chooses the most conservative option and records it. The
runner reads only these lines of its report:

```text
DECISION: <decision> | <reason> | <cost if it is wrong>
TESTFAULT: <test> | <requirement ID> | <reason from the spec>
CANNOT: <requirement ID> | <reason>
FINDING: <what it breaks> | <file:line> | <fault> | <simplest repair>
QUESTION: <question> | <document and ID> | <what can stop> | <best answer>
CAUSE | <key> | <record numbers> | <the cause in one sentence> | <the requirement that should prevent it, or none>
```

The usage limit of the AI service, or an outage, is not a try. The runner waits and starts the same
session again. After six hours, the run ends as a stop.

## Approval

The approval of the human is the button `Approve` on a review page. No skill and no session sets it.
The plan, the run and the release have no button: the start of the run and the command of the
release are the go. A milestone that stays in the plan holds its reason in its entry Stays. The
human answers it in the run report.

## Rules

- Never edit `docs/spec.md` without the approval of the human. A session of a run never changes the
  spec, the design or the plan.
- No going back: a step that the human approved does not open again for a new wish. A wish for new
  or changed behavior goes to `docs/unapproved-ideas.md`, as one line, for the next version. Only a
  real fault, which makes the work wrong or impossible, goes back to the human, as one question.
- If the spec and the design disagree, the spec is right. In a milestone, fix the design and
  record a decision (below). Outside a milestone, stop and ask.
- A decision in a milestone: choose the most conservative option and go on. When it changes the
  design, add a `DEC-NNN` (the next free number) to `docs/design.md` with the Status `Proposed`,
  and write "auto-decided in M<n>, review" in its Why. When it replaces a `Decided` decision, set
  that one to `Superseded` and change nothing else in its row: only the human makes a decision
  `Decided`. Report each decision as a `DECISION` line.
- A finding of a review is a `FINDING` line. It names the requirement, the decision or the part of
  production-level or of high-quality that the code breaks. It names the file where the fix goes. A
  review reports only a finding that it is sure of.
- A test fault is a test that goes against the spec or against a `Decided` decision, or that no
  right code can pass. An older test that fails because of a new requirement is a test fault too. A
  decision never makes a test pass against the spec.
- An idea in `docs/unapproved-ideas.md` is not a requirement and not a decision. Never design, plan,
  test or build from it. The skill that takes an idea up deletes its line.
- Never report a test as passed unless it ran. Show the failing output.
- A run calls no live external service (an AI, a paid API, a production database) and uses no real
  user data. A test uses a real local part where one exists (a database file in a temporary folder,
  a server that the test starts on 127.0.0.1), and a fake only for an external service. A `live`
  test runs only in the release checks, with a test account, under the ceiling of the design.
- Every fix, however small, is a milestone. A fault that a check, a review or the human finds goes
  through the milestone loop: a test fails while the fault is there, and then a build session
  repairs the code.
- A session does not commit, push, merge or publish. The runner commits each milestone, and it
  pushes only the branch of the version, for the check on a clean machine. Only the release changes
  `main`.
- Do not edit the project in a chat while a run works. A hook refuses the edit.

## Milestone templates

The table "Milestones at a glance" has the columns Milestone, Description, Model, Effort, Human
test and Status. Model: `haiku`, `sonnet` or `opus` (the latest model of that family), or a full
model ID such as `claude-sonnet-5-5` to stay on one version. Effort: `low`, `medium`, `high`,
`xhigh` or `max`. Human test: `yes` or `no`. Status: `open`, or `stays` when the run kept the
milestone.

```markdown
| **M<n>** <title> | <one line: what it delivers> | <model> | <effort> | <yes or no> | open |
```

A block under "Milestones":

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
