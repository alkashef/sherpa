# Principles

## Aim

**Sherpa** is a spec-driven-development workflow, designed to build software that is:

1. Written with **zero lines of code** by the developer.
2. **Production-level**: not prototype or a demo.
   - Production means: people other than the author depend on the software for a real
     purpose, in conditions that the author does not control, and the author is not there.
   - Production-level does not mean zero bugs. It fails rarely, it fails visibly, and it
     does not destroy what the user has.
   - Production has four parts for each type of software.
     - Dependence: a failure costs somebody other than the author. The cost is money, time, data
       or trust.
     - Absence: the author is not there. The software explains itself, and it fails with a clear
       message.
     - Conditions: the input, the machine and the load are those of the user.
     - Time: the software runs for months or years. The data of the user survives a crash and an
       update.
3. **High-quality**: correct, readable, tested and maintainable.

## Scope

**Sherpa is for Claude Code only.**

- Meaning: Sherpa uses the features of Claude Code: skills, rules files, permissions, hooks
  and headless sessions. It does not support a different AI coding assistant, and nobody adds
  that support unless the developer asks. The one exception today is the test session: the
  setting `test_writer` can name a different assistant. The method (spec, design, plan,
  checks) stays free of Claude-specific words where that costs nothing.
- Reason: the skill, the rules files, the permissions, the hooks and the runner all use
  features of Claude Code. Support for a second assistant needs a second version of each
  part, with its own tests. A framework for all assistants stays the ideal, and the limit is
  the current decision.
- Example: a new step must refuse an edit while a run is in progress. Sherpa uses a hook of
  Claude Code for that. It does not write a second version for a different assistant.

## From intent to software: workflow at a glance

The human says what to build, and the AI builds it in six steps. Each step answers one question.
The spec-driven development (SDD) loop revolves mainly around the first three steps and their
documents: spec, design and plan. All of these are iterative.

The first three steps each make one document, and each fact is in one document only:

1. **Spec** (`spec.md`): **what** must the software do? The AI writes it from the answers of the
   human, and the human approves it.
2. **Design** (`design.md`): **how** does the AI build it: modules, interfaces, data and test
   levels? The AI writes it from the decisions of the human, and the human approves it.
3. **Plan** (`plan.md`): in which **order** does the AI build it: milestones and their build steps?
   The AI writes it. It needs no approval: the start of the run is the go.

In the last three steps, the AI runs the plan alone. Each step is a new session:

4. **Test**: **what** shows that the code is right? A session writes the tests from the spec and the
   design, before the code exists.
5. **Build**: **which** code passes the tests? A second session writes it, and it cannot change a
   test.
6. **Review**: **what** did the tests miss? A session that wrote no test and no code compares the
   code with the spec and the design.

The workflow keeps 3 documents, and not one, for these reasons:

- **Intent**: the human owns the spec, so the spec is apart from all that the AI decides.
- **Quality**: the design is the explicit statement of the architecture decisions. It is apart
  from the spec, so the human examines and approves it separately. From the design, the human
  also judges the quality of the software that the AI builds.
- **Independence**: the test session writes the tests from the spec and the design, so the build
  steps are in a different document, the plan.
- **Life**: the spec and the design stay for the life of the product. The plan holds only the work
  that is left, and it ends with its version.

## Definitions

- **Check**: A check examines a result.

- **Test**: A test is code that runs the software and compares the result with an expected result.
  A test shows that the code agrees with the spec only if the test is correct.

- **Linter**: A linter is a tool that reads the code, does not run it, and reports faults and breaks of
  style rules. Examples of style rules:
  - Line length: a line has a maximum of 100 characters.
  - Names: all function names use one form, for example `get_total` and not `getTotal`.
  - Import order: first the standard library, then external packages, then project modules.

- **Type check**: A type check reads the code, does not run it, and reports each value that has the
  wrong type.

- **Hook**: A hook is a command that runs automatically at a set event, for example after an edit or
  before a commit. A hook that runs before an action can refuse it.

- **Script**: A script is a file of commands that does the same steps in each run, for example
  `scripts/check.py`.

- **Proof**: A proof is the answer of a deterministic check: a tool that gives the same answer for the
  same input. Only a proof makes a result count. Deterministic checks can be either of the following: a test, a linter, a type checker, a hook, or a script.

- **Evidence**: An evidence is a finding that supports a statement but does not prove it.

- **Review**: A review is a check by an AI run that wrote no test and no code. It compares the code
  with the spec and the design. A second review of the same result can give a different answer, so a
  review gives evidence, not a proof. A review finds faults that no tool finds, but it can also miss
  one.

- **Human test**: In a human test, the human uses a screen and compares it with the spec. It
  replaces a proof where no tool can prove the result.

## Units

- **Session**: A session is one run of the AI with its own context.

- **Milestone**: A milestone is a set of sessions that builds a few requirements, with their tests and
  code.

- **Version**: A version is a set of milestones that builds one approved scope of the spec.

- **Release**: A release is a set of versions that the users get.

- The chain: A release has several versions, a version has several milestones and review sessions,
  and a milestone has several sessions. The checks become deeper with each unit. These units are the
  target: today, one release ends one version.

- **Definition of done**:

  | Unit      | Definition of done                                                                                          |
  | --------- | ----------------------------------------------------------------------------------------------------------- |
  | Session   | The check of its step passes: tests fail for a valid reason, code passes them, or a review gives its report |
  | Milestone | The fast checks pass: the static checks and the tests of its change                                         |
  | Version   | The full checks pass, run one time: all tests, and reviews by sessions that did not write the code          |
  | Release   | The real-world checks pass (the installed package and the live services), and the human gives a go          |

- The reasons for four units:
  - Independence: a milestone has separate sessions, so no session checks its own work.
  - Cost: the fast checks keep each milestone short, and the deep checks run one time for each
    version.
  - Proof: some faults show only when the parts work together, or with a real service. The
    version and the release find them.
  - Intent: the human owns each release, so the human ends it.

## The principles

The principles are the fixed part of Sherpa. A skill, a script or a step can change, but each
change must obey them.

1. **Intent. The human owns the intent: what to build and when to release it. The AI writes the spec from that intent. A spec, or a change to it, counts only after the human approves it.**
   - Meaning: a session that finds a gap or a fault in the spec does not correct it. The session reports it, and the human decides.
   - Reason: no check can prove that the spec is what the human wants. A test proves only that the code agrees with the spec. A session that can change the spec can make wrong work correct: it changes the target and not the work.

2. **Method. The AI writes the design, the plan, the tests and the code, and builds the software.**
   - Meaning: the human writes no code and no test. The human gives the intent in natural
     language: answers, decisions and approvals. The AI makes the design, the plan, the tests and
     the code from them. When a result is wrong, the human does not repair the file by hand. The
     human reports the fault or changes an input, and the AI does the work again.
   - Example: a function returns a wrong total. The human does not edit the function. The human
     reports the fault. Then one session writes a test that fails, and one session repairs the
     code.

3. **Proof. A result counts only when a deterministic check confirms it.**
   - Meaning: a deterministic check is a tool that gives the same answer for the same input: a
     test, a linter, a type checker, a hook or a script. The report of a session is not a result.
     "The tests pass" counts only after the workflow runs the tests and reads their exit code. A
     rule that a tool can enforce goes into the configuration of that tool, not into prose. The
     one exception is a result that no tool can prove: the human checks it in a human test.
   - Conditions: a deterministic check gives a proof only if it obeys three conditions.
     - Independent: the session that made the result did not write the check, and it cannot
       change the check.
     - Direct: the workflow runs the check and reads its result. It does not use the report of a
       session about its own work.
     - Current: the check ran on the files as they are now. A change to a file ends the proof.
   - Limit: a proof shows only that the result agrees with the check. No proof shows that the spec
     is what the human wants. An approval is also not a proof: it is a decision of the human (an intent).
   - Reason: the output of an AI is probabilistic. The same prompt can give two different
     outputs, and a session can report a success that did not occur. Deterministic checks put a
     limit on that risk.
   - Example: a build session reports that all tests pass. The runner does not use that report.
     It runs the linters, the type checks and the tests itself, and the milestone continues only if
     they pass.

4. **Independence. No session checks its own work. One session writes the tests, one writes
   the code, and one reviews it.**
   - Meaning: a session is one run of the AI with its own context. The test session writes the
     tests from the spec and the design, and it does not see the code. The build session writes
     the code, and it cannot change a test. A third session, which wrote no test and no code,
     reviews the result.
   - Reason: a session that checks its own work repeats its own error. If it reads a requirement
     incorrectly, it writes that error into the code and into the test, and the test passes. A
     session that can change a test can also make a failing test pass with no repair of the
     code. A separate session does not share the context, so it does not share the error.
   - Example: the spec says "round to 2 decimals", and the build session truncates the number.
     If that session writes the test, the test expects the truncated value and passes. A
     separate test session takes the expected value from the spec. Thus the test fails until the
     code is correct.

5. **Autonomy. The human approves before a run and reviews after it. During a run, the AI
   works alone, with zero stops and zero interruptions, even if that costs more time and more
   tokens.**
   - Target: zero stops and zero interruptions are the end in mind. Today, the target is the
     minimum: a run interrupts the human the minimum number of times, and the human waits the
     minimum time. Sherpa measures the two and improves them toward zero. A run does not skip a
     requirement.
   - Workflow: the design of the workflow must make sure that the human is not interrupted, and
     that the build never waits for a human. The human takes all decisions and gives all approvals
     for a run before it starts. After the start, the workflow has no step that interrupts the
     human. The design names each library, service and permission that the run needs.
   - Meaning: the work of the human is at the two ends of a run. Before the run, the human
     approves the spec and the design, and gives the run all that it needs. During the run, a
     session does not ask a question. For each open decision, it selects the most conservative
     option, records the decision and continues. When a task needs an action that the session
     must not do, the session does not drop the requirement of that task. It records the reason
     and continues with other work, and the requirement stays in the plan. After the run, the
     human reads the decisions, the findings and the requirements that stay in the plan.
   - Stops: the workflow plans none. A hook or a permission refuses a forbidden action before it
     occurs. Then the run continues with other work, and the requirement stays in the plan. A
     stop that occurs in a run counts against the target. The run records it with its cause, so
     that a change to Sherpa can remove the cause.
   - Reason: each stop costs the time of the human, and the run waits. A blocked task delays only
     its own requirement, because the run continues with the other work. The human answers all
     the questions one time, after the run.
   - Example: the package server does not answer, so one library does not install. The session
     does not stop. It records the reason and builds the other requirements. The requirement that
     needs the library stays in the plan, and the human gets the reason at the end of the run.

6. **Cost. Proof comes before time and tokens. For the same proof, the shortest time wins.**
   - Meaning: the cost of a run is its time and its tokens. The principle sets an order. First,
     no change removes or weakens a check to decrease the time or the tokens. That applies to a
     proof and to the evidence of a review. Second, when two methods give the same proof, Sherpa
     uses the faster one. Thus a change for speed must show that the proof stays the same.
   - Reason: the objective of Sherpa is production-level software, so wrong software that is
     ready fast has no value. But time that adds no proof is waste. A check that runs two times
     on the same files proves nothing new.
   - Example: the commit hook does not run the tests again when they passed on the same files
     and the same installed packages. The proof is the same, and the commit is faster. A run
     without the review is also faster, but it loses the evidence of the review, so Sherpa does
     not permit it.

7. **Simplicity. Do not over-engineer. Thin evidence (one case, or none) makes no general
   rule. Repair the case, and wait for a second one.**
   - Meaning: a new rule, check or step needs evidence, and evidence is a fault that occurred.
     One fault is thin evidence. A fault that somebody only expects is no evidence. With thin
     evidence, Sherpa repairs that one case and records the idea. It makes the general rule or
     check when a second case shows the same fault.
   - Reason: each rule and each check costs time in each later run, and each one can fail or
     stop a run. A rule from one case frequently fits only that case. Then all projects pay for
     it, and one project gets the benefit.
   - Example: one run stops because a test waits for a network call that does not return. The
     repair is in that test. A general check against network calls waits until a second run
     shows the same fault.

8. **Measurement. Sherpa measures each run: its stops, its bugs, its time and its tokens. A
   change to Sherpa is an improvement only when a measure shows it. This is an engineering
   approach, and it guides the design of Sherpa.**
   - Meaning: each run records its numbers: each stop and its cause, each bug that a later step
     or a user finds, the time of each session and each check, and the tokens. A principle gets
     a measure with a target where that is possible: the stops for Autonomy, and the time and
     the tokens for Cost. A change to Sherpa names the measure that it must move, and the next
     runs show the result. A number from one project is thin evidence (principle 7).
   - Reason: without a measure, "better" is an opinion. Proof checks the software, and
     Measurement checks Sherpa itself. The measures also give the evidence that Simplicity
     asks for.
   - Example: a change removes the second run of the full tests in a milestone. The time of a
     milestone must decrease, and the bugs after the merge must not increase. If the bugs
     increase, the change is not an improvement, and Sherpa reverts it.

## Trade-off

**If a run costs much time and many tokens, it must not stop at all, and the
quality of its result must be very high.**

- Meaning: cost, stops and quality are one trade. Sherpa accepts a high cost only when the
  run gives two things for it: no stop, and very high quality. Quality means software that is
  correct, readable, tested and maintainable. This section gives no number for a high cost.
- Reason: a high cost must buy something. It buys a run that needs no human, and a result
  that the human can trust. A run that is expensive and also waits for the human has two
  costs: the tokens, and the time of the human. A run that is expensive and gives faults has
  no gain for its cost.
- Example: a run of 6 hours finds, in hour 2, a question that only the human can answer. The
  run does not wait. It records the question, continues with the work that does not need the
  answer, and gives the question to the human at the end.

## Design choices

### Open issues

The points to decide about the aim and the principles. Each point has a number. A decision that
says what an aim means goes into the Aim section. A decision that changes a principle goes into
that principle. A design choice that the developer approves goes into the sub-section "Agreed",
in the form of that sub-section.

4. **Proof:** add a check of the tests (mutation tests, a test for each requirement), because a
   proof needs correct tests.
5. **Proof:** add hidden tests that the build session never sees, so that code fitted to the
   visible tests fails.
6. **Review:** make a failing test from each finding, so that evidence becomes proof.
7. **Intent:** require an ID and an acceptance example for each requirement, so that the test
   session does not guess.
8. **Method:** prove "zero lines of code" with a tool, because principle 3 asks for that.
9. **Autonomy:** state that a skipped requirement keeps the version open, so that "no stop"
   cannot hide missing work.
10. **Cost:** add a cap on the repair rounds, so that a run with no stop also has an end.
11. **Measurement:** give each aim a measure and a target, because today only Autonomy and Cost
    have them.

### Agreed

This sub-section gives the design of Sherpa as a design from the start. It holds each choice that
the developer approved, and each choice that Sherpa already has. Each point says only what Sherpa
does. A number in square brackets, such as [1], points to a source in the section "References". The
sub-items of a point give the aims and the principles that it serves.

#### Before the run:

12. **Project start:** a skill sets up an empty folder as a new project [1]. It writes the rules,
    the docs, the skills and the tool configs, the same in every project [2]. It also creates a
    conda environment and a GitHub repository.
    - Aims: zero lines of code, high-quality.
    - Principles: Method, Proof.

13. **Three documents:** the spec says what to build, the design says how, and the plan gives the
    order [1, 3, 4]. Each fact is in one file only. Git keeps the finished work, not the docs.
    - Aims: high-quality.
    - Principles: Intent, Independence.

14. **One way in:** one skill (`/sherpa`) reads the state of the docs and what the human asks. It
    names the next step and starts the skill of that step [5].
    - Aims: zero lines of code.
    - Principles: Method.

15. **Stable IDs:** each requirement has an ID (`AREA-NNN` or `NFR-NNN`) [6, 7], each acceptance
    example an `EX-NNN`, and each design decision a `DEC-NNN`. Nobody renumbers or reuses an ID. The
    plan, the tests and the code name these IDs.
    - Aims: high-quality.
    - Principles: Intent, Proof.

16. **Three requirements for each project:** for each project, Sherpa collects three requirements:
    who depends on the software, what the pressure is, and what a failure costs.
    - Aims: production-level.
    - Principles: Intent.

17. **Launch checklist:** when the AI writes the spec, it first asks the human who depends on the
    software, and what a failure costs (point 16). Then it asks about each of these parts of the
    pressure [8]: capacity and performance, reliability and failover, monitoring, security, external
    dependencies, release and rollback. Each answer becomes a requirement, or "not applicable" with
    a reason.
    - Aims: production-level.
    - Principles: Intent, Autonomy.

18. **Spec by interview, in EARS:** the AI interviews the human, one question at a time [9]. Each
    requirement is one EARS statement [3, 4, 10] that a test can check without the design. The
    acceptance examples [11] give the most likely cases first, then the edge cases. A glossary gives
    each term one name [12].
    - Aims: zero lines of code, high-quality.
    - Principles: Intent, Proof.

19. **Pressure limits in the spec:** each spec states its pressure limits as requirements, with a
    number where a number is possible [6, 13].
    - Aims: production-level.
    - Principles: Intent, Proof.

20. **Screens before the approval:** for an app with a user interface, the AI designs each screen as
    one plain HTML file on the draft spec. The requirements that a screen needs go into the spec.
    - Aims: zero lines of code.
    - Principles: Intent.

21. **Design with named parts:** the design shows the components and their interfaces, the data
    model and the module boundaries [14]. It names each library and each external service in a
    table, and a row is the approval of the human. It gives each requirement a test level: `unit`,
    `e2e`, `ui` or `live` [15].
    - Aims: production-level, high-quality.
    - Principles: Intent, Proof, Autonomy.

22. **One approval for each document:** the human approves the whole spec one time, then the whole
    design one time [3, 16], on a local page (the dashboard). The plan needs no approval: the start
    of the run is the go.
    - Aims: zero lines of code.
    - Principles: Intent, Autonomy.

23. **No going back:** a stage that the human approved does not open again for a new wish [17, 18].
    The wish goes to the unapproved ideas (point 24), for the next version.
    - Aims: none directly.
    - Principles: Intent, Autonomy.

24. **Unapproved ideas:** one file, `docs/unapproved-ideas.md`, holds each idea that nobody
    approved [17]. The AI adds an idea in one line when the human asks, and it adds each wish that
    comes after the approval of its stage. Nobody designs, plans, tests or builds from an idea. An
    idea becomes work only through the spec, the design or the plan step, with the approval of that
    step. The skill that takes an idea up deletes its entry.
    - Aims: none directly.
    - Principles: Intent, Autonomy.

25. **Plan of milestones:** the plan divides the work into milestones [2, 3, 19, 20]. Each milestone
    names its requirement IDs, the module that owns the change, its tests, its build and its gate. A
    milestone gets a human test only when no tool can prove its result.
    - Aims: high-quality.
    - Principles: Proof, Independence.

26. **Each fix is a milestone:** a fix, also a small one, is a milestone. Its first test fails while
    the fault is there [21].
    - Aims: zero lines of code, high-quality.
    - Principles: Method, Proof.

27. **Question gate:** the run does not start while the spec or the design has an open
    question [6, 22, 23, 24], or while the spec, the design and the plan disagree on an ID.
    - Aims: none directly.
    - Principles: Autonomy, Intent.

28. **Preflight check:** a script proves that each library, service, credential and permission of
    the design is available [23, 25, 26]. It also starts each browser of the `ui` tests, and it runs
    the checks on the base branch.
    - Aims: none directly.
    - Principles: Autonomy.

29. **No action that needs a confirmation:** the run works on its own branch, and it does not push,
    merge or publish [23, 27, 28].
    - Aims: none directly.
    - Principles: Autonomy, Intent.

#### During the run:

30. **Script as the driver:** a script starts each session and sets its time limit [29, 30]. The
    script runs each check and reads its exit code [26, 31].
    - Aims: none directly.
    - Principles: Autonomy, Proof.

31. **The existing runner:** Sherpa keeps its runner, `scripts/milestones-runner.py`, as the script
    of point 30, and changes it only where an agreed point asks for it. The human starts it from a
    terminal. It runs the milestones of the plan in order, each in its own branch. For each
    milestone, it starts headless sessions with the model and the effort that the plan gives: the
    test session, the build session, the review session and the repair sessions. It runs the checks
    itself between the sessions. It runs the start checks before the first milestone, stops a
    session that passes its time limit, and tries a session again when it did not finish. It shows a
    live table of the run, and it writes the time and the tokens of each session to logs.
    - Aims: zero lines of code, high-quality.
    - Principles: Autonomy, Proof, Independence, Measurement.

32. **superpowers skills where they fit:** Sherpa uses a skill of the superpowers plugin where it
    fits a step [32], and keeps its own skill where superpowers breaks an agreed point. The fits:
    `systematic-debugging` for each failure, `verification-before-completion` before the report of a
    build or repair session, the reviewer prompt in the review session [28], and the rulings in the
    decision record. Three skills do not fit. `test-driven-development` does not fit the build
    session, because that session cannot change a test (point 35). The menu of
    `finishing-a-development-branch` asks the human. `brainstorming` in a headless session waits for
    a human who does not answer. Each project holds one pinned version of the plugin, and the runner
    loads it.
    - Aims: high-quality.
    - Principles: Autonomy, Proof, Simplicity.

33. **Test session without the code:** a session writes the tests of a milestone from the spec and
    the design, before the code [9, 21, 33]. It works in a temporary folder with no `src/` and no
    `.git`. A different AI can write the tests.
    - Aims: high-quality.
    - Principles: Independence, Proof.

34. **Tests checked before the build:** the script checks the tests before the build. Each new test
    fails for a valid reason [21], and each older test passes. A test that also fails on the commit
    before the milestone is an older fault.
    - Aims: high-quality.
    - Principles: Proof.

35. **Locked tests:** the build session cannot change a file in `tests/` [19, 34]. It reports a test
    fault, and a test session changes the test only when it agrees.
    - Aims: high-quality.
    - Principles: Independence, Proof.

36. **Hooks at each edit and each commit:** after each edit, the linter fixes the file and reports
    the rest [2, 35]. Before each commit, all checks and tests run, and a failure refuses the
    commit [36]. The commit hook does not run the tests again when they passed on the same files and
    the same packages.
    - Aims: high-quality.
    - Principles: Proof, Cost.

37. **Guard rails:** permission rules refuse a forbidden action, a way around the hooks, a read of
    the secrets file and an install [9, 37]. The runner refuses each edit of the spec. A session
    loads only the settings and the servers of the project. A hook refuses an edit in a chat while a
    run works.
    - Aims: production-level.
    - Principles: Intent, Autonomy, Proof.

38. **Limits for each function:** a linter refuses a function with a cyclomatic complexity over 8, a
    cognitive complexity over 15 [38, 39], more than 4 parameters, or more than 20 lines (15
    statements in Python) [40, 41]. It also checks the names and the docstrings. Tools: ruff,
    ESLint, `complexipy`, ESLint `sonarjs`.
    - Aims: high-quality (readable).
    - Principles: Proof.

39. **Limits for the structure:** a check refuses a crossing of the module boundaries of the
    design [2], an import cycle, a second class in a file, and duplicated lines over 3% [42, 43].
    Tools: `scripts/check.py`, ESLint, `import-linter`, `jscpd`. The targets come from tools that
    many teams use, not from the numbers of one project.
    - Aims: high-quality (maintainable).
    - Principles: Proof.

40. **Requirement coverage:** a script proves that each requirement of a milestone, and each of its
    acceptance examples, has a test or a manual check [44].
    - Aims: high-quality.
    - Principles: Proof, Intent.

41. **Real local parts, then live checks:** a milestone uses real local parts, such as a database
    file in a temporary folder, and a fake only for an external service [15, 45, 46]. It calls no
    live service and uses no real user data. After the run, a script runs the live checks with a
    test account [47], under a budget ceiling that the human approves.
    - Aims: production-level.
    - Principles: Proof, Autonomy, Cost.

42. **Review session:** a new session, which wrote no test and no code, reviews the diff of the
    milestone in a temporary worktree [28, 48, 49]. It compares the code with the spec and the
    design. It also finds what no tool measures [50]: clever code, a function that does two things,
    and logic that the project already has in a different form. Repair sessions take its findings,
    and a last review checks the repairs.
    - Aims: high-quality (correct, readable).
    - Principles: Independence, Proof (a finding is evidence, not a proof).

43. **Decision record:** each decision of a session gets a record with the decision, the reason and
    the cost if it is wrong [32, 51, 52].
    - Aims: none directly.
    - Principles: Autonomy, Intent.

44. **Retry, then keep in the plan:** a blocked task gets a set number of attempts. Then the run
    continues with other work, and the task stays in the plan [26].
    - Aims: none directly.
    - Principles: Autonomy.

45. **Security scan:** the checks of a version include a security scan by a tool: a dependency audit
    and a secret scan [53, 54].
    - Aims: production-level.
    - Principles: Proof.

46. **Checks on a clean machine:** at each push, GitHub installs the project on a clean machine from
    its dependency files and runs all checks [55].
    - Aims: production-level.
    - Principles: Proof.

#### After the run:

47. **Three counts for each run:** the interruptions with their cause, the requirements that stay in
    the plan, and the questions at the end [56].
    - Aims: none directly.
    - Principles: Measurement, Autonomy.

48. **Cause list:** each interruption gets a repair of its case, and a cause that occurs two times
    gets a change to Sherpa [2, 9, 56].
    - Aims: none directly.
    - Principles: Simplicity, Measurement.

49. **Table of measures:** a page shows each measure with its value, its target and its trend over
    the milestones [2, 56]: the stops and their causes, the time and the tokens [26], the sessions
    and the repairs, the refused changes of the spec, the lines that no session wrote, the bugs
    after a merge, the change failure rate [57], the flaky tests, the branch coverage (80% or more),
    the requirement coverage (100%), and the measures of points 38 and 39.
    - Aims: zero lines of code, high-quality.
    - Principles: Measurement.

50. **Bug search before a release:** a session compares the code that changed since the last release
    with the spec and the design, with most attention on the lines that no test runs. It reads the
    dependency audit and the mutants that survived a mutation run [58]. Each bug becomes a fix
    milestone.
    - Aims: production-level, high-quality.
    - Principles: Proof, Independence.

51. **Release:** the human starts the release. A script builds it with the installed versions, tags
    it with the date [59], and adds a row to the list of releases. One release ends a version. After
    the first release, a change that breaks the data or an interface of a released version needs a
    decision that records the transition.
    - Aims: production-level.
    - Principles: Intent.

## References

The sources of the design choices, in the order of their first citation. Under each source, one line
for each point that cites it says what the point takes from it.

- [1] GitHub, "Spec Kit": https://github.com/github/spec-kit
  - Point 12: `specify init`.
  - Point 13: spec, plan and tasks.
- [2] OpenAI, "Harness engineering: leveraging Codex in an agent-first world", February 2026:
  https://openai.com/index/harness-engineering/
  - Point 12: the specs, the plans and the rules live in the repository.
  - Point 25: execution plans in the repository.
  - Point 36: lint errors give the agent the remediation.
  - Point 39: custom linters and structural tests for the architecture.
  - Point 48: "we promote the rule into code".
  - Point 49: `QUALITY_SCORE.md`: a grade and a trend for each layer.
- [3] Kiro, "Specs" (documentation): https://kiro.dev/docs/specs/
  - Point 13: requirements, design and tasks.
  - Point 18: requirements in EARS.
  - Point 22: an approval after the requirements and after the design.
  - Point 25: tasks.
- [4] cc-sdd: https://github.com/gotalab/cc-sdd
  - Point 13: requirements, design and tasks.
  - Point 18: requirements in EARS.
- [5] Jesse Vincent, superpowers, the skill "using-superpowers":
  https://github.com/obra/superpowers/blob/main/skills/using-superpowers/SKILL.md
  - Point 14: a start skill that selects the next skill.
- [6] GitHub Spec Kit, the spec template:
  https://raw.githubusercontent.com/github/spec-kit/main/templates/spec-template.md
  - Point 15: `FR-001`.
  - Point 19: a mandatory part for measurable limits.
  - Point 27: `[NEEDS CLARIFICATION]` marks.
- [7] ISO/IEC/IEEE 29148:2018, "Systems and software engineering - Life cycle processes -
  Requirements engineering": https://www.iso.org/standard/72089.html
  - Point 15: a unique ID for each requirement.
- [8] Google, "Launch Coordination Checklist", in "Site Reliability Engineering":
  https://sre.google/sre-book/launch-checklist/
  - Point 17: the Launch Coordination Checklist.
- [9] Anthropic, "Best practices for Claude Code" (documentation):
  https://code.claude.com/docs/en/best-practices
  - Point 18: "Interview me until you could write the spec".
  - Point 33: a fresh session builds from the spec.
  - Point 37: deny rules hold in every permission mode.
  - Point 48: a rule for "Anything you've had to correct twice already".
- [10] A. Mavin, P. Wilkinson, A. Harwood and M. Novak, "Easy Approach to Requirements Syntax
  (EARS)", IEEE International Requirements Engineering Conference, 2009:
  https://research.manchester.ac.uk/en/publications/easy-approach-to-requirements-syntax-ears/
  - Point 18: the syntax of a requirement.
- [11] G. Adzic, "Specification by Example", Manning, 2011:
  https://gojko.net/books/specification-by-example/
  - Point 18: acceptance examples.
- [12] M. Fowler, "Ubiquitous Language", 2006:
  https://martinfowler.com/bliki/UbiquitousLanguage.html
  - Point 18: the ubiquitous language of Domain-Driven Design.
- [13] Google, "Service Level Objectives", in "Site Reliability Engineering":
  https://sre.google/sre-book/service-level-objectives/
  - Point 19: service level objectives.
- [14] SEI, "ADD 3.0: Rethinking Drivers and Decisions in the Design Process":
  https://sei.cmu.edu/library/add-30-rethinking-drivers-and-decisions-in-the-design-process/
  - Point 21: Attribute-Driven Design 3.0.
- [15] Microsoft, "Shift testing left with unit tests":
  https://learn.microsoft.com/devops/develop/shift-left-make-testing-fast-reliable
  - Point 21: test levels.
  - Point 41: test levels.
- [16] GitHub Spec Kit, "Workflows" (documentation):
  https://github.github.com/spec-kit/workflows/overview.html
  - Point 22: a human review after each step.
- [17] K. Schwaber and J. Sutherland, "The Scrum Guide", 2020:
  https://scrumguides.org/scrum-guide.html
  - Point 23: no change that puts the Sprint Goal at risk.
  - Point 24: the Product Owner orders the Product Backlog.
- [18] OpenAI, "Run long horizon tasks with Codex":
  https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
  - Point 23: "Keep diffs scoped (don't expand scope)".
- [19] Anthropic, "Effective harnesses for long-running agents":
  https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
  - Point 25: a list of features, one feature at a time.
  - Point 35: "It is unacceptable to remove or edit tests".
- [20] GitHub Spec Kit, the tasks template:
  https://raw.githubusercontent.com/github/spec-kit/main/templates/tasks-template.md
  - Point 25: tasks.
- [21] K. Beck, "Canon TDD": https://newsletter.kentbeck.com/p/canon-tdd
  - Point 26: Canon TDD.
  - Point 33: Canon TDD.
  - Point 34: a new test fails first.
- [22] Factory, "Missions" architecture, April 2026: https://factory.com/news/missions-architecture
  - Point 27: questions until the requirements are unambiguous.
- [23] Anthropic, "Measuring agent autonomy", February 2026:
  https://www.anthropic.com/research/measuring-agent-autonomy
  - Point 27: 35% of the stops of Claude are for a choice of approach and 13% for an unclear
    request.
  - Point 28: 12% of the stops are for credentials.
  - Point 29: 11% of the stops confirm an action.
- [24] Ambig-SWE, ICLR 2026: https://arxiv.org/abs/2502.13069
  - Point 27: with the full spec, up to 74% more tasks solved.
- [25] Taskmaster, "TDD workflow: AI agent integration":
  https://docs.task-master.dev/tdd-workflow/ai-agent-integration
  - Point 28: a `PREFLIGHT` step.
- [26] BMAD, "bmad-loop": https://github.com/bmad-code-org/bmad-loop
  - Point 28: it names environment faults.
  - Point 30: "No LLM in the control loop".
  - Point 44: `max_dev_attempts`, `deferred-work.md`.
  - Point 49: the tokens of each run.
- [27] Kiro, "Autonomous agent" (documentation): https://kiro.dev/docs/autonomous-agent/
  - Point 29: "Kiro never merges changes automatically".
- [28] Jesse Vincent, superpowers, the skill "subagent-driven-development":
  https://raw.githubusercontent.com/obra/superpowers/main/skills/subagent-driven-development/SKILL.md
  - Point 29: three of its four stop cases are such actions.
  - Point 32: the reviewer prompt.
  - Point 42: a fresh reviewer for each task.
- [29] The Ralph loop, "Ralph playbook": https://claytonfarr.github.io/ralph-playbook
  - Point 30: a shell loop that starts the agent again for each task.
- [30] Stripe, "Minions: Stripe's one-shot, end-to-end coding agents, Part 2":
  https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2
  - Point 30: a run as fixed code with agent steps.
- [31] An audit of a gated spec-driven workflow, November 2026: https://arxiv.org/abs/2611.05094
  - Point 30: the weak point was the orchestrator that runs and judges its own checks.
- [32] Jesse Vincent, "superpowers", a plugin for Claude Code: https://github.com/obra/superpowers
  - Point 32: the skills of the plugin.
  - Point 43: "Rulings, not stalls".
- [33] AgentCoder, a separate programmer and test designer: https://arxiv.org/abs/2312.13010
  - Point 33: a separate test writer: test accuracy 89.9% against 51.8%.
- [34] ImpossibleBench, ICLR 2026: https://arxiv.org/abs/2510.20270
  - Point 35: read-only tests stop the test edits.
- [35] Anthropic, the Claude Code hooks guide (documentation):
  https://code.claude.com/docs/en/hooks-guide
  - Point 36: Claude Code hooks.
- [36] Git, "githooks" (documentation): https://git-scm.com/docs/githooks
  - Point 36: the pre-commit hook.
- [37] GitHub, the hooks reference of Copilot (documentation):
  https://docs.github.com/en/copilot/reference/hooks-reference
  - Point 37: a `preToolUse` hook can deny a tool call.
- [38] SonarSource community, "S3776 - Reason for the current default value of 15":
  https://community.sonarsource.com/t/s3776-reason-for-the-current-default-value-of-15/127103
  - Point 38: cognitive complexity 15.
- [39] M. Muñoz Barón, M. Wyrich and S. Wagner, "An Empirical Validation of Cognitive Complexity as
  a Measure of Source Code Understandability", ESEM 2020: https://arxiv.org/abs/2007.12520
  - Point 38: cognitive complexity follows the time to understand code.
- [40] Code Climate, "Maintainability" (documentation):
  https://docs.codeclimate.com/docs/maintainability
  - Point 38: limits for each function.
- [41] MSR 2026, a study of 806 repositories that use Cursor, against 1,380 controls:
  https://arxiv.org/abs/2511.04427
  - Point 38: complexity +42%.
- [42] SonarSource, "Introduction to quality gates" (documentation):
  https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-quality-gates/introduction-to-quality-gates
  - Point 39: 3% duplicated lines in new code.
- [43] GitClear, "AI Copilot Code Quality: 2025":
  https://www.gitclear.com/ai_assistant_code_quality_2025_research
  - Point 39: copied lines from 8.3% to 12.3% of the changed lines, 2021 to 2024.
- [44] BMAD, "Test Architect (TEA) Overview":
  https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/explanation/tea-overview/
  - Point 40: the trace step of its test architect.
- [45] T. Winters, T. Manshreck and H. Wright, "Software Engineering at Google", chapter "Test
  Doubles": https://abseil.io/resources/swe-book/html/ch13.html
  - Point 41: real parts before test doubles.
- [46] StrongDM, "Software Factory", February 2026: https://factory.strongdm.ai/
  - Point 41: copies of external services.
- [47] Anthropic, a migration of an API to Rust, November 2026:
  https://www.anthropic.com/engineering/migrating-api-to-rust
  - Point 41: 98% of the tests passed, and about 25% of the production inputs matched.
- [48] Anthropic, "Harness design for long-running application development", March 2026:
  https://www.anthropic.com/engineering/harness-design-long-running-apps
  - Point 42: agents "reliably skew positive when grading their own work".
- [49] Anthropic, AI code migration, July 2026: https://claude.com/blog/ai-code-migration
  - Point 42: two reviewers in separate contexts.
- [50] METR, "Many SWE-bench-passing PRs would not be merged into main", March 2026:
  https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/
  - Point 42: maintainers refused about half of the agent PRs that passed the tests.
- [51] GSD Core, "Commands":
  https://raw.githubusercontent.com/open-gsd/gsd-core/main/docs/COMMANDS.md
  - Point 43: it decides reversible details and logs them.
- [52] M. Nygard, "Documenting Architecture Decisions", 2011:
  https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
  - Point 43: architecture decision records.
- [53] Microsoft, an AI-led SDLC with an end-to-end agentic pipeline (Apps on Azure blog):
  https://techcommunity.microsoft.com/t5/apps-on-azure-blog/an-ai-led-sdlc-building-an-end-to-end-agentic-software/ba-p/4491896
  - Point 45: CodeQL in its pipeline.
- [54] OWASP, "Secure Coding with AI Cheat Sheet":
  https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html
  - Point 45: a dependency audit before each merge of AI code.
- [55] M. Fowler, "Continuous Integration":
  https://martinfowler.com/articles/continuousIntegration.html
  - Point 46: continuous integration.
- [56] Jesse Vincent, superpowers, the release notes:
  https://raw.githubusercontent.com/obra/superpowers/main/RELEASE-NOTES.md
  - Point 47: it counts the questions in the tests of a release: from 41 to 23. The research found
    no workflow that publishes the three counts.
  - Point 48: a measured fault becomes a change: commits to main without permission in 21 of 21
    runs, then in 0 of 21.
  - Point 49: a measure for each change to the workflow.
- [57] DORA, the research program of Google Cloud on software delivery: https://dora.dev/
  - Point 49: the change failure rate.
- [58] Google, "Practical Mutation Testing at Scale: A view from Google":
  https://research.google/pubs/pub50658/
  - Point 50: mutants on the changed lines only.
- [59] CalVer, "Calendar Versioning": https://calver.org/
  - Point 51: a date as the version.
