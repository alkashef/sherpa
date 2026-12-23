---
name: write-design
description: Turn an approved software spec into a practical technical design through a lightweight adaptation of Attribute-Driven Design 3.0. Use for architecture, technology stack selection, design reviews, or changes to docs/design.md in a Spec, Design, Plan workflow. Recommend languages, frameworks, and major libraries. Preserve requirement IDs and stable DEC IDs. Support users without programming experience through one question at a time. Do not use for initial requirements discovery, visual styling alone, implementation planning, or coding.
---

# Write Design

Build a design that explains how the approved requirements will work. Apply ADD 3.0 with depth proportional to technical risk.
Treat this as an adaptation of ADD, not the official method or a guarantee of technical quality.

## Establish the baseline

- Read project instructions, applicable rules, `docs/workflow.md`, `docs/spec.md`, and the current `docs/design.md`.
- Read `docs/reference/ui/ui.md` and its screens when they exist. `/write-ui` made them, and the user approved them with the spec: design the components that serve them, and do not ask for a second approval of a screen.
- Read existing code, manifests, and tests when available. Distinguish an implemented fact from a proposed design.
- Use the project's paths and conventions. Default to `docs/design.md` when none exist.
- Identify whether the request creates, resumes, reviews, or amends a design. Preserve unrelated decisions and user edits.
- Read `docs/unapproved-ideas.md` when it exists. An idea there is not a decision. Take one up only when the user asks; when it becomes a decision, or the user drops it, delete its line there in the same change.
- Confirm approval from `docs/approvals.json` (the spec is approved when its row has the hash of `docs/spec.md` today) or the user's instruction. If the spec is unapproved, analyze it provisionally and resolve approval before finalizing design.
- If requirements are absent, ask for the spec or use `/write-spec` first. Do not invent business behavior to make architecture possible.

Read [the design guide](references/design-guide.md) when choosing drivers, boundaries, or validation methods.
Read [the technology guide](references/technology-guide.md) before recommending a stack or new dependency.
A new project gets `docs/design.md` with all its headings and tables. Write into it, and preserve its format.

## Start from the existing code

Do this part when the spec has requirements with the Source `existing code: <file>` and the design
does not describe that code yet: `/project-init` started Sherpa in a repository that already had
code.

- Read the code, its manifests and its tests. Describe the structure that exists: name each file and
  each module that exists, with its path and its task, in the components, the directory structure
  and the module boundaries. Name the interfaces that exist as the code has them.
- Write the rows of the table Tools from the tools that the repository already uses, with the
  commands of its manifests, scripts and workflows. Look for a new tool only for a check that no
  tool of the repository does.
- Write a row of Approved parts for each library and each service that the code already uses. The
  user confirms these rows, as each other row.
- Do not design a new structure for code that works. A change of the structure needs a requirement
  or a decision of the user.

The review and the approval are the same as for a new project.

## Keep each fact in its proper file

Keep requirements and EARS statements in `spec.md`. Cite their IDs in design instead of copying their text.
Keep architecture, technical rules, data structures, interfaces, settings, and decisions in `design.md`.
Keep milestones, task order, and implementation approvals in `plan.md` under the local workflow.
Keep installed direct dependencies and exact pins in the existing dependency files. Do not duplicate the installed inventory in design.

When a design requires a changed requirement, propose the exact spec change for approval. Do not silently edit the spec.
Treat the spec as authoritative when design and spec conflict. Analyze unaffected parts while the conflict awaits resolution.
Follow local rules for an active blocked milestone. Do not start a milestone or create a plan merely to finish design.

## Select the drivers

Find the requirements and constraints that most affect structure or technology. Cite existing IDs and the source of project constraints.
Consider critical workflows, data ownership, performance, availability, security, privacy, deployment, cost, and maintainability only where relevant.
Use measurable quality scenarios from the spec. If a missing target could change the design, ask one business question to resolve it.
Do not invent traffic volumes, uptime targets, budgets, retention periods, or regulatory obligations.
Label estimates and assumptions. Record who must resolve each material unknown and whether it blocks design or later implementation.

## Develop the design

For each major design issue, apply this cycle internally:

1. Select the driver or risk to address.
2. Compare the recommended approach with a meaningful feasible alternative.
3. Define responsibilities, data ownership, interfaces, and allowed dependencies.
4. Walk a critical workflow and its failure paths through the design.
5. Assess the result against the driver and identify the remaining uncertainty.

Repeat only where another decision or unresolved risk warrants more detail. Avoid alternatives for trivial choices.
Prefer the smallest structure that satisfies the drivers and project rules. Add distributed services, queues, or abstraction layers only with a concrete reason.
In an existing project, examine the cost of reuse, migration, and operating both designs before proposing a replacement.
Record enough detail for separate implementation sessions to make consistent choices. Do not specify every private function.

## Work with the user

Infer expertise from the conversation. Ask at most one question per message and give one procedural step at a time.
Explain consequences in business terms. Recommend the technical choice yourself rather than asking a non-programmer to choose a library by name.
Ask only for facts, priorities, permissions, or trade-offs that the available evidence cannot resolve.
For a consequential choice, state the recommendation, relevant alternatives, business effect, and the exact decision needed.
Do not ask for approval again when the user already approved that choice and scope.
Distinguish business approval from technical review. Identify the specific decision that needs an experienced software reviewer when the evidence exceeds your ability to assess it.
Do not require a technical reviewer for every routine choice or claim that an AI review proves correctness.

## Write the design

Preserve the project's headings. For project-init, retain Decisions, Architecture, Data model, Interfaces, Test levels, and Open design questions, and the tables Approved parts, Test levels and Tools, each below the heading with its name.
Add compact subsections for drivers, technology choices, important flows, and unresolved risks only when needed.
Cover these concerns where they apply:

- Components, layers, responsibilities, import rules, and the directory structure.
- Languages, runtime, frameworks, database, major libraries, and verification tools.
- Each library, external service, permission and device that the run needs as a row of the table "Approved parts" (Part, Kind, Why, Ceiling, Check). Kind is `library`, `service`, `permission` or `device`. Ceiling is the budget of a service that costs money, such as `5 USD`, or `none`. Check is a command that ends with exit code 0 when the part is available. A row is the user's approval of that part: add or change one only with the user's answer in this session. No milestone session changes a row, and a milestone that needs a part that the table does not name stops.
- How the code uses each approved library, as a row of the table "Libraries" (Library, Why, How it is used), with its install name in backticks. The data that each approved external service gets, as a row of "External services" (Service, Data it gets, Cost). The browser test tool of the `ui` tests and its browser are approved parts too.
- The tool of each check as a row of the table "Tools" (Check, Command, Files, Report): one row for each check name that the table lists, in the language of the project. A check with no tool in that language has `not applicable: <reason>` as its command. Each test command writes a JUnit XML report, and the `unit` command also an LCOV report. The scripts read each command there, so no other file repeats it. `/write-plan` writes the config of each tool.
- Data types, identities, ownership, relationships, integrity, persistence, and migration boundaries.
- Public contracts, authorization boundaries, validation, errors, and recovery behavior.
- Deployment, external data flows, secrets, settings, and operational failure handling.
- How each requirement is tested, as one row of the table "Test levels": its level, the lowest one that can prove it (`unit` for the code alone, `e2e` through the outermost entry point with no screen, `ui` for what only the screen shows, `live` for what only a live external service can prove), and the real local part or the fake that the test uses.
- A test uses a real local part where one exists: a database file in a temporary folder, a server that the test starts on 127.0.0.1. Name a fake only for an external service.
- Every user scenario of a project with a browser front end gets a `ui` test.
- The module boundaries, as rows of the table "Module boundaries": each module under `src/`, and the other modules that it can import. The check `boundaries` of the table Tools fails when the code breaks a row.

The test writer reads only the spec and the design, never the code (`/write-tests`). So name every interface a test needs: entry points, request and response fields, stored records, and public functions.

Draw the data model under "Data model" as one Mermaid `erDiagram`: each entity with its typed attributes, and the relationships between the entities. Name each entity with a Term of the glossary in `docs/spec.md`. Under "Interfaces", link a stored record to its entity and do not copy its attributes.

For an AI feature, define the provider or local runtime, outgoing data, output validation, failure handling, and test boundaries. Respect project rules.
Draw one Mermaid diagram of the components and their interfaces under "Components". This diagram is required: show each component, each connection, and the contract or the data on each important connection. Add another diagram only when it clarifies boundaries, dependencies, or runtime behavior. Use the least detail that helps implementation.
A retry, a fallback or a recovery needs a requirement that asks for it. Then a `Decided` decision says how, and the test design names the test that covers it (`CLAUDE.md`, Error handling).
After the first release (`docs/releases.md` lists a release), a change that breaks the stored data or an interface of a released version needs a `DEC-NNN` that records the transition: how the old data or the old callers move to the new version. Ask the user for that decision, and do not finish the design without it.
Keep directory entries and technical settings concrete. Reference requirement IDs for user-visible rules and limits.

## Record decisions and evidence

Give every significant design decision a stable `DEC-NNN`, or the existing project convention.
Never renumber or reuse IDs. Find the highest allocated ID in the current document and available Git history before assigning a new one.
If history is unavailable, resolve the allocation boundary before finalizing new IDs. Provisional labels must not enter the approved design.
Record context, requirement references, choice, rationale, alternatives, consequences, and a validation method. Use compact tables or nearby details.
Give every decision a Status. Set it to `Decided` only when the user chose or confirmed the decision. A decision that you derived from a requirement is `Proposed` until the user confirms it.
Keep one current decision per topic. When a decision is replaced, keep its row, set its Status to `Superseded`, and name the replacement in its Why. Give the replacement a new ID.
A `Proposed` decision whose Why says "auto-decided in M<n>, review" was made by a milestone session (`docs/workflow.md`, Rules). Show each one to the user: confirm it as `Decided`, or replace it.
Record a question that the design cannot settle in the table "Open design questions", with who decides it and what it blocks. Delete the row when the question is closed.
Separate observed results, documented capabilities, estimates, assumptions, and planned checks. Cite sources for consequential claims.
Never mark a test, benchmark, compatibility check, or prototype as successful unless it actually ran.

## Finish at the design boundary

Check that the design addresses the architectural drivers, respects the spec, and gives significant decisions real alternatives and validation methods.
Check references, unique IDs, technology evidence, data flows, interface failures, and consistency with project rules.
Check that material unknowns have an owner and a blocking condition. Do not call an unresolved stack choice final.
Check that every requirement has a test level and that the interfaces its test needs are named. `python scripts/spec_coverage.py --consistency` lists a requirement without a test level and an ID that the spec does not have.
Check that the component diagram and the table of module boundaries agree with the directory structure.
When no design question is open, commit `docs/design.md` with the message `Design of <version name>` (the Name of section 1 of the spec). Run `python scripts/dashboard.py --background`: it starts the dashboard, or finds the one that runs, and prints its link. Give the user the link with `#design-review` at its end, and tell the user to read the review and press `Approve` on that page. Ask no question about approval in the chat. The button records the hash of `docs/design.md` in `docs/approvals.json` and commits both, with no second question. It also approves each change of the spec since its approval, which the page shows. It is there only when `python scripts/spec_coverage.py --consistency` has no problem. A change that the user asks for instead goes into the design: make it, commit it, and tell the user to press `Approve` again, because a changed character ends the approval.
Record only approval actually given: a decision becomes `Decided` when the user chooses or confirms it, in the chat and before the review, because a change of the text after the button ends the approval. Do not edit `docs/approvals.json`, and do not say that the design is approved before the button did it. Technical review and user approval are separate facts.
Save authorized design edits and follow applicable document checks and Git rules. Report the result and any remaining blocker briefly.
Stop after design. Do not install dependencies, create application code, run experiments, or build milestones unless separately authorized.
After approval, tell the user the next step is `/write-plan`.
