---
name: write-tests
description: Write the failing tests of one milestone in docs/plan.md from the spec's requirements and acceptance examples and the design's interfaces, before the code exists and without reading it. Use as the first session of a milestone, or when the user asks to write the tests for a milestone. Do not use to write or fix application code, or to make a failing test pass.
---

# Write Tests

Write the tests that prove one milestone, from what the app must do, not from how it is built.
Another session builds the code afterwards and may not change these tests. Write tests only.

The runner starts this session in a temporary folder that holds the docs, the rules, the tool
configs and the test files, but no code and no `.git`. It copies the test files back and checks
the tests: the static checks of the Tools table pass, each new test fails for a valid reason, each
older test passes. A valid reason is a wrong result, or a message that the row `missing-part` of
the Tools table finds (a part that does not exist yet). A new test that passes at once counts only
if it fails on a mutant: a copy of the code with one changed line among the lines that the test
runs. A problem comes back to you once, with its error type and message.

## Read only what the tests come from

- Read `CLAUDE.md`, `docs/workflow.md`, and the milestone's block in `docs/plan.md`.
- Read the rows of `docs/spec.md` that the block cites in **Refs**, the scenarios they belong to,
  and the acceptance examples (`EX-NNN`) that cite them.
- Read in `docs/design.md`: the test design, the interfaces of the modules in **Owner** (entry
  points, request and response fields, stored records, public functions), the data model they use,
  and the decisions in **Refs**.
- Read the test harness that the design names: the shared fixtures, helpers and fakes among the
  test files. Read existing tests only to reuse their fixtures.
- Do not read the code of the project, also not through the shell. The tests must come from the
  spec and the design, so that they catch code that drifts from them. If a test needs an interface the
  design does not name, that is a gap in the design. Choose the most conservative name, use it, and
  report it as a `DECISION:` line (`docs/workflow.md`, Rules).

## Write the tests

1. Write one test for each name under **Tests first**, at the level the block gives it, in the
   test files of that level that the Tools table of the design names:
   - `unit:` a logic module, through its public functions.
   - `e2e:` a user workflow, through the outermost non-browser entry point (HTTP API, command line
     or service).
   - `ui:` the page, through the browser tool of the design, against a server that a fixture
     starts on 127.0.0.1. Check with an assertion of the tool that waits by itself.
     Before each action, wait for the state that the action needs: the control is visible, and
     the answer to an earlier request arrived. Scope a locator to the region it is in (a panel, a
     row), so that it finds one element. Use one new browser context for each user or profile.
     Never wait for a fixed time or for a network that is idle. Pass only the argument types that
     the docs of the tool give.
   - `live:` a live external service, with the test account that the design
     names. Write the test, but do not run it: no milestone session calls a live service. The
     test reads the amount of the budget ceiling from the environment variable
     `LIVE_BUDGET_CEILING` (a plain number, such as `5`) and its currency from
     `LIVE_BUDGET_CURRENCY` (such as `USD`), and stops
     before it passes it.

   A test uses the real local part that the design names (a database file in a temporary folder,
   a server that the test starts on 127.0.0.1). It uses a fake only for an external service.
2. Each test checks one behavior and asserts the result its requirement or example names: what the
   system answers, what is stored, or what the user sees. Do not assert private functions, log
   lines, or the order of calls.
3. Cover each acceptance example that cites the requirement: first the most likely cases, in
   full, then the edge cases (an unwanted-behavior requirement, `If ..., then ...`, is one). The
   name of each test holds the ID of its requirement, and a test that comes from an example also
   holds the example ID. Write an ID in lower case, with `_` in place of `-`: `PAY-001` and
   `EX-003` become `pay_001` and `ex_003`, as in `test_pay_001_ex_003_refund_over_limit`. So the
   source of each expected result is on record, and the gate finds the ID in the name of a test
   that passed. Each requirement and each example of the block has a test, or the human test of
   the block names its ID: else the runner refuses the tests.
   Take each expected result from the spec. Never work it out the way the code would.
   Then test the limits and the defaults that the requirements name:
   - For each limit (a length, a range, a count), test the limit and one value on each side.
   - For each default, test a call that leaves out the value.
   - For each invalid input, test one value of each kind (out of range, wrong type).
   - When a requirement states a rule for all inputs (every slug holds only lowercase letters,
     a total never goes below zero), also write one property test with the property test tool
     of the design: a strategy for the inputs, and 50 examples or more. It carries the
     requirement ID in its name, as the other tests do. A test tool of the design needs no
     decision.
4. Use invented data. No test outside the `live` tests calls a live external service (an LLM, a
   network API), and no test reads the user's data. The config of the test tool refuses a
   connection to any host but this machine. A test keeps its files in a temporary folder. Fix
   the clock and any random value, so the test gives the same result on every run.
   Only a requirement with a time limit (such as "within 2 seconds") gets a test that reads the
   real clock.
5. Do not change an existing test, unless its requirement changed in `spec.md`. Then name the test
   and the spec change in the report. Change each older test that **Tests first** names as
   replaced ("Changed because its requirement changed"), so that it states the new requirement.

## Run them

1. Run the new tests, except the `live` tests. Each must fail because the behavior is
   missing: a missing module named in
   **Owner**, a missing entry point, a wrong value. A syntax error, a broken fixture, or a wrong
   import path of the test itself is not a valid failure: fix the test until it fails for the
   right reason.
2. Do not run the older tests: the folder of a test session has no code, so they cannot run
   there. The runner runs them after you, with the code.

## Finish

Do not commit: the pre-commit hook refuses failing tests. Leave the files for the build session.
Leave no other file: put a file that you only try something with in the temp folder of the
system, never in the project.
Report, one line each: the test, the requirement ID and the example ID it checks, and how it fails
now. Then each requirement ID in **Refs** without a test, and why (`Manual: <requirement ID>`).
Then each `live:` test that you wrote and did not run. Then the `DECISION:` lines.
