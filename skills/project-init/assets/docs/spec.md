# Spec — {{PROJECT_NAME}}

What to build. Written with `/write-spec`. Change only with the user's approval. Each requirement is
in EARS syntax and has an ID that tests cite.

## 1. Version

The version that this spec defines. `/write-spec` asks for it first. The spec review shows it, and
`scripts/release.py` writes its name into `docs/releases.md`. UI design is `no` only for an app
that is command-line only.

- **Name:** v1
- **UI design:** <yes or no>
- **In scope:**
  - <one line for each item>
- **Out of scope:**
  - <one line for each item>

## 2. Purpose

The purpose given to `/project-init` is "{{PURPOSE}}".

Record the business problem, affected people, current workaround, desired improvement, and binding
constraints. Record how the business outcome will be evaluated when applicable.

## 3. Roles and glossary

Define the relevant user roles and decision-makers. Then give each domain term one row below.
Avoid lists the other words that people use for the same thing. The spec and the code use the
Term, never an Avoid word.

| Term | Meaning | Avoid |
| --- | --- | --- |

## 4. User scenarios

Write each scenario as a block: a heading `### <actor and goal>` with no ID, then one bullet for
each of these entries.

- Trigger and preconditions
- Main success path
- Relevant alternate paths and failure paths
- For each external system that the scenario uses: what the program does when that system fails
- Observable result
- Source and confirmation status

## 5. Functional requirements

| ID | EARS requirement | Priority | Status | Business reason | Source | Examples |
| --- | --- | --- | --- | --- | --- | --- |

Use `AREA-NNN` for IDs, for example `PAY-001`. Distinguish Proposed, Confirmed, and Withdrawn
requirements. A confirmed requirement still needs the spec approval before implementation. Each
functional requirement has at least one acceptance example in section 7, and an ID is in one row
only: `scripts/spec_coverage.py --spec` refuses the spec otherwise.

## 6. Non-functional requirements

| ID | EARS requirement | Priority | Status | Business reason | Source | Acceptance evidence |
| --- | --- | --- | --- | --- | --- | --- |

Use `NFR-NNN` for IDs. State the relevant workload, conditions, and measurable acceptance limits.
Ask for an unknown limit. Do not invent values.

## 7. Acceptance examples

| ID | Requirement IDs | Situation and input | Expected result |
| --- | --- | --- | --- |

List the cases of each user scenario: first the most likely cases, in full, then the edge cases.
Each example gets a test. Link rules by ID instead of repeating their text. An example decides
nothing that its requirement does not say: a case that needs a decision is a question to the user.

## 8. Assumptions and open questions

### 8.1 Assumptions

| Assumption | Evidence | Consequence if wrong |
| --- | --- | --- |

### 8.2 Open questions

| Question | What it blocks |
| --- | --- |

Nothing is deferred to a later stage. The spec is not approved while this table has a row:
`scripts/spec_coverage.py --consistency` refuses it. A wish that is not in this version goes to
Out of scope, or to `docs/unapproved-ideas.md`.

## 9. Launch checklist

One row for each of the ten parts. The Requirements cell names the IDs of the requirements that
cover the part, or `not applicable`, and then the Reason cell says why. A part with no requirement
and no reason is a gap: `scripts/spec_coverage.py --spec` refuses the spec. Ask the user for each
part, one question at a time (`/write-spec`).

| Part | Requirements | Reason |
| --- | --- | --- |
| Capacity and performance | | |
| Reliability and failover | | |
| Monitoring | | |
| Security | | |
| External dependencies | | |
| Release and rollback | | |
| Messages and failures | | |
| Input and machine of the user | | |
| Operation for years | | |
| Data after a crash and an update | | |

## 10. Review and approval

The user reads the spec review on the dashboard and approves the whole spec once, after the UI
design when UI design is `yes`. Do not prefill approval or treat silence as consent. The approval is the button `Approve`: it
records the hash of this text in `docs/approvals.json`. A change of the text ends the approval.

For amendments, record the approved change and affected IDs here. Preserve IDs and withdrawn rows.
