# New sherpa

The work in each milestone, version and release of the redesign. A version has several
milestones, and a release has several versions.

Status: a proposal of December 6, 2026. It is not approved.

## Milestone: three separate sessions, a fast gate, no stop

- Test session: a separate session writes the tests from the spec and the design, in a folder without the code
- Levels: L0 and L1 are unit tests, L2 uses real local parts, L3 uses the started app with fakes
- Lowest level: each test sits at the lowest level that proves its requirement
- Holdout: the same session writes hidden L3 variants with other data, and the runner stores them outside the project
- Lock: the runner hashes the tests, and no build or repair session can change, skip or delete one
- Test checks: each new test fails for a valid reason and keeps the limits of its level
- Build session: writes the code only, and runs L0 to L2 while it works
- Gate: static checks, all L0, L1 and L2 tests, and the L3 tests of this milestone, in a time budget
- Review session: a third session reads the code and the tests against the spec, the design and the checklist
- Repair: one round, in which a build session repairs the `high` code findings and a test session the test findings
- Dispute: the builder reports a wrong test with evidence, a test session decides one time, and the runner locks again
- Park: after its caps and a last try with the strongest model, the branch stays and the run continues
- Merge: into the version branch, with a push as a backup and no CI run
- Not here: the older L3 tests, the holdout run, the evaluator, mutation tests, a human test, L4

## Version: the unseen proof, one time, in depth

Before the first milestone:

- Approvals: the spec with its acceptance examples, then the design, one time each
- Levels in the design: each requirement gets the lowest level that can prove it, and each level a time limit
- Premortem: a fresh session lists each probable blocker of the plan, and the human answers them before the run
- Test harness, by a test session: one shared server and browser, a data reset, a fake of each external service

After the last milestone, by sessions that did not write the code:

- Clean-room run, in the place of CI: a fresh clone and a fresh environment run all L0 to L3 tests
- Coverage: each requirement has a test, and the changed code keeps the branch target
- Holdout run: the hidden L3 tests run, and a build session gets only the IDs of the requirements that fail
- Flake check: the suite runs again in random order, and a flaky test is a fault to repair
- Mutation tests: on the changed lines only, and a test session writes a test for each mutant that survives
- Evaluator: a separate session uses the running app as a user, through the screens, the API and the stored data
- Evaluator criteria: functionality, product depth and visual design, each with a hard threshold that fails the gate
- Evaluator scope: each scenario of the spec, then cases that the spec does not list
- Deep review: fresh sessions grade the code quality of the whole diff: spec, architecture, security, duplicate and dead code
- Non-functional checks: performance budgets, dependency audit, static security scan
- Hardening: a test session writes a failing test for each fault, a build session repairs it, then the gate runs
- Cap: the hardening loop ends after a set number of rounds, and the report lists what stays
- Holdout refresh: after a failed hidden test, a test session writes new hidden variants for that requirement
- Report: one page for the human: requirement trace, decisions, parked items as questions, known issues and cost
- Lessons: three at most, each as a new check or rule
- Merge: the version branch into `main`, with a tag

## Release: the real world and the human

- Candidate: the package, built from a clean checkout of `main` with pinned dependencies
- Install test: a fresh environment installs the package as a user does, starts it and runs the smoke tests
- Regression: all L0 to L3 tests and the holdout of all versions, against the installed package
- L4: a small set of live tests against the real external services, with a test account and a budget ceiling
- Fake check: the L4 tests also prove that each fake still matches its service
- Upgrade test: the data and settings of the last release move to this one, and the way back works
- Load test: the non-functional requirements under load, compared with the last release
- Security: full dependency and license audit, secret scan of the git history, review of each new data flow
- Full mutation run: the whole code, with a score target
- Docs: release notes from the version reports, and a test that each README command runs
- Human acceptance: one session with the human tests of all versions, as a script with expected results
- Decision: the human reads one release report and says go or no-go
- Publish: tag, release record, and the last release kept for a rollback
- After the release: a test session writes a failing test for each escaped bug, and their count measures the factory
