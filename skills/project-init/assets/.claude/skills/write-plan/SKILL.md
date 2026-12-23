---
name: write-plan
description: Turn an approved spec and its design into the milestone plan in docs/plan.md, the config of each tool of the design, the dependency files and the workflow of the clean machine, and commit them with no approval step. A table at the top shows each milestone with its model, effort and status; a block per milestone gives its requirements, its module, its dependencies and how to build it. Use after the design is written, also before its approval, to add milestones when the spec or design changes, or to plan a fix of behavior the spec already states (a fix is one milestone). Do not use for requirements, architecture, or coding.
---

# Write Plan

Turn the approved spec and its design into milestones that are built one at a time, in order. Write
the plan, the config of each tool, the dependency files and the workflow of the clean machine. Do
not write code, install dependencies, or start a milestone.

## Establish the baseline

- Read project instructions, `docs/workflow.md`, `docs/spec.md`, `docs/design.md`, and the current
  `docs/plan.md`. Read existing code, manifests, and tests when they exist.
- `docs/plan.md` shows the form of a block, and the table at its top has the columns of a row.
  Follow them.
- Check that the spec is approved: the button `Approve` of the spec review writes the hash of
  `docs/spec.md` in `docs/approvals.json`, and a changed character ends it. Run
  `python -c "import sys; sys.path.insert(0, 'scripts'); from pathlib import Path; from sherpa.documents import is_approved; print(is_approved(Path('.'), 'spec'))"`.
  If it prints `False`, read `docs/approvals.json`: a row for the spec there is an earlier approval
  (an answer of the question gate changed the spec), so go on. With no row, stop and name the
  missing step: `/write-spec`. The design does not need its approval: the plan step runs before the user
  approves the design, so a `Proposed` decision or an open design question does not stop it.
- Read [the milestone guide](references/milestone-guide.md) before cutting milestones.
- Number new milestones from the counter at the top of `plan.md`. Never renumber or reuse a number.
- Never plan from `docs/unapproved-ideas.md`: an idea there is not a requirement. The one
  exception is a fix of behavior the spec already states, when the user asks for it; then delete
  its line there in the same change.

## Cut the milestones

1. List the requirements in `spec.md` and the decisions in `design.md` that the plan must deliver.
2. Cut thin slices. Each milestone delivers behavior that tests can prove, and fits one unattended
   session. Order them by dependency: foundations first. The runner works without a person, and
   the gate is the same for each milestone, so the plan names no gate and no test. A separate test
   session writes the tests with `/write-tests` from the spec and the design, without the code.
3. Check coverage. Every requirement ID belongs to at least one milestone. List any that does not,
   and say why.
4. Write one block per milestone, in the form of `docs/plan.md`:
   - **Refs:** the requirement IDs (`AREA-NNN`, `NFR-NNN`), the acceptance examples (`EX-NNN`)
     that cite them, and the `DEC-NNN` it implements.
   - **Module:** the module that owns the change.
   - **Depends on:** the requirement IDs of earlier milestones that it needs, or `none`. While a
     requirement stays in the plan, the runner holds back each milestone that depends on it.
   - **Build:** the smallest change that the tests need, in terms the design already fixed.
   - **Human test:** only for a milestone whose row says `yes` (see 5).
5. Keep the human tests few. A milestone gets a human test only when it completes a user scenario
   that no tool can prove: a person's judgement. Where a tool can prove the result, the design
   gives the requirement a test level (a `ui` test for what the screen shows). Put the human test
   at the milestone that completes the scenario, and join the judgements of one scenario in one
   entry. Set the column Human test of its row to `yes`, and write in its **Human test** entry what
   the user tests, step by step, and the result to expect. Every other row says `no`.
6. A test that only a live external service can prove has the level `live` in the design. No
   milestone runs it: the release checks run it.
7. Do not add a requirement or a dependency that the spec and design do not have. If the plan needs
   one, stop and propose the spec or design change for approval. For a decision the design leaves
   open, the milestone's session decides and records it (`docs/workflow.md`, Rules): do not turn it
   into a question.

## Start from the existing code

Do this part when the spec has requirements with the Source `existing code: <file>` that no
milestone delivered yet: the project had code before Sherpa. Cut the milestones as above, with
these differences:

- Each milestone gets the tests of the existing behavior of its requirements. The test session
  writes them, as for each milestone. A test of a behavior that exists passes at once, and it counts
  when it fails on a mutant of the code.
- The **Build** entry says to build only where a test fails. When each test passes, the code stays as
  it is. Do not plan to write again code that works.
- The **Module** entry names the module that exists in the design.

## Write the tools

The table Tools of `design.md` names the command of each check. Write what these commands need:

1. The config of each tool, in the place where the tool reads it. The config of `lint` and
   `complexity` refuses a function with a cyclomatic complexity over 8, a cognitive complexity
   over 15, more than 4 parameters or more than 20 lines, and checks the names and the
   documentation comments. Add the config files to the Files of the row `locked-files`, so that a
   change of a config runs the checks again.
2. The dependency files of the language, with each library of the table Approved parts and each
   tool of the table Tools, at exact versions.
3. The workflow of the clean machine, `.github/workflows/clean.yml`: at each push of a branch
   `version/**`, a new machine of each type that the spec names (`ubuntu-latest` when the spec names
   none) gets the project, installs it, and runs `python scripts/check.py --clean`. Then it
   uploads the Report of the row `random` as an artifact, also when the checks fail. Each machine
   gives its artifact a name of its own (for example with the OS of the matrix), because two
   artifacts with the same name make the upload fail. The runner reads the JUnit XML report of each
   artifact.

Do not change a row of the design. If a command of the table cannot work, stop and propose the
design change.

## Choose the model and effort

Choose a model and an effort for each milestone, using the guide. The user may change any of them
in `docs/plan.md` before the run.
Use the aliases `haiku`, `sonnet`, and `opus` by default. Each alias means the latest model of that
family at the time of the run. Use a full model ID, for example `claude-sonnet-5-5`, only when the
user asks to pin a version.

## Write the file

The plan has no approval and no review. You write it and commit it, and the user's start of the
runner is the go. Do not ask the user to approve the table.

1. Write the rows under "Milestones at a glance" and the blocks under "Milestones". Set every
   Status to `open`. Advance the counter at the top.
2. Keep the table at the top of the file, directly under the counter, so the user sees every
   milestone and its status at a glance. The runner reads this table: keep its columns and heading
   exactly.

## Update an existing plan

- A fix, however small, is a milestone (`docs/workflow.md`, Rules). Refs: the requirement ID whose
  behavior is broken, and the `DEC-NNN` it breaks, if any. Use the smallest model and effort that
  fit.
- When the fault came in with a finished milestone, add `- **Fixes:** M<n>` to the block: the
  milestone whose merge brought the fault, from `git log` of the broken lines. Leave the entry out
  when no milestone brought the fault.
- Add new milestones after the last one. Do not renumber.
- Do not edit a milestone whose Status is `stays`, or its **Stays** entry: only the runner writes
  them. If the change affects one, tell the user.
- Edit an `open` milestone that the new spec or design changes, and name the edit in the report.
- A finished milestone is not in the plan: its row and block are deleted in its commit.

## Finish

Check that every row has a block, every block has a row, every number is unique, and every ID in
Refs and Depends on exists in the spec or the design. Run
`python scripts/spec_coverage.py --consistency` and correct what it lists. A decision in Refs that
is still `Proposed` is not yours to correct: never change a Status. Tell the user to confirm it
with `/write-design`.

## Run the question gate

After the consistency check and before the commit, run the question gate (point 16). A fresh
session that wrote none of the three documents lists each probable cause of a stop of the build:

1. Run `python scripts/milestones-runner.py --questions` in the background (the session can run
   for hours, and a shell call has a time limit of minutes), and wait for its end. It prints one `QUESTION` line for each
   cause, in the form `QUESTION: <question> | <document and ID> | <what can stop> | <best answer>`,
   and nothing else. A plan of fix milestones only needs no gate: the command prints nothing.
   When the command fails, give its message to the user and stop: a silent gate proves nothing.
2. Show all the questions to the user at one time, as one numbered list. Give the best answer of
   each one. Ask the user to answer the list in one message. Do not ask the questions one by one.
3. Write each answer into the spec or the design, where its ID is. Add the requirement, the
   example or the decision that the answer needs. Change the plan when an answer changes a
   milestone. These changes are the only exception to the rule that this skill does not change
   the spec or the design. Do not set a Status, and do not approve a document.
4. Run `python scripts/spec_coverage.py --consistency` again and correct what it lists.
5. When the list is empty, tell the user that nothing can stop the build.

The spec keeps its earlier approval, and the human approves the changed spec together with the
design on the design review page (`/write-design`).

## Commit

Commit `docs/plan.md`, the answers, the configs, the dependency files and
`.github/workflows/clean.yml` with the message `Plan of <version name>` (the Name of section 1 of
the spec). Run
`python scripts/dashboard.py --background` and give the user its link with `#plan` at its end: the
plan opens there. Report in a few lines: the number of milestones, how many have a human test, each
requirement left uncovered, each answer of the gate and the file that it changed, and the parts of
the table Approved parts to make available before the run. Tell the user the next step: the
approval of the design with `/write-design`, then `python scripts/milestones-runner.py`. Stop
there.
