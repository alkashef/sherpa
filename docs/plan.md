# Plan — sherpa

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

**Next milestone number: M45**

## Milestones at a glance

| Milestone | Description | Model | Effort | Human test | Status |
| --- | --- | --- | --- | --- | --- |

## Milestones

None planned.

## Trial projects

The user tests the released sherpa in a real project later, and points Claude to it (December 22,
2026). The runner does not do this work. Each stop and each fault of that run is a cause in
`unapproved-ideas.md`. The method of a trial (point 48):

1. Install the skill of the release in a second profile of Claude Code (`CLAUDE_CONFIG_DIR`). The
   human signs in there one time.
2. Build two small projects of different types, for example a command-line tool in Python and a
   browser game in TypeScript. Each one has three to five milestones.
3. Record the table of measures of each run as the baseline.
4. In a copy of each project, put one fault of each kind of points 27 and 28 into the code, one at a
   time. See that the check refuses each one.
5. Repair each case that stops a run. Make a general rule only for a cause that occurs two times.

**Done when:** each run ends with 0 stops, or each stop has a repair and a second run with 0 stops.
