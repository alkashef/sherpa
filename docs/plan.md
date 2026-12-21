# Plan

The milestones that build [spec.md](spec.md) by [design.md](design.md), in their order.
`scripts/milestones-runner.py` builds them. A milestone leaves this file in the commit that finishes
it, and the git history keeps it. [workflow.md](workflow.md) has the loop, the rules and the
templates. A point is a number of
[design-choices.md](references/sherpa-design/design-choices.md).

Run it on the branch `rebuild`, in a terminal:

```bash
conda activate sherpa
python scripts/milestones-runner.py
```

- One call builds all the milestones, with no `--end`, so that a fix milestone that the run adds
  is in the range.
- The decider of `workflow.md` answers each question and does the human test of M17. The user
  approved its decisions in advance (December 19, 2026). Read `.claude/logs/decisions.log` after
  the run.
- Do not edit the repository during a run.
- If the run stops, it says why. If it left changes in the tree, add `--resume` to continue them.
- A `blocked` milestone has a question in its block. `workflow.md` says how to answer it.
- You can change a model or an effort in the table before a run.

**Next milestone number: M45**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |
| **M44** Run review with no way back to the version | An error of the way back to the branch of the version does not end the run before its run review and its last line | opus | high | no | blocked |

## Milestones

### M44 — Run review with no way back to the version

- **Refs:** LEARN-001; DEC-009, DEC-126
- **Fixes:** M37
- **Owner:** `S/milestones-runner.py`
- **Tests first:** in `tests/test_run_review.py`, with the helpers of that file. Write the rule of
  Build in the comment of the test.
  - `test_learn_001_run_review_runs_when_the_root_cannot_go_back_to_the_version`: one test with
    the parameter `error`, for `ValueError` and for `OSError`.
    - The project is `make_run` with the builds `[TOTAL_BUILD, PRODUCT_BUILD]`. The session of the
      run review gets the step `UNEXPECTED_REVIEW`, as `start_with_gate_error` gives it.
    - A driver as `GATE_ERROR` runs the runner until it ends. At its first call, the gate of the
      driver writes the mark. Then it puts a function that raises `error` in the place of
      `version_name`, in each module of `sherpa` that has it, as `GATE_ERROR` does for the gate.
      Then it raises the `KeyError`. So M1 stops on its branch `milestone/M1`, no later milestone
      starts a branch, and `recover` raises `error` at the end of the run.
    - The test asserts these. The mark is there. One session of the role `run-review` started.
      The output has the text `The run ended:`. The output has the text
      `cannot go back to the branch of the version`.
    - The test does not assert that the output has no traceback: each record `stop` writes one on
      the error output. It asserts nothing on the cause list and nothing on the records of the
      run review, because the root is not on the branch of the version.
- **Old tests:** none.
- **Build:** an error of the way back to the version does not end the run before its run review.
  - The fault: `run_started` suppresses only `check.CheckError` around `recover(root)`. `recover`
    calls `version_branch`, and `repository.version_name` raises `ValueError` for a spec that
    names no version. The read of the spec can raise `OSError`. Then the runner ends with a
    traceback: the run has no run review and no last line (LEARN-001), and the comment "the
    review still runs" is wrong.
  - The rule: in `run_started`, an error `check.CheckError`, `ValueError` or `OSError` of
    `recover(root)` does not end the run. The runner says one line,
    `The root cannot go back to the branch of the version: <the error on one line>`. Then it
    starts the run review and says the last line of the run, as it does with no error. The error
    gives no record, and the count of the stops and the exit code do not change.
  - Change only `run_started` and its comment. `recover`, `enter_version` and `review` do not
    change. No step of the workflow changes, so `A/docs/workflow.md` and `A/docs/workflow.html`
    do not change.
  - Design: add one row to the table Decisions of `docs/design.md`, with the next free number and
    the Status `Proposed`. Its text is the rule above, as an addition to the decision of the
    details of M37. Its Why is the fault above, and it ends with `auto-decided for M37`.
- **Gate:** `python scripts/check.py` and `python scripts/spec_coverage.py M44` pass.
- **Blocked:** A session found a test that looks wrong (docs/workflow.md, step 5).
  - BLOCKED: tests/test_run_review.py::test_learn_001_run_review_runs_when_the_root_cannot_go_back_to_the_version | With RECOVER_ERROR, M2 builds and merges after M1 stops, so the run ends on version/v1. `recover` correctly does nothing there (DEC-009), never reads the version name, and the expected "cannot go back" line cannot appear. | Should the test keep the root on milestone/M1 at the end (for example, by stopping every milestone, as VERSION_ERROR does), or should `recover` read the version name even when HEAD is not on a milestone branch?
  - The code and the tests are kept in the milestone branch. To continue, approve one of these:
    1. Keep the test as it is: the code must pass it.
    2. Repair it in this way: <your instruction>.

## Trial projects

The last work, after the run, with the human in a chat (point 48). The runner does not do it.

**Needs the human:** the answers of two short interviews, and two approvals for each project.

1. Install the skill from the branch `rebuild` in a second profile of Claude Code
   (`CLAUDE_CONFIG_DIR`). The human signs in there one time.
2. Build two small projects of different types, for example a command-line tool in Python and a
   browser game in TypeScript. Each one has three to five milestones.
3. Record the table of measures of each run as the baseline.
4. In a copy of each project, put one fault of each kind of points 27 and 28 into the code, one at a
   time. See that the check refuses each one.
5. Repair each case that stops a run. Make a general rule only for a cause that occurs two times.
6. Merge `rebuild` into `main`, tag it with the date, and copy the skill to the folder of the user.
   Delete the files of the rebuild in `scripts/`, and put the new workflow in place of
   `docs/workflow.md`. `docs/spec.md` and `docs/design.md` stay for the life of Sherpa.

**Done when:** each run ends with 0 stops, or each stop has a repair and a second run with 0 stops.
