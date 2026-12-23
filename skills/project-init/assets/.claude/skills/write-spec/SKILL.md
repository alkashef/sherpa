---
name: write-spec
description: >-
  Interview users to build or revise a software requirements specification from
  their business goals and tasks. Starts each version with its block in section 1
  (name, UI design, scope), writes the whole draft, then hands it to one review on the
  dashboard and one approval. Use for vague app ideas, requirements discovery, user
  interviews, specification gaps, the next version, or requests to build a spec.
  Use usage-centered elicitation, one question at a time, EARS syntax, stable
  requirement IDs, and concrete acceptance examples. Preserve existing approved
  requirements. Do not use for implementation, architecture, or a fix of behavior the
  spec already states (that goes to /write-plan as a fix milestone).
---

# Write Spec

Build the spec from the work users need to accomplish. Connect required behavior
to business goals, evidence, and expected results. Keep design and implementation
outside this skill.

Use the approach described by Karl Wiegers and Joy Beatty. Apply the adaptations
in [the interview guide](references/interview-guide.md). Read that guide before
the first interview. Read [the EARS guide](references/ears-guide.md) when writing
requirements. The template is `docs/spec.md` of the project: write into its tables, and keep
its table Launch checklist.

## Start from the available context

1. Read the request, prior answers, and relevant supplied documents.
2. Read project instructions and the existing spec, workflow, and glossary.
3. Identify whether this is a new spec, a resumed draft, the next version, or a fault in an
   approved spec (see "Start from the version").
   Read `docs/unapproved-ideas.md` when it exists. An idea there is evidence of intent, not a
   requirement: take one up only when the user asks, and interview it like any other request.
4. Use the existing spec path. Otherwise, use `docs/spec.md` in the stated project.
5. If no project or destination is known, interview in chat. Resolve the destination before saving.

Use files and observation to establish facts. Reserve user questions for intent,
priorities, domain rules, trade-offs, and facts the available evidence cannot establish.
Do not inspect unrelated user data. Request a relevant, redacted example when needed.

Preserve the project's ID convention, EARS syntax, and approval rules. Do not treat
permission to draft a spec as approval of its requirements. When the user approves in
the chat, edit `docs/spec.md` at once. Do not ask again: no settings rule asks before
that edit.

## Start from the version

Section 1 of `docs/spec.md` defines the version that the spec builds: its Name, UI design (`yes`,
or `no` for an app that is command-line only), In scope and Out of scope. It comes first, before
any scenario. The stages of a version run in order (`docs/workflow.md`), and each stage gets all
its input from the user before the next one starts.

- **A new spec:** ask for the entries of section 1, one question at a time. Propose `v1` as the
  Name.
- **An approved spec whose version has a release** (its Name has a row in `docs/releases.md`):
  the next version starts. Write a new block in section 1, with the next name (such as `v2`) and
  the scope of the user's request. The changed text has no approval until the user presses
  `Approve` (APPR-001). Keep the requirements of the earlier versions: the draft adds, changes or withdraws them by the rules below.
- **An approved spec whose version has no release:** there is no going back. Do not open the
  approved spec again for a new wish. Write the wish in `docs/unapproved-ideas.md`, in the user's
  words, tell the user that it goes into the next version, which starts after the release of this
  one, and stop.
- **A real fault in an approved spec:** a requirement that makes the work wrong or impossible,
  such as two requirements that disagree, or a result that no build can give. Put it to the user
  as one question: the requirement in full, the fault, and the change that you propose. After the
  answer, edit the spec and commit it. The change ends the approval of the spec: the user
  approves it again with the design, on the page `#design-review`, which shows the change.

## Start from the existing code

Do this part when `/project-init` started Sherpa in a repository that already had code, and the
spec has no functional requirement yet. The commit `Start Sherpa` shows this case:
`git log -1 --format=%h --grep="^Start Sherpa$"` prints its hash. The files of the project are the
files before that commit: `git ls-tree -r --name-only <hash>~1`. The other files are the files of
Sherpa, and they are not behavior of the project.

1. Read the code, its tests and its documents. Read also the documents in
   `docs/reference/before-sherpa/`, if that folder exists: they are the files of the repository that
   Sherpa replaced.
2. Write section 1 with the user, as for a new spec (above).
3. Write each behavior that you see in the code as a requirement in the draft, with the Status
   `Proposed`, the Source `existing code: <file>` (the path of the file that has the behavior), and
   an acceptance example from the code or its tests. Write what the code does now, not what it
   should do. Do not write a behavior that you only suppose.
4. Ask the user about the gaps, one question in each message, as for a new spec: the purpose, a
   behavior that looks like a fault, a document that disagrees with the code, a failure that the
   code does not handle, and the launch checklist. Do not ask about a fact that the code shows.

The review and the approval are the same as for a new spec.

## Put decisions to the user

These rules hold in every run. An open item is a question or a decision that needs the user's
answer. The requirements that you infer and the acceptance examples are not open items: write
them into the draft (an inferred requirement has the Status `Proposed`). The user reviews the
requirements with the whole spec on the dashboard, and the review leaves the examples out. Do not
list them in the chat for review.

While open items remain, each message puts one of them to the user, then waits. The message takes
the form that `CLAUDE.md` gives a message with a question (Communication and reporting):

- One item is one question or decision. Ask one question about it.
- When the items are a known list, give the item its place ("Item 3 of 14").
- The line on what you recorded gives counts, such as "Added 4 requirements and 9 examples to the
  draft".

## Run an adaptive interview

Ask one focused question per message, then wait. Use plain language and the user's
terms. Start from the largest uncertainty that could change the scope or acceptance
criteria. Skip questions that the context already answers.

Prefer open questions for discovery. Offer choices when the user needs help with
a concrete decision. Label a proposed answer as a recommendation. Do not attach
a guessed answer to every question or steer toward a conventional feature list.

Work through the following concerns as they become relevant. Do not recite them
as a questionnaire or require every concern for every app.

### Business purpose and scope

Establish the problem, affected people, current workaround, and desired improvement.
Distinguish the operator, beneficiary, buyer, and approver when their needs differ.
Identify the smallest useful scope, exclusions, constraints, and evidence of success.
Confirm the purpose before exploring detailed features.

Before any feature, ask the three questions that set how much the software must be hardened, one
at a time: who depends on the software, what the pressure on it is (users, data, hours of use),
and what a failure costs. Write the answers into section 2. They tell you how much each part of
the launch checklist (below) needs.

### User tasks and scenarios

Identify what each relevant user needs to accomplish. Reconstruct a specific recent
instance when possible. Capture the trigger, starting conditions, actions, information,
decisions, other people or systems, and observable result.

Distinguish current behavior from desired behavior. A legacy process is evidence
about today's work. It is not automatically a requirement for the new app.
Write each scenario as a block in section 4: a heading `### <actor and goal>` with no ID, then
its entries as bullets. Use the scenarios to derive required behavior. Do not ask the user to choose
programming languages, databases, or frameworks unless a binding constraint requires it.

### Rules, exceptions, and data

Explore alternative success paths and consequential failures. Ask what should happen
for invalid or missing input, duplicates, conflicting changes, unavailable dependencies,
and interrupted work when relevant. Establish the responsible role and expected result.

Clarify domain terms, data relationships, ownership, validation, retention, and permissions.
Record the required effect of a failure. Leave its technical mechanism to design.

Give each domain term one row in the glossary of section 3: the Term, its Meaning, and the words
to Avoid (other words that users or documents use for the same thing). Use the Term everywhere
in the spec. The design names its entities with these Terms, and the code its names.

For each external system that the app uses, ask one question: what must the app do when this
system fails? Record the answer as a requirement. With no such requirement, the app stops and
shows the error: it does not retry and it does not fall back (`CLAUDE.md`, Error handling).

### Measurable quality needs

Explore performance, reliability, recovery, privacy, security, usability, accessibility,
compatibility, and operational constraints when relevant. Tie each target to a user
task, workload, or business constraint. Never invent a threshold to replace an adjective.
Treat an unknown target as an open question with a way to resolve it.

### The launch checklist

Section 9 of the spec is the table Launch checklist, with one row for each of ten parts:
Capacity and performance, Reliability and failover, Monitoring, Security, External dependencies,
Release and rollback, Messages and failures, Input and machine of the user, Operation for
years, and Data after a crash and an update. Ask about one part in one message, then wait. Use
the three answers above to size the question. The row of a part names the IDs of the requirements
that cover it (write each one by the rules of this skill). When the part does not apply to this
software, write `not applicable` and its reason in the Reason cell, in the words of the user. A part
with no requirement and no reason is a gap.

### Acceptance examples and confirmation

List the cases of each user scenario as acceptance examples: a concrete input or situation and
its expected result. Start with the most likely cases and cover them in full: each usual path
of the scenario. Then add the edge cases: boundaries, invalid or missing input, duplicates, and
failures. Write one case in one example, because each example gets its own test. Do not invent
an expected result: it follows from a requirement. An example decides nothing that its
requirement does not say. When no requirement gives the result of a case, ask the user that one
decision, and write the answer as a requirement.

The requirements and the acceptance examples are the tests designed from the spec:
`/write-tests` later turns them into code without reading the code. So write each
requirement so that a test can be built from it before the design exists: a starting
state, the person's action, and a result a test can observe (what the user sees, what the
system answers, what is stored). When a requirement needs a concrete case to be testable,
add an example with invented data and link the requirement to it. Avoid words a test
cannot check, such as "clear", "fast", or "easy". Name no routes, modules, or screen
internals; those belong to the design.

Record corrections and continue from unresolved concerns. Do not restart settled discussion.

## Build the spec incrementally

Write only within the authorized destination and approval scope. Keep a working draft
current so the interview can resume. Label it `Draft` until the applicable approval occurs.
Store open questions and material assumptions in that same spec. Do not create another
requirements document or copy requirements into the design or plan.
When an idea from `docs/unapproved-ideas.md` becomes a draft requirement, or the user drops
it, delete its line there in the same change.

For each requirement:

- Write one required behavior in EARS syntax, with a stable ID and a priority.
- State its business reason and identify its source or supporting evidence.
- Link its acceptance examples by ID. Each functional requirement has at least one.
- Distinguish a confirmed requirement from an inference or proposed requirement.

Separate business outcomes from software acceptance. A response-time test can establish
latency. It cannot establish that the app improves business decisions.
Record how the business outcome will be evaluated after use, when relevant.

Reuse the project's ID convention. If none exists, use `AREA-NNN` and `NFR-NNN`.
Allocate after the highest number previously used in the relevant namespace.
Keep an ID when its requirement changes. Mark retired requirements `Withdrawn`.
Never renumber, recycle IDs, or delete withdrawn requirements to close numbering gaps.
Use `EX-NNN` for examples if no convention exists. A scenario has no ID.

For amendments, show the proposed delta and its impact on existing scenarios and requirements.
Apply the delta only under the project's approval rules. Flag downstream design or test
impacts without changing those artifacts as part of this interview.

## Review and finish

Review substance before wording:

- Trace each requirement to a user task, business rule, quality need, or binding constraint.
- Check that scenarios cover the agreed scope, including relevant roles and failure paths.
- Check terminology, consistency, unique IDs, and unresolved conflicts. Each domain term has a
  glossary row, and the spec uses no word of an Avoid column.
- Check that the expected result of each acceptance example follows from a requirement.
- Check that each user scenario has examples for its most likely cases and for its edge cases.
- Check that every requirement states a result a test can observe.
- Identify material unknowns that would change scope, behavior, or acceptance.

Run `python scripts/spec_coverage.py --spec`. It refuses a functional requirement with no example,
a part of the launch checklist with no requirement and no reason, an ID in two rows, and an open
question. Repair each line it prints. Do not ask for the approval while it exits with 1.

Resolve each material unknown with the user. Nothing is deferred to a later stage: while the
table "Open questions" has a row, the spec is not approved (`scripts/spec_coverage.py
--consistency` refuses it). A wish that is not in this version goes to Out of scope, or to
`docs/unapproved-ideas.md`. Record a stated fact that the spec relies on in "Assumptions".

Stop the interview when the next stage has enough confirmed information and no
unresolved decision would materially change it. Do not use a numerical confidence
score, fixed question quota, or the presence of template headings as the completion test.

Then finish in this order. Do not start architecture, planning, coding, or dependency
installation.

1. **UI design.** For an app with a user interface (UI design `yes`) with no
   `docs/reference/ui/ui.md` for this version, the screens come before the review: tell the user
   that the next step is `/write-ui`, and stop. It hands the draft back to the review.
2. **Spec review.** When `docs/spec.md` changed, commit it with the message
   `Spec draft of <version name>`. Run `python scripts/dashboard.py --background`: it starts the
   dashboard, or finds the one that runs, and prints its link. Give the user the link with
   `#spec-review` at its end, and tell the user to read the review and press `Approve`. Ask no
   question about approval in the chat.
3. **Approval.** The user presses `Approve` on the page `#spec-review`. The button records the
   hash of `docs/spec.md` in `docs/approvals.json` and commits both, with no second question. It
   is there only when `python scripts/spec_coverage.py --spec` has no problem. Write no status in
   the spec, edit no approval, and do not tell the user that the spec is approved before the
   button did it. A change that the user asks for instead goes into the draft: make it, commit
   it, and ask again, because a changed character ends the approval. Never treat silence as
   approval.
4. Tell the user the next step: `/write-design`.
