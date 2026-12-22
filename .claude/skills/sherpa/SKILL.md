---
name: sherpa
description: The way into spec-driven development (SDD) in this repo. Reads the state of docs/spec.md, docs/design.md, docs/plan.md and docs/unapproved-ideas.md and what the user asks, names the step of docs/workflow.md that comes next, and starts that one skill (/write-spec, /write-ui, /write-design, /write-plan, or a milestone with /write-tests). Use when the user asks for a new feature, a change, a fix of any size, the next step, to build or run milestones, to note or take up an idea, or where the project stands, even if they do not name a skill. Runs one step, then stops.
---

# Sherpa

Route the request to one step of the loop in `docs/workflow.md`, start that step's skill, and stop.
Hold no rule of your own: `docs/workflow.md` and `CLAUDE.md` own the rules. Never pass an approval
gate for the user.

## 1. Read the state

Read the files, not memory:

- **Version:** section 1 of `docs/spec.md` (Name, UI design, In scope, Out of scope), and whether
  its Name has a row in `docs/releases.md`.
- **Spec file:** whether `docs/spec.md` has an approval (`is_approved`: the hash in
  `docs/approvals.json`), its table "Open questions" (section 8), and whether
  `docs/reference/ui/ui.md` exists.
- **Design file:** the Status of each decision in `docs/design.md` (`Decided`, `Proposed` or
  `Superseded`), and its table "Open design questions". The design is approved when
  `is_approved(root, "design")` is true (the hash in `docs/approvals.json`). Compare the date of the last commit of each file
  (`git log -1 --format=%cs -- docs/spec.md`, then the same for `docs/design.md`). A spec commit
  newer than the last design commit means the design may be stale.
- **Plan file:** the rows of "Milestones at a glance" in `docs/plan.md`, and the Status of each
  (`open`, `blocked`, `approved`).
- **Ideas:** the lines under "Ideas" in `docs/unapproved-ideas.md`. They are not requirements.
- **Git:** `git status --short`, whether the branch is ahead of its remote, whether a branch
  `milestone/M<n>` exists (`git branch --list "milestone/*"`): a milestone that did not finish, and
  whether a milestone commit follows the last release tag (`git describe --tags --abbrev=0`).

Run `python scripts/dashboard.py --background` too. It starts the dashboard, or finds the one that
runs, and prints its link.

If a state is unclear (for example, you cannot tell whether the design covers the newest spec), ask
the user that one question before you route.

## 2. Sort the request

| The user asks for | Step | Skill |
| --- | --- | --- |
| New or changed behavior, or the next version | Spec (see 3 for an approved version) | `/write-spec` |
| A real fault in the spec: it is wrong or silent, so the work is wrong or impossible | Spec: one question | `/write-spec` |
| The screens of an app with a user interface, on a draft spec | Screens | `/write-ui` |
| A change of architecture, data, interfaces, settings or libraries, with no change of behavior | Design | `/write-design` |
| Milestones for an approved spec and design | Plan | `/write-plan` |
| A fix of any size, of behavior the spec already states | Plan: one fix milestone | `/write-plan` |
| The causes of a stop, before the design approval | Question gate | `/write-plan` |
| To build, run or go on with the milestones | Run | see 4 below |
| What the last run did | Run report | see 4 below |
| A release | Release | see 4 below |
| To note an idea for later | none | add one line to `docs/unapproved-ideas.md` |
| To take up an idea from `docs/unapproved-ideas.md` | the row above that fits the idea | that row's skill |
| Where the project stands, or what is next | none | the status report of 3 below |

When the request does not say which row it is, ask one question. Quote the user's words.

To note an idea, write it in the user's words as `- <YYYY-MM-DD>: <the idea>`, and do nothing else
with it. To take one up, sort it like any other request; the skill that takes it deletes its line.
Never build, plan or design from an idea that did not pass its step's approval.

## 3. Check the order, then route

The steps of a version run in order (`docs/workflow.md`). The first row whose condition is true is
the step of the user, and its skill comes next. The spec has an approval when
`is_approved(root, "spec")` is true. An answer of the question gate can change its text after that.
The spec then keeps its earlier approval (its row in `docs/approvals.json`), and the approval of
the design approves the two texts.

1. **Spec:** section 1 has no Name, or a Name with a release: `/write-spec` writes the next
   version. Also an open question or no functional requirement, while the spec has no approval:
   `/write-spec`.
2. **Screens:** the spec has no approval, UI design `yes`, and no `docs/reference/ui/ui.md`:
   `/write-ui`.
3. **Spec approval:** the spec has no approval (`is_approved(root, "spec")` is false, and
   `docs/approvals.json` has no earlier row for it): `/write-spec`. It gives the link of the spec
   review. The human presses `Approve` there.
4. **Design:** an open question in the design, or a stale design (its text is older than the
   approved spec), while `is_approved(root, "spec")` is true and `is_approved(root, "design")` is
   false: `/write-design`. A spec that the gate changed has its earlier row in
   `docs/approvals.json`: it counts as approved here, so this row does not send the human back to 3.
5. **Plan:** no milestone row, and no milestone commit since the last release tag, while the
   design is complete (no open question, no stale text): `/write-plan`.
6. **Question gate:** milestone rows, none of them `blocked`, and `git status --short docs/` lists
   a change of `docs/plan.md`: the gate did not end, because `/write-plan` commits the plan only
   after the answers. With a `blocked` row, the change is most likely the approval of the user:
   row 8 comes first. A change of only `docs/spec.md` or `docs/design.md` is a plain edit: row 8
   names it.
   `/write-plan` runs
   `python scripts/milestones-runner.py --questions`, shows all the questions to the human at one
   time, and writes each answer into the spec or the design.
7. **Design approval:** a `Proposed` decision, and no milestone row, or milestone rows that no run
   started (no milestone commit since the last release tag), while the spec has an approval,
   `is_approved(root, "design")` is false and nothing is open (no open question, no stale
   text, and no gate that did not end): `/write-design`. A spec with only an earlier row in
   `docs/approvals.json` has an approval here. It gives the link of the design
   review. The human presses `Approve` there. A `Proposed` decision that a milestone adds does not
   stop the build: the Build page of the dashboard lists it, and this stage comes back after the
   last milestone, before the release.
8. **Run:** milestone rows. A `blocked` milestone comes before every other milestone: show its
   **Blocked** entry, and ask the user to approve or change it (`docs/workflow.md`, Approval). Do
   not edit its entries. Uncommitted changes to `docs/` come before a run: name them, and ask the
   user to commit them. Then give the command of 4, `python scripts/milestones-runner.py`.
9. **Run report:** the run ended, with milestone commits since the last release tag, and a human
   test needs a human, or the user asks what the run did. The dashboard marks the same stage and
   shows the report on its page `Run report`. Read the questions of the run
   (`.claude/logs/run.jsonl`: the records `fault` that stay), and write each answer of the user into
   the spec or the design. Then send the user to the approval of that document, in row 3 or 7.
   Tell the user the stops, the milestones that stay with their reasons, the decisions and the
   human tests. A human test answers Pass or Fail with the buttons of that page. Then see 4.
10. **Release:** no milestone row, and milestone commits since the last release tag. First show
    each line of "Causes from the runs" in `docs/unapproved-ideas.md` that proposes a change (the
    run review writes it, and the runner commits it), and ask the user to approve or reject each
    change (`docs/workflow.md`, Release). Then see 4. The command is `scripts/release.py`.

If the request skips a step (for example, "build X" when X is not in the spec), say which step
comes first and why, and route there.

No going back: a step that the user approved does not open again for a new wish.
After an approval, a new wish becomes one line of `docs/unapproved-ideas.md`.
A new wish does not change or open the spec or the design.
While `is_approved(root, "spec")` is true and its version has no release, a request for new or
changed behavior is an idea for the next version: note it (section 2), tell the user that the next
version starts after the release, and stop.
Only a fix of a behavior that the spec states goes to the plan, as one milestone.
Only a real fault of the spec goes back to an approved step, as one question.

Before you start the skill, tell the user in two lines: the step you found, with the link of the
dashboard, and the skill you start. For a status request, give only those lines, the number of
unapproved ideas, and the next command.

## 4. Execute

- **Default:** give the runner command for the open rows: `python scripts/milestones-runner.py`.
  The user runs it in a terminal; it handles retries, timeouts and logs. A milestone is not built
  in a chat: its test session (`/write-tests`), its build session and its review session
  (`/code-review-sherpa`) each run alone, with the runner.
- **When the user asks for a release:** give the command
  `python scripts/release.py [--without ID ...]`. The user runs it in a terminal. It refuses the
  release, with a list, when a proof of the last run is missing. `--without ID` releases with no
  proof of that requirement, and the row of the release records the ID.

## 5. Stop

Run one skill, then stop. When it ends, tell the user the next step in one line, for example
"Next: approve the design, then run `/sherpa` again." Never start the next step yourself.
