# Plan — {{PROJECT_NAME}}

The milestones of the version, in their order. `/write-plan` writes them, and the runner builds
them. A milestone leaves this file in the commit that finishes it, and the git history keeps it.
When the run keeps a milestone in the plan, its Status is `stays`, and its block gets the entry
Stays with the reason.

Each milestone has one row in the table and one block in this form. A milestone has a Human test
only if no tool can prove the result. Only a fix milestone has Fixes, and only the runner writes
Stays.

```markdown
### M<n> — <title>

- **Refs:** <requirement IDs, EX-NNN and DEC-NNN>
- **Module:** <the module that owns the change>
- **Depends on:** <requirement IDs, or none>
- **Build:** <the steps>
- **Human test:** <the steps and the expected result>
- **Fixes:** <M-numbers>
- **Stays:** <the reason>
```

**Next milestone number: M1**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.
