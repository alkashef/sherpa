# Design of Sherpa

How to build what [spec.md](spec.md) says. [plan.md](plan.md) gives the order of the work. Each
session of the run reads this file in full, because a milestone leaves the plan when it is built. If
this file and the spec disagree, the spec is right.

## 1. Decisions

The user approved these decisions on December 15, 2026.

| ID | Status | Decision | Why |
| --- | --- | --- | --- |
| DEC-001 | Decided | The scripts of Sherpa use the Python 3.12 or later on the PATH, also in a project with no Python. The start checks look for it. No conda environment is necessary. | Point 17. One runtime for the scripts, in each language |
| DEC-002 | Decided | The Tools table of the design holds the commands, and the scripts read them there. No second file repeats them. | Points 2 and 10. Each fact is in one file |
| DEC-003 | Decided | Each test command writes a JUnit XML report, and the `unit` command also writes an LCOV report. | Point 10. Tools of many languages write these two |
| DEC-004 | Decided | The name of a test holds the ID, as `SYNC-001` or `sync_001`. Before the build, the script looks for the ID in the text of the test files. At the gate, the ID must be in the name of a test that passed, in the JUnit report. | Point 23 |
| DEC-005 | Decided | One script of Sherpa makes the mutants, with changes of text on one line. A mutant that does not compile does not count. The Tools table has no row for it. | Points 23, 31 and 33 run one mutant again later, in each language |
| DEC-006 | Decided | An approval is a row in `docs/approvals.json` with the SHA-256 of the document. A different hash is a change with no approval. Only the dashboard writes this file. | Point 11 |
| DEC-007 | Decided | Each run adds JSON lines to `.claude/logs/run.jsonl`. This one file feeds the live table, the run report, the measures and the decision record. | Points 34, 39 and 41 |
| DEC-008 | Decided | At the usage limit or an outage, the runner waits and starts the same session again. The wait is not a try, and its record has the cause and the time. After six hours, the run ends as a stop. | Point 35 |
| DEC-009 | Decided | After a crash or Ctrl+C, the next start continues from the branch of the version. A milestone that did not pass its gate starts again from its tests. | Point 35 |
| DEC-010 | Decided | The question gate runs for each version with a new requirement. A version with only fix milestones does not need it. | Point 16 |
| DEC-011 | Decided | The Tools table names the files of the tests and the locked files. All other files of the project, with no docs and no Sherpa files, belong to the build session. | Points 10 and 24 |
| DEC-012 | Decided | If the spec names no type of clean machine, the machine is `ubuntu-latest` on GitHub. | Point 47 |
| DEC-013 | Decided | The run report has one list of the human tests, not a script. | `principles.md`: a script is a file of commands |
| DEC-014 | Proposed | `set_cell` takes the key, the column and the value as `*cell`, so that a call with six positional values stays the same. | The limit of four arguments of point 27 refuses six named arguments. Auto-decided in M2, review |
| DEC-015 | Proposed | `commands.run` starts the command with no shell. On Windows, the system splits the text of the command, and on Linux `shlex` splits it. A command of the Tools table that needs a shell names it, such as `cmd /c npm test`. | No shell is the safer default, and the lint rule refuses a shell. Auto-decided in M2, review |
| DEC-016 | Proposed | A line end of a document is a line end of Markdown: LF, CR or CRLF. `set_cell` refuses a value with one (`ValueError`) and leaves the file as it was. A value with another break of `str.splitlines` (such as U+2028) is refused, or `table` gives it back whole. | Markdown ends a line only at LF, CR or CRLF, and the tests ask for no more than the design says. Auto-decided in M2, review |
| DEC-017 | Proposed | `tools` reads the table below the heading `Tools` of `docs/design.md` (as `table(root, "design", "Tools")`). The Check cell and the Files cell are lists that a comma separates, with the spaces cut. An empty Files cell gives `()`, and an empty Report cell gives `""`. A command `not applicable: <reason>` (or `not applicable` alone) gives `command == ""` and `reason == "<reason>"`, and every other row has `reason == ""`: a command that only starts with the words (`not applicable-linter {files}`) is a command. A check that two rows (or one row twice) name is refused with `ValueError`. A project with no such table, or with no row in it, gives `{}`. | Section 3.1 names the columns and the form `not applicable: <reason>` but not the heading, the list form or the fields of such a row, and the three other tables of a project use their name as their heading. Auto-decided in M4, review |
| DEC-018 | Proposed | `case_results` gives `[]` for a report that is missing, empty, cut short, not XML, or XML with no `testcase`. `covered_lines` keeps only a line with a count of 1 or more, gives the file name as the LCOV file writes it, and adds the counts of a line when a file has more than one record. `branch_share` is the sum of all `BRH` over the sum of all `BRF` (it gives `None` if the sum of `BRF` is 0 or there is no branch), and it gives `None` for a report that is missing or empty, or that has a record with no `BRF` or no `BRH` while it has the other, more than one of them, or a `BRH` above its `BRF`. A value of `DA`, `BRF` or `BRH` is ASCII digits only. A `DA` line after `end_of_record` and before the next `SF` belongs to no file. A UTF-8 byte order mark is not a part of the first line. | Section 4 does not say what a bad report or an uncovered line gives. CHK-003 needs a bad report to be a result that the check can fail on, and not a crash. Auto-decided in M4, review; repaired after the last review of M4 |
| DEC-019 | Proposed | `tools` refuses with `ValueError` a Tools table that lacks the column Check, Command, Files or Report, a row with no check name, and a check with no command and no reason (`not applicable:` with an empty reason too). `case_results` reads a report whose tags have a namespace or a prefix, and gives `[]` for a report with an encoding that Python does not know. A line of an LCOV report ends at LF, CR or CRLF only, so a file name keeps another break (such as U+2028). | A design with a wrong table is a fault that the check must show, not a check with no tool. A valid report must not lose its tests, and a name must not be cut. Auto-decided in M4, review |
| DEC-020 | Proposed | The Files cell of the Tools table holds glob patterns below the root of the project, such as `src/*.py` or `src/**/*.py`. The files of a row are the files that a pattern matches. `{files}` gets each selected file as one argument, also a name with a space. `check.py` runs each command in the root of the project. | Section 3.1 does not say the form of the Files cell or of `{files}`. CHK-001 and CHK-007 need it. Auto-decided in M5, review |
| DEC-021 | Proposed | `CheckResult.state` is `passed`, `failed` or `skipped`. A test check that does not start after a failed static check is `skipped`, never `passed`. A report that is there from before the command started is not a report of the command (CHK-003). `--edited FILE` runs `fix` and then `lint` with `{files}` equal to this one file, and prints the output of `lint`. With no row `build`, the full checks run the `e2e` and `ui` tests on the files of the project, until M18. | Section 4 names the modes but not the states, the old report, the checks of `--edited`, or the full checks before the package exists. Auto-decided in M5, review |
| DEC-022 | Proposed | `check.py` gets the files of a row from git: each file that git tracks, and each other file that git does not ignore. The input hash uses the git object ID of each file: from the index for `--commit`, and from `git hash-object` for the working files. Thus a staged text and the same working text give the same hash. Without git, the checks stop with an error. A pattern that names a folder selects each file below it. A whole pass of `--fast` or `--full` adds one hash of all the rows of the fast checks to `passed.json`, with the key `fast`, and `--commit` looks for the hash of the staged files there. A row with no Files never counts as a pass. When `--commit` refuses, it names each fast row with no Files, or else each file of the fast rows whose working text is not its staged text: an untracked file, a deletion that is not staged, or a change after `git add`. The refusal of such a difference stays, because the staged files were not checked as they are. A file of the rows that changes during the run keeps no pass, because the checks did not read the text of the hash. Each row that does not apply gives its own reason. In `--edited`, a command that does not start or does not end is a problem that the hook reports. A fault of a file, such as a report that Windows keeps locked, is a reason: the hook gives it in its `block` decision, and the other modes exit with code 2. When the table has the row `test-files`, a test check gets only the files that the Files cell of that row selects. With no mode, `check.py` runs `--fast`. `--edited` with no FILE reads the JSON of the Claude Code hook and gives a `block` decision. The full checks run the static checks, `unit`, `e2e`, `ui` and the three scans, but not `live` or `random`. The scans run with the static checks and do not stop the tests. `--clean` runs `install`, and a failed `install` stops `random`. A check with no selected file is `skipped` when its command has `{files}`, or when only the changed files count. `{folder}` gets the value of `SHERPA_PACKAGE`, or the root. Each command has a time limit of 3600 seconds. | Section 4, DEC-020 and DEC-021 do not say how the hook compares the staged files, what a row with no Files or a folder pattern gives, or the input of `--edited` from a hook. The settings start `--edited` with the JSON on stdin, and the `e2e` row can also select files of the code. Auto-decided in M5, review ; repaired after the last review of M5 |
| DEC-023 | Superseded | When `{files}` makes a command longer than 8000 characters, `check.py` runs the command more times, each time on a part of the selected files, so that each file is in one command. `batches(command, root, files)` gives these commands. A test check reads its report after each command. The check fails if one command fails. | On Windows, a command line has at most 32,767 characters, and 8,191 with `cmd /c` (DEC-015). A row with a few hundred files is longer, and then its check fails on each run. Auto-decided in M5, review |
| DEC-024 | Proposed | The input hash of each row of the Tools table also covers the files that the Files cell of the row `locked-files` selects, such as the config of a linter or a test tool. These files do not go to `{files}` or to the selection of a check. With no row `locked-files`, the hash is as before. | The config of a tool cannot be in the Files cell of a row with `{files}`, because the tool then gets it as an argument. Without this, a changed config keeps the old pass, and `--commit` accepts code that the new config refuses (CHK-001). Auto-decided in M5, review |
| DEC-025 | Superseded | The fixed list of INIT-001 (EX-001) is: `.claude/settings.json`, `.githooks/pre-commit`, `.gitignore`, `CLAUDE.md`, `README.md`, `config/sherpa.json`, and in `docs/` the files `design.md`, `plan.md`, `releases.md`, `spec.md`, `unapproved-ideas.md`, `workflow.html` and `workflow.md`. Then `scripts/` holds a copy of each file of `S`, and `.claude/skills/` holds the seven skills `code-review-sherpa`, `sherpa`, `write-design`, `write-plan`, `write-spec`, `write-tests` and `write-ui`, each with its `SKILL.md` and only files of the same skill in `K`. A new project gets no other file: no starting folder for the code or the tests (`src/`, `tests/unit/`), no `.vscode/`, no `.github/`, no rules file and no tool config. The installer makes no environment and calls no `conda`. | The spec and section 2.8 name the parts that leave, but no file names the list. INIT-001 names the rules, the docs, the skills, the scripts and the dashboard, and point 1 lets the design select the folders of a language. `config/sherpa.json` keeps the test writer, and `docs/releases.md` the releases. The files of `S` and `K` change in later milestones, so the test reads them there. Auto-decided in M6, review |
| DEC-026 | Superseded | The fixed list of INIT-001 (EX-001) is: `.claude/settings.json`, `.gitattributes`, `.githooks/pre-commit`, `.gitignore`, `CLAUDE.md`, `README.md`, `config/sherpa.json`, and in `docs/` the files `design.md`, `plan.md`, `releases.md`, `spec.md`, `unapproved-ideas.md`, `workflow.html` and `workflow.md`. Then `scripts/` holds a copy of each file of `S`, and `.claude/skills/` holds the seven skills `code-review-sherpa`, `sherpa`, `write-design`, `write-plan`, `write-spec`, `write-tests` and `write-ui`, each with its `SKILL.md` and only files of the same skill in `K`. A new project gets no other file: no starting folder for the code or the tests (`src/`, `tests/unit/`), no `.vscode/`, no `.github/`, no rules file and no tool config. The installer makes no environment and calls no `conda`. | DEC-025, with `.gitattributes`: the user approved it in M6 (approval 2 of December 16, 2026). It keeps the LF line ends of the git hook and `scripts/run-check.sh`, which fail with CRLF. Supersedes DEC-025. Auto-decided in M6, review |
| DEC-027 | Proposed | `A/.claude/settings.json` has no permission rule for an install. The guard of M11 refuses an install with the program of the `install` row (GUARD-002). | A rule such as `Bash(* install *)` also matches `git commit -m "M3: add the install step"`, and an `ask` rule refuses in an unattended session, so the commit stops. A rule that names a program names a language (NFR-001). No project runs with these settings before M11. Auto-decided in M6, review |
| DEC-028 | Proposed | `spec_problems` (`--spec`) reads only `docs/spec.md`. A functional requirement is a requirement whose ID does not start with `NFR`, and it has an example when a row of the table Acceptance examples (a row that is not withdrawn) cites it in its second cell. A launch part has a row (the name is not case-sensitive), and the row names a requirement of the spec or gives a reason. A part with `not applicable` and an empty Reason is a gap. A duplicate ID is an ID in the first cell of two rows of the spec, withdrawn rows too. A row of the table Open questions with any text is a gap, approved or not. The new spec template has the table Launch checklist as section 9, before Review and approval (section 10), so that sections 1 to 8 keep their numbers. | Section 3.2 and SPEC-001 to SPEC-003 do not say where a requirement has its example, what a row with IDs and no reason gives, or where the table is. Auto-decided in M7, review |
| DEC-029 | Superseded | `consistency_problems` (`--consistency`) reads each table of the design below the heading with its name (`Approved parts`, `Test levels`, `Tools`), with or without a number, and not a whole section: the test levels come from the table `Test levels` only, and a requirement with no level gives a line that starts with `<ID> has no test level`. Each ID of the entry `Depends on` of a block must be a requirement row of the spec. "The Tools table lacks a check" means: the table has one row or more, and a name of section 3.1 (all 27 names, also the group Project) is in no row. Each missing name is a problem that names it. A Tools table with no row is no problem, because a new project has no tool before its plan step. The plan of a new project has no milestone: `milestones` gives `[]`, and `add_milestone` works on it. | Section 3.1 lists the names but does not say which ones a complete table needs, and PLAN-003 does not say how a new project with an empty table passes. DEC-017 reads `Tools` below its heading, and the other tables use their name as their heading. Auto-decided in M8, review |
| DEC-030 | Proposed | `add_milestone` writes the row with the title in the cells Milestone (`**M<n>** <title>`) and Description, `yes` in Human test when the milestone has one, and `open` or `stays`. It writes the block of section 3.3: Refs with the requirements and then the examples (`none` with no ID), the module in backticks, Depends on with `none` when it is empty, Build and Human test as one line for one step or one nested item for each step, and Fixes and Stays only when they have a value. A milestone with the number 0 gets the next free number (the counter `Next milestone number` of the plan, or one more than the last block). A number that the plan has already, a text with a line end, or a plan with no table Milestones at a glance or no heading Milestones is refused with `ValueError`. The counter goes up above the number. The block goes to the end of the section Milestones, in place of `None planned.`. `milestones` reads the model and the effort from the row, and each ID of Refs that is not an `EX` or a `DEC` is a requirement: a `DEC` of the Refs is not a field of `Milestone`. `remove_milestone` and `keep_milestone` refuse a number with no block (`ValueError`), and `keep_milestone` also an empty reason. `waits_for` gives the first ID of `depends_on` that a requirement of another staying milestone has. | Sections 3.2, 3.3 and 4 name the entries and the functions, but not the Description, the form of the steps, the number of a new milestone, or the faults. Auto-decided in M8, review |
| DEC-031 | Proposed | The design of a new project keeps the tables Libraries and External services: they say how the code uses each library and what data each service gets, and the table Approved parts holds the approval, the ceiling and the check of each part. `/write-design` writes the rows of the table Tools, and `/write-plan` writes the config of each tool, the dependency files and `.github/workflows/clean.yml`. The table Test levels is the section `5. Test levels`, with no Test tool column. `spec_coverage.py` with no mode exits with code 2 and its usage. Until M26, `A/docs/workflow.md` keeps its old block template and its old step of the build in a chat (section 7). | Point 10 puts the libraries and the services in Approved parts, but the dashboard shows the table Libraries in the design review. Point 10 says that the design names each tool and that the plan step writes the configs. Auto-decided in M8, review |
| DEC-032 | Superseded | `consistency_problems` (`--consistency`) gives one problem for a Tools table with a row that lacks the column Check, Command, Files or Report. The problem names each missing column. The check does not read the names of the checks from another column. | DEC-019 refuses such a table in `tools`, so the consistency check must show the same fault and not pass. Auto-decided in M8, review |
| DEC-033 | Proposed | `add_milestone` refuses with `ValueError` a module that would read back as another module, such as `` `src/x.py` `` (the block writes it as it is, and reading removes the backticks), and leaves the plan as it was. `consistency_problems` (`--consistency`) gives a problem for each heading of level 3 below Milestones that is not `### M<n> - <title>` (a hyphen, an en dash or an em dash), and the problem names the heading. It also gives a problem for each row of Milestones at a glance with no block, and the problem names the M-number. | EX-022 needs a milestone that reads back equal, and a block that is not read would let its Depends on name an ID that the spec does not have (EX-024). Section 3.3 gives the form of the heading, but not what happens to another form. Auto-decided in M8, review |
| DEC-034 | Proposed | `consistency_problems` (`--consistency`) reads each table of the design below the heading with its name (`Approved parts`, `Test levels`, `Tools`), with or without a number, and not a whole section: the test levels come from the table `Test levels` only, and a requirement with no level gives a line that starts with `<ID> has no test level`. Each ID of the entries `Refs` and `Depends on` of a block is checked by its kind: a requirement ID must be a requirement row of the spec, an `EX` an example row of the spec, and a `DEC` a decision row of the design. A line with no indent right below the text of an entry, with no blank line between, continues the entry, for `milestones` too, unless it starts a list item, a heading, a quote or a code block. After a blank line, such a line ends the entry. "The Tools table lacks a check" means: the table has one row or more, and a name of section 3.1 (all 27 names, also the group Project) is in no row. Each missing name is a problem that names it. A Tools table with no row is no problem, because a new project has no tool before its plan step. The plan of a new project has no milestone: `milestones` gives `[]`, and `add_milestone` works on it. | DEC-029, with the continuation lines: a writer who wraps a long entry must not hide the IDs on the next line from the check (EX-024). PLAN-003 refuses an ID that the documents disagree on, and an example of the spec in Depends on is not such an ID. Supersedes DEC-029. Auto-decided in M8, review |
| DEC-035 | Proposed | `add_milestone` reads its new row and block back before it writes the plan, and refuses with `ValueError` (with a message) each milestone that would read back as another milestone, and leaves the plan as it was. Such a milestone has, for example, a text field with spaces at its ends (the title, the reason of Stays), an empty build step, a requirement ID that is not upper case, an `EX` or a `DEC` ID among the requirements, or an entry of `depends_on` that is not one ID. This widens the module case of DEC-033 to each field. | EX-022 needs a milestone that reads back equal, and DEC-030 and DEC-033 name only some of the faults. Refusing is the conservative choice: a plan never holds a milestone other than the one that was added. Auto-decided in M8, review |
| DEC-036 | Proposed | `consistency_problems` (`--consistency`) gives one problem for a Tools table with a row that `tools` refuses. A table that lacks the column Check, Command, Files or Report gives a problem that names each missing column. Each other refusal of `tools` (a check in two rows, a row with no check name, a check with no command and no reason) gives a problem with the message of `tools`. The check does not read the names of the checks from another column. | DEC-032, widened to each refusal of `tools` (DEC-017, DEC-019): the consistency check must show the same fault as `tools` and not pass. Supersedes DEC-032. Auto-decided in M8, review |
| DEC-037 | Proposed | The document of `approve`, `is_approved` and `change_since_approval` is `spec` or `design`. The hash is the SHA-256 of the UTF-8 text with each CRLF and each CR changed to LF, written in `docs/approvals.json` as 64 hexadecimal digits. `approve` writes the file and commits it with the document; approving `design` also approves the text of the spec. `change_since_approval` gives a diff of the document with the text that was approved, or `""`. The approval buttons are on the pages `spec-review` and `design-review` (`data-view`). A button is an element with the attribute `data-approve='spec'` or `data-approve='design'` and the text `Approve`. A page of a document with a problem shows each problem line of `spec_problems` (spec) or `consistency_problems` (design) and has no such element. The page of the design shows `change_since_approval` of the spec. Each page holds the token of the server as `<meta name='sherpa-token' content='TOKEN'>`, and the server makes it at its start. The button sends `POST /approve/spec` or `POST /approve/design` with the header `X-Sherpa-Token`. A POST with no token or another token gets 403, and the server writes nothing. `K/write-spec/SKILL.md` and `K/write-design/SKILL.md` tell the human to press `Approve`, and no skill sets a status. | APPR-001 to APPR-004 and DEC-006 do not say the form of the document name, of the hash for a line end, of the button, of the token or of the POST. Auto-decided in M9, review |
| DEC-038 | Proposed | `docs/approvals.json` is one JSON object with the keys `spec` and `design`. Each value has `sha256` (the hash of DEC-037) and `text` (the approved text with LF line ends), so that `change_since_approval` needs no git history. A file that is missing or bad gives no approval, and `change_since_approval` gives `""` for a document that was never approved. `approve` commits only the approvals file and the documents that it approves, and a commit that git refuses (no repository, or a failed hook) leaves the approvals as they were and raises `RuntimeError`. `approve` changes no Status of a decision. A review page offers `Approve` only when `spec_problems` is empty, and the design page also needs `consistency_problems` and `spec_problems` empty, because the design approval approves the text of the spec. A POST for a document with a problem gets 409 with its problem lines, and the server compares the token in constant time. A document with no problem and an approved hash shows a note in place of the button. `/write-plan` reads the approval of the spec from `is_approved`. | DEC-037 does not say what the file holds, what a refused commit does, or whether a decision changes. A decision that the approval changed after the hash would end the approval it made. Auto-decided in M9, review |
| DEC-039 | Superseded | The button `Approve` carries `data-hash='<64 hex digits>'`: the SHA-256 of the text of its document (DEC-037) as the page was made. The button sends it in the header `X-Sherpa-Hash` with the token. After the check of the problems (DEC-038), a POST whose hash is missing or is not the hash of the text on the disk gets 409 and no approval, and the server writes nothing. A page that was made before an edit cannot approve the new text; a new page shows the new hash. | APPR-001 and APPR-003: the approval is the hash of the text that the human read. DEC-037 sends only the token, so a text that changed after the page was made would be approved without a read. Auto-decided in M9, review |
| DEC-040 | Proposed | DEC-039, and the button of the design also carries `data-spec-hash='<64 hex digits>'`: the SHA-256 of the text of the spec as the page was made. It sends it in the header `X-Sherpa-Spec-Hash`. After the check of the problems (DEC-038), a POST to `/approve/design` whose design hash or spec hash is missing or is not the hash of the text on the disk gets 409 and no approval, and the server writes nothing. The button of the spec carries no spec hash. | DEC-037: the approval of the design approves the text of the spec. A spec that changed after the page was made would be approved without a read. Supersedes DEC-039. Auto-decided in M9, review |
| DEC-041 | Proposed | The server answers a GET or a POST whose `Host` header is not `127.0.0.1:<port>` or `localhost:<port>` (the port of the server) with 403 and the text `The request has a foreign Host.`, and changes nothing. A request with `Host: [::1]:<port>` gets 403 too. | APPR-003: the page holds the token (DEC-037), so a page that rebinds a name of its own to 127.0.0.1 could read the token with a GET and then send the POST. The check on `Host` stops that, for the GET and for the POST. Auto-decided in M9, review |
| DEC-042 | Proposed | The page of the design offers `Approve` only when `docs/approvals.json` has a row for the spec from an earlier approval. A POST to `/approve/design` with no such row gets 409 and the line `The spec has no earlier approval. Approve the spec first.`, and the server writes nothing. The rule reads the row, not `is_approved("spec")`: after an answer of the question gate changes the spec, the row stays, and one button approves the two documents. | APPR-002: the approval of the design approves the text of the spec, so a spec that was never approved must not be approved by the button of the design. Auto-decided in M9, review |
| DEC-043 | Proposed | `approve(root, document, *, sha256=None, spec_sha256=None)` takes the hashes that the page showed (DEC-039, DEC-040). It reads the text of the document, and for `design` the text of the spec, and compares each given hash with the SHA-256 of that text (DEC-037) before it writes. A hash that differs gives `StaleTextError` (DEC-044), and nothing is written or committed. The server answers that error with 409. A hash that is `None` is not compared. | DEC-037, DEC-039, DEC-040: the server checks the shown hash, and the text can change between that check and the write, so `approve` checks again. A keyword argument and a message are the smallest form that a test can follow. Auto-decided in M9, review |
| DEC-044 | Proposed | `documents.StaleTextError` is a subclass of `ValueError`. `approve` raises it when a shown hash is not the hash of the text that it reads, and the server answers 409 for its type, not by the words of its message. Another `ValueError` gets 500. A review page shows the note "approved" only when the approved hash is the hash of the text that the page read and of the text on the disk now. Else it shows the button with the shown hash, and a press gets 409. | APPR-001: the words of a message are no contract, and a page must not say "approved" for a text that changed on the disk. Auto-decided in M27, review |
| DEC-045 | Proposed | The fixed list of INIT-001 (EX-001) is the list of DEC-026, and also each file of `A/.claude/plugins/build/`: the plugin of the role `build`, with the skills `systematic-debugging` and `verification-before-completion` of superpowers 7.0.2, its license and its `plugin.json`. The copy has the cuts of NFR-001 and SES-002: it names no language, and it names no skill that the plugin does not have. A project gets a copy of each file of that folder. The search for the names of NFR-001 reads this folder. The other searches of the text of the assets skip it, because Sherpa does not write its text. Supersedes DEC-026. | The plan of M10 says that the installer copies the plugin and that the tests of the words skip it, but DEC-026 does not name the folder, so its test refuses the new files. Auto-decided in M10, review |
| DEC-046 | Proposed | `run_session` starts the program `claude` that the PATH gives (on Windows also `claude.cmd`), in `folder`, or else in `root`. The session gets the environment of the runner, with `SHERPA_RUN` and with `SHERPA_ROLE` set to the role. It gets `--setting-sources project`, so that it loads no settings of the user (SES-002). Only the role `build` gets `--plugin-dir` with the folder `<root>/.claude/plugins/build`. The prompt that the session gets holds the prompt of the caller and the form of the `DECISION` line of section 3.4. | Section 3.6 and the plan name the plugin and the role, but not how a session loads only the settings of the project, where the plugin is, or how a test puts its fake in place of `claude`. Auto-decided in M10, review |
| DEC-047 | Proposed | `sessions.WAITS` is the tuple of the waits after a usage limit or an outage, in seconds: 60, 300, and then 900 while the sum stays at six hours or less (23 waits of 900, 21,060 seconds in all). `sessions.TIME_LIMIT` is the time limit of one start of `claude`, in seconds. `run_session` reads the two at each call, so that a test can make them short. A start that ends at the usage limit (section 2.7) or with an outage adds a record `wait` with the cause `usage-limit` or `outage`, the reason (the text of `claude`) and the seconds of the wait. Then it waits and starts the same session again. After the last wait, the session ends as `failed`. A start that passes the time limit is `timed out` and is not started again. `run_session` adds one record `session` when the session ends, not one for each start. The parts of a report line are split at `\|`, with the spaces cut. A line with fewer parts than its form in section 3.4 is not in `lines`, and it gives one record `broken` with the whole line as `text`. Each complete `DECISION` line gives one record `decision`. | DEC-008 and the plan give the waits and the six hours, but not the names that a test can make short (section 5.1), the cause, what a record `session` counts, or the form of a broken line. Auto-decided in M10, review |
| DEC-048 | Proposed | `run_session(root, role, prompt, milestone, *folder)` takes the folder of the session as a fifth positional value, and refuses more than one with `TypeError`. A call with five positional values stays the same as in section 4. A role that section 3.6 does not name is refused with `ValueError`. | The limit of four arguments of point 27 refuses a fifth named argument, as for `set_cell` (DEC-014). Auto-decided in M10, review |
| DEC-049 | Superseded | `run_session` gives the prompt to `claude` through a pipe on its standard input, as UTF-8. The text of the caller comes first, then the rules of a run: a rule of the prompt is stronger than a rule of a skill, the session does not ask, it uses no skill that it does not have, and it writes each decision as a `DECISION` line. The command has `-p`, `--permission-mode bypassPermissions`, `--output-format json` and `--strict-mcp-config`, and `--mcp-config` with the `.mcp.json` of the folder when it has one. A milestone gives `--model` and `--effort`. `sessions.TIME_LIMIT` is 180 minutes, as in the runner of the rebuild. `commands.finish(process, seconds, began)` waits for a process that the caller started and stops its tree at the limit, and `commands.run` uses it. A start is a usage limit when `claude` ends with an exit code that is not 0 and its JSON has `api_error` `usage_limit_reached` or `api_error_status` 429, or its text starts with `You've hit your`. It is an outage when the JSON has `terminal_reason` `api_error` or the text starts with `API Error:`. The state is `finished` only for exit code 0 and a JSON with no `is_error`. The tokens are the sum of `modelUsage`, else of `usage`, over all starts, and the model is the model of `modelUsage` with the most tokens, else the model of the milestone. A report line is a line that starts with its word and a colon, after spaces and a list mark (`-` or `*`). A line with an empty part is broken too. A line with more parts than its form keeps the rest, with ` \| `, in its last part. | On Windows, `cmd.exe` starts a `.cmd` program and gives it no text of a file on its standard input, and a prompt as an argument breaks on `\|` and on line ends. The plan names the parts of a session, but not these values. A decision with no reason or no cost is not the record of SES-003. Auto-decided in M10, review |
| DEC-050 | Proposed | `sessions.ROLE_SKILLS` gives the project skills of each role of section 3.6: `test` gets `write-tests` and `write-scenarios`, `review` gets `code-review-sherpa`, `use` gets `use-software`, and `build` and `questions` get none. `sessions.skill_denials(root, role, folder)` finds each folder of `.claude/skills/` with a `SKILL.md`, in the folder of the session and in the root, whose name the role does not get. For these names, sorted, it gives the options `--disallowedTools` and one value: the rules `Skill(<name>)`, split by commas. With no such name, it gives `[]`. The command of the session ends with these options. The skills of the plugin of `build` are not in `.claude/skills/`, so no rule denies them. | With `--setting-sources project`, a session loads each skill of `.claude/skills/`, so a `build` or `questions` session could use `/write-tests`. Section 3.6 gives the skills of each role, and DEC-046 gives only the plugin. A deny rule is a check of the tool, not a line of the prompt. Auto-decided in M10, review |
| DEC-051 | Proposed | `check.py` gives no file below `.claude/plugins/` to a check, also when a pattern of the Files cell matches it, such as `**/*.ts`: the working files and the staged files of DEC-022 leave out that folder. | The plugin of `build` (DEC-045) holds text that Sherpa does not write, with examples of code that does not run. Sherpa copies it with no change, and the role `build` may not change `.claude/`, so a check that reads them fails on each run. Auto-decided in M10, review |
| DEC-052 | Superseded | `run_session` gives the prompt to `claude` through a pipe on its standard input, as UTF-8. The text of the caller comes first, then the rules of a run: a rule of the prompt is stronger than a rule of a skill, the session does not ask, it uses no skill that it does not have, and it writes each decision as a `DECISION` line. The command has `-p`, `--permission-mode bypassPermissions`, `--output-format json` and `--strict-mcp-config`, and `--mcp-config` with the `.mcp.json` of the folder when it has one. A milestone gives `--model` and `--effort`. `sessions.TIME_LIMIT` is 180 minutes, as in the runner of the rebuild. `commands.finish(process, seconds, began)` waits for a process that the caller started and stops its tree at the limit, and `commands.run` uses it. A start is a usage limit when `claude` ends with an exit code that is not 0 and its JSON has `api_error` `usage_limit_reached` or `api_error_status` 429, or its text starts with `You've hit your`. It is an outage when the JSON has `terminal_reason` `api_error` or the text starts with `API Error:`. The state is `finished` only for exit code 0 and a JSON with no `is_error`. The tokens are the sum of `modelUsage`, else of `usage`, over all starts, and the model is the model of `modelUsage` with the most tokens, else the model of the milestone. A report line is a line that starts with its word and a colon, after marks that are not words (spaces, a list mark, `**`, a backtick). Each part loses the spaces, the `*` and the backticks at its two ends, so `**DECISION:** a \| b \| c` and `` `DECISION: a \| b \| c` `` give the parts `a`, `b` and `c`. A line with an empty part is broken too. A line with more parts than its form keeps the rest, with ` \| `, in its last part. Supersedes DEC-049. | On Windows, `cmd.exe` starts a `.cmd` program and gives it no text of a file on its standard input, and a prompt as an argument breaks on `\|` and on line ends. The plan names the parts of a session, but not these values. A decision with no reason or no cost is not the record of SES-003. The review of M10 found that a line in bold or in backticks gave no record `decision` and no record `broken`, and the runner of the rebuild accepted such a line. Auto-decided in M10, review |
| DEC-053 | Proposed | `run_session` gives the prompt to `claude` through a pipe on its standard input, as UTF-8. The text of the caller comes first, then the rules of a run: a rule of the prompt is stronger than a rule of a skill, the session does not ask, it uses no skill that it does not have, and it writes each decision as a `DECISION` line. At its start, `run_session` makes `root` and the folder full paths, so a relative folder such as `wt` gives the same command as its full path. Then it refuses a root whose full path holds a `%` with `ValueError` and a message that names the path, and it does not start `claude`. The command has `-p`, `--permission-mode bypassPermissions`, `--output-format json` and `--strict-mcp-config`, and `--mcp-config` with the full path of the `.mcp.json` of the folder when it has one. A milestone gives `--model` and `--effort`. `sessions.TIME_LIMIT` is 180 minutes, as in the runner of the rebuild. `commands.finish(process, seconds, began)` waits for a process that the caller started and stops its tree at the limit, and `commands.run` uses it. A start is a usage limit when `claude` ends with an exit code that is not 0 and its JSON has `api_error` `usage_limit_reached` or `api_error_status` 429, or its text starts with `You've hit your`. It is an outage when the JSON has `terminal_reason` `api_error` or the text starts with `API Error:`. The state is `finished` only for exit code 0 and a JSON with no `is_error`. The tokens are the sum of `modelUsage`, else of `usage`, over all starts, and the model is the model of `modelUsage` with the most tokens, else the model of the milestone. A report line is a line that starts with its word and a colon, after marks that are not words (spaces, a list mark, `**`, a backtick). Such marks can also come between the word and its colon. Each part loses the spaces, the `*` and the backticks at its two ends, so `**DECISION:** a \| b \| c`, `` `DECISION: a \| b \| c` `` and `**DECISION**: a \| b \| c` give the parts `a`, `b` and `c`. A line with an empty part is broken too. A line with more parts than its form keeps the rest, with ` \| `, in its last part. Supersedes DEC-052. | DEC-052, and the review of M10: the session runs in its folder, so a relative path of `--mcp-config` or `--plugin-dir` names another file. `cmd.exe`, which starts `claude.cmd`, changes `%NAME%` also in quotes, and no quote stops it, so the session would lose its plugin. A line `**DECISION**:` gave no record `decision` and no record `broken`. Auto-decided in M10, review |
| DEC-054 | Proposed | The refusal of DEC-053 names the folder too. `run_session` makes `root` and the folder full paths, and refuses a root or a folder whose full path holds a `%` with `ValueError` and a message that names that path. It does not start `claude`. The folder is checked also when it lies outside the root. The rest of DEC-053 stays. | The plan of M28: the session runs in the folder, and `cmd.exe` changes `%NAME%` in the path of the folder as in the path of the root. Auto-decided in M28, review |
| DEC-055 | Superseded | The hook is the script `scripts/sherpa/guard.py` of the project. One `PreToolUse` entry of `A/.claude/settings.json`, with the matcher `*` or no matcher, starts it before each tool, with the JSON of Claude Code on stdin. It runs in the root of the project, and `CLAUDE_PROJECT_DIR` names the root too. A refusal is the JSON `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "<reason>"}}` with exit code 0, and the reason of a refused change names its file. A permit prints nothing and ends with exit code 0. The tools that change a file are `Edit`, `Write`, `MultiEdit` and `NotebookEdit`. The path of a tool is the value of `file_path`, `notebook_path` or `path` in its input. A path outside the project and the temporary folder is refused for each tool, also a read. The temporary folder is the folder of `tempfile.gettempdir()`. An install is a shell command whose program is the program of the `install` row, with the word `install`. With no role, the hook refuses only an edit while a run works. A path of `snapshot`, `restore`, `SessionReport.refused` and of a record `refused` is relative to the root, with `/`. | Section 4 and the plan name the hook, its rules and the repair, but not the form of the answer, how the hook finds the root and the temporary folder, or the form of a path. The JSON answer with exit code 0 is the form of the older `--before-edit` hook, because PowerShell changes a refusal by exit code into 1. An `allow` answer would skip the deny rules of the settings. auto-decided in M11, review |
| DEC-056 | Superseded | The hook entry runs `scripts/run-check.sh` with the path of `guard.py` as its first argument, so the guard gets the same Python as `check.py` (DEC-001). With no such Python, the script refuses the tool of a session (exit code 2) and lets a person go on. For a role, a fault of the hook JSON or of the Tools table refuses the call. A git command reads only when it is a known reading command (such as `status`, `diff`, `log`, `show`), `branch` or `tag` with only listing options, or `stash list`, `remote -v`, `config --get` and the like. Each other git command changes something, also an alias, and so does an argument `--output`. The programs of an install are the first program of the `install` row that is not a shell (`cmd /c`, DEC-015) and the word before `install`. The guard reads each word of the command as a program, and a word with a space (such as the text of `-c`) as a command too. A role may not change a file in `.git/`. On Windows, a path and a pattern match with no case. `snapshot` and `restore` read the files that git tracks and the other files that git does not ignore (in a folder with no git, all files), with no file of `.claude/logs/`. `restore` puts back the files of the snapshot first, and then reads the rules, so that a changed design cannot widen the role. `run_session` repairs `root`, also when the session ends with an error. | DEC-055 does not say how the hook finds its Python, which git commands change, how a command that starts another shell is read, or which files the repair reads. A list of reading commands is the conservative form: a new or unknown command is refused. The log of the run changes during a session, and the runner writes it. auto-decided in M11, review |
| DEC-057 | Superseded | The hook entry runs `scripts/run-check.sh` with the path of `guard.py` as its first argument, so the guard gets the same Python as `check.py` (DEC-001). With no such Python, the script refuses the tool of a session (exit code 2) and lets a person go on. For a role, a fault of the hook JSON or of the Tools table refuses the call. A git command reads only when it is a known reading command (such as `status`, `diff`, `log`, `show`), `branch` or `tag` with only listing options, or `stash list`, `remote -v`, `config --get` and the like. Each other git command changes something, also an alias, and so does an argument `--output`. The programs of an install are the first program of the `install` row that is not a shell (`cmd /c`, `sh -c`, DEC-015) and the word before `install`. When the row gives its command to a shell as quoted text (`sh -c "pip install -r requirements.txt"`), the program is the first program of that text. A command of such a program is an install when it has the word `install`, or when its first argument that is not an option is `i` or `add` (`npm i`, `uv add`). Another command of the program (`npm test`, `uv run`) is no install. The guard reads each word of the command as a program, and a word with a space (such as the text of `-c`) as a command too. A role may not change a file in `.git/`. On Windows, a path and a pattern match with no case. `snapshot` and `restore` read the files that git tracks and the other files that git does not ignore (in a folder with no git, all files), with no file of `.claude/logs/`. `restore` puts back the files of the snapshot first, and then reads the rules, so that a changed design cannot widen the role. `run_session` repairs `root` and writes a record `refused` for each path of the repair, also when the session ends with an error. Supersedes DEC-056. | DEC-056, and the review of M11: a row such as `sh -c "pip install ..."` gave the whole quoted text as its program, so no install was refused, and `npm i` and `uv add` install with no word `install`. A session that ended with an error was repaired, but no record named the files of the repair. auto-decided in M11, review |
| DEC-058 | Proposed | The hook is the script `scripts/sherpa/guard.py` of the project. One `PreToolUse` entry of `A/.claude/settings.json`, with the matcher `*` or no matcher, starts it before each tool, with the JSON of Claude Code on stdin. It runs in the root of the project, and `CLAUDE_PROJECT_DIR` names the root too. A refusal is the JSON `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "<reason>"}}` with exit code 0, and the reason of a refused change names its file. A permit prints nothing and ends with exit code 0. The tools that change a file are `Edit`, `Write`, `MultiEdit` and `NotebookEdit`. The path of a tool is the value of `file_path`, `notebook_path` or `path` in its input. A path outside the project and the temporary folder is refused for each tool, also a read. The temporary folder is the folder of `tempfile.gettempdir()`. A tool that changes no file may also use the folder `projects` of the config folder of Claude Code: `CLAUDE_CONFIG_DIR`, else `.claude` in the home folder. An install is a shell command whose program is the program of the `install` row, with the word `install`. With no role, the hook refuses only an edit while a run works. A path of `snapshot`, `restore`, `SessionReport.refused` and of a record `refused` is relative to the root, with `/`. Supersedes DEC-055. | DEC-055, and the review of M11: Claude Code saves a long tool output in `projects/<project>/<session>/tool-results/` of its config folder and tells the model to read it. The guard refused that read, so a build session could not see a long test failure. Only the folder `projects` opens, so a read of the other files of the config folder stays refused. auto-decided in M11, review |
| DEC-059 | Superseded | The hook entry runs `scripts/run-check.sh` with the path of `guard.py` as its first argument, so the guard gets the same Python as `check.py` (DEC-001). With no role and no file `.claude/logs/runner.lock`, the script ends with exit code 0 and starts no Python, because the guard permits each call then. With no such Python, the script refuses the tool of a session (exit code 2) and lets a person go on. For a role, each fault of the guard refuses the call: a fault of the hook JSON or of the Tools table, each other exception, and a fault when the guard imports `check.py` or `sherpa.documents`. With no role, a fault of the JSON or of the Tools table refuses nothing, and another fault ends the hook with exit code 1. A git command reads only when it is a known reading command (such as `status`, `diff`, `log`, `show`), `branch` or `tag` with only listing options, or `stash list`, `remote -v`, `config --get` and the like. Each other git command changes something, also an alias, and so does an argument `--output`. The programs of an install are the first program of the `install` row that is not a shell (`cmd /c`, `sh -c`, DEC-015) and the word before `install`. When the row gives its command to a shell as quoted text (`sh -c "pip install -r requirements.txt"`), the program is the first program of that text. A command of such a program is an install when it has the word `install`, or when its first argument that is not an option is `i` or `add` (`npm i`, `uv add`). Another command of the program (`npm test`, `uv run`) is no install. The signs `( ) ; < > \| & { }` and a line end split a command into simple commands. The program of a simple command is its first word after the prefixes (`call`, `start`, `Start-Process`, `exec`, `env`, `xargs`, `iex`, and the keywords such as `if`, `then` and `do`), the variables of sh (`NAME=value`), and a shell with its options (`cmd /c`, `powershell -Command`). Only that program is read as git, so `grep -rn git docs/` is no git command. Each word of a simple command can be the program of an install, as in `python -m pip install`. In a simple command that starts a shell or runs its text (`iex`, `Invoke-Expression`), a word with a space is read as a command too, so `cmd /c "git push"` is a git command and `rg "git push" src` is not. A role may not change a file in `.git/`. On Windows, a path and a pattern match with no case. `snapshot` and `restore` read the files that git tracks and the other files that git does not ignore (in a folder with no git, all files), with no file of `.claude/logs/`. `restore` puts back the files of the snapshot first, and then reads the rules, so that a changed design cannot widen the role. `run_session` repairs the folder of the session, and the root only when it is that folder, and writes a record `refused` in the root for each path of the repair, also when the session ends with an error. Supersedes DEC-057. | DEC-057, and the review of M11: each word named `git` was read as git, so `grep -rn git docs/` was refused. An exception other than `ValueError`, `TypeError` and `OSError`, or a `check.py` that a session broke, ended the hook with exit code 1, and Claude Code then permits the call. The repair of `root` missed the changes in a separate folder (DEC-048), and while a test session of a later milestone works (LANE-006) it put back older files over the work of the build lane in the root. Each tool call of a chat started Python. A program of an install keeps each word, because a module runner (`python -m pip`) names it after its first word. auto-decided in M11, review |
| DEC-060 | Superseded | DEC-059, with these changes. A simple command of the `install` row whose program only changes the folder (`cd`, `chdir`, `pushd`, `popd`, `Set-Location`, `sl`, `Push-Location`, `Pop-Location`) is a set-up step, not the program of the install: the program of `cd web && npm ci` is `npm`. The text of a command substitution, `$(...)` or text in backticks, is read as a command too, also in double quotes, so `echo "$(git push)"`, `x="$(git push)"` and `` `git commit -am x` `` are git commands. A `$(` with no end takes the rest of the command. For `stash`, `remote`, `config`, `worktree`, `reflog`, `notes` and `submodule`, the options `-v` and `--verbose` before the first argument are skipped, and the next argument decides: `git remote -v` and `git remote -v show` read, and `git remote -v add` and `git remote --verbose set-url` change something. `snapshot` and `restore` also read `.claude/settings.local.json`, which git ignores: a change of it outside the role is put back, and a new one is deleted. | DEC-059, and the review of M11: a row with a set-up step gave `cd` as the program, so no install was refused. A substitution in quotes was one word, so its git command was not read. `remote -v` as a first argument made `git remote -v add` a read. Claude Code loads the local settings in each later session, and git ignores them, so a session could give the next sessions more permissions and the repair did not see it. auto-decided in M11, review |
| DEC-061 | Proposed | DEC-060, with this change. Each simple command of the `install` row gives programs of the install, not only the first one. A simple command whose program only changes the folder gives none. Each other simple command gives its first program that is not a shell, and the word before `install` when it has that word. So `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` gives `python` and `pip`, `corepack enable && pnpm install` gives `corepack` and `pnpm`, and `nvm use && npm ci` gives `nvm` and `npm`. Supersedes DEC-060. | DEC-060, and the tests of M11 after the review: a row with a set-up step that is not a change of folder (`python -m venv`, `corepack enable`, `nvm use`) gave only the program of that step, so `pip install`, `pnpm add` and `npm i` were permitted. auto-decided in M11, review |
| DEC-062 | Superseded | `snapshot` and `restore` also read `.git/config` and `.git/info/exclude` of the folder of the session, for each role, as they read `.claude/settings.local.json`. A changed or a deleted one comes back, and a new one is deleted. Its path in the result of `restore`, in `SessionReport.refused` and in a record `refused` is `.git/config` or `.git/info/exclude`. `restore` puts the two files back before it lists the files of the project, so a new file outside the role that a changed exclude hides is deleted and recorded too. The repair reads no other file of `.git/`. When `.git` is a file (a git worktree) or is not there, the repair reads no file of git, and it does not look for the git folder of the worktree. The hook and its rules do not change. | The plan of M29: a shell command can change `.git/config` (for example `core.hooksPath`, which turns off the commit hook) or `.git/info/exclude` (which hides a new file from the repair), and git ignores the two files. Git and the runner change the other files of `.git/`, and another session can use the git folder of a worktree at the same time. auto-decided in M29, review |
| DEC-063 | Superseded | DEC-062, with this change. A `.gitignore` that a session writes cannot hide a file from the repair, as a changed exclude cannot. The files of ignore rules are each `.gitignore` below the folder of the session, also one that git ignores and, on Windows, one with another case (`.GITIGNORE`), which git reads too, and `.git/info/exclude` when `.git` is a folder. `snapshot` also holds the bytes of each one, in the role or not. Before `restore` lists the files of the project, each one has its bytes of the snapshot, and a new one is empty. So a new file outside the role that a new or a changed `.gitignore` hides is deleted and recorded, and so is a new `.gitignore` outside the role that hides itself (`*`). After the list, each file of ignore rules in the role gets the bytes of the session again (its change stays, and it is not in the result), and so does a new one that the old rules hide. A file of ignore rules outside the role that is in the snapshot comes back, also one that git ignores. Supersedes DEC-062. | DEC-062, and the tests of M29 after the review: the role build may change the root `.gitignore`, so a line in it hid a new file outside the role from the repair, and a new `docs/.gitignore` with `*` hid itself and a new file of `docs/`. auto-decided in M29, review |
| DEC-064 | Proposed | DEC-063, with this change. `restore` puts back the files of the snapshot first, and only then lists the files of ignore rules that are not in the snapshot. So a `.git/config` that git cannot read (for example a line `[core` with no `]`) hides no new `.gitignore` from the repair: `.git/config` comes back, and a new `.gitignore` outside the role that hides itself (`*`) and the new files that it hides are deleted and recorded. One limit: the repair reads the ignore rules of the folder of the session, and not the global excludes file of the user (`core.excludesFile`). Supersedes DEC-063. | DEC-063, and the tests of M29 after the review: a session that broke `.git/config` made each git command fail, so `restore` found no new `.gitignore` before it put `.git/config` back, and a new `docs/.gitignore` with `*` hid itself and a new file of `docs/`. auto-decided in M29, review |
| DEC-065 | Superseded | DEC-064, with this change. In `restore`, after the files of the snapshot come back, when `.git` is there (a folder or a file) and `git ls-files` fails, the repair cannot tell a new file from a file that git ignores. It then deletes no file and makes no file of ignore rules empty. The files of the snapshot come back as before, and their paths outside the role are in the result. Each file of ignore rules of the snapshot in the role gets the bytes of the session again. The result also has the path `.git` one time, so `SessionReport.refused` and one record `refused` name it. When `.git` is not there, `restore` reads all the files, as before. `snapshot` does not change. The repair does not put back `.git/index` or `.git/HEAD`, and it reads no other file of `.git/`. The hook and its rules do not change. One limit: when git cannot list the files, a new file outside the role stays. The path `.git` in the record shows this case, and the next git command of the runner fails, so the new file gets into no commit. | The plan of M30: `snapshot` lists the files with git, so it holds no file that git ignores. A session that broke `.git/index` or `.git/HEAD` through the shell made `git ls-files` fail in `restore`. `restore` then read all the files of the folder, and deleted each file outside the role that git ignores (such as `.venv/` or `data/`). DEC-064 stays for a git that lists the files. auto-decided in M30, review |
| DEC-066 | Proposed | DEC-065, with these changes. (1) Git lists the files of the folder of the session only when `git rev-parse --show-toplevel` is that folder. Else git cannot list the files, also when `git ls-files` succeeds (for example, git uses another repository that holds the folder). (2) `snapshot` gives a `Snapshot`: a `dict[str, bytes]` with the field `listed`, which is True when git listed the files when the snapshot was taken. `restore` takes this `Snapshot`. (3) In `restore`, the case of DEC-065 (delete no file, make no file of ignore rules empty, give `.git` one time) occurs when `listed` is True and git cannot list the files after the files of the snapshot come back, also when `.git` is no longer there. When `listed` is False, the snapshot holds all the files, and `restore` reads all the files, as before. The limit of DEC-065 stays. Supersedes DEC-065. | DEC-065, and the tests of M30 after the review: a session in a git worktree deleted the file `.git`, so `restore` read all the files and deleted a file that git ignores. A session that broke `.git/HEAD` in a project inside another repository made git list the files of the outer repository, with no rule of `.git/info/exclude` of the project, so `restore` deleted a file that only that exclude hides. auto-decided in M30, review |
| DEC-067 | Proposed | `milestones-runner.py --questions` works in the root of the project: the folder where the command runs. It reads `milestones` of the plan. When the plan has one milestone or more and each one has a `Fixes` entry, the version has no new requirement (DEC-010): the option starts no session, prints nothing and ends with exit code 0. Else (also a plan with no milestone) it calls `ask_questions(root)` and prints each line that this call gives, one for each line, in the form of section 3.4 (the parts split at `\|` and joined with ` \| `), and nothing else. It ends with exit code 0, also when the session gives no question. The session is fresh: it resumes no other session. The prompt of the session names `docs/spec.md`, `docs/design.md` and `docs/plan.md`, and the form of a `QUESTION` line. `ask_questions` always starts the session, and it gives the lines with or without the word `QUESTION:` (a test compares the parts). The option does not need `SHERPA_RUN`: a person starts it from `/write-plan`. | DEC-010 and point 16 say that a version of fix milestones needs no gate, but not who decides, what the option prints, or what the exit code is. The plan of M12 gives only the role and the lines. Auto-decided in M12, review |
| DEC-068 | Proposed | `K/sherpa/SKILL.md` names each step of WAY-001 as the bold label of a list item (`**Question gate:**`). The label in lower case, with no colon and with no note in brackets, is the name of the step: spec, screens, spec approval, design, plan, question gate, design approval, run, run report, release. The first items with these labels come in this order. The numbered rows of the routing are these ten steps, from 1 to 10: the design is row 4 and the design approval is row 7. A row or a stage with the label `Spec`, `Screens`, `Design`, `Plan`, `Run` or `Release` names the skill or the script that starts the step (`/write-spec`, `/write-ui`, `/write-design`, `/write-plan`, `scripts/milestones-runner.py`, `scripts/release.py`). The step `question gate` names `/write-plan` or `--questions`, and the two approvals name `Approve`. The step `design` reads `is_approved(root, "spec")`. Until M23, `K/sherpa/SKILL.md` does not say that the dashboard marks the same stage, and its section 4 names no `--start` and no `--end`. | WAY-001 and the plan of M12 give the ten steps and their order, but no form that a test can read, and the old rows 5 and 6 of the routing follow the old order of the dashboard. The old rows of the order of the dashboard leave with the old test of the stages. Auto-decided in M12, review |
| DEC-069 | Superseded | `ask_questions` raises `RuntimeError` when its session does not end as `finished`, and `milestones-runner.py --questions` then writes the message to the error output and ends with exit code 1. A plan that cannot be read gives exit code 1 too. `milestones-runner.py` with no option ends with exit code 2 and says that the run is not built yet, until M17. `/write-plan` runs the gate after its consistency check and before its commit, so the commit `Plan of <name>` holds the answers. Thus the row `question gate` of `K/sherpa/SKILL.md` is a plan with a change of `docs/spec.md`, `docs/design.md` or `docs/plan.md` that is not committed. The spec keeps its earlier approval (DEC-042) after an answer changes it, so the row `spec approval` also needs that `docs/approvals.json` has no earlier row for the spec. `A/.claude/settings.json` allows `python scripts/milestones-runner.py --questions` in each shell. | DEC-067 gives exit code 0 for a session with no question, but not for a session that fails: a silent failure would look like a gate with nothing to ask. A person starts the option from a chat, and a rule of `allow` avoids a prompt for each run. The old row `design review` of the routing needed no row for the gate. Auto-decided in M12, review |
| DEC-070 | Proposed | DEC-069, with this change: the row `question gate` of `K/sherpa/SKILL.md` is a plan with milestone rows and a change of `docs/plan.md` that is not committed (the gate did not end). A change of only `docs/spec.md` or `docs/design.md` is a plain edit: the row `run` names it and asks the user to commit it. The rest of DEC-069 stays: `ask_questions` raises `RuntimeError` when its session does not end as `finished`, and `milestones-runner.py --questions` then writes the message to the error output and ends with exit code 1. A plan that cannot be read gives exit code 1 too. `milestones-runner.py` with no option ends with exit code 2 and says that the run is not built yet, until M17. `/write-plan` runs the gate after its consistency check and before its commit, so the commit `Plan of <name>` holds the answers. The spec keeps its earlier approval (DEC-042) after an answer changes it, so the row `spec approval` also needs that `docs/approvals.json` has no earlier row for the spec. `A/.claude/settings.json` allows `python scripts/milestones-runner.py --questions` in each shell. | `/write-plan` commits the plan after the answers, so an uncommitted `docs/plan.md` is what tells a gate that did not end from a plain edit of the spec or the design. With the three files in the row, the rule of the row `run` for uncommitted changes of `docs/` could not be reached for them. Auto-decided in M12, review |
| DEC-071 | Proposed | Three behaviors of the question gate, which DEC-047 and DEC-070 keep. (1) `ask_questions` raises `RuntimeError` when the report has one or more `QUESTION` lines with too few parts or an empty part, also when other `QUESTION` lines are complete. The message gives the number of these lines and each one in full, as the session wrote it, and says that the gate must run again. The record `broken` stays, and `milestones-runner.py` does not change: it writes the message to the error output and ends with exit code 1. (2) In the section `## Establish the baseline` of `A/.claude/skills/write-plan/SKILL.md`, when `is_approved(root, "spec")` prints `False`, the skill reads `docs/approvals.json`. A row for the spec there (the key `spec` with a `sha256`) is an earlier approval, and an answer of the question gate changed the spec (DEC-042): the skill goes on. It stops and names `/write-spec` only when the file has no row for the spec. (3) In the section `## Run the question gate`, step 1, the skill starts `python scripts/milestones-runner.py --questions` in the background (the option `run_in_background` of the shell tool), and reads its output and its exit code only after the command ends. What the skill does when the command fails does not change. | The review of M12: a `QUESTION` line with too few parts among complete lines was dropped from the list that the human sees, and only the log kept it. After a gate answer changes the spec, the hash differs, and the baseline check of `/write-plan` named the wrong step although `/sherpa` treats that spec as approved. The session of the gate can run for hours, and a shell call has a time limit of minutes. auto-decided in M12, review |
| DEC-072 | Proposed | The forms of the start checks. (1) `start_problems(root)` runs the command `install` first (a row with a command; a row `not applicable` is skipped), in the root, and then looks for the problems. It gives one line for each problem, and `[]` when there is none. It changes no tracked file. (2) Each line of `spec_problems` and of `consistency_problems` is a line of the list, with no change. (3) A document of `spec` or `design` with no approval, or with a text that changed after its approval (`is_approved` is False), gives one line that holds its file name (`docs/spec.md` or `docs/design.md`) and the word `approval`. (4) A row of the table Approved parts whose Check does not end with 0 gives one line that holds the name of the part, for each kind (`library`, `service`, `permission`, `device`). (5) A command of the Tools table whose program the system does not find (a path that is not a file, or a name that is not on the PATH) gives one line that holds the name of its check. A row `not applicable` has no program. (6) A design with no Tools table, or a Tools table with no row, gives one line that holds the word `Tools`. (7) Each file that git shows as untracked, changed or staged gives one line that holds its path. (8) The sign-in checks are `claude auth status` and `gh auth status`: an exit code that is not 0 gives one line that holds `claude` or `gh`. (9) A machine with no Python 3.12 or later on the PATH gives one line that holds `Python 3.12`. (10) A failure of the fast checks is no line of the list. `first_fix(root)` runs the fast checks through `check.py`, so a pass for the same files and the same installed packages is not run again (CHK-001). With no failed check it gives `None` and adds nothing. Else it adds one milestone with `add_milestone` and gives that milestone back with its number, so `milestones(root)` has an equal milestone. The title or a build step names each failed check. | The plan of M13 and point 17 name the problems, but not the form of a line, the command of a sign-in check, or what `first_fix` gives back. A line that holds a name is the form that the other checks of Sherpa already use, and a test can follow it. `gh auth status` and `claude auth status` change no state. The fakes of `claude` and `gh` answer both. auto-decided in M13, review |
| DEC-073 | Proposed | `ChangedTests` gets a fourth field, `before: dict[str, bytes \| None]`, with an empty dict as its default: the bytes of each file of `files` in the folder as `make_folder` made it (`None`: the file was not there). `make_folder` makes a new folder below `tempfile.gettempdir()`, outside the root. It takes the files of the commit, not the working files of the root, and then the files of each earlier change in their order, so a later change of one file wins. It makes no change in the root: no file, no branch and no worktree. `read_change` gives each file that the row `test-files` selects and that differs from the folder as `make_folder` made it: a changed, a new or a deleted file. A change of another file of the folder is not in it. A path in `files`, in `before` and in the list of `apply_change` is relative, with `/`. `apply_change` changes the working files of the root. For each file, the base of the join is `before[path]`, else the file at `base`. When the file of the root is equal to the base, it gets the new bytes, or it goes away. Else `git merge-file` joins the base, the root and the new bytes. A file that does not join (also a deletion of a file that the root changed, or two different new files) keeps its bytes in the root, with no conflict marks, and its path is in the list. | With the commit as the only base, `git merge-file` refuses the flow of LANE-006: the folder of M2 holds the new test of M1 (`earlier`), so M1 and M2 add text at the same place of the base, and EX-043 fails. Section 4 and the plan of M14 do not say where the folder is, which files a change holds, the form of a path, or what a file that does not join leaves in the root. auto-decided in M14, review |
| DEC-074 | Superseded | The files of Sherpa in the folder of a test session are `.claude/settings.json`, each file of `scripts/` and each file of the skills of the role `test` in `.claude/skills/` (`sessions.ROLE_SKILLS`), from the commit. `make_folder` reads the patterns of `test-files` and `locked-files` from the design of the commit, and refuses with `ValueError` a design with no row `test-files` with files. It copies no link and no submodule. The runner keeps the folder as made in its memory: `read_change` refuses with `ValueError` a folder that `make_folder` of the same process did not make. `read_change` reads no link. `apply_change` refuses with `ValueError` a path that is absolute or leads out of the root, before it changes a file. A path in the root that is a folder does not join. | The settings start the guard with `scripts/run-check.sh`, so a folder with the settings and no scripts refuses each tool call, and a session needs the skills of its role. A record in the folder could be changed by the session, and the test lane is one thread of the runner (point 20). auto-decided in M14, review |
| DEC-075 | Proposed | DEC-074, with these changes. (1) `read_change` leaves out a new file that the ignore rules of the root exclude (`git check-ignore --no-index` in the root of `make_folder`), such as `tests/__pycache__/x.pyc`. `ignored(root, names)` gives these names. A file that was in the folder as made stays in the change. (2) `apply_change` refuses with `ValueError`, before it changes a file, a path that a link or a junction of the root leads out of the root (the resolved path is not below the resolved root). (3) A path with a file among its parents in the root (`tests/helpers` is a file, the change has `tests/helpers/b.py`) does not join, as a path that is a folder in the root. (4) `discard(folder)` removes a folder that `make_folder` made, and its record, so `read_change` then refuses the folder. It does nothing for another folder. The build lane calls it after `apply_change`. The rest of DEC-074 stays: the files of Sherpa in the folder of a test session are `.claude/settings.json`, each file of `scripts/` and each file of the skills of the role `test` in `.claude/skills/` (`sessions.ROLE_SKILLS`), from the commit. `make_folder` reads the patterns of `test-files` and `locked-files` from the design of the commit, and refuses with `ValueError` a design with no row `test-files` with files. It copies no link and no submodule. The runner keeps the folder as made in its memory: `read_change` refuses with `ValueError` a folder that `make_folder` of the same process did not make. `read_change` reads no link. `apply_change` refuses with `ValueError` a path that is absolute or leads out of the root, before it changes a file. A path in the root that is a folder does not join. Supersedes DEC-074. | The review of M14: a test session runs its tests in the folder, so `__pycache__` files went into the change. A path text below the root can still lead out of it through a link. A file among the parents raised an error after earlier files were written, with no list. Each folder stayed in the temporary folder, and its test bytes stayed in the memory of the runner for the whole run. auto-decided in M14, review |
| DEC-076 | Proposed | `check.run_git(root, *args, stdin=b"", codes=(0,))` runs git in the root and gives the ended process when its exit code is one of `codes`. Else, and when git is not on the PATH, it raises `check.CheckError` with the error output of git. `check.git` gives the output of `run_git` with the default codes. `new_tests` joins a file with `git merge-file -p` and the codes 0 to 127: 0 is a join, 1 to 127 is a conflict (the file does not join), and a higher code (a fault of git, such as a binary file) raises `check.CheckError`. | The review of M14: the join had its own copy of the git call of `check.git` and read each exit code that is not 0 as a conflict, so a fault of git became a file that does not join, with no reason. auto-decided in M14, review |
| DEC-077 | Proposed | `make_folder` writes each file of the commit into the folder as a checkout of the commit writes it: the filters and the line ends of the attributes of the commit apply. `checkout_files(root, commit, files)` gives these bytes for each path and object ID, with one `git --attr-source=<commit> cat-file --filters --path=<path> <object>` for each file. A base of `apply_change` that comes from the commit (a path with no row in `before`) has the same form. | The review of M14: under the shipped `.gitattributes`, a `.cmd` test file has LF in the commit and CRLF in the project. With the bytes of the commit in the folder, a test session that changed nothing gave a change of the file, and a change of the file did not join. In `--batch` mode with `--filters`, git gives the size before the filters, so one call for each file is necessary. auto-decided in M14, review |
| DEC-078 | Superseded | The forms of the mutants and of the check of new tests. (1) `Mutant.file` is relative to the root, with `/`, `line` counts from 1, `old` is the text of the line and `new` the text of the changed line, both with no line end. (2) `make_mutants` reads the files and changes none. It gives one mutant or none for each line of `lines`, also when `lines` names a line two times, and none for another line. A line whose first sign after its spaces is `#`, `//`, `*` or `--` gets none. A swap goes both ways (`!=` gives `==`, `>=` gives `<`), and `<=` and `>=` are one sign each. `and`, `or`, `true`, `false` and a whole number count only as a whole word, so `brand`, `untrue` and `item3` give none. (3) `is_killed(worktree, mutant, tests)` takes the paths of test files, relative to the worktree with `/`, as `{files}` of the `unit` command. It writes the new line into the worktree, runs the command there with the time limit `mutants.TIME_LIMIT` (seconds, read at each call), and then writes the old line back, also after the time limit. It gives True when a test of the report failed, False when each test passed, and None when the command wrote no report with a test. A report from before the command does not count. (4) The `unit` command writes the LCOV report that the Report cell of the row `coverage` names. (5) `change_problems(root, milestone, change)` gets the root with the change applied and not committed, as the build lane gives it. It runs only the test files of the change. A wrong result is a test that the report gives as `failed`. An `error`, or no report with the test, is valid only when the pattern of `missing-part` finds the message or the output. A problem names the test (its name, or its file when the report has no test of it) and the error. It changes no file, branch or worktree of the root. (6) `repository.worktree(root, commit)` makes a detached worktree of the commit outside the root, and removes the folder and its record of git at the end. | The plan of M15 and DEC-005 give the swaps and the worktree, but not the fields of `Mutant`, the form of `tests`, the name of the time limit that a test can make short (section 5.1), where the LCOV report is, or the state of the root for the check. A sign inside a name gives a mutant that a test kills only because the name is wrong. auto-decided in M15, review |
| DEC-079 | Proposed | The details of DEC-078 that the build of M15 chose. (1) `make_mutants` changes the first sign of a line that has a swap. The signs `->`, `=>`, `<<`, `>>`, `<<=`, `>>=`, `<=>`, `++` and `--` have no swap, and their parts are not signs, so `def f() -> int:` gets no mutant. `true` and `false` are lower case only, as in the plan. A file that is not below the root, or a line that the file does not have, gets none. (2) `is_killed` gives None also when the report has an `error` and no `failed` test, or only `skipped` tests: such a mutant does not count. `mutants.TIME_LIMIT` is 600 seconds. Each write of a mutant and of the old line gives the file a new whole second as its time of change, so a test tool that keeps a compiled copy by the time and the size sees the change. (3) `change_problems` makes a worktree of `HEAD` of the root, writes the files of the change into it as the root has them, and runs the test files of the change there with the time limit of `check.py` (3600 seconds). An ID counts in each test file of the root that the row `test-files` selects and in each file of the change, as `CALC-001` or `calc_001` in any case, but not inside a longer name or number. A skipped new test is a problem. A passing test counts when it is `failed` in the report of one mutant of the lines of the LCOV report of the row `coverage`, with no line of a test file. The mutants stop when each passing test failed on one. With no report in the row `coverage`, each passing test is a problem. A text of `missing-part` that is not a regular expression is a plain text to find. A problem is one line, and it holds the last 1000 characters of the output when it names no message. | DEC-078 does not say which sign of a line changes, what `error` and `skipped` give, the value of the time limit, or how the check finds the IDs and the lines of a test. A test tool that keeps compiled files by their time of change would run an old copy and give a wrong result. auto-decided in M15, review |
| DEC-080 | Superseded | DEC-078, with these changes to (5). (1) A test is its file and its name: `reports.CaseResult` has a fourth field `classname` (the class of the report, default `""`). The file of a case is the test file of the run whose path, with `.` or `/` and with no suffix, is the class or starts it (`tests.test_calc` or `tests.test_calc.TestSum`). Else it is the one test file whose text names the test. A problem names the test as `<file>::<name>`. (2) Only a new or changed test must fail on a mutant, and a skipped test is a problem only when it is new or changed. An older test is in a file of the change, and its lines are the same in the base of the file (`bases_of`): the lines of a test run from the first line that names it to the next line that names another test of the file, with no blank line. An `error` of any test of the run is checked. (3) An `error` is valid only when the pattern of `missing-part` finds its own message. A case with no message uses the part of the output of its file. (4) With no report with a test, each test file is valid only when the pattern finds its part of the output. A part runs from a line that names the path of the file (with `/` or `\`) to the next line that names a test file. A file that no line names gets no problem when a line names another file. When no line names a test file, each file uses the whole output. A problem holds the end of the part. The rest of DEC-078 stays. Supersedes DEC-078. | The review of M15: two tests of one name in two files were one test, so a strong test hid a weak one. An older test of a changed file that kills no mutant was a problem, but the session may not change it. The message of a missing part in the output of one file made the error of another file valid. auto-decided in M15, review |
| DEC-081 | Superseded | DEC-080, with these changes. (1) The `unit` command has `{files}`: `mutants.unit_tool` raises `ValueError` for a command with no `{files}`. `run_tests` runs the commands that `check.batches` gives (DEC-023), and it reads the report after each one: the cases of each report count, and the end of the run has the first exit code that is not 0, the outputs, and the time limit when one command did not end. (2) `change_problems` runs only the files of the change that the Files cell of the row `unit` selects, as `check.py` does (DEC-020). (3) Each test file that has no case in the report gets a problem, also when other files have cases, unless the pattern of `missing-part` finds its part of the output. With no case in the report, a file that the output does not name, when it names another file, gets no problem (DEC-080). A run that does not end in the time limit gives "did not end in N seconds" in the problem. (4) The worktree gets a link (a junction on Windows) to each top folder of the root that the ignore rules exclude, such as `node_modules` or a virtual environment, but not `.claude` and not the folder of a Report cell. The links go away before the worktree. (5) A mutant runs only the test files of the passing tests that did not fail on a mutant yet. The rest of DEC-080 stays. Supersedes DEC-080. | The review of M15: a file with no test in a report with cases gave no problem. A `conftest` or a helper file of the change went to the `unit` command. A `unit` command with no `{files}` ran the whole suite for each mutant. A worktree has no ignored dependency folder, so the tests of some languages cannot run there. A time limit gave only "wrote no report". auto-decided in M15, review |
| DEC-082 | Superseded | DEC-081, with these changes. (1) `reports.CaseResult` has a fifth field `text` (default `""`): the text of the element `failure`, `error` or `skipped`, such as the traceback of pytest. With no `message`, the message is the text, as before. (2) The Tools table can have the row `wrong-result`, with a pattern in place of a command, such as `AssertionError`. A `failed` case is valid only when that pattern or the pattern of `missing-part` finds its message or its text. With no row `wrong-result`, each `failed` case is valid, as before. An `error` is valid only when the pattern of `missing-part` finds its message or its text; a case with neither uses the part of the output of its file (DEC-080). A problem holds the message and the last line of the text. `start_checks` looks for no program for the row `wrong-result`. (3) A case with no class whose name is the path of a test file, with `.` or `/` and with no suffix (`tests.test_calc`), is a case of that file, such as a collection error of pytest. (4) `mutants.file_of`, and so `make_mutants` and `is_killed`, take no file whose resolved path is not below the resolved root: a file that a link of the worktree (DEC-081, (4)) leads to the project gets no mutant, and `is_killed` refuses its mutant with `ValueError` before it writes. The rest of DEC-081 stays. Supersedes DEC-081. | The review of M15: pytest gives a test file that does not import as one collection error with the message `collection failure`, and the `ModuleNotFoundError` only in the text of the element, so a valid missing module was a problem. pytest and `node --test` give each exception of a test as `failed`, also a `NameError` of the test itself, so a broken test counted as a wrong result. The LCOV path of a file in a linked dependency folder led a mutant into the file of the project. auto-decided in M15, review |
| DEC-083 | Proposed | DEC-082, with these changes. (1) A test is its file, the class of its report and its name. The class of a case in its file is the part of the class of the report after the path of the file (`tests.test_calc.TestSum` gives `TestSum`). A problem names the test as `<file>::<class>::<name>`, with no empty part, so it holds the class when the report gives a class that is not the path of the file. A case with no clear file keeps the class of the report. A test name that the cases of two classes have in one file is not an older test. (2) In `_test_texts`, the lines of a test start after the last blank line above the first line that names it, but not above the line after the first line that names the test before it. They end before the first line that names the next test. Thus the lines between a blank line and the name of the next test, such as a decorator, are lines of the two tests, and a change there makes the two tests new. No rule reads a sign of one language, such as `@`. (3) `mutants.run_tests(worktree, tests, seconds, lcov="")` gets a fourth parameter: the path below the worktree of an LCOV report that each command writes again. The call deletes it before each command, and at the end it holds the records of each command, one after the other. `change_problems` gives the Report cell of the row `coverage`, so the lines of each command get their mutants. `reports.covered_lines` adds the counts of a file that has two records. (4) When one or more cases of the report are in no test file (no file by the class or the name of the case, and no test file whose text holds the name), such as a title of a test tool (`test calc 001 weak` in the class `suite`), a test file with no case in the report gets no problem. (5) The docstring of `id_pattern` says that an ID has one `-` (`documents.ANY_ID`). (6) The template of the design says, directly after the sentences on `wrong-result`, to write this row when the test tool gives each exception of a test as a failed test, and it names no tool. The entry `wrong-result` of section 3.1 has the same rule. The rest of DEC-082 stays. Supersedes DEC-082. | The review of M15: two tests of one name in two classes of one file were one test, and the lines of a test with one name in two classes were those of the first class. A changed decorator was a line of the test above it. With more than one command, the LCOV report held only the lines of the last command. A test tool that reports titles gave each test file the problem that it wrote no report. The template did not say when to write the row `wrong-result`, so with a test tool that gives each exception as `failed`, an error of the test itself was a valid failure. auto-decided in M15, review |
| DEC-084 | Superseded | One rule of a kill, in one place: `mutants.kills(case, wrong)`. A case of the report of a mutant kills the mutant when its state is `failed` and the pattern of the row `wrong-result` (`wrong`) finds its message or its text. With no row `wrong-result`, each `failed` case kills, as before. An `error` never kills. `is_killed` reads the row from the Tools table of the worktree. It gives True when a case kills. It gives None when no case kills and a case has an `error`, or a case failed and does not kill, or no case passed. Else it gives False. `unkilled` of `new_tests.py` removes a test only when one of its cases kills the mutant. `mutants.row_pattern(table, name)` is the one reader of the pattern of a row (`missing-part`, `wrong-result`), and `new_tests.py` uses it. | The plan of M31: a test tool that gives each exception of a test as a failed test also gives a failed test for a mutant that does not compile, when the test loads the code in its body. That mutant then killed a weak test, against MUT-001, and the rule of a kill was in two places. auto-decided for M15 |
| DEC-085 | Superseded | DEC-084, with these changes. (1) `mutants.mutant_results(worktree, mutant, tests)` gives a `MutantRun`: the cases of the report, the output of the run, and `loaded`. The run writes the LCOV report of the row `coverage` again (`run_tests` with `lcov`), and `loaded` is True when that report has a line of the file of the mutant that ran (`mutants.file_ran(worktree, coverage, name)`): the mutant compiles. With no row `coverage`, `loaded` is False. (2) `mutants.kills(case, wrong, loaded=False, output="")`: a case kills when its state is `failed`, and the table has no row `wrong-result`, or `loaded` is True, or the pattern finds its message or its text. A case with neither uses `output`: in `unkilled`, the part of the output of its file (DEC-080); in `is_killed`, the whole output. An `error` never kills. (3) The template of the design and section 3.1 say that a test that passes at once counts when it fails on a mutant whose file ran, or with a message that the pattern finds. The rest of DEC-084 stays. Supersedes DEC-084. | The review of M31: TEST-003 refuses a test only when it passes on each mutant, but a mutant that compiles and makes the code raise an `IndexError` did not kill the test. A test tool that writes an empty `<failure/>`, with the message only in the output, killed no mutant. A mutant that does not compile runs no line of its file, so it still kills no test (MUT-001). auto-decided in M31, review |
| DEC-086 | Proposed | DEC-085, with these changes. (1) `loaded` of `MutantRun` is `bool \| None`. It is None when the Tools table has no row `coverage`, or when the run left no LCOV report at the path of the Report cell of that row: nothing tells if the mutant compiles. It is True when the report has a line of the file of the mutant that ran. It is False when the report is there and has no such line. (2) `mutants.kills(case, wrong, loaded=None, output="")`: a case kills only when its state is `failed`. With `loaded` True, it kills. Else, with a pattern (`wrong`), it kills when the pattern finds its message or its text, or the output for a case with neither. Else, with no pattern, it kills when `loaded` is None, as before, and it does not kill when `loaded` is False. An `error` never kills. (3) `is_killed` and `unkilled` keep their rules, and they give `loaded` and the output to `kills`. The rest of DEC-085 stays. Supersedes DEC-085. | The plan of M33: with no row `wrong-result`, `kills` gave True for each `failed` case and did not read `loaded`. With a test tool that gives each exception of a test as a failed test, a mutant that does not compile then killed a test that loads the code in its body, against MUT-001 and TEST-003. A run with no LCOV report tells nothing, so each failure still kills there. auto-decided for M31 |
| DEC-087 | Proposed | `_case_place` of `new_tests.py` looks at each test file of the run, and at each form of its path: with `.` and no suffix, with `/` and no suffix, and the path itself. A form fits when it is the class of the report, or the class starts with the form and a `.`, or the case has no class and its name is the form. The file of the case is the file with the longest form that fits. The class in the file is the part of the class of the report after this form. With no form that fits, the file is the one test file whose text names the test, as before. The rest of DEC-083 stays. | The plan of M32: `_case_place` gave the first test file whose dotted path starts the class of the report. With a module and a folder of the same name (`tests/test_calc.py` and `tests/test_calc/test_inner.py`), a case of the file in the folder went to the module. The file in the folder then got the problem that it has no case, and its test the problem that it fails on no mutant. auto-decided for M15 |
| DEC-088 | Superseded | The forms of the build lane (M16). (1) The name of a version is the value of the entry `Name` in the section `Version` of `docs/spec.md`, so its branch is `version/<name>`, such as `version/v1`. (2) The tests of a milestone that stays, and the tests of a requirement that moves (`CANNOT`), wait for the next run in `.claude/pending-tests/M<n>/<path>`: the bytes of each test file of the change, below the number of the milestone that holds them now. For a requirement that moves, that is its new milestone. (3) When a milestone stays, the runner commits to the branch of the version the plan with the reason of `keep_milestone`, and each helper or fake of the change. A changed test file is a helper or a fake only when a JUnit report of the tests of the milestone has cases and no case of this file. With no such report, no file of the change goes into the version. (4) The tests of a requirement that moves are the changed test files whose text names its ID (DEC-079). They leave the branch of the milestone before the gate, and the gate reads only the other requirements. | Section 3.6 gives `version/<name>`, but not where the name comes from. The plan of M16 names `.claude/pending-tests/`, but not its form, the branch that keeps the plan of a milestone that stays, or what a run with no report of the tests gives. A failing test in the version refuses the gate of each later milestone (CHK-005), and a plan that is not in a commit is lost at the next clean branch. auto-decided in M16, review |
| DEC-089 | Superseded | The forms of the build lane that the build of M16 chose. (1) `start_version` makes `version/<name>` from HEAD when it is not there, and checks out no branch. `start_milestone` gives the commit of the version. It checks out `milestone/M<n>` from that commit with `--force -B`, and removes each file that git does not track and does not ignore, so no work of an earlier try stays. (2) `commit_milestone` first sets the branch back to the commit of the version and keeps the files, so a commit of a session does not stay. The subject is `M<n>: <title>`, with ` (stays)` for a kept milestone. `Sherpa-Milestone` is `M<n>`. `Sherpa-Refs` holds the IDs that the commit builds: the requirements and the examples that did not move, or `none` for a kept milestone, so `built_by` does not find it. With no `SHERPA_RUN`, it raises `ValueError`. `merge_milestone` is a fast-forward: it checks out the version and deletes the branch. Before each commit, the runner runs the fast checks, so the commit hook of the project has its pass. (3) The gate compares the `e2e` and `ui` files with the branch of the version. It reads the JUnit report of each test check that ran or has a cached pass. Only the requirements must be in the name of a passed test, not the examples. Each check gives a record `check`. (4) Each round starts from a clean branch, also the round after the test session of a TESTFAULT. The check of TEST-003 reads the whole change at the first round and after a repair, and only the files of the decision after a TESTFAULT. Its problems, and the test files that do not join, go to one test session one time (point 23), and that is not a try. After it, a problem keeps the milestone. A second TESTFAULT is a failed try. (5) A CANNOT line counts only in a session that finished, and only for a requirement of the milestone. The examples that the table Acceptance examples of the spec gives for the requirement move with it. The new milestone has the title `<title> (<ID>)`, the model, the effort, the module, the entry Depends on and the build steps of the milestone, no human test, and the entry Stays with the reason. So its status is `stays`, and a milestone that depends on it waits. The runner adds it before the passed milestone leaves the plan, so its number is new. When each requirement moves, the milestone stays with the reasons, with no second try and no new milestone. A milestone that stays keeps all its requirements and all its tests. (6) The runner commits a kept milestone from a clean branch: the plan of `keep_milestone` and the helpers, which `apply_change` joins. When the fast checks fail with the helpers, the commit has only the plan. Then the tests go to `.claude/pending-tests/M<n>/`, which holds only the files of the change, with no deleted file. (7) An exception that nobody expects gives the record `stop` with the cause `unexpected-error`, and the traceback on the error output. The milestone does not stay, and no test waits. In the record `milestone`, `tries` counts the build sessions that are a try. (8) `new_tests.files_of_cases` (before `_files_of_cases`) is public, and `A/.gitignore` names `.claude/pending-tests/`. | The plan of M16 and DEC-088 name the steps, but not the clean branch, the form of the commit and of the merge, the commit hook, the moved milestone, or what a problem of the check of the tests gives. A commit with no trailers would be the work of a person, and a kept commit with refs would show a requirement as built. auto-decided in M16, review |
| DEC-090 | Superseded | DEC-088, with these changes. (4) The tests of a requirement that moves (`CANNOT`) are the changed test files whose text names its ID (DEC-079). Before that, a changed test file that names a requirement that moves and a requirement that stays goes to one test session, in a folder of the version with the change (point 22). The session puts the tests of the requirement that moves into their own file, and keeps the other tests in their file. That session is not a try, and the check of TEST-003 does not read its change: the gate reads the tests that stay, and the tests that move wait. A file that still names the two requirements after the session moves whole, as before. The tests that move leave the branch of the milestone before the gate, and the gate reads only the other requirements. (5) The requirement IDs of an acceptance example are in the second cell of its row in the table Acceptance examples, as `spec_coverage.py` reads them, whatever the name of the column. The spec template names it `Requirement IDs`. The rest of DEC-088 stays. Supersedes DEC-088. | The review of M16: the usual test file of a module holds the tests of each requirement of the module. When one requirement moved, the whole file moved, and the tests of the requirement that stays left the version with it. The build lane read the column `Requirement`, which the spec template does not have, so the examples of a moved requirement did not move, and the commit of the milestone named them in `Sherpa-Refs`. auto-decided in M16, review |
| DEC-091 | Proposed | DEC-090, with this change to (3) of DEC-088: a changed test file is a helper or a fake only when a JUnit report of the tests of the milestone has cases and no case of this file, and the Files cells of the rows `live` and `random` of the Tools table do not select the file. The rest of DEC-090 stays. Supersedes DEC-090. | The review of M16: the fast checks do not run a `live` or a `random` test, so its file has no case in the report of the gate. When the milestone stayed, the runner put such a test into the version without its code, and the live checks after the last milestone (LIVE-001) failed on it. auto-decided in M16, review |
| DEC-092 | Proposed | An addition to (4) of DEC-090, which DEC-091 keeps. A changed test file that names two or more requirements that move goes to the same one test session too, also when it names no requirement that stays. The session puts the tests of each requirement that moves into a file of its own. Then the tests of each requirement that moves are the changed test files whose text names its ID, and only they wait below its new milestone. The rest of DEC-091 stays. | The review of M16: one test file can hold the tests of two requirements that move. LANE-003 moves only the requirement that cannot be built, and each one moves alone to a new milestone (DEC-089(5)), but DEC-090 gives the test session only a file that names a requirement that stays. Whole, the file would wait below the new milestone of each requirement, and the gate of each one would fail on the tests of the other. auto-decided in M16, review |
| DEC-093 | Proposed | DEC-023, with this change: the cases of all the commands of a test check count as one report. A command that writes no report or a report with no test fails the check (CHK-003). When each case of all the commands is skipped, the check fails too, but a command whose cases are all skipped does not fail it alone. After more commands, `check.py` writes one JUnit report at the path of the Report cell, with a root `testsuites` that holds the suites of the report of each command, so the gate of a milestone (DEC-004) and a later cached pass read the cases of each command. The rest of DEC-023 stays. Supersedes DEC-023. | The review of M16: each command wrote its report again, so the gate read only the cases of the last command, and a requirement whose tests passed in an earlier command did not count. A command that held only a skipped test failed the check as "ran no test", although the other commands ran tests. auto-decided in M16, review |
| DEC-094 | Proposed | An addition to (4) of DEC-089 and to (3) of DEC-079. `change_problems(root, milestone, change, checked=None)` gets a fourth parameter: a part of the change. The worktree gets each file of the change, as before. With `checked`, only the test files of that part run, with the bases of that part, so only its new or changed tests need a mutant. An ID counts in each file of the change. After the test session of a TESTFAULT, the build lane gives the whole change and, as `checked`, the change of that session. With no `checked`, the whole change runs, as before. The rest of DEC-089 and DEC-079 stays. | The review of M16: after a decision, the check got only the files of the decision, so the worktree did not have a conftest, a helper or a fake of the same change. A correct test then failed with an error of its own, and the milestone stayed when its one repair was already used. auto-decided in M16, review |
| DEC-095 | Proposed | DEC-089, with these changes. A test session of the build lane that did not finish (its state is not `finished`, for example after the exit code 1) gives no change, also when it wrote files: the runner reads none of its files, so no later session and no commit gets them. `lanes.run_test_session` then gives None. (1) A test session that decides on the TESTFAULT lines and does not finish decided nothing: the TESTFAULT is a failed try, and the next TESTFAULT goes to a new test session. (2) A test session that repairs the problems of the check (point 23) and does not finish repaired nothing: it is a failed try, and the next round gives the problems to a new test session. The one decision and the one repair of (4) count only a test session that finished. (3) A split session (DEC-092) that does not finish, or changes nothing, leaves each shared file whole. The files of each requirement that moves are found before a file leaves the change, so a file that names two requirements that move waits whole below the new milestone of each one. (4) In the record `milestone`, `tries` counts the build sessions that are a try and the test sessions of (1) and (2). The rest of DEC-089, with the addition of DEC-094, stays. Supersedes DEC-089. | The review of M16: the runner read the change of a test session that ended with an error, so a test file that it did not finish joined the change, failed the check, and kept the milestone. A decision or a repair that did not finish used its one time, so the next TESTFAULT was a failed try with no decision, and the next problem of the check kept the milestone. When a file that names two requirements that move stayed whole, it left the change with the first one, so the second one got no test. auto-decided in M16, review |

## 2. Architecture

### 2.1 Components

```mermaid
flowchart LR
  human([Human]) --> skills[Skills of a project]
  human --> dashboard[dashboard.py]
  skills --> documents[(spec, design, plan)]
  dashboard --> approvals[(approvals.json)]
  human --> runner[milestones-runner.py]
  documents --> runner
  approvals --> runner
  runner --> start[Start checks]
  runner --> lanes[Test lane and build lane]
  runner --> version[Version checks and release checks]
  runner --> fixes[One round of fixes]
  lanes --> sessions[Sessions with a guard]
  version --> sessions
  fixes --> lanes
  lanes --> check[check.py]
  version --> check
  runner --> log[(run.jsonl)]
  log --> dashboard
  human --> release[release.py]
  log --> release
```

- The skills talk with the human and write the three documents.
- The runner is a plain script. It starts each session, reads its report lines and runs each check.
- `run.jsonl` is the one log of a run. The dashboard and the release only read it.

### 2.2 Files

| Short | Folder |
| --- | --- |
| `A` | `skills/project-init/assets` |
| `S` | `skills/project-init/assets/scripts` |
| `K` | `skills/project-init/assets/.claude/skills` |
| `P` | `skills/project-init/scripts` |

| File in `S` | Its one task | Made by |
| --- | --- | --- |
| `sherpa/documents.py` | Read and change the spec, the design, the plan and the approvals | M2, M4, M8, M9 |
| `sherpa/records.py` | Add and read the lines of `run.jsonl` | M1 |
| `sherpa/commands.py` | Run one command with a time limit, and stop its process tree | M2 |
| `sherpa/reports.py` | Read JUnit XML and LCOV | M4 |
| `check.py` | The fast, full, edited, commit and clean checks | M5 |
| `spec_coverage.py` | The problems of the spec, and the consistency of the documents | M7, M8 |
| `dashboard.py` | The pages for the human | M3, M9, M17, M23, M25 |
| `sherpa/sessions.py` | Start one session with its role, its prompt and its skills | M10, M12 |
| `sherpa/guard.py` | The hook that refuses a tool call outside the role, and the repair of locked files | M11 |
| `milestones-runner.py` | The command line, and the order of the run | M12, M17 |
| `sherpa/start_checks.py` | The start checks (point 17) | M13 |
| `sherpa/new_tests.py` | The folder of a test session, and the check of its tests | M14, M15 |
| `sherpa/mutants.py` | Make a mutant, run it, and say if a test kills it | M15 |
| `sherpa/repository.py` | Git: branches, commits, merges, worktrees | M15, M16 |
| `sherpa/lanes.py` | The build lane and the test lane | M16, M17 |
| `sherpa/faults.py` | What a fault is | M18 |
| `sherpa/package.py` | Build, install, start and update the package, and the clean machines | M18, M19 |
| `sherpa/live_checks.py` | The live tests, with the real services and with the fakes | M19 |
| `sherpa/version_checks.py` | The checks and the reviews after the last milestone | M20 |
| `sherpa/scenarios.py` | The hidden scenarios: their folder, their run and their faults | M21 |
| `sherpa/fixes.py` | Fix milestones and the one round | M22 |
| `sherpa/run_report.py` | The content of the run report | M23 |
| `release.py` | The proofs and the steps of a release | M24 |
| `sherpa/measures.py` | The measures of point 41 and the cause list | M25 |
| `sherpa/VERSION` | The version of Sherpa (point 49): one line, the date of its last release (`YYYY.MM.DD`), or `unreleased` before the first release. A project gets it with the scripts | M25 |

### 2.3 Settings

The runner gives these variables to a session, a hook or a test.

| Setting | Value | Meaning |
| --- | --- | --- |
| `SHERPA_RUN` | The ID of the run | It is in each record. With no value, a person works |
| `SHERPA_ROLE` | A role of section 3.6 | The guard reads it |
| `SHERPA_PACKAGE` | The folder of the installed package | The `e2e` and `ui` tests of the full checks use it |

### 2.4 Module boundaries

- `documents.py`, `records.py`, `commands.py` and `reports.py` import no other module of Sherpa.
- No import goes in a circle. `milestones-runner.py` is at the top, and no module imports it.
- A module of `sherpa/` can import `check` and `spec_coverage`.

### 2.5 Libraries

None. The shipped scripts and the installer use only the standard library of Python. The tools of
the test suite are in `requirements-dev.txt`.

| Library | Why | How it is used |
| --- | --- | --- |

### 2.6 External services

| Service | Data it gets | Cost |
| --- | --- | --- |
| Claude Code (`claude`) | The files of the project, through a session | The subscription of the human |
| GitHub (`gh` and git) | The repository of the project | Free within the quota of the account |

### 2.7 Facts from a probe

Five headless sessions with Claude Code 2.1.318 on December 15, 2026, in the mode
`bypassPermissions` on Windows, gave these facts:

- A `deny` rule holds. An `ask` rule also refuses, and the session continues.
- The shell tool was PowerShell, so a rule for `Bash(...)` alone did nothing. Each shell rule needs
  the two names.
- A hook before a tool can refuse a read, a shell command and a skill. It sees the environment
  variables that the runner sets.
- `--plugin-dir` loads a copy of a plugin, with only the skills in that folder.
- Three sessions at the same time work.
- The usage limit ends a session with exit code 1. The JSON has `"is_error": true`,
  `"api_error_status": 429`, `"terminal_reason": "api_error"`, `"api_error": "usage_limit_reached"`
  and a `result` that starts with `You've hit your`.

### 2.8 Parts that leave Sherpa

No requirement asks for these parts, and the user approved their removal:

- The 14 project modules, their rules files, the 12 tool configs and the conda environment. The plan
  step of a project writes the configs that the project needs (point 10).
- `ste_lint.py`, `cleanup.py`, `docs/bugs.md`, the skill `/find-bugs`, `mutation.yml` and
  `check.yml`.
- In the runner: the stops for an approval, the review before each merge, the pause for a human
  test, the chat steps `--tests-only` and `--review-only`, the table in the terminal and the timed
  tests.
- In the dashboard: the code map, the trace, the check budget and the part with the principles.
- The IDs `SCN-NNN` in the spec.

## 3. Data and formats

### 3.1 The Tools table

It is in `docs/design.md` of a project, with the columns Check, Command, Files and Report. Two
checks with one command share a row (`lint, complexity`). A check with no tool has `not applicable:
<reason>` as its command. These are all the names:

| Group | Names |
| --- | --- |
| Project | `install`, `versions`, `test-files`, `locked-files`, `missing-part`, `real-services` |
| Static | `fix`, `lint`, `complexity`, `format`, `types`, `boundaries`, `duplicates` |
| Tests | `unit`, `e2e`, `ui`, `live`, `random`, `coverage` |
| Security | `dependencies`, `secrets`, `security` |
| Package | `build`, `install-package`, `start`, `update`, `publish` |

- `{files}` in a command gets the selected files, and `{folder}` gets the folder of the package.
- `missing-part` holds a pattern in place of a command. It finds the messages that say "this part
  does not exist yet", such as `ModuleNotFoundError|Cannot find module`.
- `wrong-result` is a row that a table can leave out. It holds a pattern of a failed assertion,
  such as `AssertionError`. A new test that fails is valid only when this pattern or the pattern of
  `missing-part` finds its message (DEC-082). Write this row when the test tool gives each
  exception of a test as a failed test. The pattern finds each message of the test tool for a
  wrong result: a failed assertion, and an expected error that did not occur. A test that passes at
  once counts when it fails on a mutant whose file ran (the mutant compiles), or with a message that
  this pattern finds (DEC-085). With no row, an error of the test itself, such as a misspelled
  name, is a valid failure (DEC-083). With no row, a failure on a mutant does not count when the
  LCOV report of the run has no line of the file of the mutant (DEC-086).
- `real-services` holds `NAME=value`, the setting that selects the real services.

### 3.2 The other tables of a project

| Table | Document | Columns |
| --- | --- | --- |
| Launch checklist | spec | Part, Requirements, Reason |
| Approved parts | design | Part, Kind, Why, Ceiling, Check |
| Test levels | design | Requirement, Level, Real part or fake |
| Milestones at a glance | plan | Milestone, Description, Model, Effort, Human test, Status |

- **Launch checklist:** the Requirements cell has IDs, or `not applicable`, and then the reason is
  necessary. The ten parts are: Capacity and performance, Reliability and failover, Monitoring,
  Security, External dependencies, Release and rollback, Messages and failures, Input and machine of
  the user, Operation for years, Data after a crash and an update.
- **Approved parts:** the kind is `library`, `service`, `permission` or `device`. Check is a command
  that ends with 0 if the part is available.
- **Milestones at a glance:** the status is `open`, or `stays` when the run kept the milestone.

### 3.3 The block of a milestone in a project

```markdown
### M<n> — <title>

- **Refs:** <requirement IDs, EX-NNN and DEC-NNN>
- **Module:** <the module that owns the change>
- **Depends on:** <requirement IDs, or none>
- **Build:** <the steps>
- **Human test:** <the steps and the expected result; only if no tool can prove it>
- **Fixes:** <M-numbers; only in a fix milestone>
- **Stays:** <the reason; only the runner writes it>
```

### 3.4 The lines of a session report

The runner reads only these lines. All other text of a report is not data.

```text
DECISION: <decision> | <reason> | <cost if it is wrong>
TESTFAULT: <test> | <requirement ID> | <reason from the spec>
CANNOT: <requirement ID> | <reason>
FINDING: <what it breaks> | <file:line> | <fault> | <simplest repair>
QUESTION: <question> | <document and ID> | <what can stop> | <best answer>
```

### 3.5 The records of a run

Each line of `run.jsonl` has `at`, `run` and `kind`, and then the fields of its kind. The run is the
value of the variable `SHERPA_RUN`, which the runner sets.

| Kind | Fields |
| --- | --- |
| `run` | `event` (start or end), `sherpa`, `plugin`, `models` |
| `session` | `milestone`, `role`, `state`, `seconds`, `tokens`, `model` |
| `check` | `milestone` (0 after the last one), `name`, `state`, `detail`, `seconds`, `cached` |
| `milestone` | `milestone`, `state` (passed, failed or waits), `tries`, `seconds`, `reason` |
| `stop`, `wait` | `cause`, `reason`, `seconds` |
| `decision` | `milestone`, `decision`, `reason`, `cost` |
| `refused` | `milestone`, `role`, `path` |
| `broken` | `milestone`, `text`: a report line with too few parts |
| `fault` | `fault` (its kind), `text`, `source`, `requirement`, `module`, `stays` |
| `mutant` | `file`, `line`, `state` (killed, survived or not run) |
| `human` | `requirement`, `state` (open, passed or failed), `steps`, `sha256` |

### 3.6 Roles, branches and commits

| Role | Files that it can change | Skills |
| --- | --- | --- |
| `test` | The files of `test-files` | `/write-tests`, or `/write-scenarios` |
| `build` | All files, but no test file, no locked file, no `docs/` except `docs/user/`, no `.claude/`, `.githooks/`, `.github/` or `scripts/`, and no `CLAUDE.md` | The two skills of the plugin |
| `review` | None | `/code-review-sherpa` |
| `use` | None | `/use-software` |
| `questions` | None | None |

- The runner gives the role in `SHERPA_ROLE`.
- A version has the branch `version/<name>`, and a milestone has `milestone/M<n>`.
- The runner writes each commit of a milestone, with the trailers `Sherpa-Run`, `Sherpa-Milestone`,
  `Sherpa-Module` and `Sherpa-Refs`. A commit with no `Sherpa-Run` is the work of a person.

## 4. Interfaces

A milestone makes exactly these names. A later milestone and its tests use them. No name starts with
`test_` or `Test`, because pytest would collect it as a test.

```python
# sherpa/documents.py
def table(root: Path, document: str, title: str) -> list[dict[str, str]]
    # the rows below the heading `title` of docs/<document>.md, by column name; `\|` is a `|`
def set_cell(root: Path, document: str, title: str, *cell: str) -> None
    # cell: the key (the first cell of the row), the column and the value (DEC-014)
@dataclass(frozen=True)
class Tool: check: str; command: str; files: tuple[str, ...]; report: str; reason: str
def tools(root: Path) -> dict[str, Tool]
@dataclass(frozen=True)
class Milestone:
    id: int; title: str; model: str; effort: str
    requirements: tuple[str, ...]; examples: tuple[str, ...]; module: str
    depends_on: tuple[str, ...]; build: tuple[str, ...]; human_test: tuple[str, ...]
    fixes: tuple[int, ...]; stays: str
def milestones(root: Path) -> list[Milestone]
def add_milestone(root: Path, milestone: Milestone) -> int      # gives the number
def remove_milestone(root: Path, number: int) -> None
def keep_milestone(root: Path, number: int, reason: str) -> None
def waits_for(milestone: Milestone, staying: Sequence[Milestone]) -> str   # a requirement, or ""
def approve(root: Path, document: str, *, sha256: str | None = None, spec_sha256: str | None = None) -> None   # DEC-043
def is_approved(root: Path, document: str) -> bool        # the hash of today is the approved hash
def change_since_approval(root: Path, document: str) -> str       # a diff, or ""

# sherpa/records.py
def add(root: Path, kind: str, **fields: str | int | float) -> None      # safe for two threads
def read(root: Path, kind: str = "", run: str = "") -> list[dict[str, Any]]

# sherpa/commands.py
@dataclass(frozen=True)
class Done: code: int; output: str; seconds: float; timed_out: bool
def run(command: str, folder: Path, seconds: float, extra: Mapping[str, str] | None = None) -> Done

# sherpa/reports.py
@dataclass(frozen=True)
class CaseResult: name: str; state: str; message: str   # passed, failed, error or skipped
    classname: str = ""                                    # the class of the report (DEC-080)
def case_results(report: Path) -> list[CaseResult]
def covered_lines(report: Path) -> dict[str, dict[int, int]]      # file, line, count
def branch_share(report: Path) -> float | None

# check.py: --fast [--changed COMMIT] | --full | --edited [FILE] | --commit | --clean (DEC-022)
@dataclass(frozen=True)
class CheckResult: name: str; state: str; detail: str; seconds: float; cached: bool
def run_checks(root: Path, names: Sequence[str], files: Sequence[str] = ()) -> list[CheckResult]
def input_hash(root: Path, tool: Tool, staged: bool = False) -> str
def batches(command: str, root: Path, files: Sequence[str]) -> list[str]   # DEC-023, DEC-093
def run_git(root: Path, *args: str, stdin: bytes = b"", codes: Container[int] = (0,)
            ) -> subprocess.CompletedProcess[bytes]                         # DEC-076

# spec_coverage.py: --spec | --consistency
def spec_problems(root: Path) -> list[str]
def consistency_problems(root: Path) -> list[str]

# sherpa/sessions.py
@dataclass(frozen=True)
class SessionReport:
    state: str            # finished, failed or timed out
    lines: dict[str, list[tuple[str, ...]]]      # by the word before the colon
    tokens: int; model: str; seconds: float; refused: tuple[str, ...]
def run_session(root: Path, role: str, prompt: str, milestone: Milestone | None,
                *folder: Path) -> SessionReport      # at most one folder (DEC-048)
def ask_questions(root: Path) -> list[str]                # the QUESTION lines

# sherpa/guard.py
def may_change(root: Path, role: str, path: str) -> bool
def refusal(root: Path, role: str, tool: str, data: Mapping[str, Any]) -> str    # a reason, or ""
class Snapshot(dict[str, bytes]):                         # DEC-066
    listed: bool                                          # git listed the files
def snapshot(root: Path, role: str) -> Snapshot           # each file outside the role
    # and each file of ignore rules (DEC-063)
def restore(root: Path, role: str, before: Snapshot) -> list[str]
    # puts back each file that is different, deletes each new one, and gives the paths;
    # when git listed the files for the snapshot and cannot list them now, it deletes none
    # and gives `.git` too (DEC-065, DEC-066)

# sherpa/start_checks.py
def start_problems(root: Path) -> list[str]
def first_fix(root: Path) -> Milestone | None

# sherpa/new_tests.py
@dataclass(frozen=True)
class ChangedTests: milestone: int; base: str; files: dict[str, bytes | None]   # None: deleted
    before: dict[str, bytes | None] = field(default_factory=dict)   # the folder as made (DEC-073)
def make_folder(root: Path, commit: str, earlier: Sequence[ChangedTests]) -> Path
def read_change(folder: Path, milestone: int, commit: str) -> ChangedTests
def apply_change(root: Path, change: ChangedTests) -> list[str]      # the files that do not join
def change_problems(root: Path, milestone: Milestone, change: ChangedTests,
                    checked: ChangedTests | None = None) -> list[str]   # runs only `checked` (DEC-094)
def discard(folder: Path) -> None              # removes a made folder and its record (DEC-075)
def ignored(root: Path, names: Sequence[str]) -> set[str]   # the names that the root ignores
def checkout_files(root: Path, commit: str, files: Mapping[str, str]) -> dict[str, bytes]
                                               # a checkout form of each file (DEC-077)

# sherpa/mutants.py
@dataclass(frozen=True)
class Mutant: file: str; line: int; old: str; new: str
def make_mutants(root: Path, lines: Mapping[str, Sequence[int]]) -> list[Mutant]
def is_killed(worktree: Path, mutant: Mutant, tests: Sequence[str]) -> bool | None
    # None: the mutant does not compile, so the report has no test, or a test failed and no case
    # kills (DEC-086)
@dataclass(frozen=True)
class MutantRun: cases: list[CaseResult]; output: str; loaded: bool | None   # DEC-086
def mutant_results(worktree: Path, mutant: Mutant, tests: Sequence[str]) -> MutantRun
def file_ran(worktree: Path, coverage: Path, name: str) -> bool  # a line of the file ran
def kills(case: CaseResult, wrong: re.Pattern[str] | None, loaded: bool | None = None,
          output: str = "") -> bool                              # the one rule of a kill

# sherpa/repository.py
def start_version(root: Path) -> str                      # makes or finds version/<name>
def start_milestone(root: Path, number: int) -> str       # a clean milestone/M<n> from the version;
                                                          # gives the commit of the version (DEC-089)
def commit_milestone(root: Path, milestone: Milestone) -> str       # the commit, with its trailers
def merge_milestone(root: Path, number: int) -> None      # into the version; deletes the branch
def worktree(root: Path, commit: str) -> AbstractContextManager[Path]
def built_by(root: Path, requirement: str) -> tuple[int, str]      # milestone and module, or (0, "")

# sherpa/lanes.py
@dataclass(frozen=True)
class Outcome: state: str; reason: str       # passed, failed or waits
def gate(root: Path, milestone: Milestone) -> Outcome
def build_milestone(root: Path, milestone: Milestone, change: ChangedTests) -> Outcome
def run_milestones(root: Path) -> list[Outcome]           # the two lanes

# milestones-runner.py: (no option: the run) | --questions
def run_version(root: Path) -> int           # the exit code

# sherpa/faults.py
@dataclass(frozen=True)
class Fault:
    kind: str; text: str; source: str; requirement: str = ""; module: str = ""
    mutant: Mutant | None = None       # only for a missing test

# sherpa/fixes.py
def fix_milestones(root: Path, faults: Sequence[Fault]) -> list[Milestone]
def run_round(root: Path, faults: Sequence[Fault]) -> list[Fault]      # the faults that are left

# sherpa/package.py
@dataclass(frozen=True)
class Package: path: Path; sha256: str; commit: str
def build_package(root: Path) -> Package | Fault
def installed(root: Path, package: Package) -> AbstractContextManager[Path]
def clean_machine_faults(root: Path) -> list[Fault]
def update_faults(root: Path, package: Package) -> list[Fault]

# sherpa/live_checks.py
def live_faults(root: Path) -> list[Fault]

# sherpa/version_checks.py
def version_faults(root: Path, package: Package) -> list[Fault]
def is_valid_finding(root: Path, parts: Sequence[str]) -> bool

# sherpa/scenarios.py
def write_scenarios(root: Path, milestones: Sequence[Milestone]) -> None
def scenario_faults(root: Path, package: Package) -> list[Fault]

# sherpa/run_report.py
@dataclass(frozen=True)
class Report:
    stops: tuple[str, ...]; staying: tuple[Milestone, ...]; questions: tuple[str, ...]
    decisions: tuple[str, ...]; findings: tuple[Fault, ...]; human_tests: tuple[str, ...]
    checks: tuple[CheckResult, ...]
def run_report(root: Path, run: str) -> Report

# release.py [--without ID ...]
def release_problems(root: Path, without: Sequence[str]) -> list[str]

# sherpa/measures.py
def values(root: Path) -> dict[str, list[float | None]]          # one value for each run
```

## 5. Test design

### 5.1 Rules for the tests

- The tests of a module are in `tests/test_<module>.py`. The test names of the plan are exact, and
  each name starts with the ID of its requirement. One test can have more than one case.
- A test imports a module of Sherpa at the top of its file, as `from sherpa.records import add` or
  `import check`.
- A new test must fail with a wrong result, or because its module or its name is missing. Thus a
  test runs a script that does not exist yet as a command and asserts the exit code. It asserts that
  a file exists before it reads the file.
- No test uses the network, the real `claude` or the real `gh`. `tests/fake_claude.py` and
  `tests/fake_gh.py` take their place, and a milestone can give them a new state.
- Each test works in `tmp_path`. `tests/helpers.py` makes the projects. A sample project has a Tools
  table with commands that run in less than one second, such as a small Python script that writes a
  report.
- A change of `tests/helpers.py` or of a fake keeps the older test files green, also before the
  build.
- `tests/conftest.py` removes each variable `SHERPA_*` of the run that builds Sherpa. A test that
  needs one sets it.
- A test that needs the ID of an ended process keeps the process object until the test ends. Without
  it, Windows can give the ID to a new process.
- No test waits longer than one second. A wait of the runner is a value that the test makes short.
- An older test that the new behavior replaces leaves the suite or changes, also when the entry Old
  tests does not name it. Do not make a test weaker for another reason.
- Before M26, a test that compares a skill, a template or a script with `A/docs/workflow.md` or its
  page leaves the suite in the milestone that changes that file.
- The set `NOT_YET` in `tests/helpers.py` holds the shipped files that still name a tool of a
  language. A milestone that cleans such a file does not change the set: its own test
  `test_nfr_001_...` reads the file. M26 removes the set and `is_not_yet`. In the same change, the
  two tests that call `is_not_yet` lose the call, so they fail with a wrong result until the build.

### 5.2 Level of each requirement

`unit` calls the code with its files and starts no other program. `e2e` runs a script, a program or
a whole flow. No requirement needs a `ui` or a `live` test: the dashboard tests read the page as
text, and the human test of M17 uses the real service.

| Requirement | Level | Real part or fake |
| --- | --- | --- |
| INIT-001 | `e2e` | Real git, the fake `gh` |
| INIT-002 | `e2e` | Real git, the fake `gh` |
| INIT-003 | `e2e` | Real git, the fake `gh` |
| DOC-001 | `unit` | Real files |
| LOG-001 | `unit` | Real files |
| CMD-001 | `e2e` | Real processes |
| DASH-001 | `unit` | Real files |
| DASH-002 | `unit` | Real files |
| TOOL-001 | `unit` | Real files |
| TOOL-002 | `unit` | Real reports of two tools |
| CHK-001 | `e2e` | Real git, small commands |
| CHK-002 | `e2e` | Real git |
| CHK-003 | `e2e` | Small commands |
| CHK-004 | `e2e` | Small commands |
| CHK-005 | `e2e` | Real git, small commands |
| CHK-006 | `e2e` | Small commands |
| CHK-007 | `e2e` | Small commands |
| SPEC-001 | `e2e` | Real files |
| SPEC-002 | `e2e` | Real files |
| SPEC-003 | `e2e` | Real files |
| DES-001 | `unit` | Real files |
| DES-002 | `unit` | Real files |
| PLAN-001 | `unit` | Real files |
| PLAN-002 | `unit` | Real files |
| PLAN-003 | `e2e` | Real files |
| APPR-001 | `e2e` | Real git |
| APPR-002 | `e2e` | Real server on 127.0.0.1 |
| APPR-003 | `e2e` | Real server on 127.0.0.1 |
| APPR-004 | `unit` | Real files |
| SES-001 | `e2e` | The fake `claude` |
| SES-002 | `e2e` | The fake `claude` |
| SES-003 | `e2e` | The fake `claude` |
| GUARD-001 | `unit` | Real files |
| GUARD-002 | `e2e` | Real git |
| GUARD-003 | `e2e` | Real git, the fake `claude` |
| GUARD-004 | `e2e` | Real processes |
| GATE-001 | `e2e` | The fake `claude` |
| WAY-001 | `unit` | Real files |
| WAY-002 | `unit` | Real files |
| START-001 | `e2e` | The fakes of `claude` and `gh` |
| START-002 | `e2e` | Small commands |
| START-003 | `e2e` | Real git, small commands |
| TEST-001 | `e2e` | Real git |
| TEST-002 | `e2e` | Real git |
| TEST-003 | `e2e` | Small commands |
| TEST-004 | `unit` | Real files |
| MUT-001 | `e2e` | Real git, small commands |
| MUT-002 | `e2e` | Real git, small commands |
| LANE-001 | `e2e` | Real git, the fake `claude` |
| LANE-002 | `e2e` | Real git, the fake `claude` |
| LANE-003 | `e2e` | Real git, the fake `claude` |
| LANE-004 | `e2e` | Real git, small commands |
| LANE-005 | `e2e` | Real git, the fake `claude` |
| LANE-006 | `e2e` | Real git, the fake `claude` |
| LANE-007 | `e2e` | Real git, the fake `claude` |
| RUN-001 | `e2e` | Real git, real processes |
| RUN-002 | `e2e` | Real git, the fake `gh` |
| PKG-001 | `e2e` | A small package |
| PKG-002 | `e2e` | A small package |
| PKG-003 | `e2e` | Real git, a small package |
| CLEAN-001 | `e2e` | The fake `gh` |
| UPD-001 | `e2e` | Two small packages |
| LIVE-001 | `e2e` | A local server in place of the service |
| REV-001 | `e2e` | Real git, the fake `claude` |
| REV-002 | `e2e` | The fake `claude` |
| REV-003 | `unit` | Real files |
| SCEN-001 | `e2e` | Real git, the fake `claude` |
| SCEN-002 | `e2e` | The fake `claude` |
| USE-001 | `e2e` | The fake `claude`, a small package |
| FIX-001 | `e2e` | Real git |
| FIX-002 | `unit` | Real files |
| FIX-003 | `e2e` | Real git, the fake `claude` |
| FIX-004 | `e2e` | Real git, small commands |
| REP-001 | `unit` | Real files |
| REP-002 | `e2e` | Real server on 127.0.0.1 |
| REL-001 | `e2e` | Real git, the fake `gh` |
| REL-002 | `e2e` | Real git, the fake `gh` |
| REL-003 | `e2e` | Real git, the fake `gh` |
| MEAS-001 | `e2e` | Real git, a log of a fake run |
| MEAS-002 | `unit` | Logs of two fake runs |
| MEAS-003 | `unit` | A log of a fake run |
| NFR-001 | `unit` | Real files |
| NFR-002 | `unit` | Real files |
| NFR-003 | `unit` | Real files |

## 6. Open design questions

None.

## 7. Rules for each milestone

- `spec.md`, `workflow.md` and the folder `references/` do not change during the run.
- The work is on the branch `rebuild`. `main` gets it after the trial projects (`plan.md`). The
  installed skill is a copy, so the user keeps the old version until then.
- A shipped script names no language and no library, and it imports only the standard library of
  Python 3.12 and the package `sherpa`.
- Windows is the only target, but `check.py` and the modules that it imports also run on Linux.
- Each function obeys the limits of point 27, and it has type hints and a documentation comment.
- The built `CLAUDE.md` of a new project has fewer than 200 lines.
- All prose is in ASD-STE100: short sentences, active voice, and one name for one thing.
- **One exception to `CLAUDE.md`:** before M26, no milestone changes `A/docs/workflow.md` and its
  page. M26 writes the two one time.
- The files in `scripts/` at the root of this repository run the rebuild. No milestone changes them.
  `scripts/milestones-runner.py` is also the source of the code that the new runner keeps: move a
  function from it where it fits, and change it only where a requirement asks for it.
- Delete a file with `git rm`. A rule refuses `rm -r`, an install and a push.

## 8. Cases to look for in a review

The spec implies these cases, and they are the most probable ones to hurt a user:

1. The usage limit or an outage in the middle of a run: the run waits and continues (M10).
2. A tool that ends with exit code 0 but ran no test or wrote no report: a failure (M5).
3. A crash or Ctrl+C: the next start loses nothing that passed (M17).
4. Two milestones that change the same test file: no test disappears (M14).
5. A path with a space or an accent, and a `|` in a cell of a table (M2, M5).
