# Design — {{PROJECT_NAME}}

How to build what `spec.md` says. If this file and the spec disagree, the spec wins.

## 1. Decisions

One current decision per topic. Status: `Decided` means the user chose or confirmed it. `Proposed`
means the AI derived it and the user has not confirmed it. `Superseded` means a newer decision
replaced it: keep its row, and name the replacement in Why. Never reuse or renumber an ID. Why
names the driver (a requirement ID or a constraint) and the alternative that the decision rejects.
A decision that needs more than its row gets a `### DEC-NNN: <topic>` block under the table.

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Proposed | {{STACK}} | TBD |

## 2. Architecture

### 2.1 Components

One Mermaid diagram of the components and their interfaces, then one line for each component:
what it does and what it owns.

TBD

### 2.2 Directory structure

Create a folder only when it is listed here, and update this table in the same change.

{{DIRECTORY_STRUCTURE}}

### 2.3 Settings

| Setting | Default | Meaning |
| --- | --- | --- |

### 2.4 Module boundaries

A module is a folder or a file under `src/`. `May import` lists the other modules of this table
that it can import, or `none`. The check `boundaries` of the table Tools fails when the code breaks
a row.

| Module | May import |
| --- | --- |

### 2.5 Approved parts

Each library, external service, permission and device that the run needs. A row is the approval
of the user. A milestone that needs a part that this table does not name stops, and no milestone
session changes a row. The check and test tools of the project are approved with the table Tools.
Kind is `library`, `service`, `permission` or `device`. Ceiling is the budget of a service that
costs money, as an amount and a currency (`5 USD`), or `none`. Check is a command that ends with
exit code 0 when the part is available: the run does not start when a check fails.

| Part | Kind | Why | Ceiling | Check |
| --- | --- | --- | --- | --- |

### 2.6 Libraries

How the code uses each library of the table Approved parts. The Library column gives the install
name in backticks. The exact versions stay in the dependency files.

| Library | Why | How it is used |
| --- | --- | --- |

### 2.7 External services

Each service of the table Approved parts that the software calls outside the machine, the data
that it gets, and its cost. With no row, the software calls no external service.

| Service | Data it gets | Cost |
| --- | --- | --- |

### 2.8 Tools

The command of each check, in the language of the project. `scripts/check.py` and the runner read
each command here, and no other file repeats it. `/write-design` writes the rows, and the plan step
(`/write-plan`) writes the config of each tool. A check with no tool has `not applicable: <reason>`
as its command, and then the review looks for the faults of that check. Two checks with one command
share a row (`lint, complexity`). In a command, `{files}` gets the selected files, and `{folder}` gets the
folder of the package. Files holds glob patterns. Each test command writes a JUnit XML report to
the file in Report, and `unit` also writes an LCOV report and runs only the test files of
`{files}`. When the table has a row,
`scripts/spec_coverage.py --consistency` fails if one of these checks has no row:

- Project: `install`, `versions`, `test-files`, `locked-files`, `missing-part` (a pattern of the
  message "this part does not exist yet"), `real-services` (the setting `NAME=value` that selects
  the real services).
- Static: `fix`, `lint`, `complexity`, `format`, `types`, `boundaries`, `duplicates`.
- Tests: `unit`, `e2e`, `ui`, `live`, `random`, `coverage`.
- Security: `dependencies`, `secrets`, `security`.
- Package: `build`, `install-package`, `start`, `update`, `publish`.

The row `wrong-result` can be left out. It holds a pattern of a wrong result. With it, a new test
that fails is valid only when this pattern or that of `missing-part` finds its message. Write this
row when the test tool gives each exception of a test as a failed test. The pattern finds each
message of the test tool for a wrong result: a failed assertion, and an expected error that did not
occur. A test that passes at once counts when it fails on a mutant whose file ran (the mutant
compiles), or with a message that this pattern finds. The text of a failed test can hold the source
of the test, so the pattern finds only the line where the test tool names the type of the failure,
not a word of the source, such as the name of an error that the test expects. With no row, an error
of the test itself, such as a misspelled name, is a valid failure.

| Check | Command | Files | Report |
| --- | --- | --- | --- |

## 3. Data model

One Mermaid `erDiagram`: each entity, with its typed attributes, and the relationships between
the entities. Entity names are Terms of the glossary in `spec.md`. Then one line for each entity:
the module that owns it, and where it is stored.

TBD

## 4. Interfaces

Name every interface a test needs: entry points, inputs and outputs, stored records, and public
functions. For a stored record, link to its entity in "3. Data model" and do not copy its
attributes. The tests are written from the spec and this file, without the code.

TBD

## 5. Test levels

The level of each requirement is the lowest level that can prove it. `unit` runs the code alone.
`e2e` runs the software with its real local parts and its fakes, through an interface with no
screen. `ui` runs the started software through its screens. `live` runs the installed software with
the real external services. A test uses a real local part where one exists, such as a database file
in a temporary folder, and a fake only for an external service. `scripts/spec_coverage.py
--consistency` fails when a requirement has no row here.

| Requirement | Level | Real part or fake |
| --- | --- | --- |

## 6. Open design questions

The human approves the design with its button on the dashboard. The button records the hash of the
text that the page showed. This table can be empty or not; its rows do not approve the design.

| ID | Question | Who decides | Blocks what |
| --- | --- | --- | --- |
