# Unapproved ideas

Ideas for later that nobody approved. An idea is not a requirement and not a design decision: never
design, plan, test or build from this file (`docs/workflow.md`, Rules).

- To note an idea, add one line to the list. Use the user's words and do not act on it.
- To take an idea up, run `/sherpa` and name it. `/sherpa` routes it to `/write-spec` (new or
  changed behavior), `/write-design` (a change of design with no change of behavior) or
  `/write-plan` (a fix of behavior the spec already states).
- The skill that takes an idea up deletes its line, and so does the user who drops one. Git history
  keeps it.

## Ideas

One line each: `- <YYYY-MM-DD>: <the idea>`.

None yet.

## Causes from the runs

The run review writes this list after each run, and the runner commits it (`docs/workflow.md`, Run
review). A script counts the causes, so do not change a line by hand. Each key has one line, in this
form:

`- <key> (count <n>): last case <YYYY-MM-DD>, runs <run IDs>. <the cause>. Prevented by: <the
requirement or the check that should prevent it, in one sentence, or none>. Change: <one requirement
or one check, or none yet>.`

A line with the count 1 proposes no change. From the count 2, it proposes one change. The human
approves or rejects that change before the release. After the release that has an approved change,
the human deletes its line, so a new case starts at the count 1.
