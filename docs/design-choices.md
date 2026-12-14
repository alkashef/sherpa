# Design choices

How Sherpa serves the aims and the principles of [principles.md](principles.md). Each point
gives the aims and the principles that it serves, and its sources.

## Contents

- [Before the run](#before-the-run)
- [During the run](#during-the-run)
- [After the run](#after-the-run)
- [References](#references)

## Before the run:

1. **Project start:** a skill sets up an empty folder as a new project [1]. It writes the rules,
   the docs, the skills and the tool configs, the same in every project [2]. It also creates a
   conda environment and a GitHub repository.
   - Aims: zero lines of code, high-quality.
   - Principles: Method, Proof.

2. **Three documents:** the spec says what to build, the design says how, and the plan gives the
   order [1, 3, 4]. Each fact is in one file only. Git keeps the finished work, not the docs.
   - Aims: high-quality.
   - Principles: Intent, Independence.

3. **One way in:** one skill (`/sherpa`) reads the state of the docs and what the human asks. It
   names the next step and starts the skill of that step [5].
   - Aims: zero lines of code.
   - Principles: Method.

4. **Stable IDs:** each requirement has an ID (`AREA-NNN` or `NFR-NNN`) [6, 7], each acceptance
   example an `EX-NNN`, and each design decision a `DEC-NNN`. Nobody renumbers or reuses an ID. The
   plan, the tests and the code name these IDs.
   - Aims: high-quality.
   - Principles: Intent, Proof.

5. **Three requirements for each project:** for each project, Sherpa collects three requirements:
   who depends on the software, what the pressure is, and what a failure costs.
   - Aims: production-level.
   - Principles: Intent.

6. **Launch checklist:** when the AI writes the spec, it first asks the human who depends on the
   software, and what a failure costs (point 5). Then it asks about each of these parts of the
   pressure [8]: capacity and performance, reliability and failover, monitoring, security, external
   dependencies, release and rollback. It also asks about the parts of the definition of
   production that this list does not cover: how the software explains itself, how it fails, the
   input and the machine of the user, the operation for months or years, and how the data of the
   user survives a crash and an update. Each answer becomes a requirement, or "not applicable" with
   a reason.
   - Aims: production-level.
   - Principles: Intent, Autonomy.

7. **Spec by interview, in EARS:** the AI interviews the human, one question at a time [9]. Each
   requirement is one EARS statement [3, 4, 10] that a test can check without the design. The
   acceptance examples [11] give the most likely cases first, then the edge cases. Each functional
   requirement has at least one acceptance example, so that the AI writes one concrete case for it
   and asks the human about each gap [12]. A script refuses a spec in which a functional
   requirement has no example. A non-functional requirement (`NFR-NNN`) needs no example, because
   it states its limit (point 8). A glossary gives each term one name [13].
   - Aims: zero lines of code, high-quality.
   - Principles: Intent, Proof, Autonomy.

8. **Pressure limits in the spec:** each spec states its pressure limits as requirements, with a
   number where a number is possible [6, 14].
   - Aims: production-level.
   - Principles: Intent, Proof.

9. **Screens before the approval:** for an app with a user interface, the AI designs each screen as
   one plain HTML file on the draft spec. The requirements that a screen needs go into the spec.
   - Aims: zero lines of code.
   - Principles: Intent.

10. **Design with named parts:** the design shows the components and their interfaces, the data
    model and the module boundaries [15]. It names each library and each external service in a
    table, and a row is the approval of the human. It gives each requirement a test level: `unit`,
    `e2e`, `ui` or `live` [16]. The level is the lowest one that can prove the requirement [16],
    because a lower level gives the same proof in less time.
    - Aims: production-level, high-quality.
    - Principles: Intent, Proof, Autonomy, Cost.

11. **One approval for each document:** the human approves the whole spec one time, then the whole
    design one time [3, 17], on a local page (the dashboard). The plan needs no approval: the start
    of the run is the go.
    - Aims: zero lines of code.
    - Principles: Intent, Autonomy.

12. **No going back:** a stage that the human approved does not open again for a new wish [18, 19].
    The wish goes to the unapproved ideas (point 13), for the next version.
    - Aims: none directly.
    - Principles: Intent, Autonomy.

13. **Unapproved ideas:** one file, `docs/unapproved-ideas.md`, holds each idea that nobody
    approved [18]. The AI adds an idea in one line when the human asks, and it adds each wish that
    comes after the approval of its stage. Nobody designs, plans, tests or builds from an idea. An
    idea becomes work only through the spec, the design or the plan step, with the approval of that
    step. The skill that takes an idea up deletes its entry.
    - Aims: none directly.
    - Principles: Intent, Autonomy.

14. **Plan of milestones:** the plan divides the work into milestones [2, 3, 20, 21]. Each milestone
    names its requirement IDs, the module that owns the change, its tests, its build and its gate. A
    milestone gets a human test only when no tool can prove its result. A milestone also names the
    milestones that it depends on, so that a milestone that fails holds only those that need it
    (point 35). Its tests part names requirement IDs and acceptance examples, and it holds no test
    code: the test session writes the tests from the spec and the design (point 22).
    - Aims: high-quality.
    - Principles: Proof, Independence, Autonomy.

15. **Each fix is a milestone:** a fix, also a small one, is a milestone. Its first test fails while
    the fault is there [22].
    - Aims: zero lines of code, high-quality.
    - Principles: Method, Proof.

16. **Question gate:** the run does not start while the spec or the design has an open
    question [6, 23, 24, 25], or while the spec, the design and the plan disagree on an ID. Before
    the gate, a fresh session that wrote none of the three documents reads them. It lists each
    probable cause of a stop: an unclear requirement, a missing dependency, or a decision that a
    session would have to take alone. The human answers the list one time, before the run starts.
    - Aims: none directly.
    - Principles: Autonomy, Intent, Independence.

17. **Preflight check:** a script proves that each library, service, credential and permission of
    the design is available [24, 26, 27]. It also starts each browser of the `ui` tests, and it runs
    the checks on the base branch.
    - Aims: none directly.
    - Principles: Autonomy.

18. **No action that needs a confirmation:** the run works on its own branch, and it does not push,
    merge or publish [24, 28, 29].
    - Aims: none directly.
    - Principles: Autonomy, Intent.

<p align="right"><a href="#contents">↑ Up</a></p>

## During the run:

19. **Script as the driver:** a script starts each session and sets its time limit [30, 31]. The
    script runs each check and reads its exit code [27, 32].
    - Aims: none directly.
    - Principles: Autonomy, Proof.

20. **The existing runner:** Sherpa keeps its runner, `scripts/milestones-runner.py`, as the script
    of point 19, and changes it only where an agreed point asks for it. The human starts it from a
    terminal. It runs the milestones of the plan in order, each in its own branch. For each
    milestone, it starts headless sessions with the model and the effort that the plan gives: the
    test session, the build session, the review session and the repair sessions. It runs the checks
    itself between the sessions. It runs the start checks before the first milestone, stops a
    session that passes its time limit, and tries a session again when it did not finish. It shows a
    live table of the run, and it writes the time and the tokens of each session to logs.
    - Aims: zero lines of code, high-quality.
    - Principles: Autonomy, Proof, Independence, Measurement.

21. **superpowers skills where they fit:** Sherpa uses a skill of the superpowers plugin where it
    fits a step [33], and keeps its own skill where superpowers breaks an agreed point. The fits:
    `systematic-debugging` for each failure, `verification-before-completion` before the report of a
    build or repair session, the reviewer prompt in the review session [29], and the rulings in the
    decision record. Three skills do not fit. `test-driven-development` does not fit the build
    session, because that session cannot change a test (point 24). The menu of
    `finishing-a-development-branch` asks the human. `brainstorming` in a headless session waits for
    a human who does not answer. The start hook of the plugin and its controller skills
    (`subagent-driven-development`, `executing-plans` and `using-git-worktrees`) also do not run in
    a session of the runner, because the script is the driver (point 19). The runner gives each
    session only the skills of its role, so a setting keeps a skill out of a session, and not
    prose. Each project holds one pinned version of the plugin, and the runner loads it.
    - Aims: high-quality.
    - Principles: Autonomy, Proof, Simplicity.

22. **Test session without the code:** a session writes the tests of a milestone from the spec and
    the design, before the code [9, 22, 34]. It works in a temporary folder with no `src/` and no
    `.git`. The runner gives it the requirement IDs and the acceptance examples of the milestone,
    and never the build steps of the plan. A different AI can write the tests.
    - Aims: high-quality.
    - Principles: Independence, Proof.

23. **Tests checked before the build:** the script checks the tests before the build. Each new test
    fails for a valid reason [22], and each older `unit` test passes. A test that also fails on the
    commit before the milestone is an older fault. The older `e2e` and `ui` tests do not run here:
    they run in the full checks of the version (point 25).
    - Aims: high-quality.
    - Principles: Proof, Cost.

24. **Locked tests:** the build session cannot change a file in `tests/` [20, 35]. It reports a test
    fault, and a test session changes the test only when it agrees. That session decides one time.
    The lock is a hash: after each test session, the runner hashes the tests and the configuration
    of each check. It refuses a build that adds, changes, skips or deletes a test, or that changes
    the configuration of a check.
    - Aims: high-quality.
    - Principles: Independence, Proof.

25. **Hooks at each edit and each commit:** after each edit, the linter fixes the file and reports
    the rest [2, 36]. Before each commit, the fast checks run: the static checks, all `unit`
    tests [16], and the `e2e` and `ui` tests that the milestone adds or changes. A failure refuses
    the commit [37]. The commit hook does not run the tests again when they passed on the same
    files and the same packages. The full checks, with all tests, run after the last milestone of a
    version, and not at each commit: they add the older `e2e` and `ui` tests. Each failure there
    becomes a fix milestone (point 15), and the version counts only when the full checks pass on
    its last files. Thus the proof of the version stays the same, and each milestone is shorter.
    - Aims: high-quality.
    - Principles: Proof, Cost.

26. **Guard rails:** permission rules refuse a forbidden action, a way around the hooks, a read of
    the secrets file and an install [9, 38]. The runner refuses each edit of the spec. A session
    loads only the settings and the servers of the project. A hook refuses an edit in a chat while a
    run works.
    - Aims: production-level.
    - Principles: Intent, Autonomy, Proof.

27. **Limits for each function:** a linter refuses a function with a cyclomatic complexity over 8, a
    cognitive complexity over 15 [39, 40], more than 4 parameters, or more than 20 lines (15
    statements in Python) [41, 42]. It also checks the names and the docstrings. It refuses an
    error handler that does nothing [66], and an import or a variable that nothing uses [67].
    Tools: ruff, ESLint, `complexipy`, ESLint `sonarjs`.
    - Aims: high-quality (correct, readable, maintainable).
    - Principles: Proof.

28. **Limits for the structure:** a check refuses a crossing of the module boundaries of the
    design [2], an import cycle, a second class in a file, and duplicated lines over 3% [43, 44].
    Tools: `scripts/check.py`, ESLint, `import-linter`, `jscpd`. The targets come from tools that
    many teams use, not from the numbers of one project.
    - Aims: high-quality (maintainable).
    - Principles: Proof.

29. **Requirement coverage:** a script proves that each requirement of a milestone, and each of its
    acceptance examples, has a test or a manual check [45].
    - Aims: high-quality.
    - Principles: Proof, Intent.

30. **Real local parts, then live checks:** a milestone uses real local parts, such as a database
    file in a temporary folder, and a fake only for an external service [16, 46, 47]. It calls no
    live service and uses no real user data. A test session writes each fake, and the build session
    cannot change it (point 24). After the run, a script runs the live checks with a test
    account [48], under a budget ceiling that the human approves. The live checks also compare each
    fake with its service: a difference is a fault of the fake, and it becomes a fix milestone
    (point 15).
    - Aims: production-level.
    - Principles: Proof, Autonomy, Cost, Independence.

31. **Mutation tests on the changed lines:** after the last milestone of a version, a tool runs
    mutation tests on the lines that the version changed [49]. A review session, which wrote no
    test and no code, gets each surviving mutant. For each mutant that changes the behavior, it
    gives a test session that behavior, not the code, and that session writes the missing test from
    the spec [50]. The script checks that the new test kills the mutant. A low mutation score does
    not stop the run.
    - Aims: high-quality (tested).
    - Principles: Proof, Independence, Autonomy, Cost.

32. **Review session:** a new session, which wrote no test and no code, reviews the diff of the
    milestone in a temporary worktree [29, 51, 52]. It compares the code and the new tests with the
    spec and the design. It also finds what no tool measures [53]: clever code, a function that
    does two things, and logic that the project already has in a different form. It looks for an
    error that the code hides [66], for code or an abstraction that no requirement needs [68, 69],
    and for a comment that disagrees with the code or that only says what the code does
    [68, 70, 71]. Each finding goes to a session by its kind (point 33), and a last review checks
    the repairs.
    - Aims: high-quality (correct, readable, maintainable).
    - Principles: Independence, Proof (a finding is evidence, not a proof).

33. **Findings by kind:** the review marks the kind of each finding. A test session gets each
    behavior fault, each missing test and each wrong test as a behavior, not as code. For a
    behavior fault, it writes a test that fails before the repair [22, 54]. For a missing test, it
    writes the test. For a wrong test, which is a test that disagrees with the spec, it decides one
    time, and it changes the test only when it agrees (point 24). The script checks that a test for
    a fault fails before the repair, and that each new test passes after it. A repair session takes
    each quality finding. Each spec gap goes to the questions at the end of the run (point 39).
    - Aims: high-quality (correct, tested).
    - Principles: Proof, Independence, Intent.

34. **Decision record:** each decision of a session gets a record with the decision, the reason and
    the cost if it is wrong [33, 55, 56].
    - Aims: none directly.
    - Principles: Autonomy, Intent.

35. **Retry, then keep in the plan:** each repair loop has a cap [57]. A task that fails gets a
    second try in a fresh session, and a milestone gets at most two reviews. At a cap, the run
    continues with other work, and the task stays in the plan [27]. The gate decides what waits. A
    milestone whose gate fails at the cap does not count, and only the milestones that depend on it
    (point 14) wait with it. A finding that stays while the gate passes does not hold the
    milestone [2]: it gets a decision record (point 34), and the human reads it after the run.
    - Aims: none directly.
    - Principles: Autonomy, Cost, Proof.

36. **Security scan:** the checks of a version include a security scan by a tool: a dependency
    audit, a secret scan and a static scan of the code [58, 59].
    - Aims: production-level.
    - Principles: Proof.

37. **Hidden scenarios for each version:** a test session writes end-to-end scenarios from the spec,
    without the code. The runner keeps them outside the project, so no build session sees
    them [47, 60]. They run after the last milestone of the version. Each failure becomes a fix
    milestone (point 15), and a new hidden scenario replaces the one that failed. The fix milestone
    gets only the requirement ID and the symptom of the failure, never the scenario. A version gets
    one round of these fix milestones. When a new scenario also fails, its fix milestone stays in
    the plan for the next run (point 35).
    - Aims: high-quality (correct).
    - Principles: Proof, Independence, Autonomy, Cost.

38. **Checks on a clean machine:** at each push, GitHub installs the project on a clean machine of
    each type that the spec names, from its dependency files, and runs all checks [61]. If the spec
    names no type, one clean machine does this.
    - Aims: production-level.
    - Principles: Proof.

<p align="right"><a href="#contents">↑ Up</a></p>

## After the run:

39. **Three counts for each run:** the interruptions with their cause, the requirements that stay in
    the plan, and the questions at the end [62]. After the run, one page gives the human these
    items, each decision (point 34) and each finding that stays (point 35), so that the human
    answers all of them one time.
    - Aims: none directly.
    - Principles: Measurement, Autonomy.

40. **Cause list:** each interruption gets a repair of its case, and a cause that occurs two times
    gets a change to Sherpa [2, 9, 62]. The same rule applies to a bug that a later step or a user
    finds: one bug gets a fix milestone (point 15), and a cause that occurs two times gets a change
    to Sherpa. Where a tool can find the fault, the change is a check of that tool, not a rule in
    prose.
    - Aims: none directly.
    - Principles: Simplicity, Measurement, Proof.

41. **Table of measures:** a page shows each measure with its value, its target and its trend over
    the milestones [2, 62]. It groups the measures by aim, and a fourth group holds the measures of
    the run. For zero lines of code: the lines that no session wrote (0). For production-level: the
    launch coverage (100%), which is the share of the parts of the launch checklist (point 6) that
    have a requirement or "not applicable" with a reason, and the bugs found after a release
    (falling). The page shows the launch coverage as two numbers: the parts with a requirement, and
    the parts that are "not applicable". A bug after a release is a fix milestone whose `Fixes:`
    entry names a milestone of an earlier release. For high-quality: the bugs after a merge (0), the
    change failure rate [63] (under 10%), the measures of points 27 and 28, the branch coverage (80%
    or more), the requirement coverage (100%), the mutation score of a release (80% or more) [64],
    and the flaky tests (0, point 44). For the run: the stops and their causes, the time that the
    run waits at each stop, the time and the tokens [27], the sessions and the repairs, and the
    refused changes of the spec. Each run also records the version of Sherpa and the version of the
    plugin (point 21), so that a change of a measure has a known cause.
    - Aims: zero lines of code, production-level, high-quality.
    - Principles: Measurement.

42. **Bug search before a release:** a session compares the code that changed since the last release
    with the spec and the design, with most attention on the lines that no test runs. It reads the
    dependency audit and the mutants that survived a mutation run [49]. Each bug becomes a fix
    milestone.
    - Aims: production-level, high-quality.
    - Principles: Proof, Independence.

43. **Release:** the human starts the release. A script builds it with the installed versions, tags
    it with the date [65], and adds a row to the list of releases. The script refuses the release
    while a requirement of the spec has no test and no manual check, unless the human names each
    such requirement in the command [18]. The row of the release records these requirements, and
    they stay in the spec and the plan for the next version. One release ends a version. After the
    first release, a change that breaks the data or an interface of a released version needs a
    decision that records the transition.
    - Aims: production-level, high-quality.
    - Principles: Intent, Proof, Autonomy.

44. **Flaky-test check before a release:** a script runs the tests a second time, in a random
    order. This run proves what the full checks (point 25) cannot: that no result depends on the
    order or on chance. A test must be reliable [16]: a test that gives two different results on
    the same files gives no proof. It is a fault, not a result to run again, and it becomes a fix
    milestone (point 15).
    - Aims: high-quality (tested).
    - Principles: Proof, Measurement.

45. **Use of the started app before a release:** a session that wrote no test and no code uses the
    started app as a user does: through its screens, its interfaces and its stored data [51]. It
    does each acceptance example of the spec, then cases that the spec does not list. The app uses
    its fakes, not a live service (point 30). Each fault becomes a fix milestone (point 15), and
    each spec gap goes to the questions (point 39). A score of this session fails no gate, because
    the session gives evidence, not a proof.
    - Aims: production-level, high-quality (correct).
    - Principles: Independence, Proof (a finding is evidence, not a proof).

46. **Human tests in one session:** a run does not wait for a human test. The human tests of all
    milestones (point 14) go into one script, each with its steps and its expected result. The
    human does the script one time, after the run and before the release. A human test that fails
    becomes a fix milestone (point 15).
    - Aims: none directly.
    - Principles: Autonomy, Proof.

47. **Checks on the installed package:** the release script (point 43) builds the package one time.
    Before it tags the release, it installs that package in a fresh environment as a user does,
    starts the software, and runs the tests and the hidden scenarios (point 37) against it. For
    software that keeps data of the user, it also proves the transition after the first release:
    it installs the last release, lets it write data, and updates it to the new package. A test
    then proves that the data is still correct. A failure refuses the release. The release
    publishes the package that passed, and a checksum proves that it is the same one, because a new
    build ends the proof.
    - Aims: production-level.
    - Principles: Proof.

48. **Trial projects for a change to Sherpa:** a change to Sherpa counts as an improvement only when
    runs on two or more small projects of different types show it in the table of measures
    (point 41). A number from one project is thin evidence, and a rule that fits one project costs
    time in all the others.
    - Aims: none directly.
    - Principles: Measurement, Simplicity.

<p align="right"><a href="#contents">↑ Up</a></p>

## References

The sources of the design choices, in the order of their first citation. Under each source, one line
for each point that cites it says what the point takes from it. The sources from [66] came later,
and they are at the end.

- [1] GitHub, "Spec Kit": https://github.com/github/spec-kit
  - Point 1: `specify init`.
  - Point 2: spec, plan and tasks.
- [2] OpenAI, "Harness engineering: leveraging Codex in an agent-first world", February 2026:
  https://openai.com/index/harness-engineering/
  - Point 1: the specs, the plans and the rules live in the repository.
  - Point 14: execution plans in the repository.
  - Point 25: lint errors give the agent the remediation.
  - Point 28: custom linters and structural tests for the architecture.
  - Point 35: few gates that block a merge.
  - Point 40: "we promote the rule into code".
  - Point 41: `QUALITY_SCORE.md`: a grade and a trend for each layer.
- [3] Kiro, "Specs" (documentation): https://kiro.dev/docs/specs/
  - Point 2: requirements, design and tasks.
  - Point 7: requirements in EARS.
  - Point 11: an approval after the requirements and after the design.
  - Point 14: tasks.
- [4] cc-sdd: https://github.com/gotalab/cc-sdd
  - Point 2: requirements, design and tasks.
  - Point 7: requirements in EARS.
- [5] Jesse Vincent, superpowers, the skill "using-superpowers":
  https://github.com/obra/superpowers/blob/main/skills/using-superpowers/SKILL.md
  - Point 3: a start skill that selects the next skill.
- [6] GitHub Spec Kit, the spec template:
  https://raw.githubusercontent.com/github/spec-kit/main/templates/spec-template.md
  - Point 4: `FR-001`.
  - Point 8: a mandatory part for measurable limits.
  - Point 16: `[NEEDS CLARIFICATION]` marks.
- [7] ISO/IEC/IEEE 29148:2018, "Systems and software engineering - Life cycle processes -
  Requirements engineering": https://www.iso.org/standard/72089.html
  - Point 4: a unique ID for each requirement.
- [8] Google, "Launch Coordination Checklist", in "Site Reliability Engineering":
  https://sre.google/sre-book/launch-checklist/
  - Point 6: the Launch Coordination Checklist.
- [9] Anthropic, "Best practices for Claude Code" (documentation):
  https://code.claude.com/docs/en/best-practices
  - Point 7: "Interview me until you could write the spec".
  - Point 22: a fresh session builds from the spec.
  - Point 26: deny rules hold in every permission mode.
  - Point 40: a rule for "Anything you've had to correct twice already".
- [10] A. Mavin, P. Wilkinson, A. Harwood and M. Novak, "Easy Approach to Requirements Syntax
  (EARS)", IEEE International Requirements Engineering Conference, 2009:
  https://research.manchester.ac.uk/en/publications/easy-approach-to-requirements-syntax-ears/
  - Point 7: the syntax of a requirement.
- [11] G. Adzic, "Specification by Example", Manning, 2011:
  https://gojko.net/books/specification-by-example/
  - Point 7: acceptance examples.
- [12] S. Fakhoury, A. Naik, G. Sakkas, S. Chakraborty and S. K. Lahiri, "LLM-Based Test-Driven
  Interactive Code Generation: User Study and Empirical Evaluation", IEEE Transactions on Software
  Engineering, 2024: https://arxiv.org/abs/2404.10100
  - Point 7: concrete tests that the user approves make the intent clear.
- [13] M. Fowler, "Ubiquitous Language", 2006:
  https://martinfowler.com/bliki/UbiquitousLanguage.html
  - Point 7: the ubiquitous language of Domain-Driven Design.
- [14] Google, "Service Level Objectives", in "Site Reliability Engineering":
  https://sre.google/sre-book/service-level-objectives/
  - Point 8: service level objectives.
- [15] SEI, "ADD 3.0: Rethinking Drivers and Decisions in the Design Process":
  https://sei.cmu.edu/library/add-30-rethinking-drivers-and-decisions-in-the-design-process/
  - Point 10: Attribute-Driven Design 3.0.
- [16] Microsoft, "Shift testing left with unit tests":
  https://learn.microsoft.com/devops/develop/shift-left-make-testing-fast-reliable
  - Point 10: test levels, and each test at the lowest level possible.
  - Point 25: the levels L0 to L2 run before each commit.
  - Point 30: test levels.
  - Point 44: reliable tests.
- [17] GitHub Spec Kit, "Workflows" (documentation):
  https://github.github.com/spec-kit/workflows/overview.html
  - Point 11: a human review after each step.
- [18] K. Schwaber and J. Sutherland, "The Scrum Guide", 2020:
  https://scrumguides.org/scrum-guide.html
  - Point 12: no change that puts the Sprint Goal at risk.
  - Point 13: the Product Owner orders the Product Backlog.
  - Point 43: an item that does not meet the Definition of Done cannot be released, and it returns
    to the Product Backlog.
- [19] OpenAI, "Run long horizon tasks with Codex":
  https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
  - Point 12: "Keep diffs scoped (don't expand scope)".
- [20] Anthropic, "Effective harnesses for long-running agents":
  https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
  - Point 14: a list of features, one feature at a time.
  - Point 24: "It is unacceptable to remove or edit tests".
- [21] GitHub Spec Kit, the tasks template:
  https://raw.githubusercontent.com/github/spec-kit/main/templates/tasks-template.md
  - Point 14: tasks.
- [22] K. Beck, "Canon TDD": https://newsletter.kentbeck.com/p/canon-tdd
  - Point 15: Canon TDD.
  - Point 22: Canon TDD.
  - Point 23: a new test fails first.
  - Point 33: a failing test before the fix.
- [23] Factory, "Missions" architecture, April 2026: https://factory.com/news/missions-architecture
  - Point 16: questions until the requirements are unambiguous.
- [24] Anthropic, "Measuring agent autonomy", February 2026:
  https://www.anthropic.com/research/measuring-agent-autonomy
  - Point 16: 35% of the stops of Claude are for a choice of approach and 13% for an unclear
    request.
  - Point 17: 12% of the stops are for credentials.
  - Point 18: 11% of the stops confirm an action.
- [25] Ambig-SWE, ICLR 2026: https://arxiv.org/abs/2502.13069
  - Point 16: with the full spec, up to 74% more tasks solved.
- [26] Taskmaster, "TDD workflow: AI agent integration":
  https://docs.task-master.dev/tdd-workflow/ai-agent-integration
  - Point 17: a `PREFLIGHT` step.
- [27] BMAD, "bmad-loop": https://github.com/bmad-code-org/bmad-loop
  - Point 17: it names environment faults.
  - Point 19: "No LLM in the control loop".
  - Point 35: `max_dev_attempts`, `deferred-work.md`.
  - Point 41: the tokens of each run.
- [28] Kiro, "Autonomous agent" (documentation): https://kiro.dev/docs/autonomous-agent/
  - Point 18: "Kiro never merges changes automatically".
- [29] Jesse Vincent, superpowers, the skill "subagent-driven-development":
  https://raw.githubusercontent.com/obra/superpowers/main/skills/subagent-driven-development/SKILL.md
  - Point 18: three of its four stop cases are such actions.
  - Point 21: the reviewer prompt.
  - Point 32: a fresh reviewer for each task.
- [30] The Ralph loop, "Ralph playbook": https://claytonfarr.github.io/ralph-playbook
  - Point 19: a shell loop that starts the agent again for each task.
- [31] Stripe, "Minions: Stripe's one-shot, end-to-end coding agents, Part 2":
  https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2
  - Point 19: a run as fixed code with agent steps.
- [32] An audit of a gated spec-driven workflow, November 2026: https://arxiv.org/abs/2611.05094
  - Point 19: the weak point was the orchestrator that runs and judges its own checks.
- [33] Jesse Vincent, "superpowers", a plugin for Claude Code: https://github.com/obra/superpowers
  - Point 21: the skills of the plugin.
  - Point 34: "Rulings, not stalls".
- [34] AgentCoder, a separate programmer and test designer: https://arxiv.org/abs/2312.13010
  - Point 22: a separate test writer: test accuracy 89.9% against 51.8%.
- [35] ImpossibleBench, ICLR 2026: https://arxiv.org/abs/2510.20270
  - Point 24: read-only tests stop the test edits.
- [36] Anthropic, the Claude Code hooks guide (documentation):
  https://code.claude.com/docs/en/hooks-guide
  - Point 25: Claude Code hooks.
- [37] Git, "githooks" (documentation): https://git-scm.com/docs/githooks
  - Point 25: the pre-commit hook.
- [38] GitHub, the hooks reference of Copilot (documentation):
  https://docs.github.com/en/copilot/reference/hooks-reference
  - Point 26: a `preToolUse` hook can deny a tool call.
- [39] SonarSource community, "S3776 - Reason for the current default value of 15":
  https://community.sonarsource.com/t/s3776-reason-for-the-current-default-value-of-15/127103
  - Point 27: cognitive complexity 15.
- [40] M. Muñoz Barón, M. Wyrich and S. Wagner, "An Empirical Validation of Cognitive Complexity as
  a Measure of Source Code Understandability", ESEM 2020: https://arxiv.org/abs/2007.12520
  - Point 27: cognitive complexity follows the time to understand code.
- [41] Code Climate, "Maintainability" (documentation):
  https://docs.codeclimate.com/docs/maintainability
  - Point 27: limits for each function.
- [42] MSR 2026, a study of 806 repositories that use Cursor, against 1,380 controls:
  https://arxiv.org/abs/2511.04427
  - Point 27: complexity +42%.
- [43] SonarSource, "Introduction to quality gates" (documentation):
  https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-quality-gates/introduction-to-quality-gates
  - Point 28: 3% duplicated lines in new code.
- [44] GitClear, "AI Copilot Code Quality: 2025":
  https://www.gitclear.com/ai_assistant_code_quality_2025_research
  - Point 28: copied lines from 8.3% to 12.3% of the changed lines, 2021 to 2024.
- [45] BMAD, "Test Architect (TEA) Overview":
  https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/explanation/tea-overview/
  - Point 29: the trace step of its test architect.
- [46] T. Winters, T. Manshreck and H. Wright, "Software Engineering at Google", chapter "Test
  Doubles": https://abseil.io/resources/swe-book/html/ch13.html
  - Point 30: real parts before test doubles.
- [47] StrongDM, "Software Factory", February 2026: https://factory.strongdm.ai/
  - Point 30: copies of external services.
  - Point 37: end-to-end scenarios outside the codebase, as a holdout set.
- [48] Anthropic, a migration of an API to Rust, November 2026:
  https://www.anthropic.com/engineering/migrating-api-to-rust
  - Point 30: 98% of the tests passed, and about 25% of the production inputs matched.
- [49] Google, "Practical Mutation Testing at Scale: A view from Google":
  https://research.google/pubs/pub50658/
  - Point 31: mutants on the changed lines only, shown in the code review.
  - Point 42: mutants on the changed lines only.
- [50] C. Foster, M. Harman et al., Meta, "Mutation-Guided LLM-based Test Generation at Meta", FSE
  2025: https://arxiv.org/abs/2501.12862
  - Point 31: an AI writes a test for each surviving mutant, and the engineers accepted 73% of these
    tests.
- [51] Anthropic, "Harness design for long-running application development", March 2026:
  https://www.anthropic.com/engineering/harness-design-long-running-apps
  - Point 32: agents "reliably skew positive when grading their own work".
  - Point 45: an evaluator session that uses the running app.
- [52] Anthropic, AI code migration, July 2026: https://claude.com/blog/ai-code-migration
  - Point 32: two reviewers in separate contexts.
- [53] METR, "Many SWE-bench-passing PRs would not be merged into main", March 2026:
  https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/
  - Point 32: maintainers refused about half of the agent PRs that passed the tests.
- [54] N. Mündler, M. N. Müller, J. He and M. Vechev, "SWT-Bench: Testing and Validating Real-World
  Bug-Fixes with Code Agents", NeurIPS 2024: https://arxiv.org/abs/2406.12952
  - Point 33: keeping only the fixes that turn their own failing test into a passing one doubled the
    share of correct fixes of SWE-Agent.
- [55] GSD Core, "Commands":
  https://raw.githubusercontent.com/open-gsd/gsd-core/main/docs/COMMANDS.md
  - Point 34: it decides reversible details and logs them.
- [56] M. Nygard, "Documenting Architecture Decisions", 2011:
  https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
  - Point 34: architecture decision records.
- [57] M. Adnan and C. C. N. Kuhn, "The Debugging Decay Index: Rethinking Debugging Strategies for
  Code LLMs", 2025: https://arxiv.org/abs/2506.18403
  - Point 35: most models lose 60 to 80% of their power to repair within 2 to 3 tries, and a fresh
    start helps.
- [58] Microsoft, an AI-led SDLC with an end-to-end agentic pipeline (Apps on Azure blog):
  https://techcommunity.microsoft.com/t5/apps-on-azure-blog/an-ai-led-sdlc-building-an-end-to-end-agentic-software/ba-p/4491896
  - Point 36: CodeQL in its pipeline.
- [59] OWASP, "Secure Coding with AI Cheat Sheet":
  https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html
  - Point 36: a dependency audit before each merge of AI code.
- [60] E. K. Smith, E. T. Barr, C. Le Goues and Y. Brun, "Is the Cure Worse Than the Disease?
  Overfitting in Automated Program Repair", ESEC/FSE 2015:
  https://www.cs.washington.edu/homes/brun/pubs/pubs/Smith15fse.pdf
  - Point 37: held-out tests show a repair that fits only the given tests.
- [61] M. Fowler, "Continuous Integration":
  https://martinfowler.com/articles/continuousIntegration.html
  - Point 38: continuous integration.
- [62] Jesse Vincent, superpowers, the release notes:
  https://raw.githubusercontent.com/obra/superpowers/main/RELEASE-NOTES.md
  - Point 39: it counts the questions in the tests of a release: from 41 to 23. The research found
    no workflow that publishes the three counts.
  - Point 40: a measured fault becomes a change: commits to main without permission in 21 of 21
    runs, then in 0 of 21.
  - Point 41: a measure for each change to the workflow.
- [63] DORA, the research program of Google Cloud on software delivery: https://dora.dev/
  - Point 41: the change failure rate.
- [64] Stryker Mutator, StrykerJS "Configuration", the option "thresholds" (documentation):
  https://stryker-mutator.io/docs/stryker-js/configuration/
  - Point 41: a mutation score of 80% or more is "high" by default.
- [65] CalVer, "Calendar Versioning": https://calver.org/
  - Point 43: a date as the version.
- [66] R. Vir, Columbia University DAPLab, "9 critical failure patterns of coding agents", January
  2026:
  https://daplab.cs.columbia.edu/general/2026/01/08/9-critical-failure-patterns-of-coding-agents.html
  - Point 27: agents hide errors: "The agent prioritizes execution over correctness."
  - Point 32: code that catches an error and only writes it to a log.
- [67] G. Orlanski et al., "SlopCodeBench: Benchmarking How Coding Agents Degrade Over Long-Horizon
  Iterative Tasks", 2026: https://arxiv.org/abs/2603.24755
  - Point 27: agent code is 2.3 times more verbose than human code, and a prompt about quality
    does not slow the decay.
- [68] Google, "What to look for in a code review" (Engineering Practices):
  https://google.github.io/eng-practices/review/reviewer/looking-for.html
  - Point 32: a reviewer looks for over-engineering, and a comment says why, not what.
- [69] Anthropic, "Prompting best practices" (documentation):
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
  - Point 32: a tendency to add files, abstractions and flexibility that nobody asked for.
- [70] Python, "PEP 8 - Style Guide for Python Code": https://peps.python.org/pep-0008/
  - Point 32: "Comments that contradict the code are worse than no comments."
- [71] W. Macke and M. Doyle, "Testing the Effect of Code Documentation on Large Language Model Code
  Understanding", NAACL 2024 Findings: https://arxiv.org/abs/2404.03114
  - Point 32: wrong documentation decreases the code understanding of an LLM, and missing
    documentation does not.

<p align="right"><a href="#contents">↑ Up</a></p>
