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
that it can import, or `none`. `scripts/check.py` fails when the code breaks a row.

| Module | May import |
| --- | --- |

### 2.5 Libraries

Each third-party library that the code uses, and why and how. A row is the user's approval of the
library: a milestone that needs a library that this table does not name stops (`docs/workflow.md`,
Blocked), and no milestone session changes a row. The check and test tools of the project are
approved without a row. The exact versions stay in the dependency files. The Library column gives
the install name in backticks (`fastapi`): before a run, the runner checks that it is installed.

| Library | Why | How it is used |
| --- | --- | --- |

### 2.6 External services

Each service outside the machine that the app calls, the data that it gets, and its cost. A row is
the user's approval of that flow of data. A milestone that sends data to a service that this table
does not name stops, and no milestone session changes a row. With no row, the app calls no
external service.

| Service | Data it gets | Cost |
| --- | --- | --- |

### 2.7 Rules modules

The modules of `/project-init` that the project needs (`build_instance.py --list-modules`): for
each, its rules file in `.claude/rules/` and the folders that the file covers (the `paths:` globs
at its top). The user approves this table with the design. Then `/write-design` adds each module
that the project does not have yet, and sets the globs.

| Module | Rules file | Paths |
| --- | --- | --- |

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

## 5. Test design

The test level of each requirement (`unit`, `e2e`, `ui` or `live`), the test tool, and the real
local part or the fake that the test uses. `CLAUDE.md` (Testing) and `.claude/rules/code-quality.md`
(Test code) own the test rules.
`scripts/spec_coverage.py --consistency` fails when a requirement has no row here.

| Requirement | Level | Test tool | Real local part or fake |
| --- | --- | --- | --- |

## 6. Open design questions

The design is approved when no decision is `Proposed` and this table is empty.

| ID | Question | Who decides | Blocks what |
| --- | --- | --- | --- |
