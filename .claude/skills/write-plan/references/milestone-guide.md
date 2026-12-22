# Milestone guide

## Size

A milestone is one unit of delivered behavior. Test it with these questions:

- Can one session finish it, including its tests, in one commit?
- Can a test prove each of its requirements, at the level that the design gives it? A human test
  stands in only for what only a person can judge (see Human test).
- Can the user say what is different when it is done?

If any answer is no, split the milestone or merge it with a neighbor.
Do not make a milestone for "set up" work that no test can show. Put setup in the first milestone
that needs it.

## Order

1. A milestone comes after everything it needs.
2. Put the riskiest unknown early, so a problem is found while the plan is cheap to change.
3. Prefer a thin end-to-end slice first. Then widen it.
4. Keep a milestone that changes a shared interface separate from the milestones that use it.

## Coverage

Make a list of requirement IDs with the milestone that owns each. A non-functional requirement
(`NFR-NNN`) belongs to the milestone where its test first can run, or to its own milestone when it
needs separate work. A requirement with status Withdrawn needs no milestone.
What only a person can judge is not a milestone: it is the human test of the milestone that
completes the scenario (see Human test). Put the requirements of one acceptance example in one
milestone, so that the example's test can pass there, and name the example in the Refs.

## Dependencies

Depends on names the requirement IDs of earlier milestones that the milestone needs, not the
milestones. When the run keeps a milestone in the plan, only the milestones that depend on its
requirements wait with it, and the run continues with the others. So name a dependency only when
the milestone cannot pass without it, and write `none` when it can.

## Model and effort

| Work | Model | Effort |
| --- | --- | --- |
| Mechanical or repetitive: rename, move, copy a pattern, fill a table | `haiku` | `low` |
| Ordinary feature that follows a clear design | `sonnet` | `medium` |
| Feature with several rules, exceptions, or integration points | `sonnet` | `high` |
| Hard to reverse, security-relevant, concurrency, data migration, or a new shared structure | `opus` | `high` |
| Unclear design edge, or work where a mistake costs a lot | `opus` | `xhigh` or `max` |

Start from `sonnet` with `medium`. Move up only for a reason you can state in one line. Allowed
values are in `docs/workflow.md`.

An alias (`sonnet`) follows the newest model of its family, so the same plan can run on a newer
model next month. A full model ID (`claude-sonnet-5-5`) stays on that version. Use an ID when a run
must be repeatable.

## Build

- Describe the smallest change that the tests of its requirements need.
- Name the files or modules the design assigns. Do not specify private functions.
- Leave out anything the design does not decide. The milestone's session decides it, records it
  as a `Proposed` decision, and reports it (`docs/workflow.md`, Rules).
- Name no test and no gate. The test session writes the tests from the spec and the design, and
  the gate is the same for each milestone.

## Human test

Each human test costs the user's time. Keep them few:

- Give a milestone a human test only when it completes a user scenario that no tool can prove.
- Where a tool can prove the result, the design gives the requirement a test level. A `ui` test
  proves what the screen shows.
- Put the human test at the milestone that completes the scenario, not at each step of it.
- Join the judgements of one scenario in one entry.
- Write the entry for a person who did not read the plan: what to start, what to do step by
  step, and the result to expect.

## Example of one row and block

```markdown
| **M3** Record a payment | A clerk records a payment and the balance falls | sonnet | medium | no | open |

### M3 — Record a payment

- **Refs:** PAY-001, PAY-002, EX-001, EX-002, DEC-004
- **Module:** `src/payments/record.py`
- **Depends on:** ACC-001
- **Build:**
  - Add `record_payment` to the payments module.
  - Refuse an amount above the balance.
```
