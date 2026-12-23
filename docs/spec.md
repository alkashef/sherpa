# Spec of Sherpa

Status: Draft of v2. The requirements of v1 restate the approved points of the reference. The
requirements of v2 (ADOPT and SUPD) come from the interview of December 23, 2026. The button
Approve of the spec review is the approval.

What the new Sherpa does. The reason for each requirement is in
[design-choices.md](references/sherpa-design/design-choices.md), the agreed design, and the column
Source gives the number of the point. If a requirement and its point disagree, the point is right.
[design.md](design.md) says how to build it, and [plan.md](plan.md) gives the order.

## 1. Version

- **Name:** v2
- **UI design:** no new screens. The dashboard keeps its look.
- **In scope:**
  - The start of Sherpa in an existing repository that has code and no Sherpa.
  - The update of a project that has an older Sherpa to the last release: any older version,
    also a project of the old workflow (releases `v2026.12.02` and `v2026.12.03`).
- **Out of scope:**
  - An AI coding assistant other than Claude Code. The test writer is the one exception.
  - Linux and macOS for the developer. Only `check.py` also runs on Linux.
  - A rule that comes from the numbers of one project alone.

The requirements of v1 (release `v2026.12.22`) stay. This version adds to them.

## 2. Purpose

A developer describes software in natural language and writes zero lines of code. The result must be
production-level and high-quality ([principles.md](references/sherpa-design/principles.md), Aim).
The old workflow stops too often and names the tools of two languages. The new one has zero stops in
a run, works for each language and each type of software, and has only the parts that a principle
needs.

**Measured by:** the table of measures (`MEAS-001`), with the stops for each run first.

## 3. Roles and glossary

- **The human:** the developer who starts a project, answers the questions, approves and releases.
- **A session:** one headless process of Claude Code with one role: `test`, `build`, `review`, `use`
  or `questions`.

The Definitions and the Units of the principles hold the other terms. The spec adds these:

| Term | Meaning | Avoid |
| --- | --- | --- |
| Run | One start of the runner, from the start checks to the run report | Job, execution |
| Stop | A point where a run cannot continue and waits for the human | Interruption |
| Gate | The checks that a milestone passes before its merge | Barrier |
| Fault | A wrong result that a check, a test or a session found | Issue, defect |
| Finding | A fault that a review reports | Comment, remark |
| Mutant | A copy of the code with one changed line, which a good test refuses | Variant |
| Proof | A record that a check passed for the last files | Evidence |
| Fix milestone | A milestone that repairs one or more faults | Bugfix, patch |
| Fake | A local part that takes the place of an external service in a test | Mock, stub |
| Ceiling | The largest amount of money that one run can spend on a service | Budget, cap |
| Clean machine | A machine with nothing of the developer on it | Fresh box |
| Cause | The reason of a stop or of a block by the last review, with a key from a fixed list | Root cause |
| Existing repository | A git repository that has code and no file of Sherpa | Legacy project, brownfield |
| Update | The step that puts the files of the last release of Sherpa into a project that has an older Sherpa | Upgrade, migration |
| Old workflow | The Sherpa of the releases `v2026.12.02` and `v2026.12.03`, with other formats of the documents | Legacy Sherpa |
| File that Sherpa owns | A file that each project gets from Sherpa with the same text, such as `scripts/check.py` | Sherpa file |

## 4. User scenarios

### Start a project

- **Start:** the human starts `/project-init` in an empty folder.
- **Main path:** Sherpa writes the files, makes the two repositories, and names the next step.
- **Failure:** GitHub does not answer. The local project is complete, and Sherpa gives the command
  that finishes the rest.

### Agree on a version

- **Start:** the human starts `/sherpa` with a wish.
- **Main path:** an interview makes the spec. The human approves it. The AI writes the design and
  the plan, and a fresh session lists the questions that can stop a run. The human answers them all
  at one time and approves the design.
- **Failure:** a document has a gap. The page names the gap and has no button.

### Run the plan

- **Start:** the human starts the runner and leaves.
- **Main path:** the runner builds each milestone, then proves the version, and repairs its faults
  in one round.
- **Failure:** the usage limit, an outage, a failed milestone or a crash. The run waits, continues
  with the other milestones, or continues from the branch at the next start.

### Read the result and release

- **Start:** the run ends.
- **Main path:** the human reads one page, does the human tests, answers the questions, approves or
  rejects each change that the run review proposes, and gives the go.
- **Failure:** a proof is missing. The release refuses, with a list.

### Start Sherpa in an existing repository

- **Start:** the human starts Sherpa in a repository that has code and no Sherpa.
- **Main path:** Sherpa adds its files and keeps each line of the files of the repository. It
  drafts the spec and the design from the existing code, and the human approves them. The first run
  writes the tests of the existing behavior.
- **Failure:** a line of the repository disagrees with a rule of Sherpa. Sherpa asks the human which
  one stays, and changes nothing before the answer.

### Update the Sherpa of a project

- **Start:** between two versions, the human starts the update of a project that has an older
  Sherpa.
- **Main path:** the update asks about each file that Sherpa owns and that the project changed. It
  puts the files of the release in place, and converts the documents of the old workflow. The human
  approves the converted spec and design.
- **Failure:** the plan has an open milestone, or a step fails. The update refuses or stops, and
  each file of the project stays as it was.

## 5. Functional requirements

Each one is in EARS syntax, and this version must have each one. An ID never changes.

### 5.1 Project start

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| INIT-001 | When the human starts Sherpa in an empty folder, Sherpa shall write the rules, the docs, the skills, the scripts and the dashboard, the same in every project. | Point 1 | EX-001 |
| INIT-002 | When Sherpa sets up a project, Sherpa shall make the git repository and the GitHub repository, and no environment. | Points 1, 17 | EX-002 |
| INIT-003 | When Sherpa sets up a project, Sherpa shall write the version of Sherpa into the project. | Point 49 | EX-080 |

### 5.2 Documents, log and commands

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| DOC-001 | When a script reads a table of a document, Sherpa shall give each row by the names of its columns. | Points 2, 4 | EX-003 |
| LOG-001 | While a run works, Sherpa shall add each event as one line to one log of the run. | Points 34, 41 | EX-004 |
| CMD-001 | If a command or a session passes its time limit, then Sherpa shall stop it and all its child processes. | Point 20 | EX-005 |

### 5.3 Dashboard

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| DASH-001 | The dashboard shall show only the pages of the spec, the design, the plan, the run and the release. | Points 11, 39 | EX-006 |
| DASH-002 | While a run works, the dashboard shall show a live table of the milestones from the log of the run. | Point 20 | EX-007 |

### 5.4 Tools and reports

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| TOOL-001 | The scripts of Sherpa shall read the command of each check from the Tools table of the design. | Point 10 | EX-008 |
| TOOL-002 | When a test command ends, Sherpa shall read its results from a JUnit XML report and its coverage from an LCOV report. | Point 10 | EX-009 |

### 5.5 Checks

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| CHK-001 | While the files, the command and the installed packages of a check are the same as at its last pass, Sherpa shall not run the check again. | Point 25 | EX-010 |
| CHK-002 | If the staged files have no pass of the fast checks, then the commit hook shall refuse the commit. | Point 25 | EX-011 |
| CHK-003 | If a test command writes no report or a report with no test, then Sherpa shall count the check as failed. | Point 25 | EX-012 |
| CHK-004 | When Sherpa runs the checks, Sherpa shall start the tests only if each static check passes. | Points 25, 27, 28 | EX-013 |
| CHK-005 | When Sherpa runs the fast checks, Sherpa shall run the static checks, all `unit` tests, and the new and changed `e2e` and `ui` tests. | Point 25 | EX-014 |
| CHK-006 | When Sherpa runs the full checks, Sherpa shall run all tests, a dependency audit, a secret scan and a static scan of the code. | Point 25 | EX-015 |
| CHK-007 | When a session changes a file, Sherpa shall repair the file with the linter and print what is left. | Point 25 | EX-016 |

### 5.6 Spec, design and plan

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| SPEC-001 | If a functional requirement has no acceptance example, then Sherpa shall refuse the spec. | Point 7 | EX-017 |
| SPEC-002 | If a part of the launch checklist has no requirement and no reason, then Sherpa shall refuse the spec. | Point 6 | EX-018 |
| SPEC-003 | If the spec has an open question or an ID two times, then Sherpa shall refuse the spec. | Points 4, 17 | EX-019 |
| DES-001 | The design of a project shall have the tables Approved parts, Test levels and Tools. | Point 10 | EX-020 |
| DES-002 | If a change breaks the data or an interface of a released version, then Sherpa shall ask for a design decision that records the transition. | Point 43 | EX-021 |
| PLAN-001 | The plan of a project shall give each milestone its requirement IDs, its examples, its module, its dependencies, its build steps, its model and its effort. | Point 14 | EX-022 |
| PLAN-002 | While a requirement stays in the plan, Sherpa shall hold back each milestone that depends on it. | Points 14, 35 | EX-023 |
| PLAN-003 | If the spec, the design and the plan disagree on an ID, or the Tools table lacks a check, then Sherpa shall refuse the documents. | Points 4, 10, 17 | EX-024 |

### 5.7 Approvals

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| APPR-001 | When the human approves a document, Sherpa shall record the hash of the document, and a different hash shall end the approval. | Point 11 | EX-025 |
| APPR-002 | When the human approves the design, Sherpa shall also approve each change of the spec since its approval, which the same page shows. | Points 11, 16 | EX-026 |
| APPR-003 | If a request to approve does not come from the page of the dashboard, then Sherpa shall refuse it. | Point 11 | EX-027 |
| APPR-004 | If a document has a problem, then Sherpa shall not offer its approval. | Points 7, 17 | EX-028 |

### 5.8 Sessions and their limits

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| SES-001 | If the usage limit or an outage ends a session, then Sherpa shall wait and start the same session again, and not count a try. | Point 35 | EX-029 |
| SES-002 | Sherpa shall give each session only the skills of its role and the settings of the project. | Points 21, 26 | EX-030 |
| SES-003 | When a session must decide, the session shall not ask, and Sherpa shall record the decision, its reason and its cost if it is wrong. | Point 34 | EX-031 |
| GUARD-001 | The permission rules of a project shall refuse a forbidden action in each shell. | Point 26 | EX-032 |
| GUARD-002 | If a session tries a change outside its role, an install, or a git command that changes something, then Sherpa shall refuse it. | Points 18, 24, 26 | EX-033 |
| GUARD-003 | When a session ends, Sherpa shall restore each file outside its role that changed, and record it. | Point 24 | EX-034 |
| GUARD-004 | While a run works, Sherpa shall refuse an edit in a chat. | Point 26 | EX-035 |

### 5.9 Questions and the way in

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| GATE-001 | Before the approval of the design of a version with a new requirement, Sherpa shall list each probable cause of a stop from a fresh session. | Point 16 | EX-036 |
| WAY-001 | When the human starts `/sherpa`, Sherpa shall name the next step and start the skill of that step. | Point 3 | EX-037 |
| WAY-002 | When the human gives a new wish after an approval, Sherpa shall write it as one line of the unapproved ideas. | Point 13 | EX-038 |

### 5.10 Start checks

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| START-001 | When the human starts a run, Sherpa shall show all the problems of the start at one time, and not start while there is one. | Point 17 | EX-039 |
| START-002 | When the human starts a run, Sherpa shall first install each library of the design that is missing. | Point 17 | EX-040 |
| START-003 | If the fast checks fail at the start, then Sherpa shall make the first fix milestone from the failure. | Points 15, 17 | EX-041 |

### 5.11 New tests and mutants

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| TEST-001 | While a test session works, Sherpa shall give it the spec, the design and the earlier tests, and not the code, the plan or the git history. | Points 22, 30 | EX-042 |
| TEST-002 | When two milestones change the same test file, Sherpa shall keep the tests of the two. | Points 20, 22 | EX-043 |
| TEST-003 | If a new test fails for a different reason than a wrong result or a missing part, or passes on each mutant, then Sherpa shall refuse the test. | Point 23 | EX-044 |
| TEST-004 | If a requirement or an example of a milestone has no test and no human test, then Sherpa shall refuse its tests. | Point 23 | EX-045 |
| MUT-001 | When Sherpa makes a mutant, Sherpa shall change one line in a separate worktree, and not count a mutant that does not compile. | Points 23, 31 | EX-046 |
| MUT-002 | After the last milestone, Sherpa shall run mutation tests on the changed lines, with a time limit. | Point 31 | EX-047 |

### 5.12 Milestones and the run

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| LANE-001 | When a milestone passes its gate, Sherpa shall commit it, merge it into the version and remove it from the plan. | Points 18, 25 | EX-048 |
| LANE-002 | If a session or a gate fails, then Sherpa shall try one time more in a fresh session, and then keep the milestone in the plan with its reason. | Point 35 | EX-049 |
| LANE-003 | If a session cannot build a requirement, then Sherpa shall move only this requirement to a new milestone. | Point 35 | EX-050 |
| LANE-004 | If no passed test has the ID of a requirement in its name, then the gate shall refuse the milestone. | Points 23, 25 | EX-051 |
| LANE-005 | When a build session reports a fault in a test, Sherpa shall let a test session decide one time from the spec. | Point 24 | EX-052 |
| LANE-006 | While a build session works, Sherpa shall run the test session of a later milestone. | Points 20, 23 | EX-053 |
| LANE-007 | If a milestone stays in the plan, then Sherpa shall continue with each milestone that does not depend on it. | Point 35 | EX-054 |
| RUN-001 | When the human starts a run after a crash, Sherpa shall continue from the branch of the version. | Point 35 | EX-055 |
| RUN-002 | While a run works, Sherpa shall not change `main`, and it shall push only the branch of the version to a clean machine. | Point 18 | EX-056 |

### 5.13 Package, clean machine and real services

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| PKG-001 | When Sherpa runs the full checks, Sherpa shall run the `e2e` and `ui` tests on the installed package. | Point 47 | EX-057 |
| PKG-002 | If the package does not build, install or start, then Sherpa shall repair that before the other checks. | Point 47 | EX-058 |
| PKG-003 | When the code changes after the build of a package, Sherpa shall end the proof of the package. | Point 47 | EX-059 |
| CLEAN-001 | After the last milestone, Sherpa shall run all tests a second time, in a random order, on each clean machine of the spec. | Point 47 | EX-060 |
| UPD-001 | Where the software keeps data of the user and has a release, Sherpa shall prove that an update keeps the data. | Point 47 | EX-061 |
| LIVE-001 | After the last milestone, Sherpa shall run each `live` test with the real service under its budget ceiling, and compare it with the fake. | Point 30 | EX-062 |

### 5.14 Reviews, scenarios and use

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| REV-001 | After the last milestone, Sherpa shall give each milestone one review session that wrote no test and no code. | Point 32 | EX-063 |
| REV-002 | When a review starts, Sherpa shall give it the lines with no test and the mutants that survived. | Points 31, 32 | EX-064 |
| REV-003 | If a finding does not name what the code breaks, then Sherpa shall refuse the finding. | Point 32 | EX-065 |
| SCEN-001 | At the start of a run, Sherpa shall write hidden scenarios from the spec, and no build session shall read them. | Point 37 | EX-066 |
| SCEN-002 | When a hidden scenario fails, Sherpa shall compare it with the spec one time, and report only the requirement ID and the symptom. | Point 37 | EX-067 |
| USE-001 | After the last milestone, Sherpa shall let one session use the installed software as a user does. | Point 45 | EX-068 |

### 5.15 Fixes and the run report

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| FIX-001 | After the checks of a version, Sherpa shall put all the faults of one module into one fix milestone. | Points 15, 33 | EX-069 |
| FIX-002 | If a fault is a gap in the spec, then Sherpa shall make a question and no milestone. | Point 33 | EX-070 |
| FIX-003 | A run shall have one round of fixes, and after it each check shall run again only if a file that it reads changed. | Point 33 | EX-071 |
| FIX-004 | When a test session writes a missing test, Sherpa shall count the test only if it kills the mutant of the fault. | Points 31, 33 | EX-072 |
| REP-001 | After a run, Sherpa shall show one page with the stops, the requirements that stay, the questions, the decisions, the findings that stay, the human tests and the results of the checks. | Point 39 | EX-073 |
| REP-002 | When the human answers a human test, Sherpa shall record the answer with the checksum of the package, and make a fix milestone from a failure. | Point 39 | EX-074 |

### 5.16 Release

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| REL-001 | If the last files have no proof of the full checks, the hidden scenarios, the release checks or a requirement, then Sherpa shall refuse the release. | Point 43 | EX-075 |
| REL-002 | Where the human names a requirement ID in the command, Sherpa shall release without this requirement and record its ID. | Point 43 | EX-076 |
| REL-003 | When the human gives the go, Sherpa shall publish the package that passed, merge the version into `main`, tag it, push it and add a row to the releases. | Points 43, 47 | EX-077 |

### 5.17 Measures

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| MEAS-001 | After a run, the dashboard shall show each measure with its value, its target and its trend. | Point 41 | EX-078 |
| MEAS-002 | If a cause of a stop occurs two times, then the dashboard shall mark it as a change to Sherpa. | Points 40, 41 | EX-079 |
| MEAS-003 | When a run starts, Sherpa shall record the versions of Sherpa, of the plugin and of the models. | Points 41, 49 | EX-081 |

### 5.18 Run review

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| LEARN-001 | After the run report, Sherpa shall add each cause of a stop or of a block by the last review in the run to the cause list in `docs/unapproved-ideas.md`, with one line for each key. | Point 51 | EX-082 |
| LEARN-002 | If a cause has the count 1, then its line shall propose no change. | Points 40, 51 | EX-083 |
| LEARN-003 | If a cause has the count 2 or more, then its line shall propose one change: a requirement for the spec or a check for a tool. | Points 40, 51 | EX-084 |
| LEARN-004 | Sherpa shall change no spec, no design and no plan from a line of the run review. | Point 51 | EX-085 |
| LEARN-005 | If the session of the run review fails, then Sherpa shall record the failure in the log of the run and end the run with no stop. | Point 51 | EX-086 |

### 5.19 Start in an existing repository and update of Sherpa

| ID | Requirement | Source | Example |
| --- | --- | --- | --- |
| ADOPT-001 | When the human starts Sherpa in a repository that has code and no Sherpa, Sherpa shall draft the spec and the design from the behavior of the existing code, for the approval of the human. | The user, December 23, 2026 | EX-087 |
| ADOPT-002 | When Sherpa starts in a repository that has a file that Sherpa also writes, Sherpa shall keep each line of the file and add its own parts. | The user, December 23, 2026 | EX-088 |
| ADOPT-003 | If a line of a file of the repository disagrees with a rule of Sherpa, then Sherpa shall ask the human which one stays, and change nothing before the answer. | The user, December 23, 2026 | EX-089 |
| SUPD-001 | If the human starts the update of Sherpa while the plan has an open milestone or a run works, then Sherpa shall refuse the update and change nothing. | The user, December 23, 2026 | EX-090 |
| SUPD-002 | If a file that Sherpa owns differs in the project from the file of the release that the project has, then the update shall ask the human, for each such file, to keep the change of the project or to take the new file. | The user, December 23, 2026 | EX-091 |
| SUPD-003 | If a step of the update fails, then Sherpa shall leave each file of the project as it was before the update. | Inferred, December 23, 2026: as `update_rig.py` | EX-092 |
| SUPD-004 | When the update ends, the project shall hold the version of the new Sherpa. | Inferred, December 23, 2026: as INIT-003 | EX-093 |
| SUPD-005 | When the update starts in a project of the old workflow, Sherpa shall convert its spec, its design and its plan into the formats of the release, with the text and the ID of each requirement, for the approval of the human. | The user, December 23, 2026 | EX-094 |

## 6. Non-functional requirements

| ID | Requirement | Source | Evidence |
| --- | --- | --- | --- |
| NFR-001 | The files that a new project gets shall name no tool of a language: `pytest`, `ruff`, `mypy`, `npm`, `eslint`, `tsc`, `playwright` or `conda`. | Points 1, 10 | A search of the files, in the test suite |
| NFR-002 | The `CLAUDE.md` of a new project shall have fewer than 200 lines. | Point 2 | A search of the files, in the test suite |
| NFR-003 | The skill and its README shall not name a part that left Sherpa (`docs/design.md`, section 2.8). | Point 2 | A search of the files, in the test suite |

## 7. Acceptance examples

Each example is one case of a test of its requirement.

| ID | Requirement | Situation and input | Expected result |
| --- | --- | --- | --- |
| EX-001 | INIT-001 | A new folder, with a name and a purpose | All the files of the fixed list, and no other file |
| EX-002 | INIT-002 | A machine with conda | The repository is pushed, and no environment is new |
| EX-003 | DOC-001 | A cell holds an escaped bar, below the heading `2.5 Parts` | The value has the bar alone, for the title `Parts` |
| EX-004 | LOG-001 | 2 threads add 200 lines each | 400 complete lines |
| EX-005 | CMD-001 | A command starts a child that never ends | The child process does not exist after the limit |
| EX-006 | DASH-001 | A project with a built milestone | No page has the code map, the trace or the principles |
| EX-007 | DASH-002 | One milestone passed and one is in its build session | Two rows with their states and their times |
| EX-008 | TOOL-001 | A row `lint, complexity` with one command | Two tools with this command |
| EX-009 | TOOL-002 | A report with a passed, a failed and a skipped test | Three results with these states |
| EX-010 | CHK-001 | Two calls with no change between them | The second call runs nothing and passes |
| EX-011 | CHK-002 | A file changes after the pass, and `git add` adds it | The commit is refused, and no test runs |
| EX-012 | CHK-003 | The command ends with exit code 0 and writes no report | The check fails |
| EX-013 | CHK-004 | The linter fails | The tests do not run, and the result names the linter |
| EX-014 | CHK-005 | A milestone changes one `ui` test of three | All `unit` tests and this one `ui` test run |
| EX-015 | CHK-006 | A version after its last milestone | Each test command and the three scans have a result |
| EX-016 | CHK-007 | A file with one fault that the linter repairs and one that it does not | The first one is gone, and the output names the second one |
| EX-017 | SPEC-001 | `PAY-001` has no row in Acceptance examples | Exit code 1, and the line names `PAY-001` |
| EX-018 | SPEC-002 | Monitoring is `not applicable` with an empty reason | Exit code 1, and the line names Monitoring |
| EX-019 | SPEC-003 | Two rows have the ID `PAY-001` | Exit code 1, and the line names `PAY-001` |
| EX-020 | DES-001 | The design of a new project | The three tables with their columns |
| EX-021 | DES-002 | A released project and a new format of its data file | `/write-design` asks for a `DEC-NNN` with the transition |
| EX-022 | PLAN-001 | A milestone is added and then read again | The two are equal |
| EX-023 | PLAN-002 | M2 depends on `PAY-001`, and the milestone of `PAY-001` stays | M2 waits, and its reason names `PAY-001` |
| EX-024 | PLAN-003 | A milestone depends on `PAY-009`, which the spec does not have | Exit code 1, and the line names `PAY-009` |
| EX-025 | APPR-001 | One character of the approved spec changes | The spec has no approval |
| EX-026 | APPR-002 | An answer of the question gate changed the spec | One button approves the two documents |
| EX-027 | APPR-003 | A POST with no token | The answer 403, and no approval |
| EX-028 | APPR-004 | The spec has an open question | The page shows the problem and no button |
| EX-029 | SES-001 | The usage limit ends the first session | The second start finishes, and the count of tries is 1 |
| EX-030 | SES-002 | A `build` session and a `review` session | Only the `build` session gets the plugin |
| EX-031 | SES-003 | A report has one `DECISION` line | One record with the three parts |
| EX-032 | GUARD-001 | `git push --force` in PowerShell | The rule is there for `Bash` and for `PowerShell` |
| EX-033 | GUARD-002 | A `build` session edits a test | The hook refuses the edit and gives the reason |
| EX-034 | GUARD-003 | A session changes the config of the linter through the shell | The file is as before, and a record names it |
| EX-035 | GUARD-004 | The human asks for an edit during a run | The hook refuses it |
| EX-036 | GATE-001 | The spec does not say what occurs when a file is empty | One question with the ID, the possible stop and the best answer |
| EX-037 | WAY-001 | An approved spec and no design | The next step is the design |
| EX-038 | WAY-002 | A wish for an export during the design | One new line, and no change of the spec |
| EX-039 | START-001 | No approval, a missing service and a file with no commit | One list with the three problems |
| EX-040 | START-002 | A library of the design is not installed | It is installed, and the start has no problem |
| EX-041 | START-003 | One `unit` test fails before the run | The run starts, and its first milestone repairs the fault |
| EX-042 | TEST-001 | A milestone changes code that exists | The folder of the session has no file of the code |
| EX-043 | TEST-002 | M1 and M2 each add a test to one file | The file has the two new tests |
| EX-044 | TEST-003 | A new test has a syntax error | The problem names the test and the error |
| EX-045 | TEST-004 | `EX-004` is in no test file | The problem names `EX-004` |
| EX-046 | MUT-001 | The line `if a == b:` | One mutant with `!=`, and no change in the project |
| EX-047 | MUT-002 | The time limit ends before the last mutant | The log has `not run` for this mutant, and the run continues |
| EX-048 | LANE-001 | M1 passes its gate | The version has M1, and the plan does not |
| EX-049 | LANE-002 | The build session of M1 fails two times | M1 stays in the plan, and its code is not in the version |
| EX-050 | LANE-003 | A library for one of two requirements does not install | The other requirement is in the version |
| EX-051 | LANE-004 | The test of `PAY-001` is skipped | The gate fails, and its reason names `PAY-001` |
| EX-052 | LANE-005 | The test expects 5, and the spec says 4 | The test changes, and a fresh build session continues |
| EX-053 | LANE-006 | Two milestones with no dependency | The second test session starts before the first build ends |
| EX-054 | LANE-007 | M1 fails, M2 depends on M1, and M3 does not | M3 is in the version, and M2 waits |
| EX-055 | RUN-001 | The machine stops in the build session of M2 | M1 stays in the version, and M2 starts from its tests |
| EX-056 | RUN-002 | A run of two milestones | `main` is the same commit before and after |
| EX-057 | PKG-001 | A package that lacks one data file | The test of this file fails |
| EX-058 | PKG-002 | The start command ends with an error | One fix milestone runs before the round of fixes |
| EX-059 | PKG-003 | A new commit after the full checks | The checksum has no proof |
| EX-060 | CLEAN-001 | A test that passes only on the machine of the developer | A fault that names the test |
| EX-061 | UPD-001 | The last release writes a note, and the new package is installed | The note is still correct |
| EX-062 | LIVE-001 | The service answers with a different field than the fake | A fault of the fake |
| EX-063 | REV-001 | A version with three milestones | Three reviews and one review of the version |
| EX-064 | REV-002 | One mutant of M1 survives | The prompt of the review of M1 has this mutant |
| EX-065 | REV-003 | A finding that says only "not elegant" | It is not in the faults |
| EX-066 | SCEN-001 | A build session reads the folder of the scenarios | The guard refuses it |
| EX-067 | SCEN-002 | The scenario is right, and the code is wrong | A fault with the ID, with no text of the scenario |
| EX-068 | USE-001 | A version with five acceptance examples | The session gets the package and the five examples |
| EX-069 | FIX-001 | Three faults of the module `store` | One fix milestone, with an entry for the milestones that made them |
| EX-070 | FIX-002 | The spec does not say the order of a list | One question in the run report |
| EX-071 | FIX-003 | A check fails again after the round | No second round, and one fix milestone for the next run |
| EX-072 | FIX-004 | The new test passes on the mutant | The test is refused |
| EX-073 | REP-001 | A run with one milestone that stays | The counts 0, 1 and 0, and the reason of the milestone |
| EX-074 | REP-002 | The human presses Fail | One fix milestone with the steps of the test |
| EX-075 | REL-001 | The hidden scenarios ran before the last commit | A list that names the hidden scenarios |
| EX-076 | REL-002 | `--without PAY-003` | The row of the release has `PAY-003` |
| EX-077 | REL-003 | The push fails, and the human starts the command again | The package is published one time |
| EX-078 | MEAS-001 | A run with no mutation test | The mutation score shows no value, and not 0 |
| EX-079 | MEAS-002 | Two runs stop at the usage limit | The cause has the count 2 and the mark |
| EX-080 | INIT-003 | Sherpa of the version 2027.01.15 sets up a project | The project holds the version 2027.01.15 |
| EX-081 | MEAS-003 | A run with Sherpa of the version 2027.01.15 | The record `run` has the version 2027.01.15 |
| EX-082 | LEARN-001 | A run with one stop at the usage limit and one block by the last review | Two lines, each with its key, the numbers of its records and the count 1 |
| EX-083 | LEARN-002 | The first run that stops at the usage limit | The line of `usage-limit` has the count 1 and the change "none yet" |
| EX-084 | LEARN-003 | The cause list has `review-block` with the count 1, and the run has one more block | The same line has the count 2 and one proposed requirement |
| EX-085 | LEARN-004 | A run review that proposes a change | `docs/spec.md`, `docs/design.md` and `docs/plan.md` do not change |
| EX-086 | LEARN-005 | The session of the run review ends with an error | The log has a record of the failure, and the run ends with no stop |
| EX-087 | ADOPT-001 | A repository with one script `add.py` that prints the sum of its two arguments, and no Sherpa | The draft spec has a requirement for the sum of two numbers, and the draft design names `add.py` |
| EX-088 | ADOPT-002 | A repository whose `.gitignore` has the line `build/` | `.gitignore` still has `build/`, and also has the lines of Sherpa |
| EX-089 | ADOPT-003 | A repository whose `.claude/settings.json` allows `Bash(git push --force *)`, which Sherpa denies | Sherpa asks which rule stays, and no file has changed |
| EX-090 | SUPD-001 | A project with an older Sherpa whose plan has the open milestone M3 | The update stops with a message that names M3, and no file has changed |
| EX-091 | SUPD-002 | A project whose `scripts/check.py` has one line that the release of the project does not have | The update asks about `scripts/check.py` alone, and the answer "keep" leaves that line in the file |
| EX-092 | SUPD-003 | An update whose checks fail after the copy of the new files | Each file of the project is as before the update, and the message names the failed check |
| EX-093 | SUPD-004 | A project of Sherpa 2026.12.03 after an update to 2026.12.22 | The version of Sherpa in the project is 2026.12.22 |
| EX-094 | SUPD-005 | A project of the old workflow whose spec has the requirement RUN-12 | The new spec has RUN-12 with the same text, and the spec review shows the new spec |

## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |
| The facts of `design.md`, section 2.7, stay true for the version of Claude Code of the run | Five sessions on December 15, 2026 | A session can do a forbidden action, or the usage limit counts as a try |
| A tool of each language can write JUnit XML, and its `unit` tool can write LCOV | Point 10 | The project needs a small converter |

### 8.2 Open questions

None.

## 9. Review and approval

- The user approved the reference, with the 13 decisions of `design.md`, on December 15, 2026.
- A change of a requirement needs the approval of the user. Write it here, with its ID and its date.
- The user approved the run review (point 51, LEARN-001 to LEARN-005) on December 20, 2026.
- On December 22, 2026, the user approved the switch: the released Sherpa becomes the rig of this
  repository (points 49 and 51). For it, the Name of section 1 is `v1`, so that it can be the name
  of a branch, and section 10 holds the launch checklist that the new runner reads.

## 10. Launch checklist

Sherpa is a skill and its scripts. One developer runs them on one Windows machine.

| Part | Requirements | Reason |
| --- | --- | --- |
| Capacity and performance | MEAS-001 | One developer runs Sherpa on one machine. The table of measures shows the run time of each milestone. |
| Reliability and failover | RUN-001, SES-001, LANE-002 | A run continues after a crash, an outage of the AI service, or a session that fails. |
| Monitoring | LOG-001, DASH-002, REP-001 | The log of the run, the live table and the run report show each event of a run. |
| Security | GUARD-001, GUARD-002, GUARD-003, GUARD-004 | The permission rules and the guard limit what each session can change. |
| External dependencies | START-001 | The start checks show each missing program, sign-in and approved part before the first session. |
| Release and rollback | REL-001, REL-002, REL-003, SUPD-001, SUPD-003 | A release needs the proofs of the last files, and the tag of each release stays. An update runs only between two versions, and a failed update changes no file. |
| Messages and failures | START-001, REP-001 | Each problem of the start and each stop of a run gives a line that names its cause. |
| Input and machine of the user | not applicable | Sherpa supports Windows only (section 1, Out of scope), and its input is the documents of the project. |
| Operation for years | LEARN-001, MEAS-002 | The run review counts each cause of a stop, and a cause that occurs two times proposes a change. |
| Data after a crash and an update | RUN-001, SUPD-002, SUPD-003, SUPD-005 | The work of a run is on the branch of the version, and git keeps it. Sherpa keeps no other data. An update of Sherpa keeps the changes of the project that the human keeps, and each requirement with its ID. |
