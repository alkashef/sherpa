# Workflow of the rig

The rig is the set of tools that builds Sherpa: this file and `scripts/`. It is the older workflow,
and it builds Sherpa until Sherpa can build itself (design choices, point 49). The rules of
`CLAUDE.md` also apply. The workflow of Sherpa, which a new project gets, is a different file:
`skills/project-init/assets/docs/workflow.md`.

## The files

| File | Role | Who changes it |
| --- | --- | --- |
| [references/sherpa-design/](references/sherpa-design/) | The agreed design of Sherpa and its reasons: `principles.md`, `design-choices.md` and the page `workflow.html`. The two files `sherpa-review-*.md` are proposals, not approved | The user decides. The AI changes it in a chat, with the approval of the user |
| [spec.md](spec.md) | What Sherpa must do: requirements with IDs, and their examples | The same |
| [design.md](design.md) | How to build it: decisions, files, formats, interfaces, test design | The AI. Only the user makes a decision `Decided` |
| [plan.md](plan.md) | What is left: only the milestones that are not built | The AI. The user adds approvals |
| [unapproved-ideas.md](unapproved-ideas.md) | Ideas that nobody approved | The user, and the AI when the user asks |

- Each fact is in one file. The git history keeps what is finished.
- If two files disagree, the reference is right, then the spec, then the design, then the plan.
- A requirement has the ID `AREA-NNN` or `NFR-NNN`, an example `EX-NNN`, and a decision `DEC-NNN`.
  An ID never changes, and no other item gets it later.

## The loop of a milestone

The runner does these steps for each row of the plan, in order. Each session is a new one.

1. **Branch:** the runner makes `milestone/M<n>` from the branch where the run started.
2. **Test session:** it writes the tests of the block in a folder that has no code. The name of each
   test starts with the ID of its requirement.
3. **Check of the tests:** each new test fails for a valid reason, and each older test passes. A
   problem goes back one time.
4. **Build session:** it makes the tests pass and changes no file in `tests/`. It deletes the row
   and the block from the plan and commits. A test that goes against the spec is a `TESTFAULT`, and
   a test session decides on it.
5. **Check of the build:** the tests, the spec and the decisions of the user did not change, and
   `python scripts/spec_coverage.py M<n>` finds each test.
6. **Review session:** it reads the diff and changes nothing. A repair session repairs the findings,
   and a last review reads the result.
7. **Merge:** the runner merges with `--ff-only`, pushes and deletes the branch.
8. **Human test:** only when the row says `yes`. A session of the decider (below) does the steps.
   A failure becomes a fix milestone that runs next.

## When a milestone is blocked

A session stops its milestone only for one of these reasons:

- It needs a new or changed requirement.
- It needs an action that `scripts/run-settings.json` refuses.
- It needs a library or a service that the design does not name.
- It finds real user data, or a secret in a committed file.

A test fault that a test session does not repair also stops it, and so does a serious finding of the
last review. The runner keeps the work in the branch and writes the question into the block.

**The decider (December 19, 2026).** The user approved its decisions in advance, so that a run has
zero stops. The decider is a session of a stronger model (`DECIDER_MODEL` in the runner). It reads
the question, the spec, the design and the work of the branch. Then it writes the Approval entry
and sets the Status to `approved`. It changes only `docs/plan.md`, `docs/spec.md`,
`docs/design.md` and `docs/unapproved-ideas.md`. The runner checks the change, commits it, pushes
it and continues. `.claude/logs/decisions.log` lists each decision.

- After one round of repair, the decider merges the milestone as it is. Each real fault that is
  left becomes a fix milestone below it.
- When a milestone fails after its retries, it runs again from its work, two times. The last time,
  it uses the model of the decider.
- The run stops only at a limit: four Approval entries in one block, two fix milestones for human
  tests, or a decider that fails two times. `--no-auto-decide` turns the decider off.

When the run stops at a blocked milestone:

1. Read the entry **Blocked** in `docs/plan.md`.
2. Write the entry `- **Approval:** <the decision>` below it, and set the Status to `approved`.
   Claude can do this in a chat. For a block by the last review, an Approval that starts with `1.`
   merges the milestone as it is, and no session runs.
3. Commit, push and start the runner again. It continues from the work of the branch.

For all other things, a session decides. It takes the most careful option, adds a `DEC-NNN` with the
status `Proposed`, and reports a `DECISION:` line. The user reads these lines after the run.

## The run

```bash
conda activate sherpa
python scripts/milestones-runner.py [--start N] [--end N] [--resume] [--retries N] [--no-auto-decide]
```

- The run works on the branch where it starts, and it pushes that branch. Use the branch `rebuild`.
- Before the first session, the runner looks for problems: the environment, a clean tree, the commit
  hook (`git config core.hooksPath .githooks`), documents that disagree, and the checks on the
  branch.
- At the usage limit, the run waits up to 24 hours and continues. The wait is not a try.
- A push that fails runs again after a wait, five times.
- Do not edit the repository during a run. Connect the charger and keep the lid open.
- The logs and the times are in `.claude/logs/`.
- No session calls a paid service, uses real user data, pushes or installs a package.

## After a run

Each run of the rig is a trial of Sherpa (design choices, point 50). When the runner stops:

1. Read the log of the run in `.claude/logs/` and each entry **Blocked** in `docs/plan.md`.
2. For each stop and each fault, add one line to the section "Causes from the rig" of
   `docs/unapproved-ideas.md`. Give the date, the milestone, the cause and the part of Sherpa that
   prevents it, or "none".
3. If the same cause is there two times, and no part of Sherpa prevents it, propose a change to
   Sherpa to the user.
4. Do not record a fault that is only in the code of the rig, for example a crash of the runner.
   Repair it in `scripts/`.

These steps are manual until the rig is a released Sherpa with the run review (design choices,
point 51, and M37). Then the run review does steps 1 to 3, and the user approves its lines at the
release. Before the first run review, give each line of "Causes from the rig" a cause key and a
count in the form of DEC-125, and rename the section "Causes from the runs".

## Release of Sherpa

1. Write the date (`YYYY.MM.DD`) into `skills/project-init/assets/scripts/sherpa/VERSION`.
2. Commit, tag the commit `v<date>`, and push the commit and the tag.
3. Give the user the lines of the cause list that propose a change, with the go of the release.
   Each change that the user approves goes into the reference and the spec of the next version.
4. The switch (design choices, points 49 and 51): the released Sherpa becomes the rig. Set up this
   repository to use its runner (step 6 of "Trial projects" in `docs/plan.md`). Then its run review
   reviews the last run of the old rig, and a trial run builds the next milestone with it. If the
   trial fails, the old rig builds that milestone from the tag, and each fault of the trial is a
   cause.

## Templates

A row of the table Milestones at a glance, then its block:

```markdown
| **M<n>** <title> | <what it delivers> | <haiku, sonnet or opus> | <effort> | <yes or no> | open |

### M<n> — <title>

- **Refs:** <requirement IDs>; <DEC-NNN>
- **Owner:** <the files that own the change>
- **Tests first:** <the file, then each test by its exact name>
- **Old tests:** <the older tests that leave or change, or none>
- **Build:** <the steps>
- **Gate:** <the checks that pass>
- **Human test:** <only when the row says yes: the steps and the expected result>
```

- The effort is `low`, `medium`, `high`, `xhigh` or `max`.
- The status is `open`, `blocked` or `approved`.
- A fix is a milestone too, with a test that fails while the fault is there.
