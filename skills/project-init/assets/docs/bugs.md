# Known bugs

One row for each known bug that no milestone fixed yet. A timed test that fails (a test of a time
limit, with the marker `timed`) is a warning, not a failure: `python scripts/check.py` prints a
`WARN:` line, and its row comes here. In a chat, the session adds the row in the same commit. In a
run, the runner adds it at the end of the milestone. A second failure of the same test changes
only its Last seen date. When the plan has no open milestone, `/sherpa` starts `/write-plan`,
which turns each row into a fix milestone and deletes the row.

| ID | Requirement | What fails | Evidence | First seen | Last seen |
| --- | --- | --- | --- | --- | --- |
