# New sherpa

The base of the redesign, and the work in each milestone, version and release. A version has
several milestones, and a release has several versions.

Status: a proposal of December 6, 2026. It is not approved.

Sources: a number in square brackets, such as [5], names an entry of the References at the end.
A line with no number has no source: it is a proposal or a decision of the redesign sessions of
December 5 and 6, 2026.

## Base: superpowers, with the runner as the controller

- Decision: start with the superpowers plugin [1], and add the independent tests and the runner [2] to it
- Not superpowers alone: its builder writes its own tests and reports its own proof. It has no runner and no measures [1]
- Not superpowers in the place of all sherpa skills: the independent test writer goes, so Independence fails [2]
- Split: superpowers gives the session rules (Autonomy, Cost) [1], and the sherpa frame gives Proof and Independence [2]
- Controller: the runner [2] does the steps of `subagent-driven-development` [1] as a fixed script [3], with one headless session for each role
- Plugin: each project holds a pinned copy of superpowers 7.0.2 (MIT license) [1], and the runner loads it with `--plugin-dir` [4]
- Units: one superpowers spec and plan is one version, and one plan task is one milestone
- Documents: the spec, the design and the plan [2]. The design is the contract and stays for the life of the product. The plan is the order of work and ends with its version
- Added rules: they go into the `CLAUDE.md` of the project, because superpowers puts user instructions above its skills [1]
- Stays from sherpa: the runner, `check.py`, `/write-tests`, all measures and a simple dashboard [2]
- Measures: `timings.csv`, `sessions.csv` and `checks.csv` stay [2]. New columns: stops, repair rounds, parked items, rulings, plugin version
- Dashboard: one read-only page with the run table, the parked items with their rulings, and the measures [2]
- Removed from sherpa: `/sherpa`, `/write-spec`, `/write-ui`, `/write-design`, `/write-plan`, `/code-review-sherpa`, `/find-bugs`, the blocked and approval states, and CI
- Not used from superpowers: the menu of `finishing-a-development-branch`, because it asks the human [1]
- First step: one milestone of a small project as a test, before any rewrite

## Milestone: three separate sessions, a fast gate, no stop

- Test session: `/write-tests`, the one sherpa skill that stays, writes the tests from the spec and the design, in a folder without the code [2]
- Test brief: the runner gives the test session the requirement IDs and the cases of the task, and never its build steps
- Levels: L0 and L1 are unit tests, L2 uses real local parts, L3 uses the started app with fakes [5]
- Lowest level: each test sits at the lowest level that proves its requirement [5]
- Holdout: the same session writes hidden L3 variants with other data, and the runner stores them outside the project [6]
- Lock: the runner hashes the tests and refuses a build diff that adds, changes, skips or deletes a test [2], [7]
- Test checks: each new test fails for a valid reason [2] and keeps the limits of its level [5]
- Build session: the implementer prompt of superpowers without its test step [1]. It writes the code only, and runs L0 to L2 while it works [5]
- Build rules: `systematic-debugging` for each failure, and `verification-before-completion` before the report [1]
- Gate: the runner runs `check.py`: static checks, all L0, L1 and L2 tests, and the L3 tests of this milestone, in a time budget [2], [5]
- Proof: the result of the gate counts. The report of the builder does not [2]
- Review session: a third session with the task reviewer prompt of superpowers [1]. It checks the code against the spec and the design, and for quality [2]
- Findings: one `FINDING:` line for each finding, which the runner reads [2]
- Repair: the fix loop of superpowers as runner code. Rounds 1 to 3 go to the same builder, rounds 4 and 5 to a stronger model [1]
- Test findings: a test session repairs them, not the builder [2]
- Dispute: the builder reports a wrong test with evidence, a test session decides one time, and the runner locks again [2]
- Park a finding: after round 5, an arbiter session writes a ruling, the runner parks the finding, and the milestone merges [1], [8]
- Park a milestone: if the gate fails after the caps, the branch stays. The run continues with the milestones that do not need it [3], [8]
- Merge: into the version branch, with a push as a backup and no CI run
- Not here: the older L3 tests, the holdout run, the evaluator, mutation tests, a human test, L4 [5], [9]

## Version: the unseen proof, one time, in depth

Before the first milestone:

- Spec: `brainstorming` writes it with the human [1]. Added rule: each requirement has an ID and acceptance examples [2]
- Design: `writing-plans` writes it first [1]. Added rule: it goes into its own file, with the modules, interfaces, data, test levels and fakes [2]
- Plan: the same session then cuts the tasks [1], and each task cites the design. Added rule: a test step names the requirement IDs and the cases, with no test code [2]
- Design check: a script fails if a task names an interface that the design does not have
- Approvals: the human approves the spec, then the design, one time each. The plan has no approval: the start of the runner is the go [2]
- Levels in the design: each requirement gets the lowest level that can prove it, and each level a time limit [2], [5]
- Design lock: the runner hashes the design when a run starts, so a changed interface shows as a ruling
- Premortem: a fresh session lists each probable blocker of the plan, and the human answers them before the run
- Test harness, by a test session: one shared server and browser, a data reset, a fake of each external service [2], [5]

After the last milestone, by sessions that did not write the code:

- Whole-branch review: one fresh session on the strongest model, with the code reviewer prompt of superpowers [1]
- Review subjects: spec, architecture, security, duplicate and dead code, and each parked finding [1]
- Fix wave: one build session repairs the findings of that review, and one scoped review checks the repairs [1]
- Clean-room run, in the place of CI: a fresh clone and a fresh environment run all L0 to L3 tests [2]
- Coverage: each requirement has a test, and the changed code keeps the branch target [2]
- Holdout run: the hidden L3 tests run, and a build session gets only the IDs of the requirements that fail [6]
- Flake check: the suite runs again in random order, and a flaky test is a fault to repair [2], [5]
- Mutation tests: on the changed lines only [10], and a test session writes a test for each mutant that survives
- Evaluator: a separate session uses the running app as a user, through the screens, the API and the stored data [9]
- Evaluator criteria: functionality, product depth and visual design, each with a hard threshold that fails the gate [9]
- Evaluator scope: each scenario of the spec, then cases that the spec does not list
- Non-functional checks: performance budgets, dependency audit, static security scan [2]
- Hardening: a test session writes a failing test for each fault, a build session repairs it, then the gate runs [2]
- Cap: the hardening loop ends after a set number of rounds, and the report lists what stays [3]
- Holdout refresh: after a failed hidden test, a test session writes new hidden variants for that requirement
- Report: one page for the human: requirement trace, rulings, parked items as questions, known issues and cost [1], [2]
- Lessons: three at most, each as a new check or rule [8]
- Merge: the version branch into `main`, with a tag

## Release: the real world and the human

- Candidate: the package, built from a clean checkout of `main` with pinned dependencies [2]
- Install test: a fresh environment installs the package as a user does, starts it and runs the smoke tests
- Regression: all L0 to L3 tests and the holdout of all versions, against the installed package
- L4: a small set of live tests against the real external services, with a test account and a budget ceiling [2], [5]
- Fake check: the L4 tests also prove that each fake still matches its service
- Upgrade test: the data and settings of the last release move to this one, and the way back works
- Load test: the non-functional requirements under load, compared with the last release
- Security: full dependency and license audit, secret scan of the git history, review of each new data flow [2]
- Full mutation run: the whole code, with a score target [2]
- Docs: release notes from the version reports, and a test that each README command runs
- Human acceptance: one session with the human tests of all versions, as a script with expected results [2]
- Decision: the human reads one release report and says go or no-go [2]
- Publish: tag, release record, and the last release kept for a rollback [2]
- After the release: a test session writes a failing test for each escaped bug, and their count measures the factory [2]

## Example: a `high` finding stays in M3 after one repair

- Today: the runner blocks M3 and waits for the human. M4 and M5 do not start [2]
- After: the same builder gets the finding 3 times at most, then a stronger model 2 times [1]
- After, if the finding stays: the arbiter writes a ruling, the runner parks the finding, and M4 starts [1]
- After the run: the human reads the ruling in the version report [1]

## Example: the design and the plan of M3, a CSV export

- Design: it holds `export_csv(orders) -> str` and its level L0, and the test session reads only that
- Plan: the task of M3 holds the step "build the rows with the `csv` module", and only the builder reads it

## Not tested

- Numbers: this design has no measured number
- Plugin load: today the runner keeps all user plugins out of a session [2], and no session ran with `--plugin-dir` [4] yet
- Rule conflict: `test-driven-development` tells the builder to write a failing test first [1], and the added rule refuses that
- Start hook: the start hook of superpowers can send a headless session to `brainstorming`, where no human answers [1]
- Updates: the plugin changes fast, so each new version is a change to measure
- Design file: superpowers writes the design and the tasks as one plan on purpose [1]. The separate file is one more added rule, and no run used it yet
- Sources: for [3] and [5] to [9], a fetch session read each page one time and gave a summary. For [10], the sessions have only a search summary

## References

- [1] superpowers 7.0.2, a plugin of Jesse Vincent for Claude Code (MIT license): https://github.com/obra/superpowers. Ideas: the skills and prompts of the sessions, the fix loop, the rulings, and the review of the whole branch
- [2] sherpa of December 6, 2026: `skills/project-init/assets/docs/workflow.md`, the principles in `workflow.html`, and the skills and scripts of `skills/project-init/assets/`. Ideas: the principles, the runner, `check.py`, the test session without the code, the three documents and their IDs, the measures, and the release steps
- [3] Stripe, "Minions: Stripe's one-shot, end-to-end coding agents, Part 2": https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2. Ideas: a run as fixed code with agent steps, and a cap on the repair rounds
- [4] Claude Code 2.1.318, the output of `claude --help`. Idea: the option `--plugin-dir`, which loads a plugin from a folder
- [5] Microsoft, "Shift testing left with unit tests": https://learn.microsoft.com/devops/develop/shift-left-make-testing-fast-reliable. Ideas: the levels L0 to L4, the lowest level for each test, and the time limits. Also the levels that run before a commit, and the reliable tests
- [6] StrongDM, the "Software Factory" site: https://factory.strongdm.ai/. The notes of Simon Willison about it: https://simonwillison.net/2026/Feb/7/software-factory/. Idea: the holdout, a set of scenarios that the builder does not see
- [7] Anthropic, "Effective harnesses for long-running agents": https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents. Idea: the locked tests. A later session changes only the result of a test, never the test
- [8] OpenAI, "Harness engineering: leveraging Codex in an agent-first world": https://openai.com/index/harness-engineering/. Ideas: few blocks before a merge, and a new tool, check or doc for each failure of the agent
- [9] Anthropic, "Harness design for long-running application development": https://www.anthropic.com/engineering/harness-design-long-running-apps. Ideas: the evaluator that uses the running app, its criteria with hard thresholds, and its one pass at the end of the build
- [10] Google, "Practical Mutation Testing at Scale: A view from Google": https://research.google/pubs/pub50658/. Idea: mutation tests on the changed lines only
