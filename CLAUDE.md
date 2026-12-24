# sherpa

## Purpose

sherpa helps a developer build software that meets the objectives below. It is delivered as the
`project-init` Claude Code skill. Run in an empty folder, the skill gives the new project its
starting files (`CLAUDE.md` and path-scoped rules, docs, README, tool configs, starting folders),
commits them, creates a GitHub repository, and pushes. Everything the skill needs is in
`skills/project-init/`.

This repository is the skill's source. Working on it is not the same as working on a project the
skill creates: `skills/project-init/assets/` holds the files new projects receive, including their
`CLAUDE.md` master (`CLAUDE_GOLDEN.md`). This file is for working on the skill itself and is never
copied into a new project.

## Names

- **sherpa**: the product, `skills/project-init/`, with the docs that describe it
  (`docs/references/sherpa-design/`, `docs/spec.md`, `docs/design.md`, `docs/plan.md`).
- **the rig**: the tools that build sherpa: the last release of sherpa, which
  `scripts/update_rig.py` sets up in `scripts/`, `.githooks/`, `.claude/` and `docs/workflow.md`
  (`design-choices.md`, points 49 and 50).

Use the two names in each reply and each text. "The workflow" or "the runner" alone is not clear:
write "the rig workflow" or "the sherpa workflow". After each run, the run review of the rig writes
the causes of its stops and faults into `docs/unapproved-ideas.md` (`docs/workflow.md`, Run review).
Read them before the next release.

## Objectives

The software a developer builds with sherpa must be:

- Written with zero lines of code by the developer: natural language is the programming language.
- Production-level: no prototype or demo software.
- High-quality: correct, readable, tested, maintainable.

`principles.md`, Aim, defines production-level and high-quality. It is in
`docs/references/sherpa-design/`, with `design-choices.md` and the page `workflow.html`.

sherpa builds the planned milestones without interrupting the developer, as fast as possible, with
no loss of quality:

- Smoother: a run has zero stops and zero interruptions (`principles.md`, Autonomy).
- Faster: a run spends less time on tests, repairs and its own checks.
- Measures: stops per run, and run time per milestone.
- Order: zero stops and quality come before time and tokens (`principles.md`, principles 5 and 6,
  and Trade-off).

## Approach

Build a Spec-Driven Development (SDD) framework for building software: approved spec, then design,
then plan, then one milestone at a time. Deterministic checks (tests, linters, type checkers, hooks)
bound the probabilistic AI generation, so a rule a tool can enforce goes into that tool's config,
not into prose.

The ideal is a framework that works with any AI coding assistant (Claude, Gemini, etc.). The
current choice is to limit it to Claude Code: the skill, the rules files, the permissions, the hooks
and the milestone runner all use Claude Code features. Do not add support for another assistant
unless asked, but keep the method itself (spec, design, plan, checks) free of Claude-specific
wording where it costs nothing.

Do not over-engineer. When the evidence for a change is thin (one case, a case from an older
runner, or no case), do not make a general rule or check for it. Repair the case, record it as an
idea, and wait for a second case.

**Generality (no over-fitting).** sherpa must work for any project, not only for the project that
gave the evidence. Do not fit sherpa to one project: a time budget, a test level or a rule that
comes from the numbers of one project alone (for example unison) waits for a case from a second
project of another type. Run the new version on other projects to get that case
(`design-choices.md`, point 48). A fault or a general practice needs no second project. Keep
the sherpa tests complete, but no test locks the numbers of one project into sherpa. Decided on
December 3, 2026.

sherpa supports Windows only (a scope limitation, decided on November 24, 2026). Do not add
support for Linux or macOS unless asked. But keep `check.py` and what it runs portable: the
workflow of the clean machine of a new project runs `check.py` on Linux.

## Where things are

- `skills/project-init/SKILL.md`: what Claude reads when the skill runs.
- `skills/project-init/scripts/`: `init_project.py` (folder, git, GitHub) and `build_instance.py`
  (builds the new project's files).
- `skills/project-init/assets/`: everything a new project receives.
- `skills/project-init/assets/docs/workflow.html`: the workflow as a diagram, for the developer.
  `assets/docs/workflow.md` owns the rules; the page shows them.
- `tests/`: the test suite. It is not installed with the skill.
- `trials/test-writers/`: the two trials of the test writers (November 21 and 23, 2026), with
  the kits, the scorer and the results. The suite does not collect it.
- `docs/references/sherpa-design/`: the reference, which says why. `principles.md` holds the aims,
  the definitions, the units and the principles: the fixed part of sherpa. `design-choices.md` holds
  how sherpa serves them, as numbered points with their sources. `workflow.html` shows the two.
  `sherpa-review-claude.md` and `sherpa-review-gemini.md` are the redesign proposals of December 6,
  2026. They are not approved, and `design-choices.md` holds what was taken from them.
- `docs/references/sent-out-v1/`: the SDD report, presentation and demo of the first workflow.
- `docs/`: the execution of the agreed design, with the files that each sherpa project has.
  `workflow.md` is the rig workflow, copied from the last release: how sherpa itself is built. `spec.md` holds the requirements,
  each with the point that it comes from. `design.md` holds the decisions, files, formats,
  interfaces and test design. `plan.md` holds the milestones that `scripts/milestones-runner.py`
  builds on the branch of the version (`version/<name>`, with the name of section 1 of `spec.md`):
  a milestone leaves it in the commit that finishes it.
  `unapproved-ideas.md` holds the open ideas and the causes from the runs. Never implement an idea
  without the user's approval.
  What is finished, decided or rejected leaves the plan and the ideas. The git history keeps it (the
  completion plan, the status table, the audit and `v2/` to `v5/` are there, up to the tag
  `v2026.12.02`).
- `scripts/`: the rig, not a part of the skill: the scripts of the last release, and
  `update_rig.py`, which copies them. Do not edit a copied file: change the skill, release it, and
  update the rig (Release, below). During a run, do not edit the repository.
- `README.md`: the full description, usage, contribution and test guide. Read it before changing
  what new projects get.

## Environment

Conda environment: `sherpa`. Use it for all testing, linting and type checks in this
repository. Do not use `base`, another project's environment, or the system Python.

Run commands in it with `conda run -n sherpa <command>`, for example
`conda run -n sherpa python -m pytest` (the suite) or
`conda run -n sherpa python skills/project-init/scripts/build_instance.py <folder> --dry-run`.
`python scripts/check.py --fast` runs the checks of the table Tools of `docs/design.md` (section
2.9): the linters, the type checks and the suite. The commit hook (`git config core.hooksPath
.githooks`) refuses staged files that have no fast pass. The tools are pinned in
`requirements-dev.txt`. At each push, `.github/workflows/suite.yml` runs the same checks on a clean
Windows machine of GitHub.

## Rules for changing the skill

- Change what new projects get by editing `skills/project-init/assets/`. For the rules, edit
  `assets/CLAUDE_GOLDEN.md` and keep its section tags.
- The built `CLAUDE.md` of a new project must stay under 200 lines, blank lines included. If the
  test fails, shorten a section or move one into a rules file. Do not raise the limit.
- The workflow, the project skills and the scripts in `assets/` are the same in every project. When
  a change comes back from a project that used them, remove that project's names first (its file
  names, ID scheme, tools) and do not bring back a check it cut. A test refuses the known ones.
- Keep `assets/docs/workflow.html` in step with the workflow. A change to a step, a gate, a
  session, a check or a permission (in `assets/docs/workflow.md`, a project skill, the runner,
  `check.py` or `settings.json`) updates the diagram and the panel of each step it touches, in the
  same commit. The page carries the SHA-256 of `assets/docs/workflow.md` in its
  `workflow-md-sha256` stamp, and a test fails when that file changes. Read the page and correct
  it first; only then write the hash that the test prints into the stamp.
- Do not edit `assets/CLAUDE_GOLDEN.md.646`. It is a reference copy that nothing reads.
- Run `python scripts/check.py --fast` before every commit. There is one exception: a commit that
  changes only files in `docs/`. For that commit, do not run the checks, and put `[skip ci]` in its
  message, so that GitHub does not run them. No test reads that folder. The hook passes it when
  the code has a fast pass. If it refuses, run the fast checks one time.

## Release

On a clean tree, in the environment `sherpa`, run `python scripts/update_rig.py --release`. First
it asks `scripts/release.py` of the rig for the proofs of the last run, for HEAD on the branch of
the version, and refuses with a list when one is missing (`--without ID` releases with no proof of
that requirement). Then it writes the date into `skills/project-init/assets/scripts/sherpa/VERSION`, runs the fast checks,
commits, tags the commit `v<date>`, moves `main` to it and pushes. Then it puts the release in
place of the rig, with the same checks. Then copy `skills/project-init/` to
`~/.claude/skills/project-init/`, so that the next new project gets the release.

## Rules for changing the docs

- When the spec and the plan disagree, the spec is right: change the plan, not the spec (decided
  on December 17, 2026).
- In `design-choices.md`, a point and a reference keep their numbers, because other texts cite
  them. Add a new point or a new reference at the end. Each point names its aims and its
  principles, and each reference has one line for each point that cites it.
- A citation says only what the source page says. Read the page before you cite it. Do not cite
  from a summary or from memory.
- `principles.md` holds no limit of a tool and no source. A limit and its source go into
  `design-choices.md`.
- In `spec.md`, a requirement and an example keep their IDs. When a point changes, change its
  requirements in the same commit, with the user's approval.

## Git

Every commit is followed by a sync: pull (`git pull --rebase`), then `git push` to `origin`. Never
leave a commit only on this machine. If the pull or the push fails, stop and report it.

## Communication rules

- Be very concise and direct.
- Use a top-down structure: big picture first, then details.
- Handle one thing at a time: one item, one question, one suggestion, etc.
- Act as a rigorous critical thinking partner: challenge my assumptions, expose weaknesses and blind spots, test my reasoning, present alternative viewpoints, and agree only when the argument is strong.
