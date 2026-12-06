# Principles

## Purpose

**Sherpa** is a spec-driven-development workflow, designed to build software that is:

1. Written with **zero lines of code** by the developer.
2. **Production-level**: not prototype or a demo.
3. **High-quality**: correct, readable, tested and maintainable.

## Workflow at a glance

The human describes in the **spec** what to build. The AI writes the **design** that satisfies the
spec, from the decisions of the human. Then the AI writes the **plan** that builds it.

Thus the workflow has three steps, and each step makes one document. Each document answers one
question, and each fact is in one document only:

- **Spec** (`spec.md`): **what** must the software do? The AI writes it from the answers of the
  human, and the human approves it.
- **Design** (`design.md`): **how** does the AI build it: modules, interfaces, data and test
  levels? The AI writes it from the decisions of the human, and the human approves it.
- **Plan** (`plan.md`): in which **order** does the AI build it: milestones and their build steps?
  The AI writes it. It needs no approval: the start of the run is the go.

The workflow keeps three documents, and not one, for these reasons:

- **Intent**: the human owns the spec, so the spec is apart from all that the AI decides.
- **Quality**: the design is the explicit statement of the architecture decisions. It is apart
  from the spec, so the human examines and approves it separately. From the design, the human
  also judges the quality of the software that the AI builds.
- **Independence**: the test session writes the tests from the spec and the design, so the build
  steps are in a different document, the plan.
- **Life**: the spec and the design stay for the life of the product. The plan holds only the work
  that is left, and it ends with its version.

## Concepts

The principles use these terms.

### Checks: proof and evidence

A check examines a result. The answer of a check is a proof or evidence. The report of the
session that made the result is neither.

- A **proof** is the answer of a deterministic check: a tool that gives the same answer for the
  same input. Only a proof makes a result count (principle 3).
- **Evidence** is a finding that supports a statement but does not prove it. A review by a
  separate session gives evidence, because a second review of the same result can give a
  different answer. A review finds faults that no tool finds, but it can also miss one.

A deterministic check gives a proof only if it obeys three conditions:

- **Independent**: the session that made the result did not write the check, and it cannot
  change the check.
- **Direct**: the workflow runs the check and reads its result. It does not use the report of a
  session about its own work.
- **Current**: the check ran on the files as they are now. A change to a file ends the proof.

The kinds of check:

| Check                        | Examples                                              | Answer                                                                                   |
| ---------------------------- | ----------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Deterministic check          | A test, a linter, a type checker, a hook, a script    | A proof                                                                                  |
| Review by a separate session | A review of the code against the spec and the design  | Evidence. It does not replace a proof                                                    |
| Human test                   | The human uses a screen and compares it with the spec | The one exception of principle 3: it replaces a proof where no tool can prove the result |

A proof has a limit: it shows only that the result agrees with the check. A test proves that the
code agrees with the spec only if the test is correct. No proof shows that the spec is what the
human wants. An approval is also not a proof: it is a decision of the human.

### Units: milestone, version and release

A version has several milestones, and a release has several versions. The checks become deeper
with each unit. These units are the target: today, one release ends one version.

| Unit      | Content                                                                    | Checks                                                                         | End                                      |
| --------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------ | ---------------------------------------- |
| Milestone | One small part of a version: a few requirements, with their tests and code | Fast: the static checks and the tests of its change                            | The run ends it when its gate passes     |
| Version   | Several milestones: one approved scope of the spec                         | Full, one time: all tests, and reviews by sessions that did not write the code | The run ends it when all its checks pass |
| Release   | Several versions: what the users get                                       | The real world: the installed package, the live services and the human         | The human ends it with a go or a no-go   |

The reasons for three units:

- Cost: the fast checks keep each milestone short, and the deep checks run one time for each
  version.
- Proof: some faults show only when the parts work together, or with a real service. The
  version and the release find them.
- Intent: the human owns each release, so the human ends it.

## The principles

The principles are the fixed part of sherpa. A skill, a script or a step can change, but each
change must obey them.

1. **Intent.** The human owns the spec and each release. No session changes the spec.
   - Meaning: the spec says what to build, and only the human decides that. The AI can write a
     draft of the spec, but the draft becomes final only with the approval of the human. The
     human also decides when to release a version. A session that finds a gap or a fault in the
     spec does not correct it. The session reports it, and the human decides.
   - Reason: no check can prove that the spec is what the human wants. A test proves only that
     the code agrees with the spec. A session that can change the spec can make wrong work
     correct: it changes the target and not the work.
   - Example: a requirement gives an export 5 columns. The build session thinks that 6 columns
     are better. It builds 5 columns and reports the idea. It does not edit the requirement.

2. **Method.** The AI writes the design, the plan, the tests and the code.
   - Meaning: the human writes no code and no test. The human gives the intent in natural
     language: answers, decisions and approvals. The AI makes the design, the plan, the tests and
     the code from them. When a result is wrong, the human does not repair the file by hand. The
     human reports the fault or changes an input, and the AI does the work again.
   - Reason: natural language is the programming language of sherpa. A repair by hand hides a
     fault of the method, and the next run makes the same fault again. A repair of an input, a
     rule or a check corrects each later run.
   - Example: a function returns a wrong total. The human does not edit the function. The human
     reports the fault. Then one session writes a test that fails, and one session repairs the
     code.

3. **Proof.** A result counts only when a deterministic check confirms it.
   - Meaning: a deterministic check is a tool that gives the same answer for the same input: a
     test, a linter, a type checker, a hook or a script. The report of a session is not a result.
     "The tests pass" counts only after the workflow runs the tests and reads their exit code. A
     rule that a tool can enforce goes into the configuration of that tool, not into prose. The
     one exception is a result that no tool can prove: the human checks it in a human test.
   - Reason: the output of an AI is probabilistic. The same prompt can give two different
     outputs, and a session can report a success that did not occur. Deterministic checks put a
     limit on that risk.
   - Example: a build session reports that all tests pass. The runner does not use that report.
     It runs `python scripts/check.py`, and the milestone continues only if the checks pass.

4. **Independence.** No session checks its own work. One session writes the tests, one writes
   the code, and one reviews it.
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

5. **Autonomy.** The human approves before a run and reviews after it. During a run, the AI
   works alone. It stops only for a named blocker or a human test.
   - Meaning: the work of the human is at the two ends of a run. Before the run, the human
     approves the spec and the design, and gives the run all that it needs. During the run, a
     session does not ask a question. For each decision that is not the decision of the human,
     it selects the most conservative option, records the decision and continues. After the run,
     the human reads the decisions and the findings, and approves or reverts each one.
   - Stops: a named blocker is a reason to stop that the workflow lists before the run. A human
     test is a check that only a person can do. For a costly run, principle 9 is stricter.
   - Reason: each stop costs the time of the human, and the run waits. A stop for a reason that
     nobody listed makes a run unpredictable. A fixed list of blockers lets the human remove
     most of them before the run starts.
   - Example: the design names no file name for a log. The session selects a name, records the
     decision and continues. But a library that the design does not name is a named blocker, and
     the run stops for it.

6. **Cost.** Proof comes before time and tokens. For the same proof, the shortest time wins.
   - Meaning: the cost of a run is its time and its tokens. The principle sets an order. First,
     no change removes or weakens a check to decrease the time or the tokens. That applies to a
     proof and to the evidence of a review. Second, when two methods give the same proof, sherpa
     uses the faster one. Thus a change for speed must show that the proof stays the same.
   - Reason: the objective of sherpa is production-level software, so wrong software that is
     ready fast has no value. But time that adds no proof is waste. A check that runs two times
     on the same files proves nothing new.
   - Example: the commit hook does not run the tests again when they passed on the same files
     and the same installed packages. The proof is the same, and the commit is faster. A run
     without the review is also faster, but it loses the evidence of the review, so sherpa does
     not permit it.

7. **Scope.** sherpa is for Claude Code only.
   - Meaning: sherpa uses the features of Claude Code: skills, rules files, permissions, hooks
     and headless sessions. It does not support a different AI coding assistant, and nobody adds
     that support unless the developer asks. The one exception today is the test session: the
     setting `test_writer` can name a different assistant. The method (spec, design, plan,
     checks) stays free of Claude-specific words where that costs nothing.
   - Reason: the skill, the rules files, the permissions, the hooks and the runner all use
     features of Claude Code. Support for a second assistant needs a second version of each
     part, with its own tests. A framework for all assistants stays the ideal, and the limit is
     the current decision.
   - Example: a new step must refuse an edit while a run is in progress. sherpa uses a hook of
     Claude Code for that. It does not write a second version for a different assistant.

8. **Simplicity.** Do not over-engineer. Thin evidence (one case, or none) makes no general
   rule. Repair the case, and wait for a second one.
   - Meaning: a new rule, check or step needs evidence, and evidence is a fault that occurred.
     One fault is thin evidence. A fault that somebody only expects is no evidence. With thin
     evidence, sherpa repairs that one case and records the idea. It makes the general rule or
     check when a second case shows the same fault.
   - Reason: each rule and each check costs time in each later run, and each one can fail or
     stop a run. A rule from one case frequently fits only that case. Then all projects pay for
     it, and one project gets the benefit.
   - Example: one run stops because a test waits for a network call that does not return. The
     repair is in that test. A general check against network calls waits until a second run
     shows the same fault.

9. **Trade-off.** If a run costs much time and many tokens, it must not stop at all, and the
   quality of its result must be very high.
   - Meaning: cost, stops and quality are one trade. sherpa accepts a high cost only when the
     run gives two things for it: no stop, and very high quality. Quality means software that is
     correct, readable, tested and maintainable. "Not at all" is stricter than Autonomy: in a
     costly run, a named blocker or a human test is also no reason to stop. The principle gives
     no number for a high cost.
   - Reason: a high cost must buy something. It buys a run that needs no human, and a result
     that the human can trust. A run that is expensive and also waits for the human has two
     costs: the tokens, and the time of the human. A run that is expensive and gives faults has
     no gain for its cost.
   - Example: a run of 6 hours finds, in hour 2, a question that only the human can answer. The
     run does not wait. It records the question, continues with the work that does not need the
     answer, and gives the question to the human at the end.

10. **Measurement.** sherpa measures each run: its stops, its bugs, its time and its tokens. A
    change to sherpa is an improvement only when a measure shows it.
    - Meaning: each run records its numbers: each stop and its cause, each bug that a later step
      or a user finds, the time of each session and each check, and the tokens. A principle gets
      a measure with a target where that is possible: the stops for Autonomy, and the time and
      the tokens for Cost. A change to sherpa names the measure that it must move, and the next
      runs show the result. A number from one project is thin evidence (principle 8).
    - Reason: without a measure, "better" is an opinion. Proof checks the software, and
      Measurement checks sherpa itself. The measures also give the evidence that Simplicity
      asks for.
    - Example: a change removes the second run of the full tests in a milestone. The time of a
      milestone must decrease, and the bugs after the merge must not increase. If the bugs
      increase, the change is not an improvement, and sherpa reverts it.
