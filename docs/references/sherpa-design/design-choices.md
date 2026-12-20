# Design choices

How Sherpa serves the aims and the principles of [principles.md](principles.md). Each point gives
the aims and the principles that it serves, and its sources.

Three rules keep the workflow lean and fast:

- **One loop:** all code comes from the milestone loop: a test session, a build session, then the
  fast checks. A fix uses the same loop.
- **One time:** a check runs again only if a file that it reads or an installed package changed. The
  one exception is the second run of the tests on a clean machine, because that run proves more
  (point 47).
- **One round:** the slow checks and the reviews run after the last milestone. All their faults go
  into one round of fixes.

The workflow is the same for each programming language and each type of software, such as a business
application, a mobile app or a game. Only the design of a project names a language and its tools
(point 10).

## Contents

- [Before the run](#before-the-run)
- [During the run: the milestones](#during-the-run-the-milestones)
- [During the run: after the last milestone](#during-the-run-after-the-last-milestone)
- [After the run](#after-the-run)
- [Retired points](#retired-points)
- [References](#references)

## Before the run

**1. Project start.** A skill sets up an empty folder as a new project [1]. It writes the rules, the
docs, the skills, the runner and the dashboard, the same in every project [2]. It also creates a
GitHub repository. It writes no file for a language or for a type of software, because the design
selects those (point 10).

_Aims: zero lines of code, high-quality · Principles: Method, Simplicity._

**2. Three documents.** The spec says what to build, the design says how, and the plan gives the
order [1, 3, 4]. Each fact is in one file only. Git keeps the finished work, not the docs.

_Aims: high-quality · Principles: Intent, Independence._

**3. One way in.** One skill (`/sherpa`) reads the state of the docs and what the human asks. It
names the next step and starts the skill of that step [5].

_Aims: zero lines of code · Principles: Method._

**4. Stable IDs.** Each requirement has an ID (`AREA-NNN` or `NFR-NNN`) [6, 7], each acceptance
example an `EX-NNN`, and each design decision a `DEC-NNN`. Nobody renumbers or reuses an ID. The
plan and the tests name these IDs.

_Aims: high-quality · Principles: Intent, Proof._

**6. Launch checklist.** The spec step first asks three things: who depends on the software, what
the pressure is, and what a failure costs. The pressure has these parts [8]: capacity and
performance, reliability and failover, monitoring, security, external dependencies, release and
rollback. The AI also asks about the parts of the definition of production that this list does not
cover:

- How the software explains itself, and how it fails.
- The input and the machine of the user.
- The operation for months or years.
- How the data of the user survives a crash and an update.

Each answer becomes a requirement, with a number where a number is possible [6, 14], or "not
applicable" with a reason.

_Aims: production-level · Principles: Intent, Proof, Autonomy._

**7. Spec by interview, in EARS.** The AI interviews the human, one question at a time [9]. Each
requirement is one EARS statement [3, 4, 10] that a test can check without the design. Each
functional requirement has one acceptance example or more [11], with the most likely case first.
Thus the AI writes one concrete case and asks the human about each gap [12]. A non-functional
requirement states its limit, so it needs no example. A glossary gives each term one name [13].

For software with screens, the AI also makes one static page for each screen. The requirements that
a screen needs go into the spec. Before the human approves the spec, a script refuses it if a
functional requirement has no example.

_Aims: zero lines of code, high-quality · Principles: Intent, Proof, Autonomy._

**10. Design with named parts.** The design shows the components and their interfaces, the data
model and the module boundaries [15]. It also has three tables:

- **Approved parts:** each library, external service and permission that the run needs, with a
  budget ceiling for each service that costs money. A row is the approval of the human.
- **Test levels:** one level for each requirement. It is the lowest level that can prove the
  requirement [16], because a lower level gives the same proof in less time.
- **Tools:** the tool that does each check (points 25, 27 and 28) in the language of the project.
  If a language has no tool for a check, the row says "not applicable" with a reason. Then the
  review looks for the faults of that check (point 32). The table also names the commands that
  build, install, start and publish the package (point 47), and the setting that selects a fake or
  the real service (point 30). It names the files of the tests and the locked files (point 24).

The scripts of Sherpa read each command from the third table, so no second file repeats it. Each
test command writes its result as a JUnit XML report, and the `unit` command also writes its
coverage in the LCOV format. The plan step writes the configuration of each tool. The test levels
are those of Microsoft [16], with four names:

| Level  | Microsoft | What the test runs                                                                         | When it runs                                                          |
| ------ | --------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| `unit` | L0, L1    | The code alone, with no other dependency                                                   | All of them, at each milestone                                        |
| `e2e`  | L2, L3    | The software with its real local parts and its fakes, through an interface with no screen  | The new and changed ones at their milestone, and all at the version   |
| `ui`   | L3        | The started software, through its screens                                                  | The new and changed ones at their milestone, and all at the version   |
| `live` | L4        | The installed software with the real external services                                     | At the release checks                                                 |

_Aims: production-level, high-quality · Principles: Intent, Proof, Autonomy, Cost._

**14. Plan of milestones.** The plan divides the work into milestones [2, 3, 20, 21]. Each milestone
names these items:

- Its requirement IDs and their acceptance examples.
- The module that owns the change.
- Its build steps.
- The requirement IDs that it depends on.
- The model and the effort of its sessions.
- A human test, only when no tool can prove the result.

The plan holds no test code, because the test session writes the tests from the spec and the design
(point 22). It names no gate, because the gate is the same for each milestone (point 25).

_Aims: high-quality · Principles: Proof, Independence, Autonomy._

**15. Each fix is a milestone.** A fault that a check, a review or the human finds goes through the
milestone loop. A test fails while the fault is there [22], and then a build session repairs the
code. All the faults of one module go into one fix milestone. If a fault names only a requirement,
its module is that of the milestone that built the requirement. The `Fixes:` entry names the
milestones that made the faults. A bug that a user finds after a release starts a new version, which
can have only fix milestones.

_Aims: zero lines of code, high-quality · Principles: Method, Proof, Cost._

**16. Question gate.** The AI writes the design and then the plan. Before the human approves the
design, a fresh session that wrote none of the three documents reads the spec, the design and the
plan. It lists each probable cause of a stop [6, 23, 24, 25]: an unclear requirement, a missing
dependency, or a decision that a session must take alone. The human answers the list one time. The
AI writes each answer into the spec or the design and updates the plan. Then the human approves
these changes together with the design (point 11) and can start the run immediately. A version with
no new requirement, such as a version of fix milestones, does not need this gate.

_Aims: none directly · Principles: Autonomy, Intent, Independence._

**11. One approval for each document.** The human approves the whole spec one time, then the whole
design one time [3, 17], on a local page (the dashboard). The page of the design also shows each
change that an answer of point 16 made in the spec. Only the dashboard records an approval, with the
hash of the document. A document with a different hash has a change with no approval. The plan needs
no approval: the start of the run is the go.

_Aims: zero lines of code · Principles: Intent, Autonomy._

**13. New wishes wait for the next version.** Before its approval, a document changes as frequently
as the human wants. After its approval, a new wish does not open it again [18, 19]. The wish goes in
one line to `docs/unapproved-ideas.md`, and the next version goes through the spec, the design and
the plan again.

Nobody designs, plans, tests or builds from an idea. An idea becomes work only through the spec step
or the design step, with the approval of that step. The skill that takes an idea up deletes its
entry. Only a fix of a behavior that the spec states goes directly to the plan (point 15).

_Aims: none directly · Principles: Intent, Autonomy._

**17. Start checks.** The human starts the run. Before the first session, the runner installs each
library of the design that is missing. Then it does all the start checks [24, 26, 27] and shows all
the problems at one time, while the human is there. The run does not start in these cases:

- The spec or the design has an open question, or a change with no approval.
- The spec, the design and the plan disagree on an ID.
- A library, a service, a credential, a permission or a tool of the design is not available.
- A device, a browser or an engine that the `ui` tests need does not start.
- The machine has no Python for the scripts of Sherpa. They need one in each project, with no
  library and no special environment.

The runner also does the fast checks on the branch of the version, if they did not pass on the same
files and the same installed packages. A failure there does not stop the start: it becomes the first
fix milestone of the run (point 15).

_Aims: none directly · Principles: Autonomy, Intent, Proof._

**18. No action that needs a confirmation.** A session does not commit, push, merge or publish
[24, 28, 29]. The runner does the git work. Each milestone has its own branch, and the runner merges
it into the branch of the version when its gate passes. Thus the next milestone starts from all the
code that passed. The run does not change `main`: only the release does that, after the go of the
human (point 43). The runner pushes only for a check on a different machine (point 47).

_Aims: none directly · Principles: Autonomy, Intent._

<p align="right"><a href="#contents">↑ Up</a></p>

## During the run: the milestones

**20. The runner is the driver.** Sherpa keeps its runner, `scripts/milestones-runner.py`, and
changes it only where a point asks for it. The human starts it from a terminal. This script, and not
an AI, starts each session, sets its time limit, runs each check and reads its exit code
[27, 30, 31, 32]. It works in two lanes at the same time:

- **Test lane:** the test sessions write the tests of the milestones, in the order of the plan.
- **Build lane:** for each milestone with tests, the runner checks the tests, starts the build
  session and runs the fast checks, in the order of the plan.

The proof is the same as with one lane. A test session does not see the code (point 22), so it does
not have to wait for the code. The dashboard shows a live table of the run.

_Aims: zero lines of code, high-quality · Principles: Autonomy, Proof, Independence, Cost, Measurement._

**21. superpowers skills where they fit.** Sherpa uses a skill of the superpowers plugin where it
fits a step [33]:

- `systematic-debugging` in a build session, for each failure.
- `verification-before-completion` in a build session, before its report.
- The reviewer prompt in a review session [29].
- The rulings in the decision record (point 34).

A skill that breaks a point stays out of a run. `test-driven-development` does not fit, because a
build session cannot change a test (point 24). The skills that ask the human or that start their own
sessions also do not fit, because the script is the driver (point 20). The runner gives each session
only the skills of its role. Each project holds one pinned version of the plugin.

_Aims: high-quality · Principles: Autonomy, Proof, Simplicity._

**22. Test session without the code.** A session writes the tests of a milestone from the spec and
the design, before the code [9, 22, 34]. It works in a temporary folder that holds the spec, the
design and the earlier tests. The folder does not hold the code or the git history. The runner gives
the session the requirement IDs and the acceptance examples of the milestone, and never the build
steps. The session also writes each fake (point 30). A different AI can write the tests.

_Aims: high-quality · Principles: Independence, Proof._

**23. Tests checked before the build.** A script checks the tests of a milestone before its build.
Each requirement and each acceptance example of the milestone has a test, or a human test in the
plan [45]. The name of a test holds the ID. At the gate, that test must be in the report of the
tests that passed. Each new or changed test fails for a valid reason [22]: a wrong result, or a part
of the design that does not exist yet. A test of a behavior that exists passes immediately, so it
counts only if it fails on a mutant of the code that it runs. A test with a fault goes back to the
test session one time, and then point 35 applies. The other tests do not run here, because they
passed on the same code at the last milestone.

_Aims: high-quality · Principles: Proof, Intent, Cost._

**24. Locked files.** A session can change only the files of its role [20, 35]:

- A test session changes the tests and the fakes.
- A build session changes the code and the docs for the user.
- A review session changes nothing.

Thus no session in a run can change the spec, the design, the plan or the configuration of a check.
Only the runner changes the plan. After each session, the runner compares the hash of each locked
file. It restores each locked file that changed, and it removes each file that a session added
outside its role. It records each refused change.

When a build session finds a fault in a test, it reports the fault and ends. A test session decides
one time, from the spec: it corrects the test, or it keeps the test with a reason. Then a fresh
build session continues. The first report in a milestone does not count as a try of point 35, and a
second one does.

_Aims: high-quality · Principles: Independence, Proof, Intent._

**25. Fast checks for a milestone, full checks for a version.** After each edit, the linter repairs
the file and reports the rest [2, 36]. While it works, a build session runs only the tests of its
milestone.

- **Fast checks:** they are the gate of a milestone. They are the static checks, all `unit` tests
  [16], and the `e2e` and `ui` tests that the milestone adds or changes. The runner runs them on the
  last files of the milestone, and it commits only when they pass. A commit hook refuses files with
  no pass [37], and it does not run the tests again.
- **Full checks:** they run after the last milestone. They run all tests, and the `e2e` and `ui`
  tests use the installed package (point 47). They add a security scan by tools: a dependency audit,
  a secret scan and a static scan of the code [58, 59].

A reliable test gives the same result on the same files [16]. The clean machine runs all tests a
second time, in a random order (point 47). A test with two different results is flaky, and it gives
no proof. A test session looks for the fault in the test. If the test is correct, the fault is in
the code. The version counts only when the full checks pass on its last files.

_Aims: production-level, high-quality · Principles: Proof, Cost._

**26. Guard rails.** Permission rules refuse a forbidden action, a way around the hooks and a read
of the secrets file [9, 38]. They also refuse an install of a library that the design does not name.
A session loads only the settings and the servers of the project. A hook refuses an edit in a chat
while a run works.

_Aims: production-level · Principles: Intent, Autonomy, Proof._

**27. Limits for each function.** A linter refuses a function with a cyclomatic complexity over 8, a
cognitive complexity over 15 [39, 40], more than 4 parameters, or more than 20 lines [41, 42]. It
also checks the names and the documentation comments. It refuses an error handler that does nothing
[66], and an import or a variable that nothing uses [67].

_Aims: high-quality (correct, readable, maintainable) · Principles: Proof._

**28. Limits for the structure.** A check refuses a crossing of the module boundaries of the design
[2], an import cycle, and duplicated lines over 3% [43, 44]. The targets come from tools that many
teams use, not from the numbers of one project.

_Aims: high-quality (maintainable) · Principles: Proof._

**34. Decision record.** A session does not ask a question. It selects the most conservative option
and writes a record with the decision, the reason and the cost if it is wrong [33, 55, 56].

_Aims: none directly · Principles: Autonomy, Intent._

**35. One more try, then keep in the plan.** A session that fails, or a milestone whose gate fails,
gets one more try in a fresh session [57]. If that try also fails, the milestone stays in the plan
with the reason [27], and its code does not go into the version. Only the milestones that depend on
its requirements wait with it, and the run continues with the others. The gate decides this, not a
finding of a review [2].

The runner keeps the tests of that milestone for the next run, which writes the code again. The
helpers and the fakes of those tests stay in the version, because the tests of a different milestone
can use them.

A requirement can need a thing that the session cannot get or an action that the session must not
do. An example is a library that does not install. Then the session records the reason and builds
the other requirements. The runner moves that requirement and its tests to a new milestone of the
plan, so it delays only itself.

The usage limit of the AI service or an outage is not a try. The runner waits, then starts the same
session again, and it records the cause and the time. After six hours, the run ends as a stop, and
the milestones that are left stay in the plan. After a crash, the next start continues from the
branch of the version.

_Aims: none directly · Principles: Autonomy, Cost, Proof._

<p align="right"><a href="#contents">↑ Up</a></p>

## During the run: after the last milestone

When no milestone is left that can run, the runner does the version checks and the release checks in
the same run, with no human. All the checks run at the same time, with one exception: the reviews
wait for the mutation tests, because they read the mutants that survived.

- **Version checks:** the full checks (point 25), the hidden scenarios (point 37), the mutation
  tests (point 31), the reviews (point 32) and the use of the started software (point 45).
- **Release checks:** the clean machines and the update (point 47), and the live checks (point 30).

**47. Checks on the installed package.** The runner builds the package one time. The package is what
the user gets, such as an installer, an app bundle, a container or a site. The runner installs it in
a fresh environment as a user does, and starts it. The `e2e` tests, the `ui` tests and the hidden
scenarios run against it. Thus one run proves the behavior and the installation. If the package does
not build, install or start, a fix milestone repairs that first, before the other checks. This
milestone is not a part of the round of fixes (point 33).

The release checks add two proofs:

- **Clean machines:** all tests of the project run a second time, in a random order, on a clean
  machine of each type that the spec names [61]. If the spec names no type, one clean Linux machine
  of GitHub does this. It installs the project from its dependency files. Thus the run proves that
  no result depends on the machine of the developer, on the order or on chance. If the machine is a
  service, the design names it (point 10). The runner pushes the branch of the version to it, and no
  other branch.
- **Update:** after the first release, and if the software keeps data of the user, the runner
  installs the last release and lets it write data. Then it updates it to the new package. A test
  proves that the data is still correct.

A checksum identifies the package that passed. A new build ends the proof.

_Aims: production-level, high-quality (tested) · Principles: Proof, Autonomy, Cost._

**30. Real local parts, then live checks.** A test uses the real local parts, such as a data file in
a temporary folder, and a fake only for an external service [16, 46, 47]. No milestone calls a live
service or uses real user data. In the release checks, the `live` tests use the real services with a
test account [48], under the budget ceiling of the design (point 10). They also compare each fake
with its service. A difference is a fault of the fake.

_Aims: production-level · Principles: Proof, Autonomy, Cost, Independence._

**37. Hidden scenarios for each version.** At the start of the run, a test session writes end-to-end
scenarios from the spec, without the code. The runner keeps them outside the project, so no build
session sees them [47, 60]. They run after the last milestone. When a scenario fails, a test session
compares it with the spec one time:

- **The scenario is wrong:** the session corrects it, and it runs again.
- **The scenario is right:** the failure goes into a fix milestone, which gets only the requirement
  ID and the symptom, never the scenario. The session writes a second hidden scenario for the same
  requirement. After the fix, the two run.

A scenario does not run while one of its requirements stays in the plan. Each version gets new
scenarios, for the requirements that it builds or repairs.

_Aims: high-quality (correct) · Principles: Proof, Independence, Autonomy, Cost._

**31. Mutation tests on the changed lines.** A script of Sherpa runs mutation tests on the lines
that the version changed, with a limit on the mutants for each line [49] and a time limit. Each
mutant is a small change of the text of one line, so the script is the same for each language. A
mutant that does not compile does not count. The review of the milestone gets each mutant that
survives on its lines (point 32). If the mutant changes a behavior of the spec, the review reports a
missing test. A test session gets that behavior, not the code, and writes the test from the spec
[50]. The script checks that the new test kills the mutant. A low mutation score does not stop the
run.

_Aims: high-quality (tested) · Principles: Proof, Independence, Autonomy, Cost._

**32. Reviews after the last milestone.** Each milestone gets one review session, which wrote no
test and no code [29, 52]. All the reviews run at the same time, after the last milestone [51]. Each
one reads the diff of one milestone, because a small change gets a more thorough review [72]. Thus a
fresh session still reviews each line, and no build waits for a review. One more session reads the
diff of the whole version, for the faults between two milestones.

The review compares the code and the tests with the spec and the design. It gives most attention to
the lines that no test runs and to the mutants that survived. It also finds what no tool measures
[53]:

- Clever code, or a function that does two things.
- Logic that the project already has in a different form.
- An error that the code hides [66].
- Code or an abstraction that no requirement needs [68, 69].
- A comment that disagrees with the code, or that only says what the code does [68, 70, 71].

Each finding names what the code breaks: a requirement, a design decision, or a part of
production-level or of high-quality. It can also name a gap in the spec. A script refuses a finding
with no such name.

_Aims: high-quality (correct, readable, maintainable) · Principles: Independence, Cost, Proof (a finding is evidence, not a proof)._

**45. Use of the started software.** One session that wrote no test and no code uses the installed
software as a user does: through its screens, its interfaces and its stored data [51]. It does each
acceptance example of the spec, then cases that the spec does not list. Examples are wrong input, an
interruption in the middle of a task, and a message that a user does not understand. The software
uses its fakes, not a live service (point 30).

_Aims: production-level, high-quality (correct) · Principles: Independence, Proof (a finding is evidence, not a proof)._

**33. One round of fixes.** The runner puts all the faults of the version checks and the release
checks into fix milestones (point 15), one for each module. A test session gets each fault as a
behavior, not as code. Each kind of fault has its session:

- **Behavior fault:** the test session writes a test that fails before the repair [22, 54]. The
  build session repairs the code.
- **Missing test:** the test session writes the test, and the test fails on a mutant (point 23).
- **Wrong test:** the test session decides one time, from the spec (point 24).
- **Wrong fake:** the test session corrects it from the recorded answer of the service. If a test
  then fails, the build session repairs the code.
- **Fault that a tool finds:** the build session repairs it, and the same tool proves the repair.
- **Quality fault:** the build session repairs the code, and the same tests still pass.
- **Spec gap:** no session repairs it. It goes to the questions of the run report (point 39).

A change to a file ends the proof. Thus, after the round, each script of the version checks and the
release checks runs again if a file that it reads changed. The mutation tests run only on the lines
of the round. One review session reads the diff of the round. A run has one round.

A check that still fails becomes a fix milestone of the next run. It also goes to the questions,
because the human can change the spec or the design in its place. An example is a library with a
security fault that nobody corrected. A finding that stays gets a decision record (point 34).

_Aims: high-quality (correct, tested) · Principles: Proof, Independence, Intent, Autonomy, Cost._

<p align="right"><a href="#contents">↑ Up</a></p>

## After the run

**39. Run report.** After the run, the runner makes one page of the dashboard. It gives the human
all that needs a human, at one time:

- The three counts [62]: the interruptions with their cause, the requirements that stay in the plan,
  and the questions.
- Each decision (point 34) and each finding that stays (point 33).
- One list of the human tests of all milestones, each with its steps and its expected result. A
  human test that fails becomes a fix milestone (point 15).
- The results of the version checks and the release checks.

The AI writes each answer into the spec or the design, and the human approves that change. The next
run of the same version builds it.

_Aims: none directly · Principles: Measurement, Autonomy, Intent, Proof._

**43. Release.** The human reads the report and gives the go. Then a script publishes the package
that passed, and the checksum proves that it is the same one (point 47). The script merges the
branch of the version into `main`, tags it with the date [65], pushes it, and adds a row to the list
of releases.

The script refuses the release if the full checks, the hidden scenarios or the release checks did
not pass on the last files. The reviews, the use of the software and the mutation score refuse
nothing, because they give evidence, not a proof. It also refuses if a requirement has no test that
passes and no human test that passes. The human can release without such a requirement only by its
ID in the command [18]. The row of the release records these IDs, and the requirements stay in the
spec and the plan. Today, one release ends one version. After the first release, a change that
breaks the data or an interface of a released version needs a design decision that records the
transition.

_Aims: production-level, high-quality · Principles: Intent, Proof, Autonomy._

**41. Table of measures.** The runner and the scripts record each number in one log of the run, so a
measure costs no session. The live table (point 20), the run report (point 39) and the decision
record (point 34) come from the same log. The dashboard shows each measure with its value, its
target and its trend over the milestones [2, 62]:

| Group                      | Measure                                                                                             | Target         |
| -------------------------- | --------------------------------------------------------------------------------------------------- | -------------- |
| Zero lines of code         | Lines that no session wrote                                                                         | 0              |
| Production-level           | Launch coverage: the parts of point 6 with a requirement, and the parts that are "not applicable"   | 100% together  |
| Production-level           | Bugs after a release: fix milestones whose `Fixes:` entry names a milestone of an earlier release   | Falling        |
| Production-level           | Change failure rate [63]                                                                            | Under 10%      |
| High-quality: correct      | Faults found after the gate of their milestone, for each step that finds them                       | Falling        |
| High-quality: correct      | Faults that stay after the round of fixes                                                           | 0              |
| High-quality: readable     | The values of point 27                                                                              | In the limits  |
| High-quality: tested       | Requirement coverage                                                                                | 100%           |
| High-quality: tested       | Branch coverage                                                                                     | 80% or more    |
| High-quality: tested       | Mutation score [64]                                                                                 | 80% or more    |
| High-quality: tested       | Flaky tests (point 25)                                                                              | 0              |
| High-quality: maintainable | The values of point 28                                                                              | In the limits  |
| Run                        | Stops, with their causes                                                                            | 0              |
| Run                        | Time that the run waits for the human                                                               | 0              |
| Run                        | Time of the run, and of each milestone, session and check                                           | Falling        |
| Run                        | Tokens of each session [27]                                                                         | Falling        |
| Run                        | Second tries, reports of a wrong test, and requirements that stay in the plan                       | Falling        |
| Run                        | Refused changes of a locked file (point 24)                                                         | 0              |
| Run                        | Faults that each check and each review finds, with its time                                         | No target      |

The last measure shows which check to keep, to move or to remove, because each part of a workflow is
an assumption to test [51]. Each run also records the versions of Sherpa, of the plugin (point 21)
and of the models, so that a change of a measure has a known cause.

_Aims: zero lines of code, production-level, high-quality · Principles: Measurement, Cost._

**40. Cause list.** Each interruption gets a repair of its case, and each bug gets a fix milestone
(point 15). A cause that occurs two times gets a change to Sherpa [2, 9, 62]. Where a tool can find
the fault, the change is a check of that tool, not a rule in prose.

_Aims: none directly · Principles: Simplicity, Measurement, Proof._

**48. Trial projects for a change to Sherpa.** The first runs on two or more small projects of
different types give the baseline of this workflow. A change to Sherpa counts as an improvement only
when the next runs on such projects show it in the table of measures (point 41). A number from one
project is thin evidence, and a rule that fits one project costs time in all the others.

_Aims: none directly · Principles: Measurement, Simplicity._

**49. Version of Sherpa.** Sherpa has a version: the date of its release, the same as a project
(point 43). One file holds it. A new project records the version of Sherpa that made it, and each
run records the version of Sherpa that ran it (point 41). The rig is the set of tools that builds
Sherpa in its own repository. When Sherpa can build itself, the rig is the last released version,
and Sherpa vN builds Sherpa vN+1. Until then, the rig is the older workflow, and it has no version
of the new Sherpa.

_Aims: production-level · Principles: Measurement, Proof._

**50. The rig is a trial of Sherpa.** Each run of the rig (point 49) is a trial of the method of
Sherpa (point 48), at no extra build cost. After each run, one session reads the log of the run and
adds each stop and each fault to the cause list (point 40), with the source `rig`. A cause that
occurs two times, in the rig or in a project, gets a change to Sherpa. A fault only in the code of
the rig, for example a crash of its runner, is not evidence about Sherpa. The repository of Sherpa
is one project of one type, so a number from the rig is one case (principle 7). Nothing changes
during a run.

_Aims: none directly · Principles: Measurement, Simplicity._

**51. Run review.** After the run report (point 39), one fresh session reads the log of the run
(point 41) and finds each cause of a stop and of a block by the last review. It is the session of
point 50, and each project has it. Each cause gets a key from a fixed list: the model picks the key,
and a script counts it and writes one line for each key into the cause list of the project (point
40). A cause with the count 1 gets a line and no change. At the count 2, the line proposes one
change: a requirement for the spec, or a check for a tool. A fault in the code is not a cause, and
it goes into a fix milestone (point 15). The run review changes no spec, no design and no plan. The
human approves or rejects each proposed change in the same sitting as the go of the release (point
43), and the next version builds the approved ones. A run review that fails is a record in the log,
not a stop. In the repository of Sherpa, the released version becomes the rig after its release
(point 49), so each version of Sherpa reviews the run that built it. Other projects give the second
case that a change needs (point 48).

_Aims: none directly · Principles: Measurement, Autonomy, Simplicity._

<p align="right"><a href="#contents">↑ Up</a></p>

## Retired points

A point keeps its number, and no new point gets an old number. These points are now parts of other
points:

| Retired point                              | Now in             |
| ------------------------------------------ | ------------------ |
| 5. Three requirements for each project     | Point 6            |
| 8. Pressure limits in the spec             | Point 6            |
| 9. Screens before the approval             | Point 7            |
| 12. No going back                          | Point 13           |
| 19. Script as the driver                   | Point 20           |
| 29. Requirement coverage                   | Points 23 and 43   |
| 36. Security scan                          | Point 25           |
| 38. Checks on a clean machine              | Point 47           |
| 42. Bug search before a release            | Point 32           |
| 44. Flaky-test check before a release | Points 25 and 47 |
| 46. Human tests in one session             | Point 39           |

<p align="right"><a href="#contents">↑ Up</a></p>

## References

The sources of the design choices. A source keeps its number, and a new source goes to the end.
Under each source, one line for each point that cites it says what the point takes from it.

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
  - Point 6: a mandatory part for measurable limits.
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
  - Point 6: service level objectives.
- [15] SEI, "ADD 3.0: Rethinking Drivers and Decisions in the Design Process":
  https://sei.cmu.edu/library/add-30-rethinking-drivers-and-decisions-in-the-design-process/
  - Point 10: Attribute-Driven Design 3.0.
- [16] Microsoft, "Shift testing left with unit tests":
  https://learn.microsoft.com/devops/develop/shift-left-make-testing-fast-reliable
  - Point 10: the levels L0 to L4, and each test at the lowest level possible.
  - Point 25: an example in which the levels L0 to L2 run before each commit, and reliable tests.
  - Point 30: functional tests with real local parts, such as a database or the file system.
- [17] GitHub Spec Kit, "Workflows" (documentation):
  https://github.github.com/spec-kit/workflows/overview.html
  - Point 11: a human review after each step.
- [18] K. Schwaber and J. Sutherland, "The Scrum Guide", 2020:
  https://scrumguides.org/scrum-guide.html
  - Point 13: no change that puts the Sprint Goal at risk, and the Product Owner orders the Product
    Backlog.
  - Point 43: an item that does not meet the Definition of Done cannot be released, and it returns
    to the Product Backlog.
- [19] OpenAI, "Run long horizon tasks with Codex":
  https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
  - Point 13: "Keep diffs scoped (don't expand scope)".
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
  - Point 20: "No LLM in the control loop".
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
  - Point 20: a shell loop that starts the agent again for each task.
- [31] Stripe, "Minions: Stripe's one-shot, end-to-end coding agents, Part 2":
  https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2
  - Point 20: a run as fixed code with agent steps.
- [32] An audit of a gated spec-driven workflow, November 2026: https://arxiv.org/abs/2611.05094
  - Point 20: the weak point was the orchestrator that runs and judges its own checks.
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
  - Point 23: the trace step of its test architect.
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
  - Point 31: mutants on the changed lines only, as a part of the code review, with a limit on the
    number of mutants for each line.
- [50] C. Foster, M. Harman et al., Meta, "Mutation-Guided LLM-based Test Generation at Meta", FSE
  2025: https://arxiv.org/abs/2501.12862
  - Point 31: an AI writes a test for each surviving mutant, and the engineers accepted 73% of these
    tests.
- [51] Anthropic, "Harness design for long-running application development", March 2026:
  https://www.anthropic.com/engineering/harness-design-long-running-apps
  - Point 32: agents "reliably skew positive when grading their own work". The author moved the
    evaluator "to a single pass at the end of the run rather than grading per sprint".
  - Point 41: each part of a harness is an assumption about what the model cannot do alone, and
    those assumptions "are worth stress testing".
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
  - Point 25: CodeQL in its pipeline.
- [59] OWASP, "Secure Coding with AI Cheat Sheet":
  https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html
  - Point 25: a dependency audit before each merge of AI code.
- [60] E. K. Smith, E. T. Barr, C. Le Goues and Y. Brun, "Is the Cure Worse Than the Disease?
  Overfitting in Automated Program Repair", ESEC/FSE 2015:
  https://www.cs.washington.edu/homes/brun/pubs/pubs/Smith15fse.pdf
  - Point 37: held-out tests show a repair that fits only the given tests.
- [61] M. Fowler, "Continuous Integration":
  https://martinfowler.com/articles/continuousIntegration.html
  - Point 47: continuous integration.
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
- [72] Google, "Small CLs" (Engineering Practices):
  https://google.github.io/eng-practices/review/developer/small-cls.html
  - Point 32: small changes are "reviewed more thoroughly" than large ones.

<p align="right"><a href="#contents">↑ Up</a></p>
