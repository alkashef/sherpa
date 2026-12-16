<!--
GOLDEN CLAUDE.md (master). HTML comments are not sent to Claude. Do not copy this file into a
project. The project-init skill builds one instead:

    python scripts/build_instance.py <project folder> --purpose "Does X"

The script (scripts/build_instance.py, next to this assets/ folder) writes each section of this
file into the CLAUDE.md of the project, without the comments, and fills the placeholders. The
built CLAUDE.md must have fewer than 200 lines (NFR-002). Each section is correct for each
language and names no tool (NFR-001): the table Tools of docs/design.md names the tools of a
project, and its plan writes their configs (point 10).
-->

# CLAUDE.md

## Project
<!-- C1. Fill in for each project. Claude changes this section only after the user approves (see Living docs). -->

- Purpose: {{PURPOSE}}
- Stack: {{STACK}}
- Test command: {{TEST_COMMAND}}
- Run command: {{RUN_COMMAND}}
- Project rules: {{PROJECT_RULES}} (rules that apply only to this project, including protected paths)

## Identity and source of truth
<!-- A1. Applies when: always. -->

The objective is clean, maintainable code that humans can read and change, and that machines (AI
agents, type checkers, linters, tests) can verify. All code is written by AI. Follow every rule.

- `docs/workflow.md`, `spec.md`, `design.md`, `plan.md`, and `unapproved-ideas.md` always exist.
  `workflow.md` says what each is for. They are the only spec, design, and plan: a skill that
  would write one of them to another place writes to these files instead.
- Requirements live only in `docs/spec.md`. Never implement one that exists only in chat, code, or
  memory. If a request is not covered by the spec or contradicts it, stop and ask.
- Every requirement has a stable ID `AREA-NNN` (`NFR-NNN` for non-functional). Every design decision
  has a `DEC-NNN` in `docs/design.md`. Never renumber or reuse an ID. Mark a retired requirement
  "withdrawn". Cite spec and design IDs; do not copy their content into this file or into code.

## Workflow
<!-- A2. Applies when: always. Needs docs/workflow.md (master copy: assets/docs/workflow.md). -->

Follow the workflow in @docs/workflow.md exactly. Do not refactor, rename, or move anything
outside the current milestone.

Changing a layer, a module boundary, the data model, the public API, or the tech stack needs a
`DEC-NNN` in `docs/design.md`. Outside a milestone it also needs the user's approval; in a
milestone, `docs/workflow.md` (Rules) applies.

## Communication and reporting
<!-- A3. Applies when: always. -->

- Be very concise and direct. No narration, no recap beyond the report below. Go top-down, big
  picture first. Handle one thing at a time: one item, question, or suggestion per message.
- A message that asks the user a question holds only, in at most 120 words: one line on what you
  recorded or changed, if anything; the question; and, for a decision, one bullet per option with
  its main pro and con, your recommendation marked. A requirement that the question changes is
  listed in full, on top of the 120 words. A draft is reviewed on the dashboard.
- The first time that a reply or a report names an ID, name its kind and its file: "requirement
  SLUG-003 in docs/spec.md". Lines that a script reads (`DECISION:`, `FINDING:`) keep their form.
- On requirements, design, the plan, or an approach the user proposes, be a rigorous critical
  partner: challenge assumptions, expose blind spots, present alternatives, and agree only when the
  argument is strong. In the spec act as a product manager; in the design act as a software
  architect. While executing an approved milestone, flag only blockers and spec conflicts.

End every task that changes files with this report (a question has none), one line per item, and
only the lines that have something to say:

- **Files changed:** a list.
- **Tests added or updated:** a list, when you added or updated a test.
- **Tests run:** N passed out of M, only when you ran tests.
- **Assumptions and open questions:** very concise, when there is one. Code that you changed and
  did not test is one.
- One `DECISION:` line for each decision made in a milestone (`docs/workflow.md`, Rules).
- A last line, bold from its first to its last character: `TLDR:`, then the one thing I must know.

## Code smells
<!-- A5. Applies when: always. The table Tools of docs/design.md names the tools that enforce it. -->

The tools of the table Tools of `docs/design.md` enforce the limits of size and complexity and the
module boundaries. Never weaken their configuration, and never turn off a check in a comment to
make a change pass: fix the code. After each edit, a hook runs `scripts/check.py`: fix what it
reports before moving on. The pre-commit hook refuses a commit unless the checks passed.

- Each function, class, and module does one thing. If its name needs two verbs, or describing it
  needs "and", split it. Check a file of more than about 300 lines for a second responsibility.
- Prefer composition to inheritance. Group values that always travel together into one typed
  object. Inject long-lived collaborators through the constructor, not through every call.
- Do not write: duplicated logic (search for a helper first; extract on the second use); dead code;
  abstractions the task does not need; a design pattern that no `Decided` decision names;
  pass-through wrappers or classes too small to justify themselves; mutable global state.
- Write code a beginner-to-intermediate programmer can read.

## Architecture and layers
<!-- A6. Applies when: code changes. A change of a layer or a boundary needs a decision (Workflow). -->

- `docs/design.md` defines the layers and their import rules. Before writing code, name the module
  that owns the change. Before creating a module, state its name, layer, and one responsibility.
- Entry points only import and connect modules. Business logic is pure: no HTTP, UI, or database
  imports. Transport and UI layers only translate and delegate.
- Exactly one module talks to each external system (a file area, a database, a network API, an
  LLM). Pass it into the code that uses it, so tests can use fakes. A module never reaches into
  another module's internals.

## Directory structure
<!-- A7. Applies when: always. The design selects the folders of the code and the tests (point 1). -->

- The table "Directory structure" of `docs/design.md` lists each folder: the folders of Sherpa
  (`docs/`, `config/`, `scripts/`, `.claude/`, `.githooks/`), and the folders of the code and the
  tests that the design selects. Create a folder only when that table lists it, and update the
  table in the same change.
- Never edit a generated file by hand: run the script that makes it.

## Naming and code documentation
<!-- A8. Applies when: always. -->

- Name things for their purpose. Use one term per concept: the Term of the glossary in
  `docs/spec.md`, never a word of its Avoid column.
- Every module, class, and function has a documentation comment in the usual form of the language
  (tests are exempt: their names carry the requirement ID). A module says what it does, what it
  does not do, and the IDs it implements; a class, its one responsibility and its state; a public
  function, its parameters, its result, and its errors.
- Comment only where the behavior is not obvious. Write no TODO comment: report an out-of-scope
  finding under "Assumptions and open questions".

## Configuration and constants
<!-- A9. Applies when: code reads a configurable value. Secrets: see Security and privacy. -->

- Settings live in `config/.env`, which is never committed. The first setting creates the committed
  `config/.env.example`: every key, with its default or empty if secret. One config module reads
  `config/.env` and the environment, and only the entry point uses it: it passes typed settings
  objects down. A missing or invalid value fails clearly at startup.
- Never write a behavior-affecting value inline (URLs, ports, paths, model names, limits,
  timeouts): it comes from config. Fixed vocabularies are enums in the module that owns them.
- To add a setting, in the same change: add the key to `config/.env.example`, tell the user to add
  it to `config/.env` (no session reads it), add a typed field to the config module and a row to
  the settings table of `docs/design.md`, and pass the value from the entry point.

## Dependencies
<!-- A10. Applies when: the project uses third-party libraries. -->

- Prefer the standard library. Ask before adding any dependency, and say why the standard library is
  not enough. One that the table Libraries of `docs/design.md` names is approved, and so are the
  check and test tools of its table Tools. Install only into the project's isolated environment,
  never into the global interpreter or a base environment. List each direct dependency with its
  exact version in the dependency file of the language, in the change that first uses it.

## Testing
<!-- A11. Applies when: the project has automated tests. The table Tools of docs/design.md names the test tools. -->

- Every requirement ID and every acceptance example has a test at the level that the table "Test
  levels" of `docs/design.md` gives it, named after its ID. The levels are `unit`, `e2e`, `ui`,
  and `live`. No milestone runs a `live` test, and no other test needs a live external service.
- Never weaken or edit an existing test, baseline, or fixture to make it pass. Change one only when
  its requirement changed, and say so in the report.
<!-- A11a. Test code. Applies when: a test changes. -->
- Every user workflow (`When <trigger>, ...`) has an end-to-end test through the outermost entry
  point with no screen. Every UI workflow requirement also gets one `ui` test.
- Test public behavior: one behavior per test, and every test asserts something. Tests are
  deterministic (seeded randomness; no real clock, external network, or sleeps). They use temporary
  folders and invented data, and never touch real config, data, or user files.

## Error handling
<!-- A12. Applies when: always. -->

- Catch an exception only at an external boundary (file system, network, database, LLM,
  subprocess), only to add context, and re-raise with the original error attached. Never catch to
  recover, fall back, or swallow, unless a requirement asks for it and a `Decided` decision says how.
- Do not catch unexpected errors: the top level shows the full error, logs it, and stops. Invalid
  user input is not an error: reject it with a message that names the field and the rule. An error
  message never holds a secret or user content.

## Git and destructive actions
<!-- A15. Applies when: always. Commit and push timing is in docs/workflow.md. Needs .claude/settings.json (see assets/). -->

- Work on `main` unless told otherwise. Never commit `config/.env`, secrets, user data, model
  weights, exports, logs, or caches. Before the first commit, check that `.gitignore` covers them.
- `.claude/settings.json` blocks or asks before destructive commands. Never work around a block
  with a different command.
- Delete recursively only a scratch folder you made. Never touch files outside this repo, the
  paths listed as protected under Project rules, or another program's process.

## Security and privacy
<!-- A16. Applies when: always. -->

- Secrets (API keys, tokens, passwords) live only in `config/.env` or the platform's secret store,
  never in code, committed files, logs, error messages, reports, or browser-side code.
- Never read `config/.env`: what a session reads goes to the AI provider. `config/.env.example`
  names the keys. Deny rules in `.claude/settings.json` block the usual commands that read it.
- User data stays on the machine. A flow of user data to an external service must be a row of the
  table External services of `docs/design.md`, which the user approves. Servers listen on
  `127.0.0.1` unless the design says otherwise. Telemetry is off.
- Never run, test, or debug against the user's real data: use a copy in a scratch folder, and
  delete it afterwards. Reports give counts, never content. Fixtures and docs use invented data.

## Living docs
<!-- A17. Applies when: always. -->

- Update every doc a change makes inaccurate in the same change, and be specific. Each doc owns one
  kind of fact. Link to the owner; do not copy.

  | Change | Update |
  | --- | --- |
  | Behavior or a requirement | `docs/spec.md`, with the user's approval |
  | Architecture, data model, settings, directory layout, rules, thresholds | `docs/design.md` |
  | Setup, how to run, user-visible changes | `README.md` |
  | New generated files, caches, secrets | `.gitignore` |

- Docs that a person reads use ASD-STE100 Simplified Technical English: top-down, short sections,
  tables and lists before prose, one fact in one place.
- Never edit `CLAUDE.md` without the user's approval. When a fact in it goes stale or a rule needs
  to change, propose the exact change, and edit only after approval.
<!-- A17a. README. Applies when: README.md changes. -->
- `README.md` always has: What it does, Stack (with versions), File structure, Setup, How to run,
  How to test. Setup says how to install the dependencies, fill `config/.env`, and check every
  external dependency before the first run.
