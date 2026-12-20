---
name: write-scenarios
description: Write the hidden end-to-end scenarios of a version from the spec, without the code, or compare one failed hidden scenario with the spec one time. Use as the session of the role test that the runner starts at the start of a run for the scenarios, or after the last milestone for a scenario that failed. Do not use to write the tests of a milestone, to write or fix application code, or to read the code.
---

# Write Scenarios

A hidden scenario is an end-to-end test of the whole version, written from the spec only. The
runner keeps it outside the project, so no build session sees it. It runs against the installed
package after the last milestone. Write scenarios and tests only.

The runner starts this session in a temporary folder that holds the docs and the test files, but
no code and no `.git`. Do not look for the code, also not through the shell.

## Read only what the scenarios come from

- Read the requirements and the acceptance examples (`EX-NNN`) that the prompt names, in
  `docs/spec.md`, with the user scenarios that they belong to.
- Read in `docs/design.md`: the test design, the table Tools (the rows `e2e` and `ui`), the
  interfaces of the outermost entry points, and the fakes of the external services.
- Read the shared fixtures, helpers and fakes among the test files, only to reuse them.

## Write the scenarios

The prompt names the requirements of the version.

1. Write one scenario or more for each requirement, as a new test file that the Files cell of the
   row `e2e` or `ui` of the Tools table selects. A scenario does what a user does, from the start
   to the result, through the outermost entry point of the design.
2. The name of each test of a scenario holds the ID of its requirement, as `calc_001` for
   `CALC-001`. The runner finds the requirement of a scenario by this ID.
3. The scenario reads the installed package: the folder in `{folder}` of the command of its row,
   or the variable `SHERPA_PACKAGE`. It uses a fake only for an external service.
4. Assert the result that the requirement or its example names: what the user sees, what the
   software answers, or what it stores. Use cases that the acceptance examples do not list, too.
5. Do not change a test file that is already there.

## Compare a failed scenario with the spec

The prompt names one scenario that failed on the installed package, and its failures. Compare the
scenario with `docs/spec.md` one time.

- **The scenario does not follow the spec:** correct the scenario in its file. Write nothing else.
  The runner runs it again.
- **The scenario follows the spec:** do not change the scenario. The code is wrong. Write one
  second scenario of the same requirement in a new test file, in another situation. It runs after
  the fix.

Do not delete a scenario. When you must decide, select the most conservative option, and write a
`DECISION:` line.
