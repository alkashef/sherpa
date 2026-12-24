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

**Next milestone number: M58**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M46** Draft from the existing code | The shipped skills draft the spec and the design from the code of an adopted repository, and the skill and the workflow name the case | sonnet | medium | yes | stays |
| **M55** Fix the faults of `skills/project-init/scripts/project_files.py`, `skills/project-init/scripts/init_project.py` | Fix the faults of `skills/project-init/scripts/project_files.py`, `skills/project-init/scripts/init_project.py` | opus | high | no | open |
| **M56** The live table while a run works | The Build page and its live table open from the start of a run, also before the first milestone commit | sonnet | medium | no | open |
| **M57** Copy the files of a commit with two git calls | The folder of a test session and the bases of a change come from one checkout of the commit, not from one git process for each file | opus | high | no | open |

## Milestones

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
- **Stays:** The tests have problems after one repair: tests/test_assets.py::test_nfr_003_removed_parts_are_not_named: the test passes, and it fails on no mutant of the lines that it runs.

### M55 — Fix the faults of `skills/project-init/scripts/project_files.py`, `skills/project-init/scripts/init_project.py`

- **Refs:** ADOPT-002
- **Module:** `skills/project-init/scripts/project_files.py`, `skills/project-init/scripts/init_project.py`
- **Depends on:** none
- **Build:**
  - Repair this behavior fault that review found: The review of the version: ADOPT-002 | skills/project-init/scripts/project_files.py:430 | When a later rule of Sherpa with another pattern overrides one attribute of a line of `.gitattributes` and the answer is `take`, the merge removes the whole line, with its other attributes. For example, `*.ps1 eol=crlf diff=powershell` with `--take` loses `diff=powershell`, which no rule of Sherpa sets. I confirmed this in the process: the merged file has only the lines of Sherpa. | For a rule with another pattern (the `_overriding` case), keep the line in its place when the answer is `take`. The later rule of Sherpa already wins for its own attribute. Do not add the line to `taken`, and do not write it again after `AGAIN`.
  - Repair this quality fault that review found: The review of the version: correct | skills/project-init/scripts/project_files.py:490 | _missing_text` removes each line of a paragraph of Sherpa that the section of the repository already has, and adds the remainder. When one line of a wrapped paragraph is the same by chance, the added paragraph loses a line in the middle of a sentence. For example, if the repository already has `Run them all.`, the added text of Sherpa is `Write the tests first, and\nkeep each test fast.` without its end. Only blocks of code and tables come whole. | Add a paragraph block (not a list) whole when it has a missing line, as for a block of code or a table. Keep the per-line add only for the items of a list.
  - Repair this tool fault that clean found: The tests on the clean machine gave no report with a test that ran (CHK-003). environment sherpa ✓ Set up Node.js ✓ Install the tools * The tests in a random order * Upload the reports * Post Set up Node.js * Post Set up the conda environment sherpa * Post Run actions/checkout@v4 Refreshing run status every 3 seconds. Press Ctrl+C to quit. * version/v2 Clean · 51411598021 Triggered via push about 18 minutes ago JOBS * clean (ID 158856903284) ✓ Set up job ✓ Run actions/checkout@v4 ✓ Set up the conda environment sherpa ✓ Set up Node.js ✓ Install the tools ✓ The tests in a random order ✓ Upload the reports ✓ Post Set up Node.js ✓ Post Set up the conda environment sherpa * Post Run actions/checkout@v4 ✓ version/v2 Clean · 51411598021 Triggered via push about 18 minutes ago JOBS ✓ clean in 18m30s (ID 158856903284) ✓ Set up job ✓ Run actions/checkout@v4 ✓ Set up the conda environment sherpa ✓ Set up Node.js ✓ Install the tools ✓ The tests in a random ...
- **Fixes:** M45, M50

### M56 — The live table while a run works

- **Refs:** DASH-002, EX-007, DEC-185
- **Module:** `skills/project-init/assets/scripts/dashboard.py`
- **Depends on:** none
- **Build:**
  - In the stage rules, a build is in progress when the plan has a row and either a milestone
    commit exists after the last release tag, or `guard.working_runner` names a working runner
    (DEC-185). With a working runner and no milestone commit, the stage is `build`, not
    `design-review`, so the button Build is on and the live table opens.
- **Fixes:** M23

### M57 — Copy the files of a commit with two git calls

- **Refs:** TEST-001, TEST-002, EX-042, EX-043, DEC-186
- **Module:** `skills/project-init/assets/scripts/sherpa/new_tests.py`
- **Depends on:** none
- **Build:**
  - In `checkout_files`, fill a temporary index with `git read-tree <commit>`
    (`GIT_INDEX_FILE` names a file below a temporary folder), and write the chosen paths with
    `git --attr-source=<commit> checkout-index --stdin -z -f --prefix=<temporary folder>/`. Read the
    bytes of each path from that folder, then remove the folder and the index (DEC-186).
  - Keep the return value and the callers as they are: `copy_files` and the bases of
    `apply_change` get the same bytes as with DEC-077.
  - Test that a call makes at most two git calls for any number of files, that a `.cmd` file of
    `eol=crlf` gets CRLF when the `.gitattributes` of the working tree says another thing, and that
    the index and the status of the project do not change.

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
