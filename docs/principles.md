# Principles

## Contents

- [Aim](#aim)
- [Scope](#scope)
- [From intent to software: workflow at a glance](#from-intent-to-software-workflow-at-a-glance)
- [Definitions](#definitions)
- [Units](#units)
- [The principles](#the-principles)
- [Trade-off](#trade-off)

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
   - High-quality means: the software does what the spec says, the tests show when it does not,
     and a reader who did not write the code can understand it and change it. This stays true
     while the software grows: the code that is there does not make the next change slower.
   - Quality has two sides. A user meets the behavior: the spec states it, also for speed,
     security and reliability (production-level), and "correct" covers it. No user meets the
     structure of the code and its tests: it sets the cost of each later change, and
     "readable", "tested" and "maintainable" cover it.
   - High-quality does not mean that the spec is right. No check can prove that the spec is what
     the human wants.
   - High-quality does not mean only that the tests pass. Tests show that the code agrees with
     the spec. They do not show that a reader can understand the code and change it.
   - High-quality has four parts.
     - Correct: the code does all that each requirement of the spec says, with no stub, for all
       valid input and not only for the input of the tests. It does not break what an earlier
       milestone built, and no code hides an error.
     - Readable: each function is short and simple, and it does one thing. Its name says what it
       does. All the code has one style, which a tool sets. A public function has a
       documentation comment that says how to call it, so a reader does not need its body. Any
       other comment says why, not what, and a comment that disagrees with the code is a fault.
     - Tested: each requirement has a test, or a human test where no tool can prove the result. A
       session that did not write the code writes the test from the spec. The test fails when
       the code is wrong, and only then. It gives the same result in each run.
     - Maintainable: each module has one task and keeps the boundary that the design gives it,
       and the dependencies go in one direction. One problem has one solution in the project,
       so no logic is in two places. The code has no part that no requirement needs, and no
       abstraction that only one place uses. Thus a change stays in the module that owns it.

<p align="right"><a href="#contents">↑ Up</a></p>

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

**Sherpa does not depend on a programming language, on a library or on a type of software.**

- Meaning: the software can be a business application, a mobile app, a game or a different type.
  The workflow is the same for each one, and no rule of the workflow needs one language or one
  library. Only the design of a project selects its language, its libraries and its tools.
- Reason: a rule that fits one language or one type of software is of no use to the other
  projects, and each of them pays for it.
- Example: one project is a mobile app, and the next one is a game in a different language. The
  two use the same steps and the same types of checks. Only the tools in their designs are
  different.

<p align="right"><a href="#contents">↑ Up</a></p>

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
   code and the tests with the spec and the design.

The workflow keeps 3 documents, and not one, for these reasons:

- **Intent**: the human owns the spec, so the spec is apart from all that the AI decides.
- **Quality**: the design is the explicit statement of the architecture decisions. It is apart
  from the spec, so the human examines and approves it separately. From the design, the human
  also judges the quality of the software that the AI builds.
- **Independence**: the test session writes the tests from the spec and the design, so the build
  steps are in a different document, the plan.
- **Life**: the spec and the design stay for the life of the product. The plan holds only the work
  that is left, and it ends with its version.

<p align="right"><a href="#contents">↑ Up</a></p>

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
  and the tests with the spec and the design. A second review of the same result can give a
  different answer, so a review gives evidence, not a proof. A review finds faults that no tool
  finds, but it can also miss one.

- **Human test**: In a human test, the human uses a screen and compares it with the spec. It
  replaces a proof where no tool can prove the result.

<p align="right"><a href="#contents">↑ Up</a></p>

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
  | Milestone | The fast checks pass: the static checks, all `unit` tests, and the other tests of its change                |
  | Version   | The full checks pass, run one time: all tests, and reviews by sessions that did not write the code          |
  | Release   | The real-world checks pass (the installed package and the live services), and the human gives a go          |

- The reasons for four units:
  - Independence: a milestone has separate sessions, so no session checks its own work.
  - Cost: the fast checks keep each milestone short, and the deep checks run one time for each
    version.
  - Proof: some faults show only when the parts work together, or with a real service. The
    version and the release find them.
  - Intent: the human owns each release, so the human ends it.

<p align="right"><a href="#contents">↑ Up</a></p>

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
   - Meaning: a new rule, check or step needs evidence. Evidence is a fault that occurred, in a
     run of Sherpa or in a published source, or a practice that many teams use. A rule that the
     text of an aim or of a principle asks for needs no more evidence. One fault is thin evidence.
     A fault that somebody only expects is no evidence. With thin evidence, Sherpa repairs that
     one case and records the idea. It makes the general rule or check when a second case shows
     the same fault.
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
     the tokens for Cost. Each aim also gets a measure with a target: the lines that no session
     wrote for zero lines of code, the launch coverage and the bugs after a release for
     production-level, and the measures of correct, readable, tested and maintainable code for
     high-quality. A change to Sherpa names the measure that it must move, and the next runs show
     the result. A number from one project is thin evidence (principle 7).
   - Reason: without a measure, "better" is an opinion. Proof checks the software, and
     Measurement checks Sherpa itself. The measures also give the evidence that Simplicity
     asks for.
   - Example: a change moves a slow check from each milestone to the version. The time of a
     version must decrease, and the bugs after a release must not increase. If the bugs
     increase, the change is not an improvement, and Sherpa reverts it.

<p align="right"><a href="#contents">↑ Up</a></p>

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

<p align="right"><a href="#contents">↑ Up</a></p>
