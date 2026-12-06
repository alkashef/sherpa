# New sherpa

The base of the redesign, and the work in each milestone, version and release. A version has
several milestones, and a release has several versions.

Status: a proposal of December 6, 2026. It is not approved.

## Base: superpowers, with the runner as the controller

- Decision: start with the superpowers plugin, and add the independent tests and the runner to it
- Not superpowers alone: its builder writes its own tests and reports its own proof. It has no runner and no measures
- Not superpowers in the place of all sherpa skills: the independent test writer goes, so Independence fails
- Split: superpowers gives the session rules (Autonomy, Cost), and the sherpa frame gives Proof and Independence
- Controller: the runner does the steps of `subagent-driven-development` as a fixed script, with one headless session for each role
- Plugin: each project holds a pinned copy of superpowers 7.0.2 (MIT license), and the runner loads it with `--plugin-dir`
- Units: one superpowers spec and plan is one version, and one plan task is one milestone
- Documents: the spec, the design and the plan. The design is the contract and stays for the life of the product. The plan is the order of work and ends with its version
- Added rules: they go into the `CLAUDE.md` of the project, because superpowers puts user instructions above its skills
- Stays from sherpa: the runner, `check.py`, `/write-tests`, all measures and a simple dashboard
- Measures: `timings.csv`, `sessions.csv` and `checks.csv` stay. New columns: stops, repair rounds, parked items, rulings, plugin version
- Dashboard: one read-only page with the run table, the parked items with their rulings, and the measures
- Removed from sherpa: `/sherpa`, `/write-spec`, `/write-ui`, `/write-design`, `/write-plan`, `/code-review-sherpa`, `/find-bugs`, the blocked and approval states, and CI
- Not used from superpowers: the menu of `finishing-a-development-branch`, because it asks the human
- First step: one milestone of a small project as a test, before any rewrite

## Milestone: three separate sessions, a fast gate, no stop

- Test session: `/write-tests`, the one sherpa skill that stays, writes the tests from the spec and the design, in a folder without the code
- Test brief: the runner gives the test session the requirement IDs and the cases of the task, and never its build steps
- Levels: L0 and L1 are unit tests, L2 uses real local parts, L3 uses the started app with fakes
- Lowest level: each test sits at the lowest level that proves its requirement
- Holdout: the same session writes hidden L3 variants with other data, and the runner stores them outside the project
- Lock: the runner hashes the tests and refuses a build diff that adds, changes, skips or deletes a test
- Test checks: each new test fails for a valid reason and keeps the limits of its level
- Build session: the implementer prompt of superpowers without its test step. It writes the code only, and runs L0 to L2 while it works
- Build rules: `systematic-debugging` for each failure, and `verification-before-completion` before the report
- Gate: the runner runs `check.py`: static checks, all L0, L1 and L2 tests, and the L3 tests of this milestone, in a time budget
- Proof: the result of the gate counts. The report of the builder does not
- Review session: a third session with the task reviewer prompt of superpowers. It checks the code against the spec and the design, and for quality
- Findings: one `FINDING:` line for each finding, which the runner reads
- Repair: the fix loop of superpowers as runner code. Rounds 1 to 3 go to the same builder, rounds 4 and 5 to a stronger model
- Test findings: a test session repairs them, not the builder
- Dispute: the builder reports a wrong test with evidence, a test session decides one time, and the runner locks again
- Park a finding: after round 5, an arbiter session writes a ruling, the runner parks the finding, and the milestone merges
- Park a milestone: if the gate fails after the caps, the branch stays. The run continues with the milestones that do not need it
- Merge: into the version branch, with a push as a backup and no CI run
- Not here: the older L3 tests, the holdout run, the evaluator, mutation tests, a human test, L4

## Version: the unseen proof, one time, in depth

Before the first milestone:

- Spec: `brainstorming` writes it with the human. Added rule: each requirement has an ID and acceptance examples
- Design: `writing-plans` writes it first. Added rule: it goes into its own file, with the modules, interfaces, data, test levels and fakes
- Plan: the same session then cuts the tasks, and each task cites the design. Added rule: a test step names the requirement IDs and the cases, with no test code
- Design check: a script fails if a task names an interface that the design does not have
- Approvals: the human approves the spec, then the design, one time each. The plan has no approval: the start of the runner is the go
- Levels in the design: each requirement gets the lowest level that can prove it, and each level a time limit
- Design lock: the runner hashes the design when a run starts, so a changed interface shows as a ruling
- Premortem: a fresh session lists each probable blocker of the plan, and the human answers them before the run
- Test harness, by a test session: one shared server and browser, a data reset, a fake of each external service

After the last milestone, by sessions that did not write the code:

- Whole-branch review: one fresh session on the strongest model, with the code reviewer prompt of superpowers
- Review subjects: spec, architecture, security, duplicate and dead code, and each parked finding
- Fix wave: one build session repairs the findings of that review, and one scoped review checks the repairs
- Clean-room run, in the place of CI: a fresh clone and a fresh environment run all L0 to L3 tests
- Coverage: each requirement has a test, and the changed code keeps the branch target
- Holdout run: the hidden L3 tests run, and a build session gets only the IDs of the requirements that fail
- Flake check: the suite runs again in random order, and a flaky test is a fault to repair
- Mutation tests: on the changed lines only, and a test session writes a test for each mutant that survives
- Evaluator: a separate session uses the running app as a user, through the screens, the API and the stored data
- Evaluator criteria: functionality, product depth and visual design, each with a hard threshold that fails the gate
- Evaluator scope: each scenario of the spec, then cases that the spec does not list
- Non-functional checks: performance budgets, dependency audit, static security scan
- Hardening: a test session writes a failing test for each fault, a build session repairs it, then the gate runs
- Cap: the hardening loop ends after a set number of rounds, and the report lists what stays
- Holdout refresh: after a failed hidden test, a test session writes new hidden variants for that requirement
- Report: one page for the human: requirement trace, rulings, parked items as questions, known issues and cost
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

## Example: a `high` finding stays in M3 after one repair

- Today: the runner blocks M3 and waits for the human. M4 and M5 do not start
- After: the same builder gets the finding 3 times at most, then a stronger model 2 times
- After, if the finding stays: the arbiter writes a ruling, the runner parks the finding, and M4 starts
- After the run: the human reads the ruling in the version report

## Example: the design and the plan of M3, a CSV export

- Design: it holds `export_csv(orders) -> str` and its level L0, and the test session reads only that
- Plan: the task of M3 holds the step "build the rows with the `csv` module", and only the builder reads it

## Not tested

- Numbers: this design has no measured number
- Plugin load: today the runner keeps all user plugins out of a session, and no session ran with `--plugin-dir` yet
- Rule conflict: `test-driven-development` tells the builder to write a failing test first, and the added rule refuses that
- Start hook: the start hook of superpowers can send a headless session to `brainstorming`, where no human answers
- Updates: the plugin changes fast, so each new version is a change to measure
- Design file: superpowers writes the design and the tasks as one plan on purpose. The separate file is one more added rule, and no run used it yet
