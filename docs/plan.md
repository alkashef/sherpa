# Plan — sherpa

The milestones of the version, in their order. `/write-plan` writes them, and the runner builds
them. A milestone leaves this file in the commit that finishes it, and the git history keeps it.
When the run keeps a milestone in the plan, its Status is `stays`, and its block gets the entry
Stays with the reason.

Each milestone has one row in the table and one block in this form. A milestone has a Human test
only if no tool can prove the result. Only a fix milestone has Fixes, and only the runner writes
Stays.

```markdown
### M<n> — <title>

- **Refs:** <requirement IDs, EX-NNN and DEC-NNN>
- **Module:** <the module that owns the change>
- **Depends on:** <requirement IDs, or none>
- **Build:** <the steps>
- **Human test:** <the steps and the expected result>
- **Fixes:** <M-numbers>
- **Stays:** <the reason>
```

**Next milestone number: M50**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M45** Start in an existing repository | `/project-init` in a repository with code merges the files of Sherpa, keeps each line, and asks about each conflict before a change | opus | high | no | open |
| **M46** Draft from the existing code | The shipped skills draft the spec and the design from the code of an adopted repository, and the skill and the workflow name the case | sonnet | medium | yes | open |
| **M47** The release of a project, and the refusal | `update_project.py` finds the release of a project from `releases.json`, and refuses while a milestone is open or a run works | sonnet | high | no | open |
| **M48** The update of the files | The update asks about each changed file, works in a worktree, and changes the project only after its checks pass | opus | high | no | open |
| **M49** The conversion of the old workflow | The update converts the spec, the design and the plan of the old workflow and keeps each requirement, and the skill and the workflow name the update | opus | high | no | open |

## Milestones

### M45 — Start in an existing repository

- **Refs:** ADOPT-002, ADOPT-003, EX-088, EX-089, DEC-170, DEC-171, DEC-172, DEC-173
- **Module:** `skills/project-init/scripts/project_files.py`, `skills/project-init/scripts/init_project.py`
- **Depends on:** none
- **Build:**
  - Add `project_files.py` with `project_state`, `Conflict`, `Merge`, `merge_files`, `apply_merge`
    and `sections` (section 4 of the design): the kinds of DEC-171, and the line form and the
    answers of DEC-172.
  - In `init_project.py`, take the case of the folder from `project_state` (DEC-170). In the case
    `existing`: refuse a tree with a change, write the files with the merge, print each open
    conflict and end with exit code 3 with no change, take the answers `--keep` and `--take`, make
    the commit `Start Sherpa` on the current branch, turn on the hook, and push or make the
    repository (DEC-173). In the case `sherpa`: end with exit code 2 and the command of
    `update_project.py`. The case `empty` stays as in v1.

### M46 — Draft from the existing code

- **Refs:** ADOPT-001, EX-087, DEC-174, DEC-182, DEC-183
- **Module:** `skills/project-init/assets/.claude/skills/`, `skills/project-init/SKILL.md`, `skills/project-init/assets/docs/workflow.md`
- **Depends on:** ADOPT-002, ADOPT-003
- **Build:**
  - Add the part "Start from the existing code" to the shipped `/write-spec` and `/write-design`,
    and the tests of the existing behavior to `/write-plan` (DEC-174).
  - In `skills/project-init/SKILL.md`, give the steps of the case `existing`: read the
    `CLAUDE.md` and the `README.md` of the repository against the rules of Sherpa, ask about each
    line that disagrees and each `CONFLICT` line, one in each message, then run the script with the
    answers (DEC-172). Change its description: the skill is also for an existing repository.
  - Add the start in an existing repository to `A/docs/workflow.md`, and to its page
    `A/docs/workflow.html` in the same change, with the new hash in its stamp (DEC-182).
- **Human test:**
  1. Make a new folder with a git repository and one commit of `add.py`, a script that prints the
     sum of its two arguments.
  2. Copy `skills/project-init/` of the branch `version/v2` to `~/.claude/skills/project-init/`
     of a second profile of Claude Code, and run `/project-init` in that folder. Answer each
     question.
  3. Expected: one commit `Start Sherpa`, and `add.py` has not changed.
  4. In a new session, run `/sherpa`, and answer the questions of `/write-spec`.
  5. Expected: the draft spec has a requirement for the sum of two numbers with the Source
     `existing code: add.py` (EX-087).
  6. Approve the spec, and run `/sherpa` again for `/write-design`.
  7. Expected: the draft design names `add.py`.

### M47 — The release of a project, and the refusal

- **Refs:** SUPD-001, EX-090, DEC-175, DEC-176, DEC-177
- **Module:** `skills/project-init/scripts/update_project.py`, `skills/project-init/scripts/releases.json`
- **Depends on:** none
- **Build:**
  - Add `text_hash` and `release_hashes` to `project_files.py` (DEC-175).
  - Write `releases.json` with the rows of the tags `v2026.12.02`, `v2026.12.03` and
    `v2026.12.22`, from `release_hashes` of the `assets/` of each tag. Read each tag with
    `git show` or `git archive` into a temporary folder, because the guard refuses a git command
    that changes something (DEC-175).
  - Add `update_project.py` with its command line, `project_release` (DEC-176) and `refusals`
    (DEC-177). A refusal prints the milestones or the process, changes no file, and ends with exit
    code 1. It imports the package `sherpa` of `A/scripts` (DEC-182).

### M48 — The update of the files

- **Refs:** SUPD-002, SUPD-003, SUPD-004, EX-091, EX-092, EX-093, DEC-178, DEC-179, DEC-180
- **Module:** `skills/project-init/scripts/update_project.py`
- **Depends on:** SUPD-001
- **Build:**
  - Add `changed_files`, and the `ASK` lines with exit code 3 and no change (DEC-172, DEC-178).
  - Add `update`: the worktree in a new temporary folder outside the project, the files and the
    sections of `CLAUDE.md` of DEC-178, the fast checks when the design has a table Tools with a
    row, the commit `Update Sherpa to <version>`, the push, and `git merge --ff-only` (DEC-179,
    DEC-180). A failure removes the worktree and prints `Stopped: <step>: <cause>`.
  - Before a new update, remove each worktree whose folder name starts with `sherpa-update-`,
    and no other one (DEC-179).
  - Give `update` the keyword parameter `assets` of section 4 of the design.

### M49 — The conversion of the old workflow

- **Refs:** SUPD-005, EX-094, DEC-181, DEC-182
- **Module:** `skills/project-init/scripts/convert_docs.py`, `skills/project-init/scripts/update_project.py`
- **Depends on:** SUPD-003
- **Build:**
  - Add `convert_docs.py` with `convert_spec`, `convert_design`, `convert_plan` and
    `lost_requirements` (DEC-181).
  - In `update`, convert the three documents of a project of a release of `OLD_WORKFLOW` in the
    worktree, and stop the update when `lost_requirements` gives an ID.
  - In `skills/project-init/SKILL.md`, give the steps of the case `sherpa`: run
    `update_project.py`, ask about each `ASK` line, one in each message, run it again with the
    answers, and then name `/sherpa` for the approval of the converted spec and design.
  - Add the update of Sherpa to `A/docs/workflow.md`, and to its page `A/docs/workflow.html` in the
    same change, with the new hash in its stamp (DEC-182).

## Trial projects

The user tests the released sherpa in a real project later, and points Claude to it (December 22,
2026). The runner does not do this work. Each stop and each fault of that run is a cause in
`unapproved-ideas.md`. The method of a trial (point 48):

1. Install the skill of the release in a second profile of Claude Code (`CLAUDE_CONFIG_DIR`). The
   human signs in there one time.
2. Build two small projects of different types, for example a command-line tool in Python and a
   browser game in TypeScript. Each one has three to five milestones.
3. Record the table of measures of each run as the baseline.
4. In a copy of each project, put one fault of each kind of points 27 and 28 into the code, one at a
   time. See that the check refuses each one.
5. Repair each case that stops a run. Make a general rule only for a cause that occurs two times.

**Done when:** each run ends with 0 stops, or each stop has a repair and a second run with 0 stops.
