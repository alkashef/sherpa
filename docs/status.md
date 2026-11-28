# Status of the finish

The state of each step of `completion-plan.md`, and of each other item that is open. Claude
updates this file when a status changes. Status: `-` to do, `doing`, `done`. A step is done when
it is built, committed and pushed, nothing still runs, and no issue is open.

The order follows the dependencies, so that no work is done two times: first the runs that can
find faults, then the repairs (C1), then the steps that check or write the README and the docs,
and the release last.

The Model and effort column recommends the Claude model and the effort for the session that
does the step, by the rule of `/write-plan`: the smallest that fit. `opus` is for a step that
judges or repairs the framework, or writes much text that must agree with the code. `sonnet` is
for a step that follows written steps. The aliases mean the latest model of each family.

Last update: November 28, 2026.

| # | Step | What it is, and why it is in this place | Model and effort | Status |
| --- | --- | --- | --- | --- |
| 1 | D1 | CI workflow (Windows only, by the user's decision). It needs nothing, and every later run uses it. | `sonnet`, medium | done |
| 2 | B5 | Other modules: `llm`, `validation`, `logging` and `live_checks.py` in a real run; the others accepted as suite-only. | `opus`, high | done |
| 3 | Hosted LLM provider | B5 used a local model only. On November 25, 2026, a run used an OpenAI model with the user's key, kept outside the project, and a ceiling of 1 USD. Its live check passed, and the key is in no file, output or transcript. A run can find faults, so it comes before C1. | `opus`, high | done |
| 4 | RUN-19 | No rule or deny rule stopped an unattended session from reading `config/.env`, so a real key could land in a session transcript. Found while row 3 was planned. Option A, approved by the user on November 25, 2026: deny rules and a rule line, checked in real sessions with a fake key. Recorded in C1. | `opus`, medium | done |
| 5 | B3 | Real interview, the only test of "zero lines of code" from the first step. 2 hours of the user's time. It can find faults, so it comes before C1. The interview ended on November 28, 2026: the user approved the spec, the design and the plan of the unison project (21 milestones). The runner started the same day. Its review blocked M1 two times: the user approved a repair, then the merge, and a milestone M22 was added to repair two findings. At 20:14 M1, M22 and M2 were merged, and the runner worked on M3. The plan's estimate of 1 hour of runs is too low for 21 milestones. Done when the runner merges each milestone. | `opus`, high | doing |
| 6 | B4 | GitHub run on the project of B5: `check.yml`, `mutation.yml`, `/find-bugs` and a release. It can find faults, so it comes before C1. | `sonnet`, high | done |
| 7 | C1 | Repairs of the faults that steps 2 to 6 find, and of RUN-19. After all the runs, so each repair is made one time. It opens again when a run finds a fault. Opened by B3 on November 25, 2026: old personal copies of the project skills would have run in place of the project's own. Moved to a backup folder, and the README install steps now say so. It closes when the B3 interview runs the project's own skills. B3 also found that step 1 of `/project-init` ran plain `python` (the Microsoft Store stub) before the fallback to Miniconda; repaired, with a test. On November 26, 2026, the dashboard of the B3 project stopped with WinError 10013 because another program held port 8765: it now falls back to a free port. It also got a side panel of links and grouped needs, by the user's request. The new `dashboard.py` is in the B3 project; the user committed it there. The consistency lines of the dashboard showed "milestone milestone M1 in plan.md", because `spec_coverage.py` already writes "milestone" before the ID; repaired, with a test. On November 28, 2026, the user noted three faults of the interview (questions all at once, long replies, empty sections in the end report). The user first decided to repair them after B3, then started the repairs the same day, after the interview: the run uses the skills that the unison project holds. All three are repaired: `/write-spec` puts one open item in each message, in a draft and a review too, and `CLAUDE.md` now makes a message with a question short, with no report, and leaves out a report line with nothing in it. The small faults that the checks left are in `completion-plan.md`. Nothing is copied into the unison project before its run ends. C1 stays open while the run of B3 goes on. | `opus`, high | doing |
| 8 | USER-25 to USER-29 | The user's workflow ideas of B3 (November 28, 2026), in Part 2, section H, of `unapproved-ideas.md`: one review of the inputs in a document for the human, approvals in the chat are enough, the spec in two passes, a UI design step, and the dashboard shows the stage of each version. The user decides each one, one at a time. All five are approved on November 28, 2026 (Part 1 of `unapproved-ideas.md`). The same day the user approved the build plan (7 steps, 0 to 6), decided its open points, and replaced the two passes of USER-27 with one approval of the spec. Step 0 (the decisions recorded) is done. Next: step 1, USER-26. After C1, because they change the workflow that the repairs touch. Before E1 and E2, because those describe the workflow. An approved idea that adds files opens D3 again. | `opus`, high | doing |
| 9 | D2 | Clean clone install: the README setup steps on a new user profile. After the repairs, because they can change those steps. Done on November 25, 2026: it found four faults (a folder of one machine in `SKILL.md`, the terms of Anaconda, the git identity, the module syntax), now repaired, and the second run of `/project-init` passed `check.py`. | `sonnet`, medium | done |
| 10 | D3 | README file tree. After every step that adds files, so the tree is written one time. | `sonnet`, low | done |
| 11 | E1 | `docs/v5/`: report, presentation and demo. After parts B to D, so it is written one time. On November 25, 2026, the user decided that it waits until B3 is done. It also waits for the decisions of row 8. | `opus`, high | - |
| 12 | E2 | Last README pass. After E1, and after every row of the paths table is closed. | `opus`, medium | - |
| 13 | E3 | Release tag. Last. | `sonnet`, low | - |
