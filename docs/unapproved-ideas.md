# Unapproved ideas

The ideas for sherpa that wait for the user, in the order of the objective. The approved work is in
`plan.md`. What is decided or rejected leaves this file. The git history keeps it.

## Open matters in the target documents

Source: the check of `docs/workflow.html` against `principles.md` and `design-choices.md`, on
December 15, 2026. Three sessions that did not write the page did the check. Each entry is a place
where the two documents disagree, or where they leave the workflow open. The order is: stops, then
quality, then words. A proposal is not approved.

### Stops

1. **Push and merge have no actor and no time.**
   - Texts: point 18 (the run does not push, merge or publish), point 38 (checks "at each push",
     in "During the run"), point 41 (the bugs after a merge), points 18 and 20 (the run on its own
     branch, and each milestone in its own branch).
   - Effect: no text says how milestone 2 gets the code of milestone 1, or when the checks of
     point 38 run.
   - Page: the Runner panel shows points 18 and 38 with no time.
   - Proposal: the runner merges each milestone that passes into the branch of the run. The human
     pushes after the run report. Point 38 goes to "After the run".

2. **The order after the run is open.**
   - Texts: point 39 (one page, and the human answers one time), points 30, 42, 44 and 45 (checks
     after the run), point 45 (each spec gap goes to the questions of point 39), point 46.
   - Effect: no text says who starts these checks, or if they come before the page.
   - Page: Release checks, then Run report with the human tests, then Release.
   - Proposal: the runner starts the checks of points 30, 42, 44 and 45 at the end of the run. Then
     the human gets one page.

3. **The question gate has no actor, and the answers have no place (point 16).**
   - Effect: no tool refuses the start, and an answer that changes the spec has no approval
     (principle 1).
   - Proposal: a script refuses the start. Each answer goes into the spec or the design, and the
     human approves the change.

4. **The budget ceiling of the live checks has no time for its approval (point 30).**
   - Texts: principle 5 (the human gives all approvals for a run before it starts).
   - Proposal: the design holds the ceiling in its table of services, where a row is the approval.

5. **The preflight check and the start checks can be one check or two.**
   - Texts: point 17 (a script, before the run), point 20 (the runner "runs the start checks before
     the first milestone").
   - Page: it shows the two.
   - Proposal: one check. The runner runs the preflight as its start checks.

### Quality

6. **The test lock covers only the build session.**
   - Texts: point 24 (the runner "refuses a build" that changes a test), point 33 (a repair session
     takes each quality finding, and no text names the session that repairs a behavior fault),
     principle 4 (a session that can change a test can make a failing test pass).
   - Effect: a repair session can change a test.
   - Proposal: the lock covers each session that writes code. A repair session also repairs each
     behavior fault.

7. **No text says when a fix milestone of the version checks runs, apart from point 37.**
   - Texts: point 25 (the version counts only when the full checks pass on its last files), the
     definition of done of a version (the full checks "run one time"), principle 3 (a change to a
     file ends the proof).
   - Page: an arrow "Fix milestone" goes from Version checks to the milestone loop.
   - Proposal: one round of fix milestones in the same run for all version checks. Then the full
     checks run one more time.

8. **The go of a release comes before one of its checks.**
   - Texts: the definition of done of a release (the real-world checks pass, and the human gives a
     go), points 43 and 47 (the human starts the release, and then the script checks the installed
     package).
   - Proposal: the start is the go, and the script publishes only if the package passes. The
     definition of done says that.

9. **The review has two units, and "the gate" has no definition.**
   - Texts: points 32 and 35 and step 6 (a review for each milestone), the definition of done
     (reviews in the version row, and none in the milestone row), points 14 and 35 ("its gate").
   - Proposal: the gate is the fast checks on the last files of the milestone. The version row
     names its reviews: points 31, 42 and 45.

10. **No guard protects the approved design.**
    - Texts: point 26 (the runner refuses each edit of the spec), point 28 (a check uses the module
      boundaries of the design).
    - Effect: a session can change the design, and then the check agrees.
    - Proposal: the runner also refuses each edit of the design.

11. **An idea can become work with no approval.**
    - Texts: point 13 (through the spec, the design or the plan step, "with the approval of that
      step"), point 11 (the plan needs no approval).
    - Proposal: point 13 names only the spec step and the design step. Only a fix of behavior that
      the spec states goes through the plan step.

### Words

12. **"Manual check" and "human test" are two names for one thing.**
    - Texts: points 29 and 43 against points 14 and 46 and the definitions.
    - Proposal: "human test" in all texts.

13. **The plan gives the model and the effort, but the list of a milestone does not hold them.**
    - Texts: point 20 against point 14.
    - Proposal: add them to the list of point 14.

14. **"All of these are iterative" disagrees with "No going back".**
    - Texts: the six steps of `principles.md` against point 12.
    - Proposal: the six steps say that a change comes with the next version.

15. **The example of principle 5 installs a library, and point 26 refuses an install.**
    - Proposal: a different example, such as a service that does not answer.

16. **Two steps have no time.**
    - Texts: the script check of the spec (point 7), and the session that writes the hidden
      scenarios (point 37).
    - Proposal: the check runs before the approval of the spec. The session runs before the first
      milestone.
